"""Exercise capture and recognition with accelerated made-up sensor samples."""

import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from aiana.ui.engine import GloveEngine
from aiana.ui.server import create_app


@pytest.fixture(autouse=True)
def silent_audio(monkeypatch):
    """Speech defaults on in the UI; automated capture tests must not play audio."""
    from aiana.actions import speech

    monkeypatch.setattr(speech, "speak", lambda *args, **kwargs: None)


def wait(client):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = client.get("/api/status").json()
        if status["mode"] == "idle":
            assert "error" not in status["state"]
            return
        time.sleep(0.02)
    raise AssertionError("Capture did not finish")


def test_capture_process_and_recognize(tmp_path):
    engine = GloveEngine(root=tmp_path, realtime=False)
    with TestClient(create_app(engine)) as client:
        assert client.post("/api/calibrate").status_code == 200
        wait(client)
        assert client.get("/api/status").json()["calibrated"]
        assert client.post("/api/train/start", json={"word": "hello"}).status_code == 200
        wait(client)
        clips = list((tmp_path / "data/raw/user01").glob("hello_*.csv"))
        assert len(clips) == 7
        for clip in clips:
            values = np.loadtxt(clip, delimiter=",", skiprows=1)
            assert values.shape == (100, 12)
            assert values[0, 0] == 0
        assert client.post("/api/process").status_code == 200
        assert client.post("/api/interpret/start").status_code == 200
        client.post("/api/fake/hand", json={"gesture": "hello"})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get("/api/status").json()
            if status["state"].get("reason") == "accepted":
                assert status["state"]["best_gesture"] == "hello"
                break
            time.sleep(0.02)
        else:
            raise AssertionError("Gesture was not recognized")


def test_validation_and_websocket(tmp_path):
    with TestClient(create_app(GloveEngine(root=tmp_path))) as client:
        assert client.post("/api/train/start", json={"word": "../bad"}).status_code == 400
        with client.websocket_connect("/ws") as ws:
            frame = ws.receive_json()
            assert len(frame["raw"]) == 11
            assert frame["source"] == "fake"


def test_management_endpoints(tmp_path, monkeypatch):
    from aiana.actions import speech

    monkeypatch.setattr(speech, "speak", lambda *args, **kwargs: None)
    engine = GloveEngine(root=tmp_path, realtime=False)
    with TestClient(create_app(engine)) as c:
        assert c.get("/api/ports").status_code == 200
        assert c.post("/api/source", json={"kind": "fake"}).status_code == 200
        assert c.post("/api/source", json={"kind": "bad"}).status_code == 400
        assert c.post("/api/user", json={"user": "user02"}).status_code == 200
        assert c.get("/api/user").json()["user"] == "user02"
        assert c.post("/api/user", json={"user": "../bad"}).status_code == 400
        assert c.put("/api/settings", json={"threshold": 0.7, "reps": 3}).status_code == 200
        assert c.get("/api/settings").json()["reps"] == 3
        assert c.put("/api/settings", json={"threshold": 2}).status_code == 400
        assert c.post("/api/speech", json={"enabled": False, "mode": "mic"}).status_code == 200
        assert c.post("/api/speech/test").status_code == 200
        assert (
            c.put(
                "/api/gestures/hello/action", json={"type": "speak", "phrase": "Hello"}
            ).status_code
            == 200
        )
        assert c.post("/api/actions/cancel").status_code == 200
        assert c.delete("/api/gestures/hello").status_code == 200
        assert c.post("/api/calibrate").status_code == 200
        wait(c)
        c.post("/api/train/start", json={"word": "hello", "reps": 2})
        wait(c)
        old = engine.session["reps"][0]["path"]
        assert c.post("/api/train/redo", json={"rep": 0}).status_code == 200
        wait(c)
        assert len(list((tmp_path / "data/raw/user02").glob("hello_*.csv"))) == 2
        result = c.post("/api/process").json()
        assert len(result["stages"]) == 7
        assert result["gestures"][0]["accuracy"] is not None
        assert old != engine.session["reps"][0]["path"]
        assert c.post("/api/train/discard").status_code == 200
        assert not list((tmp_path / "data/raw/user02").glob("hello_*.csv"))
        assert list((tmp_path / "data/raw/user02").glob("open_*.csv"))
        c.post("/api/train/start", json={"word": "idle"})
        assert c.post("/api/train/cancel").status_code == 200
        assert engine.job is None


def test_drop_rejection_and_settings_persistence(tmp_path):
    from aiana.acquisition.parser import Sample

    engine = GloveEngine(root=tmp_path, realtime=False)
    engine.configure({"threshold": 0.65, "reps": 2})
    engine.begin("hello", 1)
    seq = 0
    for tick in range(301):
        seq += 10 if tick == 250 else 1
        engine._capture(Sample(seq, tick * 20, np.zeros(11)))
    assert engine.session["reps"][0]["status"] == "failed"
    assert engine.session["reps"][0]["drops"] == 9
    loaded = GloveEngine(root=tmp_path, realtime=False)
    assert loaded.settings["threshold"] == 0.65
    assert loaded.excluded == engine.excluded
    engine.discard()
    assert not list((tmp_path / "data/raw/user01").glob("hello_*.csv"))


def test_actions_speech_and_candidates(tmp_path, monkeypatch):
    from aiana.actions import speech

    spoken = []
    monkeypatch.setattr(speech, "speak", lambda text, **kwargs: spoken.append((text, kwargs)))
    engine = GloveEngine(root=tmp_path, realtime=False)
    performed = []
    engine.dispatcher.laptop_fn = performed.append
    with TestClient(create_app(engine)) as c:
        c.post("/api/speech", json={"enabled": True, "mode": "speakers", "rate": 180})
        c.put("/api/gestures/hello/action", json={"type": "speak", "phrase": "Hello"})
        assert engine.dispatch("hello")["outcome"] == "spoke Hello"
        assert spoken == [("Hello", {"mode": "speakers", "rate": 180})]
        c.put(
            "/api/gestures/scroll/action",
            json={"type": "laptop", "action": "scroll_down", "needs_confirm": True},
        )
        engine.dispatch("scroll")
        assert not performed
        assert c.get("/api/status").json()["pending"]["name"] == "scroll"
        c.post("/api/actions/confirm")
        assert performed == ["scroll_down"]
        assert c.get("/api/status").json()["history"]
        assert c.put("/api/gestures/hello/action", json={"type": "bad"}).status_code == 400
        assert c.put("/api/settings", json={"rate": "fast"}).status_code == 400
        assert c.put("/api/settings", json={"unknown": 1}).status_code == 400
