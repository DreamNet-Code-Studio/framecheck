"""Pixel statistics for a single frame.

These are the measurements we compute for every frame we verify:
how many distinct colors it uses, how much of it one color owns,
how much edge detail it carries, and how much of it is perfectly
flat blocks.

Honest note, learned the hard way: these numbers *overlap* between
flat template renders and real scenes. A real scene shot against a
plain background can score as "flat" as a text card. So framecheck
reports these statistics as evidence — it never gates on them alone.
The gate is the template signature (see signature.py) plus a human
look. See README.md, "What this tool cannot do".
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def load_frame(path):
    """Load an image file as an int RGB numpy array (H, W, 3)."""
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB")).astype(np.int32)


def _quantized(arr, bits=4):
    """Quantize to `bits` bits per channel so near-identical colors
    (JPEG noise around a flat fill) collapse into one bucket."""
    shift = 8 - bits
    return (arr >> shift).astype(np.int32)


def distinct_colors(arr, bits=4):
    """Number of distinct quantized colors in the frame."""
    q = _quantized(arr, bits).reshape(-1, 3)
    return int(len(np.unique(q, axis=0)))


def dominant_color(arr, bits=4):
    """(share, (r, g, b)) of the most common quantized color.

    Share is the fraction of all pixels in the single biggest bucket.
    """
    q = _quantized(arr, bits)
    flat = q.reshape(-1, 3)
    colors, counts = np.unique(flat, axis=0, return_counts=True)
    i = int(np.argmax(counts))
    share = float(counts[i]) / float(flat.shape[0])
    rgb = tuple(int(c << (8 - bits)) for c in colors[i])
    return share, rgb


def edge_density(arr, threshold=24):
    """Fraction of pixels where the grayscale gradient to a neighbour
    exceeds `threshold` (0-255 scale). Flat fills score ~0; detailed
    scenes score much higher."""
    gray = arr.mean(axis=2)
    dx = np.abs(np.diff(gray, axis=1)) > threshold
    dy = np.abs(np.diff(gray, axis=0)) > threshold
    edges = int(dx.sum()) + int(dy.sum())
    return edges / float(2 * arr.shape[0] * arr.shape[1])


def flat_fraction(arr, block=8, std_threshold=2.0):
    """Fraction of `block`x`block` tiles whose per-channel standard
    deviation is below `std_threshold` everywhere — i.e. tiles that
    are effectively one flat color."""
    h, w, _ = arr.shape
    bh, bw = h // block, w // block
    if bh == 0 or bw == 0:
        return 0.0
    cropped = arr[: bh * block, : bw * block].astype(np.float64)
    tiles = cropped.reshape(bh, block, bw, block, 3)
    tiles = tiles.transpose(0, 2, 1, 3, 4).reshape(bh * bw, block * block, 3)
    stds = tiles.std(axis=1)
    flat = int((stds.max(axis=1) < std_threshold).sum())
    return flat / float(bh * bw)


def frame_stats(arr):
    """All statistics for one frame, as a plain dict."""
    share, rgb = dominant_color(arr)
    return {
        "width": int(arr.shape[1]),
        "height": int(arr.shape[0]),
        "distinct_colors": distinct_colors(arr),
        "dominant_color_share": round(share, 4),
        "dominant_color_rgb": list(rgb),
        "edge_density": round(edge_density(arr), 4),
        "flat_fraction": round(flat_fraction(arr), 4),
    }
