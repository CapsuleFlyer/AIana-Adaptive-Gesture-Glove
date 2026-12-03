import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from aiana.actions import laptop, speech


@pytest.mark.parametrize("platform,name", [("darwin", "BlackHole 2ch"), ("win32", "CABLE Input")])
def test_mic_choice_and_missing_device(monkeypatch, platform, name):
    monkeypatch.setattr(speech.sys, "platform", platform)
    sd = SimpleNamespace(query_devices=lambda: [{"name": name, "max_output_channels": 2}])
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    assert speech.default_mic_device() == name
    assert speech.find_device() == 0
    sd.query_devices = lambda: []
    with pytest.raises(RuntimeError, match="blackhole-2ch" if platform == "darwin" else "VB-CABLE"):
        speech.speak("hello")


def test_speakers_and_print_modes(monkeypatch, capsys):
    sd = SimpleNamespace(play=Mock(), wait=Mock())
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    monkeypatch.setattr(speech, "synth", lambda text: "fake.wav")
    monkeypatch.setattr(speech, "read_wav", lambda path: (np.zeros((10, 1)), 22050))
    speech.speak("hello", mode="speakers")
    assert sd.play.call_args.kwargs["device"] is None
    assert speech.speak("hello", mode="print") == (0.0, 0.0)
    assert "Speech: hello" in capsys.readouterr().out
    assert sd.play.call_count == 1


@pytest.mark.parametrize("platform,keys", [("darwin", ("command", "w")), ("win32", ("alt", "f4"))])
def test_laptop_mapping(monkeypatch, platform, keys):
    monkeypatch.setattr(laptop.sys, "platform", platform)
    keyboard = SimpleNamespace(hotkey=Mock(), scroll=Mock())
    monkeypatch.setitem(sys.modules, "pyautogui", keyboard)
    laptop.run_laptop_action("alt+f4")
    keyboard.hotkey.assert_called_with(*keys)
    laptop.run_laptop_action("ctrl+shift+tab")
    keyboard.hotkey.assert_called_with("ctrl", "shift", "tab")
    laptop.run_laptop_action("scroll_down")
    keyboard.scroll.assert_called_with(-400)


def test_mac_synthesis_uses_say_and_cache(monkeypatch, tmp_path):
    import wave

    monkeypatch.setattr(speech.sys, "platform", "darwin")
    monkeypatch.setattr(speech, "CACHE", tmp_path)

    def fake_say(command, check):
        assert command[0] == "say" and "--data-format=LEI16@22050" in command
        assert command[-2:] == ["--", "hello"] and check
        with wave.open(command[2], "wb") as wav:
            wav.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x00\x00" * 10)

    run = Mock(side_effect=fake_say)
    monkeypatch.setattr(speech.subprocess, "run", run)
    assert speech.synth("hello") == speech.synth("hello")
    assert run.call_count == 1
