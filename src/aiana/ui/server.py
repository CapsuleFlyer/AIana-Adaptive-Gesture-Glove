"""Loopback HTTP and live WebSocket transport."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import GloveEngine


class Training(BaseModel):
    word: str
    reps: int = 7


class Hand(BaseModel):
    gesture: str


def create_app(engine=None):
    engine = engine or GloveEngine()

    @asynccontextmanager
    async def lifespan(app):
        engine.start()
        yield
        engine.close()

    app = FastAPI(lifespan=lifespan)

    def run(fn):
        try:
            return fn() or {'ok': True}
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get('/api/status')
    def status():
        return engine.snapshot()

    @app.post('/api/calibrate')
    def calibrate():
        return run(engine.begin)

    @app.post('/api/train/start')
    def train(body: Training):
        return run(lambda: engine.begin(body.word, body.reps))

    @app.post('/api/train/cancel')
    def cancel():
        with engine.lock:
            engine.job = None
            engine.mode = 'idle'
        return {'ok': True}

    @app.get('/api/gestures')
    def gestures():
        return engine.gestures()

    @app.post('/api/process')
    def process():
        return run(engine.process)

    @app.post('/api/interpret/{command}')
    def interpret(command: str):
        with engine.lock:
            if command not in ('start', 'stop'):
                raise HTTPException(400, 'Use start or stop')
            if engine.job:
                raise HTTPException(409, 'Capture in progress')
            if command == 'start' and not engine.profile.normalizer:
                raise HTTPException(400, 'Calibrate first')
            engine.mode = 'interpret' if command == 'start' else 'idle'
            engine.window.reset()
        return {'ok': True}

    @app.post('/api/fake/hand')
    def hand(body: Hand):
        with engine.lock:
            if engine.kind != 'fake' or engine.job:
                raise HTTPException(409, 'Fake hand is unavailable during capture or with serial')
            engine.source.set_gesture(body.gesture)
        return {'ok': True}

    @app.websocket('/ws')
    async def ws(socket: WebSocket):
        await socket.accept()
        try:
            while True:
                await socket.send_json(engine.snapshot())
                await asyncio.sleep(.04)
        except WebSocketDisconnect:
            pass

    app.mount('/', StaticFiles(directory=Path(__file__).parent / 'static', html=True), name='static')
    return app
