"""Frame extraction from video files, via ffmpeg.

Adapted from the production verify_frames.py used by our video
pipeline: pull still frames at fixed timestamps (by default t=7s
and t=13s of a 15s clip) so the analysis — and a human reviewer —
always looks at the same moments.
"""
from __future__ import annotations

import os
import subprocess


def probe_duration(video):
    """Duration in seconds (float) via ffprobe, or None if unknown."""
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", video,
        ],
        capture_output=True, text=True, timeout=60,
    )
    if r.returncode != 0:
        return None
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def extract_frame(video, t, out_path):
    """Extract a single frame at `t` seconds. Returns out_path or None."""
    r = subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", video,
            "-frames:v", "1", out_path,
        ],
        capture_output=True, text=True, timeout=120,
    )
    if r.returncode == 0 and os.path.exists(out_path):
        return out_path
    return None


def extract_frames(video, out_dir, times=(7, 13)):
    """Extract frames at each of `times` (clamped to the duration).

    Returns {timestamp: path-or-None}. Timestamps past the end of a
    short video clamp to just before the final frame.
    """
    os.makedirs(out_dir, exist_ok=True)
    duration = probe_duration(video)
    slug = os.path.splitext(os.path.basename(video))[0]
    outs = {}
    for t in times:
        when = t
        if duration is not None and when >= duration:
            when = max(0.0, duration - 0.1)
        out = os.path.join(out_dir, f"{slug}-t{when:g}.jpg")
        outs[t] = extract_frame(video, when, out)
    return outs
