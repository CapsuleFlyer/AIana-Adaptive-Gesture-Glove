"""Noise handling for the glove signal.

On our glove a finger moves only ~30-60 ADC counts from open to fist, while
one-sample glitches are 15-20 counts and steady noise is 2-4 counts. Raw 0..1
values therefore jump by a third of a finger's range. Two small tools:

* despike()        - sliding median that removes one-sample glitches.
* FingerSmoother   - per-frame filter for the on-screen hand diagram.
"""
from collections import deque

import numpy as np


def despike(flex, k=5):
    """Sliding median along time (axis 0). Same length out; short input is returned unchanged."""
    flex = np.asarray(flex, dtype=np.float32)
    if len(flex) < k:
        return flex
    pad = np.pad(flex, ((k // 2, k // 2), (0, 0)), mode="edge")
    return np.median(np.stack([pad[i:i + len(flex)] for i in range(k)]), axis=0)


def noise_floor(clip_norm):
    """Per-channel noise sigma (0..1 units) of a still clip, from frame-to-frame differences.

    Median absolute deviation, so slow drift, movement and glitches barely inflate it.
    Pass the RAW normalized clip, not a despiked one (despiking would hide the noise).
    """
    d = np.diff(np.asarray(clip_norm, dtype=np.float64), axis=0)
    return 1.4826 * np.median(np.abs(d - np.median(d, axis=0)), axis=0) / np.sqrt(2)


class FingerSmoother:
    """Keeps the hand diagram calm but responsive.

    median-5  removes glitches
    deadband  ignores wiggle smaller than a few noise sigmas (never below `min_deadband`),
              so a still hand stays still; real motion leaves the band and is followed
    EMA       `attack` when a finger really moves, slower `release` when it settles
    slew      hard cap on change per frame
    """

    def __init__(self, channels=5, sigma=None, deadband_sigmas=2.0, min_deadband=0.03,
                 max_deadband=0.12, attack=0.35, release=0.12, max_step=0.08):
        sigma = np.zeros(channels) if sigma is None else np.asarray(sigma, float)
        # The deadband is capped: a finger with a small travel (e.g. 40 counts) has a large noise
        # sigma in 0..1 units, and an uncapped band would swallow most of its real movement.
        self.deadband = np.clip(deadband_sigmas * sigma, min_deadband, max_deadband)
        self.attack, self.release, self.max_step = attack, release, max_step
        self.hist = deque(maxlen=5)
        self.out = None

    def update(self, x):
        """x: (channels,) normalized 0..1 sample -> smoothed (channels,)."""
        self.hist.append(np.asarray(x, dtype=np.float64))
        m = np.median(np.stack(self.hist), axis=0)
        if self.out is None:
            self.out = m.copy()
            return self.out.copy()
        err = m - self.out
        moving = np.abs(err) > self.deadband
        target = self.out + np.where(moving, err - np.sign(err) * self.deadband * 0.5, 0.0)
        alpha = np.where(np.abs(target - self.out) > 2 * self.deadband, self.attack, self.release)
        step = np.clip(alpha * (target - self.out), -self.max_step, self.max_step)
        self.out = np.clip(self.out + step, 0.0, 1.0)
        return self.out.copy()
