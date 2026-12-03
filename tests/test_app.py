from itertools import islice

import numpy as np
import pytest

from aiana.acquisition import PuppetSource, Windower, resample_window
from aiana.app.profile import delete_gesture, load_profile, save_profile
from aiana.app.runtime import Debouncer, SampleBuffer, record_clip
from aiana.models import Normalizer, PrototypeRecognizer


def test_debouncer_agreement_refractory_and_release():
    clock = [0.0]
    debounce = Debouncer(clock=lambda: clock[0])
    assert [debounce.update("hello") for _ in range(3)] == [None, None, "hello"]
    clock[0] = 2
    assert debounce.update("hello") is None  # holding a pose never repeats it
    debounce.update(None)
    assert [debounce.update("hello") for _ in range(3)] == [None, None, "hello"]
    clock[0] = 2.1
    assert all(debounce.update("yes") is None for _ in range(5))
    clock[0] = 3.5
    assert [debounce.update("yes") for _ in range(3)] == [None, None, "yes"]
    debounce.update(None)
    clock[0] = 5
    assert debounce.update("one") is None
    assert debounce.update("two") is None
    assert debounce.update("one") is None


def test_profile_roundtrip_and_delete(tmp_path):
    profile = load_profile("user01", root=tmp_path)
    assert profile.normalizer is None
    profile.normalizer = Normalizer().fit(np.full((50, 11), 1000), np.full((50, 11), 3000))
    window = np.full((64, 11), 0.5, dtype=np.float32)
    profile.recognizer.enroll("hello", [window])
    save_profile("user01", profile, root=tmp_path)
    loaded = load_profile("user01", root=tmp_path)
    assert loaded.gestures == profile.gestures
    assert loaded.recognizer.predict(window) == ("hello", 1.0)
    np.testing.assert_array_equal(loaded.normalizer.lo, profile.normalizer.lo)
    delete_gesture(loaded, "hello")
    assert not loaded.recognizer.examples and not loaded.recognizer.prototypes and not loaded.recognizer.radii
    assert "hello" not in [g["name"] for g in loaded.gestures["gestures"]]
    with pytest.raises(ValueError):
        load_profile("../other", root=tmp_path)


def test_buffer_finite_source_and_error():
    class Finite:
        def read_samples(self):
            yield from islice(PuppetSource(realtime=False).read_samples(), 4)

    with SampleBuffer(Finite(), capacity=2) as buffer:
        assert len(buffer.take(4)) == 4
        with pytest.raises(EOFError):
            buffer.take(1)
    assert not buffer.thread.is_alive()

    class Broken:
        def read_samples(self):
            raise ValueError("broken source")
            yield  # keep the source interface a generator

    with SampleBuffer(Broken()) as buffer:
        with pytest.raises(RuntimeError, match="broken source"):
            buffer.take(1)


def test_record_clip_without_countdown_or_hardware():
    source = PuppetSource(realtime=False)
    raw = record_clip(source, "open", countdown_fn=lambda: None)
    assert raw.shape == (100, 11)
    assert source.current_label == "open"
    np.testing.assert_allclose(raw[:, :5].mean(0), source.adc_open, atol=2)


def test_puppet_calibration_enrollment_live_end_to_end():
    source = PuppetSource(realtime=False)
    stream = source.read_samples()

    def capture(name):
        source.set_gesture(name)
        return np.stack([s.values for s in islice(stream, 100)])

    normalizer = Normalizer().fit(capture("open"), capture("fist"))
    recognizer = PrototypeRecognizer()
    for name in ("hello", "yes", "point", "idle"):
        windows = [normalizer.transform(resample_window(capture(name))) for _ in range(5)]
        recognizer.enroll(name, windows)
    source.set_gesture("hello")
    windower, predictions = Windower(100, 10), []
    for sample in islice(stream, 160):
        raw = windower.push(sample)
        if raw is not None:
            predictions.append(recognizer.predict(normalizer.transform(resample_window(raw)))[0])
    assert predictions == ["hello"] * 7
    assert recognizer.predict(normalizer.transform(resample_window(capture("idle"))))[0] is None
