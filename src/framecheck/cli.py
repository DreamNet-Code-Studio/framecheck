"""framecheck command-line interface.

Usage:
    framecheck check FILE [FILE ...] [--signature SIG.json ...]
                       [--times 7 13] [--static-threshold 0.01]
                       [--json report.json] [--fail-on-flag]

Exit code is 0 unless a file could not be read, or --fail-on-flag
is set and at least one item was flagged.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import report as report_mod
from . import signature as signature_mod


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="framecheck",
        description="Verify rendered videos/images: pixel statistics, "
                    "template-signature detection, and motion measurement.",
    )
    sub = ap.add_subparsers(dest="command", required=True)
    ck = sub.add_parser("check", help="check image or video files")
    ck.add_argument("files", nargs="+")
    ck.add_argument(
        "--signature", action="append", default=[],
        help="template signature JSON (repeatable)",
    )
    ck.add_argument(
        "--times", nargs="+", type=float, default=[7, 13],
        help="frame timestamps in seconds for videos (default: 7 13)",
    )
    ck.add_argument(
        "--static-threshold", type=float, default=0.01,
        help="changed-pixel fraction below which a video counts as "
             "static (default: 0.01)",
    )
    ck.add_argument("--json", help="also write the full report as JSON")
    ck.add_argument(
        "--fail-on-flag", action="store_true",
        help="exit 1 if any item is flagged",
    )
    args = ap.parse_args(argv)

    signatures = []
    for path in args.signature:
        signatures.extend(signature_mod.Signature.from_file(path))

    results = []
    for path in args.files:
        try:
            results.append(
                report_mod.check_path(
                    path, signatures,
                    times=tuple(args.times),
                    static_threshold=args.static_threshold,
                )
            )
        except Exception as exc:  # unreadable file, missing ffmpeg, ...
            results.append({"path": path, "kind": "error",
                            "flags": ["error"], "verdict": f"error: {exc}"})

    print(report_mod.format_text(results))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nJSON report written to {args.json}")

    if any(r["verdict"].startswith("error") for r in results):
        return 2
    if args.fail_on_flag and any(r["flags"] for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
