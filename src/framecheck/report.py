"""Verification reports: run the checks over images and videos and
produce a verdict per item.

Verdicts are deliberately narrow. framecheck can say:

- ``suspect-flat-template`` — a frame matched a template signature.
- ``suspect-static`` — a video whose sampled frames barely change.
- ``no-automated-flags`` — nothing matched. This is *not* a pass.
  In the pipeline this tool came from, an item is only verified
  when a human (or reviewing agent) has actually looked at the
  frames. Automation's job is to catch the known failure shapes
  cheaply and put real numbers in front of the reviewer.
"""
from __future__ import annotations

import os
import tempfile

from . import extract as extract_mod
from . import motion as motion_mod
from . import signature as signature_mod
from . import stats as stats_mod

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def check_image(path, signatures):
    arr = stats_mod.load_frame(path)
    result = {
        "path": path,
        "kind": "image",
        "stats": stats_mod.frame_stats(arr),
        "signature_matches": [],
        "flags": [],
    }
    if signatures:
        for res in signature_mod.match_signatures(arr, signatures):
            if res["matched"]:
                result["signature_matches"].append(res)
        if result["signature_matches"]:
            result["flags"].append("suspect-flat-template")
    result["verdict"] = _verdict(result)
    return result


def check_video(path, signatures, times=(7, 13), static_threshold=0.01):
    result = {"path": path, "kind": "video", "frames": {}, "flags": []}
    duration = extract_mod.probe_duration(path)
    result["duration_s"] = None if duration is None else round(duration, 2)
    with tempfile.TemporaryDirectory() as tmp:
        outs = extract_mod.extract_frames(path, tmp, times=times)
        arrays = {}
        for t, frame_path in outs.items():
            if frame_path is None:
                result["frames"][str(t)] = {"error": "extraction failed"}
                continue
            arr = stats_mod.load_frame(frame_path)
            arrays[t] = arr
            entry = {"stats": stats_mod.frame_stats(arr),
                     "signature_matches": []}
            if signatures:
                for res in signature_mod.match_signatures(arr, signatures):
                    if res["matched"]:
                        entry["signature_matches"].append(res)
            result["frames"][str(t)] = entry
        if any(e.get("signature_matches") for e in result["frames"].values()):
            result["flags"].append("suspect-flat-template")
        ordered = [arrays[t] for t in sorted(arrays)]
        if len(ordered) >= 2:
            m = motion_mod.assess_motion(
                ordered[0], ordered[-1],
                static_threshold=static_threshold,
            )
            result["motion"] = m
            if m["static"]:
                result["flags"].append("suspect-static")
    result["verdict"] = _verdict(result)
    return result


def _verdict(result):
    if result["flags"]:
        return result["flags"][0]
    return "no-automated-flags"


def check_path(path, signatures, times=(7, 13), static_threshold=0.01):
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEO_EXTS:
        return check_video(path, signatures, times, static_threshold)
    if ext in IMAGE_EXTS:
        return check_image(path, signatures)
    return {"path": path, "kind": "unknown",
            "flags": ["unsupported-type"], "verdict": "unsupported-type"}


def format_text(results):
    lines = []
    for r in results:
        lines.append(f"{r['path']}")
        lines.append(f"  verdict: {r['verdict']}")
        if r["kind"] == "image":
            s = r["stats"]
            lines.append(
                "  stats: distinct={distinct_colors} dominant={dominant_color_share}"
                " edge={edge_density} flat={flat_fraction}".format(**s)
            )
            for m in r["signature_matches"]:
                lines.append(
                    f"  signature MATCH: {m['signature']} "
                    f"observed={m['observed_counts']} expected~{m['expected_counts']}"
                )
        elif r["kind"] == "video":
            lines.append(f"  duration: {r.get('duration_s')}s")
            for t, entry in r["frames"].items():
                if "stats" not in entry:
                    lines.append(f"  frame t={t}s: {entry.get('error')}")
                    continue
                s = entry["stats"]
                lines.append(
                    f"  frame t={t}s: distinct={s['distinct_colors']} "
                    f"dominant={s['dominant_color_share']} edge={s['edge_density']} "
                    f"flat={s['flat_fraction']}"
                )
                for m in entry["signature_matches"]:
                    lines.append(
                        f"    signature MATCH: {m['signature']} "
                        f"observed={m['observed_counts']} expected~{m['expected_counts']}"
                    )
            if "motion" in r:
                m = r["motion"]
                lines.append(
                    f"  motion: {m['changed_fraction']:.2%} of pixels changed "
                    f"(mean |change| {m['mean_abs_change']})"
                    + (" — STATIC" if m["static"] else "")
                )
    return "\n".join(lines)
