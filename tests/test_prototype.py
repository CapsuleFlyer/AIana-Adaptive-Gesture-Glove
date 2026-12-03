"""Synthetic checks of recognition mechanics, not estimates of glove accuracy."""

import numpy as np
import pytest

from aiana.models import PrototypeRecognizer, Recognizer
from aiana.models.features import window_features


def window(value, channels=11):
    return np.full((64, channels), value, dtype=np.float32)


@pytest.fixture(params=["prototype", "knn"])
def taught(request):
    model = PrototypeRecognizer(method=request.param)
    for name, value in (("idle", 0.1), ("hello", 0.5)):
        assert model.enroll(name, [window(value + delta) for delta in (-0.01, 0, 0.01)]).ok
    return model


def test_features_keep_time_shape_motion_and_channel_weights():
    w = np.repeat(np.linspace(0, 1, 8, dtype=np.float32), 8)[:, None]
    w = np.repeat(w, 11, axis=1)
    features = window_features(w)
    assert features.shape == (99,)
    assert features.dtype == np.float32
    means = features[:88].reshape(8, 11)
    np.testing.assert_allclose(means[:, 0], np.linspace(0, 1, 8), atol=1e-7)
    np.testing.assert_allclose(means[:, 5], means[:, 0] * 0.6)
    np.testing.assert_allclose(features[88:93], w[:, 0].std())
    np.testing.assert_allclose(features[93:], w[:, 0].std() * 0.6)
    assert window_features(window(0.5, channels=5)).shape == (45,)


def test_taught_gesture_is_recognized(taught):
    assert isinstance(taught, Recognizer)
    gesture, confidence = taught.predict(window(0.505))
    assert gesture == "hello"
    assert confidence >= 0.8
    assert taught.explain(window(0.505))["reason"] == "accepted"


def test_idle_returns_none(taught):
    assert taught.predict(window(0.1))[0] is None
    assert taught.explain(window(0.1))["reason"] == "idle"


def test_unfamiliar_window_is_rejected_even_with_high_confidence(taught):
    result = taught.explain(window(1.0))
    assert result["best_gesture"] == "hello"
    assert result["confidence"] >= 0.8
    assert result["distance"] > 0.35
    assert result["reason"] == "unfamiliar"
    assert taught.predict(window(1.0))[0] is None


def test_save_load_preserves_examples_settings_and_predictions(taught, tmp_path):
    taught.threshold, taught.temperature, taught.k = 0.75, 0.1, 2
    path = tmp_path / "recognizer.pkl"
    taught.save(path)
    loaded = PrototypeRecognizer.load(path)
    assert (loaded.threshold, loaded.temperature, loaded.method, loaded.k) == (
        0.75, 0.1, taught.method, 2)
    for name in taught.examples:
        np.testing.assert_array_equal(loaded.examples[name], taught.examples[name])
    for value in (0.1, 0.505, 1.0):
        assert loaded.explain(window(value)) == taught.explain(window(value))
        assert loaded.predict(window(value)) == taught.predict(window(value))


def test_ambiguous_gestures_are_rejected():
    model = PrototypeRecognizer()
    model.enroll("first", [window(0.5)])
    model.enroll("second", [window(0.5)])
    assert model.predict(window(0.5)) == (None, 0.5)
    assert model.explain(window(0.5))["reason"] == "low_confidence"


def test_reenrollment_updates_prototype_radius_and_default_temperature():
    model = PrototypeRecognizer(threshold=0)
    model.enroll("first", [window(0.4)])
    model.enroll("first", [window(0.6)])
    model.enroll("second", [window(0.7), window(0.9)])
    np.testing.assert_allclose(model.prototypes["first"], window_features(window(0.5)), atol=1e-7)
    radius = np.linalg.norm(window_features(window(0.6)) - window_features(window(0.5)))
    assert model.radii["first"] == pytest.approx(radius)
    distance = np.linalg.norm(model.prototypes["second"] - window_features(window(0.5)))
    expected_confidence = 1 / (1 + np.exp(-distance / radius))
    assert model.predict(window(0.5))[1] == pytest.approx(expected_confidence)


def test_knn_averages_only_three_nearest_examples():
    model = PrototypeRecognizer(method="knn")
    model.enroll("hello", [window(v) for v in (0.5, 0.5, 0.5, 1.0)])
    assert model.explain(window(0.5))["distance"] == 0
    assert model.predict(window(0.5)) == ("hello", 1.0)


def test_empty_model_and_invalid_windows():
    model = PrototypeRecognizer()
    assert model.predict(window(0.5)) == (None, 0.0)
    assert model.explain(window(0.5))["reason"] == "no_gestures"
    with pytest.raises(ValueError):
        model.enroll("hello", [])
    for invalid in (np.zeros((32, 11)), window(np.nan), window(1.1)):
        with pytest.raises(ValueError):
            window_features(invalid)
    model.enroll("hello", [window(0.5)])
    with pytest.raises(ValueError):
        model.enroll("other", [window(0.5, channels=5)])
    with pytest.raises(ValueError):
        model.predict(window(0.5, channels=5))
