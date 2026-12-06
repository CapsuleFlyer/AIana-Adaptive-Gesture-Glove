"""Noise handling: glitches must not reach features or the hand diagram."""
import types

import numpy as np
import pytest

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


# --- small-range, reversed-direction flex sensors (the real glove) -------------------------------
def _held(level, n=100, noise=2.5, seed=0):
    rng = np.random.default_rng(seed)
    c = np.zeros((n, 11)) + 8000
    c[:, :5] = level + rng.normal(0, noise, (n, 5))
    return c


def test_normalizer_accepts_a_forty_count_swing():
    """The real glove moves only ~35-50 counts open->fist with 2-3 count noise: that is a clear signal."""
    nz = Normalizer().fit(_held(2080, seed=1), _held(2040, seed=2))
    assert ((nz.hi - nz.lo) > 30).all()


def test_normalizer_still_rejects_a_dead_sensor():
    open_hand, fist = _held(2080, seed=1), _held(2040, seed=2)
    fist[:, 3] = open_hand[:, 3]                    # ring finger never changes
    with pytest.raises(ValueError, match="Ring"):
        Normalizer().fit(open_hand, fist)


def test_normalizer_is_zero_for_open_and_one_for_fist_whichever_way_the_sensor_reads():
    for open_level, fist_level in ((2080, 2040), (2040, 2080)):    # reads lower / higher when bent
        nz = Normalizer().fit(_held(open_level, seed=1), _held(fist_level, seed=2))
        assert nz.transform(_held(open_level, seed=3))[:, :5].mean() < 0.1
        assert nz.transform(_held(fist_level, seed=4))[:, :5].mean() > 0.9


def test_normalizer_pickled_before_invert_existed_still_transforms():
    nz = Normalizer()
    nz.lo, nz.hi = np.full(5, 1000.0), np.full(5, 2000.0)
    del nz.__dict__["invert"]                        # an old pickle has no such attribute
    assert nz.transform(np.full((5, 11), 1500.0))[0, 0] == 0.5


def test_smoother_follows_a_small_range_finger_through_a_partial_bend():
    s = FingerSmoother(sigma=np.full(5, 0.08))       # noisy because the finger's travel is small
    # (uncapped, 2-3 sigma would be a 0.24 deadband and the finger could rest 0.24 from the truth)
    for _ in range(40):
        s.update(np.zeros(5))
    for _ in range(60):
        last = s.update(np.full(5, 0.5))
    assert abs(last[0] - 0.5) <= s.deadband[0] + 0.01 and s.deadband[0] <= 0.12


def test_calibrating_updates_the_diagram_immediately(tmp_path):
    """A stale calibration (e.g. from the fake glove) is replaced and the hand follows at once."""
    engine = GloveEngine(kind="fake", root=tmp_path, realtime=False)
    stale = Normalizer()
    stale.lo, stale.hi, stale.noise = np.full(5, 1000.0), np.full(5, 2600.0), np.full(5, 0.01)
    engine.profile.normalizer = stale
    for i in range(10):                              # glove currently held in a fist
        engine.ring.append(types.SimpleNamespace(values=np.concatenate([_held(2040, 1)[0, :5], np.zeros(6)]), seq=i, t_ms=i * 20))
    engine._update_display(engine.ring[-1])
    before = engine.display_flex.copy()
    version = engine.snapshot()["calibration_version"]
    engine._apply_calibration(Normalizer().fit(_held(2080, seed=1), _held(2040, seed=2)))
    snap = engine.snapshot()
    assert snap["calibration_version"] == version + 1
    assert before.max() < 0.7 and min(snap["flex"]) > 0.8   # stale range showed a half-closed hand; now a fist, with no new samples


def test_real_recordings_calibrate_and_show_every_finger_moving():
    """user01's own open/fist clips (flex travel 32-52 counts) must calibrate and span the full range."""
    from pathlib import Path
    folder = Path(__file__).resolve().parents[1] / "data/raw/user01"
    if not (folder / "open_001.csv").exists():
        pytest.skip("recordings not present")
    load = lambda n: np.loadtxt(folder / n, delimiter=",", skiprows=1)[:, 1:]
    nz = Normalizer().fit(load("open_001.csv"), load("fist_001.csv"))
    assert nz.transform(load("open_001.csv"))[30:, :5].mean(0).max() < 0.15
    assert nz.transform(load("fist_001.csv"))[30:, :5].mean(0).min() > 0.85
