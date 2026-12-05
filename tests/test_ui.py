"""Exercise capture and recognition with accelerated made-up sensor samples."""
import time

import numpy as np
from fastapi.testclient import TestClient

from aiana.ui.engine import GloveEngine
from aiana.ui.server import create_app


def wait(client):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        status = client.get('/api/status').json()
        if status['mode'] == 'idle':
            assert 'error' not in status['state']
            return
        time.sleep(.02)
    raise AssertionError('Capture did not finish')


def test_capture_process_and_recognize(tmp_path):
    engine = GloveEngine(root=tmp_path, realtime=False)
    with TestClient(create_app(engine)) as client:
        assert client.post('/api/calibrate').status_code == 200
        wait(client)
        assert client.get('/api/status').json()['calibrated']
        assert client.post('/api/train/start', json={'word': 'hello'}).status_code == 200
        wait(client)
        clips = list((tmp_path / 'data/raw/user01').glob('hello_*.csv'))
        assert len(clips) == 7
        for clip in clips:
            values = np.loadtxt(clip, delimiter=',', skiprows=1)
            assert values.shape == (100, 12)
            assert values[0, 0] == 0
        assert client.post('/api/process').status_code == 200
        assert client.post('/api/interpret/start').status_code == 200
        client.post('/api/fake/hand', json={'gesture': 'hello'})
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get('/api/status').json()
            if status['state'].get('reason') == 'accepted':
                assert status['state']['best_gesture'] == 'hello'
                break
            time.sleep(.02)
        else:
            raise AssertionError('Gesture was not recognized')


def test_validation_and_websocket(tmp_path):
    with TestClient(create_app(GloveEngine(root=tmp_path))) as client:
        assert client.post('/api/train/start', json={'word': '../bad'}).status_code == 400
        with client.websocket_connect('/ws') as ws:
            frame = ws.receive_json()
            assert len(frame['raw']) == 11
            assert frame['source'] == 'fake'
