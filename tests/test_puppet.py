from itertools import islice

import numpy as np

from aiana.acquisition import PuppetSource


def clip(source, name):
    source.set_gesture(name)
    return np.stack([s.values for s in islice(source.read_samples(), 100)])


def test_puppet_names_repeat_and_differ():
    source = PuppetSource(realtime=False)
    a, b = clip(source, "hello"), clip(source, "hello")
    assert np.abs(a[:, :5].mean(0) - b[:, :5].mean(0)).max() < 3
    assert np.linalg.norm(a[:, :5].mean(0) - clip(source, "thanks")[:, :5].mean(0)) > 100
    np.testing.assert_allclose(a, clip(PuppetSource(realtime=False), "hello"))


def test_users_have_different_ranges_and_raw_units():
    a, b = PuppetSource(user_seed=1, realtime=False), PuppetSource(user_seed=2, realtime=False)
    assert not np.allclose(a.adc_open, b.adc_open)
    assert not np.allclose(a.adc_bent - a.adc_open, b.adc_bent - b.adc_open)
    opened, fist = clip(a, "open"), clip(a, "fist")
    assert ((fist[:, :5].mean(0) - opened[:, :5].mean(0)) > 1000).all()
    assert 0 <= opened[:, :5].min() <= opened[:, :5].max() <= 4095
    assert abs(opened[:, 7].mean() - 8192) < 10
    samples = list(islice(a.read_samples(), 2))
    assert samples[1].seq == samples[0].seq + 1
    assert samples[1].t_ms - samples[0].t_ms == 20
