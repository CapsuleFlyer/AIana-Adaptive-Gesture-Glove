"""Loopback HTTP and live WebSocket transport."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Body
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import GloveEngine


class Training(BaseModel):
    word: str
    reps: int | None = None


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
            return fn() or {"ok": True}
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/status")
    def status():
        return engine.snapshot()

    @app.post("/api/calibrate")
    def calibrate():
        return run(engine.begin)

    @app.post("/api/train/start")
    def train(body: Training):
        return run(
            lambda: engine.begin(
                body.word, body.reps if body.reps is not None else engine.settings["reps"]
            )
        )

    @app.post("/api/train/cancel")
    def cancel():
        engine.cancel()
        return {"ok": True}

    @app.get("/api/gestures")
    def gestures():
        return engine.gestures()

    @app.post("/api/process")
    def process():
        return run(engine.process)

    @app.post("/api/interpret/{command}")
    def interpret(command: str):
        with engine.lock:
            if command not in ("start", "stop"):
                raise HTTPException(400, "Use start or stop")
            if engine.job:
                raise HTTPException(409, "Capture in progress")
            if command == "start" and not engine.profile.normalizer:
                raise HTTPException(400, "Calibrate first")
            engine.mode = "interpret" if command == "start" else "idle"
            engine.window.reset()
        return {"ok": True}

    @app.post("/api/fake/hand")
    def hand(body: Hand):
        with engine.lock:
            if engine.kind != "fake" or engine.job:
                raise HTTPException(409, "Fake hand is unavailable during capture or with serial")
            engine.source.set_gesture(body.gesture)
        return {"ok": True}

    @app.get("/api/ports")
    def ports():
        from serial.tools import list_ports

        return [dict(port=p.device, description=p.description) for p in list_ports.comports()]

    @app.post("/api/source")
    def source(body: dict = Body(...)):
        return run(lambda: engine.switch_source(body.get("kind"), body.get("port")))

    @app.get("/api/user")
    def user():
        return {"user": engine.user}

    @app.post("/api/user")
    def set_user(body: dict = Body(...)):
        return run(lambda: engine.switch_user(body.get("user", "")))

    @app.get("/api/settings")
    def settings():
        return engine.settings

    @app.put("/api/settings")
    def settings_update(body: dict = Body(...)):
        return run(lambda: engine.configure(body))

    @app.post("/api/speech")
    def speech(body: dict = Body(...)):
        return run(lambda: engine.configure(body))

    @app.post("/api/speech/test")
    def speech_test():
        return run(engine.test_speech)

    @app.put("/api/gestures/{name}/action")
    def action(name: str, body: dict = Body(...)):
        return run(lambda: engine.action(name, body))

    @app.delete("/api/gestures/{name}")
    def delete(name: str):
        return run(lambda: engine.delete(name))

    @app.post("/api/train/redo")
    def redo(body: dict = Body(...)):
        return run(lambda: engine.redo(body.get("rep", -1)))

    @app.post("/api/train/discard")
    def discard():
        engine.discard()
        return {"ok": True}

    @app.post("/api/actions/{command}")
    def dispatch(command: str):
        if command not in ("confirm", "cancel"):
            raise HTTPException(400, "Choose confirm or cancel")
        return engine.dispatch(command)

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept()
        try:
            while True:
                await socket.send_json(engine.snapshot())
                await asyncio.sleep(0.04)
        except WebSocketDisconnect:
            pass

    app.mount(
        "/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static"
    )
    return app
