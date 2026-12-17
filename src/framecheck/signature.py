"""Template signature detection.

The one automated check that reliably caught flat text-card renders
in production: a rendered template stamps the *same* graphic element
into the *same* place in every frame. If you know the element's exact
colors and where it sits, you can count its pixels — and a template
render matches its signature almost exactly, frame after frame,
while a real scene essentially never does.

A signature is a JSON file describing one or more named elements:

    {
      "name": "example-figure-icon",
      "reference_size": [1080, 1920],
      "region": {"x": [0.40, 0.60], "y": [0.74, 0.92]},
      "colors": [
        {"name": "teal",   "hex": "#0F766E", "tolerance": 40,
         "expected_count": 4891, "count_tolerance": 0.35},
        {"name": "orange", "hex": "#D97706", "tolerance": 40,
         "expected_count": 919,  "count_tolerance": 0.35}
      ]
    }

- `region` is a box in fractions of frame width/height; only pixels
  inside it are counted.
- A pixel counts toward a color when every channel is within
  `tolerance` of the target (absorbs JPEG noise around a flat fill).
- `expected_count` is the pixel count at `reference_size`; counts
  scale linearly with frame area for other resolutions.
- A signature matches when *every* color's observed count is within
  `count_tolerance` (a fraction) of its scaled expected count.

Signatures are template-specific by design. You build one from a
known-bad (or known-anything) render of your own template: extract a
frame, find the element that never moves, read its colors, count.
"""
from __future__ import annotations

import json

import numpy as np


def hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


class Signature:
    def __init__(self, spec):
        self.name = spec["name"]
        self.reference_size = spec["reference_size"]
        self.region = spec["region"]
        self.colors = spec["colors"]

    @classmethod
    def from_file(cls, path):
        with open(path) as f:
            data = json.load(f)
        specs = data if isinstance(data, list) else [data]
        return [cls(spec) for spec in specs]

    def count_colors(self, arr):
        """Observed pixel count per signature color inside the region."""
        h, w, _ = arr.shape
        x0 = int(w * self.region["x"][0])
        x1 = int(w * self.region["x"][1])
        y0 = int(h * self.region["y"][0])
        y1 = int(h * self.region["y"][1])
        region = arr[y0:y1, x0:x1]
        counts = {}
        for color in self.colors:
            target = np.array(hex_to_rgb(color["hex"]), dtype=np.int32)
            tol = int(color.get("tolerance", 32))
            diff = np.abs(region - target).max(axis=2)
            counts[color["name"]] = int((diff <= tol).sum())
        return counts

    def match(self, arr):
        """Return a result dict: matched flag, observed counts, and
        the scaled expected counts they were compared against."""
        h, w, _ = arr.shape
        scale = (w * h) / float(
            self.reference_size[0] * self.reference_size[1]
        )
        observed = self.count_colors(arr)
        expected = {}
        matched = True
        for color in self.colors:
            exp = color["expected_count"] * scale
            expected[color["name"]] = round(exp, 1)
            tol = float(color.get("count_tolerance", 0.35))
            obs = observed[color["name"]]
            if obs == 0 or abs(obs - exp) > tol * exp:
                matched = False
        return {
            "signature": self.name,
            "matched": matched,
            "observed_counts": observed,
            "expected_counts": expected,
        }


def match_signatures(arr, signatures):
    """Run every signature against a frame; return all results."""
    return [sig.match(arr) for sig in signatures]
