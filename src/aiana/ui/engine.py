"""Single-owner sample engine; all public state is protected by a reentrant lock."""

import csv
import json
import threading
import time
from collections import deque
from datetime import date, datetime
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from aiana.models.features import window_features
from aiana.conflict import check_conflict
from aiana.actions.dispatcher import ActionDispatcher
from aiana.actions.laptop import run_laptop_action
from aiana.actions import speech
from aiana.app.profile import delete_gesture
from pathlib import Path

import numpy as np

from aiana.acquisition.sources import PuppetSource, SerialSource
from aiana.acquisition.windowing import Windower, resample_window
from aiana.app.profile import load_profile, save_profile, valid_name
from aiana.app.runtime import Debouncer
from aiana.models.api import Normalizer
from aiana.models.conditioning import FingerSmoother
from aiana.models import PrototypeRecognizer

HEADER = "timestamp_ms,flex1,flex2,flex3,flex4,flex5,ax,ay,az,gx,gy,gz"


class GloveEngine:
    def __init__(self, user="user01", kind="fake", port=None, root=Path("."), realtime=True):
        self.root = Path(root)
        self.user = user
        self.profile = load_profile(user, self.root / "saved_models")
        self.source = PuppetSource(realtime=realtime) if kind == "fake" else SerialSource(port)
        self.kind = kind
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.ring = deque(maxlen=250)
        self.window = Windower()
        self.debounce = Debouncer()
        self.mode = "idle"
        self.state = {}
        self.job = None
        self.clips = []
        self.connected = False
        self.drops = 0
        self.last = None
        self.thread = None
        self.smoother = None          # filters the diagram's finger values; rebuilt when calibration changes
        self.smoother_for = None
        self.display_flex = None
        self.display_accel = None
        self.calibration_version = 0  # bumps every time a new calibration is applied
        self.realtime = realtime
        self.settings = dict(threshold=0.8, reps=7, mode="speakers", rate=170, enabled=True)
        self.history = deque(maxlen=100)
        self.session = None
        self.results = {}
        self.excluded = set()
        self._load_preferences()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.dispatcher = ActionDispatcher(self.profile.gestures, self._speak, run_laptop_action)

    def start(self):
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        if hasattr(self.source, "close"):
            self.source.close()
        if self.thread:
            self.thread.join(3)

    def _read(self):
        try:
            for sample in self.source.read_samples():
                if self.stop.is_set():
                    break
                with self.lock:
                    self.connected = True
                    if self.last is not None:
                        self.drops += max(0, sample.seq - self.last - 1)
                    self.last = sample.seq
                    self.ring.append(sample)
                    self._update_display(sample)
                    self._capture(sample)
                    window = self.window.push(sample)
                    if self.mode == "interpret" and window is not None:
                        w = resample_window(self.profile.normalizer.transform(window))
                        self.state = self.profile.recognizer.explain(w)
                        name, _ = self.profile.recognizer.predict(w)
                        self.state["detection"] = self.debounce.update(name)
                        self.state["candidates"] = self.state.pop("candidates", [])
                        if self.state["detection"]:
                            self.pool.submit(
                                self.dispatch, self.state["detection"], self.state["confidence"]
                            )
                        self.dispatcher.handle(None)
                if not getattr(self.source, "realtime", True):
                    time.sleep(0.0001)
        except Exception as exc:
            with self.lock:
                self.state = {"error": str(exc)}
        finally:
            self.connected = False

    def _apply_calibration(self, normalizer):
        """Install a new calibration and make the hand diagram follow it straight away.

        Rebuilds the display filter from the most recent samples, so the figure shows the current
        pose in the new range on the very next snapshot instead of waiting for fresh data (or for
        a page reload). `calibration_version` tells the page that the range just changed."""
        self.profile.normalizer = normalizer
        save_profile(self.user, self.profile, self.root / "saved_models")
        self.smoother = self.smoother_for = None
        self.display_flex = None
        for recent in list(self.ring)[-5:]:
            self._update_display(recent)
        self.calibration_version += 1

    def _update_display(self, sample):
        """Filter each sample for the hand diagram (the recognizer uses its own windows)."""
        accel = np.asarray(sample.values[5:8], dtype=np.float64)
        self.display_accel = accel if self.display_accel is None else self.display_accel + 0.15 * (accel - self.display_accel)
        nz = self.profile.normalizer
        if nz is None:
            self.display_flex = None
            return
        if self.smoother is None or self.smoother_for is not nz:
            self.smoother, self.smoother_for = FingerSmoother(sigma=getattr(nz, "noise", None)), nz
        self.display_flex = self.smoother.update(nz.transform(np.asarray(sample.values)[None, :])[0, :5])

    def snapshot(self):
        with self.lock:
            raw = self.ring[-1].values.tolist() if self.ring else [0] * 11
            flex = self.display_flex.tolist() if self.display_flex is not None else None
            rate = 0
            if len(self.ring) > 1:
                elapsed = self.ring[-1].t_ms - self.ring[0].t_ms
                rate = round((len(self.ring) - 1) * 1000 / elapsed, 1) if elapsed > 0 else 0
            return dict(
                user=self.user,
                source=self.kind,
                connected=self.connected,
                raw=raw,
                accel=self.display_accel.tolist() if self.display_accel is not None else raw[5:8],
                flex=flex,
                rate=rate,
                drops=self.drops,
                mode=self.mode,
                calibrated=self.profile.normalizer is not None,
                calibration_version=self.calibration_version,
                state=self.state.copy(),
                session=self.session,
                settings=self.settings.copy(),
                history=list(self.history),
                pending=(
                    dict(
                        name=self.dispatcher.pending[0]["name"],
                        remaining=max(0, 5 - time.monotonic() + self.dispatcher.pending[1]),
                    )
                    if self.dispatcher.pending
                    else None
                ),
            )

    def begin(self, word=None, reps=7):
        with self.lock:
            if self.job:
                raise ValueError("Finish or cancel the current capture first")
            if word is not None and not valid_name(word):
                raise ValueError("Use lowercase letters, digits and hyphens for the word")
            if not 1 <= reps <= 30:
                raise ValueError("Choose between 1 and 30 repetitions")
            self.session = dict(
                id=uuid4().hex,
                word=word,
                reps=[
                    dict(status="pending", path=None, drops=0) for _ in range(reps if word else 2)
                ],
            )
            self.mode = "train" if word else "calibrate"
            self.job = dict(
                names=[word] * reps if word else ["open", "fist"],
                rep=0,
                tick=0,
                samples=[],
                calibration=[],
            )
            self.clips = []
            self.state = {"phase": "Rest", "rep": 1, "reps": reps if word else 2}

    def _capture(self, sample):
        j = self.job
        if not j:
            return
        tick = j["tick"]
        name = j["names"][j["rep"]]
        if tick in (0, 200) and hasattr(self.source, "set_gesture"):
            self.source.set_gesture(name if tick == 200 else "idle")
        self.state.update(
            phase=("Rest" if tick < 50 else str(4 - tick // 50) if tick < 200 else "GO!"), word=name
        )
        if tick > 200:
            j["samples"].append(sample)
        j["tick"] += 1
        index = j.get("redo", j["rep"])
        self.session["reps"][index]["status"] = "current"
        if len(j["samples"]) == 100:
            path = self._save(name, j["samples"])
            self.clips.append(str(path))
            drops = sum(max(0, b.seq - a.seq - 1) for a, b in zip(j["samples"], j["samples"][1:]))
            self.session["reps"][index] = dict(
                status="failed" if drops > 5 else "done", path=str(path), drops=drops
            )
            self.excluded.discard(str(path))
            if drops > 5 or self.mode == "calibrate":
                self.excluded.add(str(path))
                self._save_preferences()
            j["calibration"].append(np.stack([s.values for s in j["samples"]]))
            j["rep"] += 1
            if j["rep"] == len(j["names"]):
                try:
                    if self.mode == "calibrate":
                        if any(r["status"] == "failed" for r in self.session["reps"]):
                            raise ValueError(
                                "Calibration lost too many samples. Please recalibrate."
                            )
                        self._apply_calibration(Normalizer().fit(*j["calibration"]))
                    self.state["phase"] = "FINISHED"
                except ValueError as exc:
                    self.state = {"error": str(exc)}
                self.job = None
                self.mode = "idle"
                if hasattr(self.source, "set_gesture"):
                    self.source.set_gesture("idle")
            else:
                j.update(tick=0, samples=[])
                self.state["rep"] = j["rep"] + 1

    def _save(self, name, samples):
        folder = self.root / "data/raw" / self.user
        folder.mkdir(parents=True, exist_ok=True)
        rep = (
            max([int(p.stem.rsplit("_", 1)[1]) for p in folder.glob(f"{name}_*.csv")], default=0)
            + 1
        )
        path = folder / f"{name}_{rep:03d}.csv"
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(HEADER.split(","))
            writer.writerows([[s.t_ms - samples[0].t_ms, *s.values] for s in samples])
        metadata = dict(
            user_id=self.user,
            session_id=self.session["id"],
            date=str(date.today()),
            hand="right",
            condition="normal",
            refit=False,
            fw_version=1,
            rate_hz=50,
            notes=f"UI source: {self.kind}",
        )
        (folder / "session.json").write_text(json.dumps(metadata, indent=2))
        return path

    def process(self):
        with self.lock:
            if self.job:
                raise ValueError("Wait for capture to finish")
            if not self.profile.normalizer:
                raise ValueError("Calibrate first")
            stages = []

            def stage(name, fn):
                start = time.perf_counter()
                result = fn()
                stages.append(dict(name=name, ms=(time.perf_counter() - start) * 1000))
                return result

            def load():
                grouped = {}
                for path in (self.root / "data/raw" / self.user).glob("*.csv"):
                    name = path.stem.rsplit("_", 1)[0]
                    if str(path) not in self.excluded:
                        grouped.setdefault(name, []).append(
                            np.loadtxt(path, delimiter=",", skiprows=1)[:, 1:]
                        )
                if not grouped:
                    raise ValueError("Record a gesture first")
                return grouped

            grouped = stage("Load clips", load)
            normalized = stage(
                "Calibrate & normalize",
                lambda: {
                    n: [self.profile.normalizer.transform(w) for w in ws]
                    for n, ws in grouped.items()
                },
            )
            windows = stage(
                "Resample to 64 steps",
                lambda: {n: [resample_window(w) for w in ws] for n, ws in normalized.items()},
            )
            features = stage(
                "Extract features",
                lambda: {
                    n: np.stack([window_features(w) for w in ws]) for n, ws in windows.items()
                },
            )
            model = PrototypeRecognizer(threshold=self.settings["threshold"])

            def build():
                for n, fs in features.items():
                    model.examples[n] = fs
                    model.prototypes[n] = fs.mean(0)
                    model.radii[n] = float(np.linalg.norm(fs - fs.mean(0), axis=1).mean())

            stage("Build prototypes", build)
            conflicts = stage(
                "Check conflicts",
                lambda: {n: check_conflict(n, fs, model).warning for n, fs in features.items()},
            )

            def test():
                accuracy = {}
                for name, ws in windows.items():
                    correct = 0
                    if len(ws) < 2:
                        accuracy[name] = None
                        continue
                    for index, w in enumerate(ws):
                        trial = PrototypeRecognizer(threshold=self.settings["threshold"])
                        for n, examples in windows.items():
                            trial.enroll(
                                n, [v for i, v in enumerate(examples) if n != name or i != index]
                            )
                        result = trial.explain(w)
                        correct += result["best_gesture"] == name and result["reason"] in (
                            "accepted",
                            "idle",
                        )
                    accuracy[name] = correct / len(ws)
                return accuracy

            accuracy = stage("Self-test", test)
            self.profile.recognizer = model
            self.results = {n: dict(warning=conflicts[n], accuracy=accuracy[n]) for n in features}
            self.persist()
            return dict(
                stages=stages,
                gestures=self.gestures(),
                warnings=[v for v in conflicts.values() if v],
            )

    def _load_preferences(self):
        path = self.root / "saved_models" / self.user / "ui.json"
        if path.exists():
            data = json.loads(path.read_text())
            self.settings.update(data.get("settings", {}))
            self.excluded = set(data.get("excluded", []))
        self.profile.recognizer.threshold = self.settings["threshold"]

    def _save_preferences(self):
        path = self.root / "saved_models" / self.user / "ui.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(settings=self.settings, excluded=sorted(self.excluded))))

    def persist(self):
        self._save_preferences()
        save_profile(self.user, self.profile, self.root / "saved_models")

    def gestures(self):
        with self.lock:
            mapping = {g["name"]: g for g in self.profile.gestures["gestures"]}
            return [
                dict(
                    name=n,
                    examples=len(v),
                    radius=self.profile.recognizer.radii[n],
                    action=mapping.get(n),
                    **self.results.get(n, {}),
                )
                for n, v in self.profile.recognizer.examples.items()
            ]

    def cancel(self):
        with self.lock:
            self.job = None
            self.mode = "idle"
            if self.session:
                for rep in self.session["reps"]:
                    if rep["status"] == "current":
                        rep["status"] = "pending"
            if hasattr(self.source, "set_gesture"):
                self.source.set_gesture("idle")
            self.state = {"phase": "Cancelled"}

    def discard(self):
        with self.lock:
            self.cancel()
            for rep in (self.session or {}).get("reps", []):
                if rep["path"]:
                    Path(rep["path"]).unlink(missing_ok=True)
            self.session = None

    def redo(self, index):
        with self.lock:
            if self.job or not self.session or not self.session["word"]:
                raise ValueError("Finish a training session first")
            if not 0 <= index < len(self.session["reps"]):
                raise ValueError("Invalid repetition")
            rep = self.session["reps"][index]
            if rep["path"]:
                Path(rep["path"]).unlink(missing_ok=True)
            self.job = dict(
                names=[self.session["word"]], rep=0, redo=index, tick=0, samples=[], calibration=[]
            )
            self.mode = "train"
            self.state = dict(rep=index + 1, reps=len(self.session["reps"]), phase="Rest")

    def switch_source(self, kind, port=None):
        if kind not in ("fake", "serial"):
            raise ValueError("Source must be fake or serial")
        if self.job:
            raise ValueError("Cancel capture before switching source")
        self.close()
        with self.lock:
            self.source = (
                PuppetSource(realtime=self.realtime) if kind == "fake" else SerialSource(port)
            )
            self.kind = kind
            self.stop = threading.Event()
            self.ring.clear()
            self.smoother = self.display_flex = self.display_accel = None
            self.window.reset()
            self.last = None
            self.drops = 0
            self.mode = "idle"
            self.state = {}
        self.start()

    def switch_user(self, user):
        with self.lock:
            if self.job:
                raise ValueError("Cancel capture before switching user")
            profile = load_profile(user, self.root / "saved_models")
            self.user, self.profile = user, profile
            self.excluded = set()
            self.results = {}
            self._load_preferences()
            self.session = None
            self.smoother = self.display_flex = self.display_accel = None
            self.history.clear()
            self.mode = "idle"
            self.debounce = Debouncer()
            self.window.reset()
            self.dispatcher = ActionDispatcher(profile.gestures, self._speak, run_laptop_action)

    def action(self, name, body):
        if not valid_name(name):
            raise ValueError("Invalid gesture name")
        if body.get("type") not in ("speak", "laptop"):
            raise ValueError("Choose speak or laptop")
        if body["type"] == "speak" and not body.get("phrase"):
            raise ValueError("Enter a phrase")
        if body["type"] == "laptop" and body.get("action") not in (
            "scroll_up",
            "scroll_down",
            "ctrl+tab",
            "alt+f4",
            "space",
        ):
            raise ValueError("Unsupported laptop action")
        with self.lock:
            self.profile.gestures["gestures"] = [
                g for g in self.profile.gestures["gestures"] if g["name"] != name
            ] + [dict(body, name=name)]
            self.dispatcher.map[name] = dict(body, name=name)
            self.persist()

    def delete(self, name):
        if not valid_name(name):
            raise ValueError("Invalid gesture name")
        with self.lock:
            if self.job:
                raise ValueError("Finish capture first")
            delete_gesture(self.profile, name)
            self.dispatcher.map.pop(name, None)
            self.excluded.update(
                str(p) for p in (self.root / "data/raw" / self.user).glob(f"{name}_*.csv")
            )
            self.persist()

    def configure(self, values):
        if set(values) - set(self.settings):
            raise ValueError("Unknown setting")
        merged = self.settings | values
        if (
            not isinstance(merged["threshold"], (int, float))
            or not isinstance(merged["reps"], int)
            or not isinstance(merged["rate"], int)
            or not isinstance(merged["enabled"], bool)
        ):
            raise ValueError("Invalid setting type")
        if (
            not 0 <= merged["threshold"] <= 1
            or not 1 <= merged["reps"] <= 30
            or not 80 <= merged["rate"] <= 300
            or merged["mode"] not in ("speakers", "mic")
        ):
            raise ValueError("Invalid settings range")
        with self.lock:
            self.settings = merged
            self.profile.recognizer.threshold = merged["threshold"]
            self._save_preferences()
        return self.settings

    def test_speech(self):
        speech.speak("AIana is ready", mode=self.settings["mode"], rate=self.settings["rate"])

    def _speak(self, text):
        if self.settings["enabled"]:
            speech.speak(text, mode=self.settings["mode"], rate=self.settings["rate"])

    def dispatch(self, name, confidence=1):
        try:
            outcome = self.dispatcher.handle(name)
            mapping = self.dispatcher.map.get(name, {})
            if outcome.startswith("did ") and mapping.get("type") == "speak":
                outcome = (
                    "spoke " + mapping["phrase"] if self.settings["enabled"] else "speech disabled"
                )
            elif outcome.startswith("did ") and mapping.get("type") == "laptop":
                outcome = "did " + mapping["action"]
        except Exception as exc:
            outcome = "Error: " + str(exc)
        with self.lock:
            self.history.appendleft(
                dict(
                    time=datetime.now().isoformat(timespec="seconds"),
                    word=name,
                    confidence=confidence,
                    happened=outcome,
                )
            )
        return {"outcome": outcome}
