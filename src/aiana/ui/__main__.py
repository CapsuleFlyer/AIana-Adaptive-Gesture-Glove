"""Launch the local signal studio."""

import argparse
import threading
import webbrowser

import uvicorn

from .engine import GloveEngine
from .server import create_app

parser = argparse.ArgumentParser()
parser.add_argument("--source", choices=["fake", "serial"], default="fake")
parser.add_argument("--port")
parser.add_argument("--user", default="user01")
args = parser.parse_args()
threading.Timer(1, lambda: webbrowser.open("http://127.0.0.1:8765")).start()
uvicorn.run(create_app(GloveEngine(args.user, args.source, args.port)), host="127.0.0.1", port=8765)
