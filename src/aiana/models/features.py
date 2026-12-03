"""Small, explainable features for a normalized gesture window."""

import numpy as np


def window_features(window):
    """Return 9*C float32 features from a (64, C) window in 0..1.

    Eight segment means retain the gesture's shape over time. One standard
    deviation per channel describes how much that sensor moved.
    """
    w = np.asarray(window, dtype=np.float32)
    if w.ndim != 2 or w.shape[0] != 64 or w.shape[1] < 5:
        raise ValueError("Expected a (64, C) window with at least 5 flex channels")
    if not np.isfinite(w).all() or (w < 0).any() or (w > 1).any():
        raise ValueError("Window values must be finite and normalized to 0..1")

    channels = w.shape[1]
    weights = np.full(channels, 0.6, dtype=np.float32)
    weights[:5] = 1.0
    shape = w.reshape(8, 8, channels).mean(axis=1)
    # Accumulate variance in float64 so a constant float32 channel stays still.
    motion = w.std(axis=0, dtype=np.float64)
    return np.concatenate(((shape * weights).ravel(), motion * weights)).astype(np.float32)
