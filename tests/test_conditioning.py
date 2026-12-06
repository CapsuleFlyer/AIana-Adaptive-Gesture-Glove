"""Noise handling: glitches must not reach features or the hand diagram."""
import types

import numpy as np

from aiana.models import Normalizer
from aiana.models.conditioning import FingerSmoother, despike, noise_floor
from aiana.ui.engine import GloveEngine


def test_despike_removes_single_and_double_sample_glitches():
    x = np.full((50, 5), 0.5, dtype=np.float32)
    x[20] = 1.0
    x[30:32] = 0.0
    assert np.abs(despike(x) - 0.5).max() < 1e-6
    assert despike(x[:3]).shape == (3, 5)   # too short to filter: returned unchanged


def test_despike_keeps_a_real_step():
    x = np.concatenate([np.zeros((20, 1)), np.ones((20, 1))]).astype(np.float32)
    out = despike(x)
    assert out[:18].max() == 0 and out[22:].min() == 1


def test_noise_floor_ignores_drift_and_spikes():
    rng = np.random.default_rng(0)
    clip = 0.5 + np.linspace(0, 0.2, 200)[:, None] + rng.normal(0, 0.02, (200, 3))
    clip[50] += 0.5
    assert np.allclose(noise_floor(clip), 0.02, atol=0.006)


def test_smoother_ignores_noise_but_follows_motion():
    rng = np.random.default_rng(0)
    s = FingerSmoother(sigma=np.full(5, 0.02))
    held = np.array([s.update(0.3 + rng.normal(0, 0.02, 5)) for _ in range(200)])
    assert held[50:].std(axis=0).max() < 0.01
    for _ in range(60):
        last = s.update(np.full(5, 0.9))
    assert last.min() > 0.8                     # recovers to the new pose within ~1 s
    for _ in range(60):
        last = s.update(np.full(5, 0.1))
    assert last.max() < 0.2


def test_normalizer_fit_recovers_held_pose_and_noise_and_transform_despikes():
    rng = np.random.default_rng(1)

    def clip(level, other, ramp=30):
        """A 2 s recording: the hand is still moving in from the other pose for the first `ramp` samples."""
        c = np.zeros((100, 11)) + 8000
        c[:, :5] = level + rng.normal(0, 2, (100, 5))
        c[:ramp, :5] += (other - level) * (1 - np.linspace(0, 1, ramp))[:, None]
        return c
    open_hand, fist = clip(2000, 1900), clip(1900, 2000)
    nz = Normalizer().fit(open_hand, fist)
    plain_mean_swing = open_hand[:, :5].mean(0) - fist[:, :5].mean(0)
    assert plain_mean_swing.max() < 75                  # a plain mean would under-state the 100-count range
    assert np.abs((nz.hi - nz.lo) - 100).max() < 6      # the held-pose levels recover it
    assert nz.noise.shape == (5,) and (nz.noise > 0).all()
    w = clip(1950, 1950, ramp=1)
    w[40, 0] += 400                                      # a glitch four times the whole range
    out = nz.transform(w)[:, 0]
    assert abs(out[40] - out[39]) < 0.1


def test_engine_diagram_is_steady_through_glitches(tmp_path):
    nz = Normalizer()
    nz.lo, nz.hi, nz.noise = np.full(5, 1900.0), np.full(5, 2000.0), np.full(5, 0.02)
    engine = GloveEngine(kind="fake", root=tmp_path, realtime=False)
    engine.profile.normalizer = nz
    rng = np.random.default_rng(2)
    shown = []
    for i in range(300):
        v = np.concatenate([1950 + rng.normal(0, 2, 5), [0, 0, 8192, 0, 0, 0]])
        if i % 25 == 10:
            v[:5] += 40                                  # one-sample glitch, 40% of the range
        engine._update_display(types.SimpleNamespace(values=v))
        shown.append(engine.display_flex.copy())
    assert np.abs(np.diff(np.array(shown)[30:], axis=0)).max() < 0.03
