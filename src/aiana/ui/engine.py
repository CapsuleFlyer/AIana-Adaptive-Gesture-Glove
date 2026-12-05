"""Single-owner sample engine; all public state is protected by a reentrant lock."""
import csv
import json
import threading
import time
from collections import deque
from datetime import date
from pathlib import Path

import numpy as np

from aiana.acquisition.sources import PuppetSource, SerialSource
from aiana.acquisition.windowing import Windower, resample_window
from aiana.app.profile import load_profile, save_profile, valid_name
from aiana.app.runtime import Debouncer
from aiana.models.api import Normalizer
from aiana.models import PrototypeRecognizer

HEADER = 'timestamp_ms,flex1,flex2,flex3,flex4,flex5,ax,ay,az,gx,gy,gz'


class GloveEngine:
    def __init__(self, user='user01', kind='fake', port=None, root=Path('.'), realtime=True):
        self.root = Path(root)
        self.user = user
        self.profile = load_profile(user, self.root / 'saved_models')
        self.source = PuppetSource(realtime=realtime) if kind == 'fake' else SerialSource(port)
        self.kind = kind
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.ring = deque(maxlen=250)
        self.window = Windower()
        self.debounce = Debouncer()
        self.mode = 'idle'
        self.state = {}
        self.job = None
        self.clips = []
        self.connected = False
        self.drops = 0
        self.last = None
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        if hasattr(self.source, 'close'):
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
                    self._capture(sample)
                    window = self.window.push(sample)
                    if self.mode == 'interpret' and window is not None:
                        w = resample_window(self.profile.normalizer.transform(window))
                        self.state = self.profile.recognizer.explain(w)
                        name, _ = self.profile.recognizer.predict(w)
                        self.state['detection'] = self.debounce.update(name)
                if not getattr(self.source, 'realtime', True):
                    time.sleep(.0001)
        except Exception as exc:
            with self.lock:
                self.state = {'error': str(exc)}
        finally:
            self.connected = False

    def snapshot(self):
        with self.lock:
            raw = self.ring[-1].values.tolist() if self.ring else [0] * 11
            flex = (self.profile.normalizer.transform([raw])[0, :5].tolist()
                    if self.profile.normalizer else None)
            rate = 0
            if len(self.ring) > 1:
                elapsed = self.ring[-1].t_ms - self.ring[0].t_ms
                rate = round((len(self.ring)-1)*1000/elapsed, 1) if elapsed > 0 else 0
            return dict(user=self.user, source=self.kind, connected=self.connected,
                        raw=raw, flex=flex, rate=rate, drops=self.drops, mode=self.mode,
                        calibrated=self.profile.normalizer is not None, state=self.state.copy())

    def begin(self, word=None, reps=7):
        with self.lock:
            if self.job:
                raise ValueError('Finish or cancel the current capture first')
            if word is not None and not valid_name(word):
                raise ValueError('Use lowercase letters, digits and hyphens for the word')
            if not 1 <= reps <= 30:
                raise ValueError('Choose between 1 and 30 repetitions')
            self.mode = 'train' if word else 'calibrate'
            self.job = dict(names=[word]*reps if word else ['open', 'fist'], rep=0, tick=0, samples=[], calibration=[])
            self.clips = []
            self.state = {'phase': 'Rest', 'rep': 1, 'reps': reps if word else 2}

    def _capture(self, sample):
        j = self.job
        if not j:
            return
        tick = j['tick']
        name = j['names'][j['rep']]
        if tick in (0, 200) and hasattr(self.source, 'set_gesture'):
            self.source.set_gesture(name if tick == 200 else 'idle')
        self.state.update(phase=('Rest' if tick < 50 else str(4-tick//50) if tick < 200 else 'GO!'), word=name)
        if tick > 200:
            j['samples'].append(sample)
        j['tick'] += 1
        if len(j['samples']) == 100:
            path = self._save(name, j['samples'])
            self.clips.append(str(path))
            j['calibration'].append(np.stack([s.values for s in j['samples']]))
            j['rep'] += 1
            if j['rep'] == len(j['names']):
                try:
                    if self.mode == 'calibrate':
                        self.profile.normalizer = Normalizer().fit(*j['calibration'])
                        save_profile(self.user, self.profile, self.root / 'saved_models')
                    self.state['phase'] = 'FINISHED'
                except ValueError as exc:
                    self.state = {'error': str(exc)}
                self.job = None
                self.mode = 'idle'
                if hasattr(self.source, 'set_gesture'):
                    self.source.set_gesture('idle')
            else:
                j.update(tick=0, samples=[])
                self.state['rep'] = j['rep'] + 1

    def _save(self, name, samples):
        folder = self.root / 'data/raw' / self.user
        folder.mkdir(parents=True, exist_ok=True)
        rep = max([int(p.stem.rsplit('_', 1)[1]) for p in folder.glob(f'{name}_*.csv')], default=0)+1
        path = folder / f'{name}_{rep:03d}.csv'
        with path.open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(HEADER.split(','))
            writer.writerows([[s.t_ms-samples[0].t_ms, *s.values] for s in samples])
        metadata = dict(user_id=self.user, session_id='ui', date=str(date.today()), hand='right', condition='normal', refit=False, fw_version=1, rate_hz=50, notes=f'UI source: {self.kind}')
        (folder / 'session.json').write_text(json.dumps(metadata, indent=2))
        return path

    def process(self):
        with self.lock:
            if self.job:
                raise ValueError('Wait for capture to finish')
            if not self.profile.normalizer:
                raise ValueError('Calibrate your glove first')
            model = PrototypeRecognizer()
            grouped = {}
            for path in (self.root / 'data/raw' / self.user).glob('*.csv'):
                name = path.stem.rsplit('_', 1)[0]
                if name in ('open', 'fist'):
                    continue
                raw = np.loadtxt(path, delimiter=',', skiprows=1)[:, 1:]
                grouped.setdefault(name, []).append(resample_window(self.profile.normalizer.transform(raw)))
            warnings = []
            for name, windows in grouped.items():
                result = model.enroll(name, windows)
                if result.warning:
                    warnings.append(result.warning)
            self.profile.recognizer = model
            save_profile(self.user, self.profile, self.root / 'saved_models')
            return {'warnings': warnings, 'gestures': self.gestures()}

    def gestures(self):
        with self.lock:
            return [dict(name=n, examples=len(v), radius=self.profile.recognizer.radii[n])
                    for n, v in self.profile.recognizer.examples.items()]
