"""Cached WAV speech to a virtual mic, default speakers, or the terminal."""
import hashlib
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

CACHE = Path("saved_models/tts_cache")


def default_mic_device():
    return "BlackHole 2ch" if sys.platform == "darwin" else "CABLE Input"


def find_device(name_part=None):
    import sounddevice as sd

    name_part = name_part or default_mic_device()
    for i, device in enumerate(sd.query_devices()):
        if name_part.lower() in device["name"].lower() and device["max_output_channels"] > 0:
            return i
    return None


def synth(text, rate=170):
    """Cache 16-bit WAVs; macOS uses its built-in say, Windows uses pyttsx3."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{sys.platform}|{text}|{rate}".encode()).hexdigest()
    path = CACHE / f"{key}.wav"
    if not path.exists():
        # Only publish a complete WAV to the cache after synthesis succeeds.
        temporary = CACHE / f"{key}.tmp.wav"
        try:
            if sys.platform == "darwin":
                subprocess.run(["say", "-o", str(temporary), "--data-format=LEI16@22050",
                                "-r", str(rate), "--", text], check=True)
            else:
                import pyttsx3

                engine = pyttsx3.init()
                try:
                    engine.setProperty("rate", rate)
                    engine.save_to_file(text, str(temporary))
                    engine.runAndWait()
                finally:
                    engine.stop()
            read_wav(temporary)  # reject missing, incomplete or unsupported output
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return path


def read_wav(path):
    with wave.open(str(path), "rb") as wav:
        sr, channels, width = wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
        raw = wav.readframes(wav.getnframes())
    if width != 2:
        raise ValueError(f"expected 16-bit WAV, got {8 * width}-bit")
    data = np.frombuffer(raw, dtype=np.int16).reshape(-1, channels)
    return data, sr


def speak(text, mode="mic", device_name=None, blocking=True, rate=170):
    """Return (synthesis seconds, total seconds). Print mode needs no audio packages."""
    if mode not in ("mic", "speakers", "print"):
        raise ValueError("mode must be mic, speakers or print")
    if mode == "print":
        print(f"Speech: {text}")
        return 0.0, 0.0
    import sounddevice as sd

    device = None  # sounddevice's default output is the speakers fallback
    if mode == "mic":
        name = device_name or default_mic_device()
        device = find_device(name)
        if device is None:
            install = ("Install BlackHole: brew install blackhole-2ch, then restart audio apps."
                       if sys.platform == "darwin" else "Install VB-CABLE and reboot.")
            raise RuntimeError(f"Output device '{name}' not found. {install} "
                               "Use --mode speakers for default output, or --list to see devices.")
    t0 = time.perf_counter()
    wav = synth(text) if rate == 170 else synth(text, rate=rate)
    t1 = time.perf_counter()
    data, sr = read_wav(wav)
    sd.play(data, sr, device=device)
    if blocking:
        sd.wait()
    return t1 - t0, time.perf_counter() - t0
