"""Motion measurement by frame differencing.

"Animated" has to mean the subject actually moves — a camera pan
over a still image, or a render where only a caption fades in, is
not motion. The check we use in production reviews: take two frames
a known interval apart and measure what fraction of pixels actually
changed. Under ~1% changed over the interval, the thing is static
for any honest purpose, whatever its file format says.
"""
from __future__ import annotations

import numpy as np


def motion_fraction(arr_a, arr_b, delta=25):
    """Fraction of pixels whose grayscale value changed by more than
    `delta` (0-255 scale) between two same-sized frames."""
    if arr_a.shape != arr_b.shape:
        raise ValueError(
            f"frame sizes differ: {arr_a.shape} vs {arr_b.shape}"
        )
    gray_a = arr_a.mean(axis=2)
    gray_b = arr_b.mean(axis=2)
    changed = np.abs(gray_a - gray_b) > delta
    return float(changed.mean())


def mean_abs_change(arr_a, arr_b):
    """Mean absolute grayscale change across the whole frame."""
    gray_a = arr_a.mean(axis=2)
    gray_b = arr_b.mean(axis=2)
    return float(np.abs(gray_a - gray_b).mean())


def assess_motion(arr_a, arr_b, static_threshold=0.01, delta=25):
    """Motion summary for a frame pair."""
    frac = motion_fraction(arr_a, arr_b, delta=delta)
    return {
        "changed_fraction": round(frac, 4),
        "mean_abs_change": round(mean_abs_change(arr_a, arr_b), 2),
        "static": bool(frac < static_threshold),
        "static_threshold": static_threshold,
    }
