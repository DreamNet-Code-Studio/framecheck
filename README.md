# framecheck

**A [DreamNet Code Studio](https://dreamnet.ink) project** — built and maintained by DreamNet Code Studio.

**Verify rendered videos and images before they ship.** framecheck extracts frames from a video (or takes stills directly) and runs three checks on them:

1. **Pixel statistics** — distinct colors, dominant-color share, edge density, flat-block fraction.
2. **Template signature detection** — catches flat template renders (the "text card" failure: a headline and three pills on a flat color field, which reads as a blank screen in a feed) by counting the exact pixels of a graphic element your template stamps in the same place every time.
3. **Motion measurement** — frame differencing between two timestamps: what fraction of pixels actually changed. A "video" where 0.2% of pixels move is a still image with a file extension.

It prints a per-file report and can write the full result as JSON.

## Why this exists

framecheck is the standalone version of the verification tooling from a production short-video pipeline. In November 2026 that pipeline shipped flat text-card renders to social feeds because items were marked "verified" by a bare flag — the frames had been extracted, but nobody had actually looked at them, and no automated check knew what a text card looked like. Four of them posted as blank white/brown screens before the pattern was caught.

The cleanup produced two durable lessons, and both are baked into this tool:

- **Pixel statistics alone cannot catch a flat template.** On the real samples bundled in this repo, the genuine scene scores *flatter* than the text card (flat fraction 0.915 vs 0.905, dominant-color share 0.54 vs 0.46). The statistics are evidence for a reviewer, not a gate.
- **A template signature can.** The template stamped the same small figure icon, in the same spot, in the same two colors, in every render. Counting those pixels (teal ≈ 4,891 px, orange ≈ 919 px in a fixed region of a 1080×1920 frame) matched the bad renders almost exactly and matched zero real scenes. That scan found 112 affected videos in the bank.

And the third lesson is the verdict wording: framecheck says `no-automated-flags`, never "passed". In the pipeline this came from, an item is verified when a human or reviewing agent has actually *looked* at the frames. Automation catches the known failure shapes cheaply and puts real numbers in front of the reviewer — it does not replace the look.

## Install

```bash
pip install .
```

Requires Python 3.10+, numpy, Pillow — and `ffmpeg`/`ffprobe` on your PATH for video files (image files don't need it).

## Use

```bash
framecheck check render.mp4 still.jpg \
    --signature signatures/example-figure-icon.json \
    --json report.json --fail-on-flag
```

- `--signature FILE` — a template signature JSON (repeatable). Format documented in `src/framecheck/signature.py`. The bundled example describes the figure icon from the original incident, in both of that template's color palettes; you build signatures for *your* templates the same way: extract a frame from a known render, find the element that never moves, read its colors, count its pixels in its region.
- `--times 7 13` — frame timestamps (seconds) sampled from videos.
- `--static-threshold 0.01` — changed-pixel fraction below which a video counts as static.
- `--fail-on-flag` — exit 1 if anything is flagged (for CI / pipeline gates).

## See it work

`samples/` contains real media from the original incident: `text-card.mp4` (a flat template render) and `scene.mp4` (a real animated scene), plus their extracted frames. Running

```bash
framecheck check samples/text-card.mp4 samples/scene.mp4 \
    --signature signatures/example-figure-icon.json
```

produces (full output in `samples/sample-report.txt`, machine-readable version in `samples/sample-report.json`):

```
samples/text-card.mp4
  verdict: suspect-flat-template
  frame t=7s: distinct=349 dominant=0.4579 edge=0.0074 flat=0.905
    signature MATCH: figure-icon-light-palette observed={'teal': 4730, 'orange': 925} expected~{'teal': 4891.0, 'orange': 919.0}
  motion: 0.22% of pixels changed (mean |change| 0.29) — STATIC
samples/scene.mp4
  verdict: no-automated-flags
  motion: 1.37% of pixels changed (mean |change| 0.75)
```

The text card is caught twice — signature match *and* static — while the scene clears both. Note the scene's flat fraction (0.915) is higher than the card's (0.905): that overlap is exactly why the signature, not the statistics, is the gate.

## What this tool cannot do

- **It only catches templates it has a signature for.** A new flat layout with no signature sails through the automated checks. Signatures are per-template by design.
- **The signature detects the stamped element, not the idea of a text card.** In the original bank, a second flat template (a gauge graphic) shared the same figure icon and matched too — a true positive for "flat template," but a reminder that a match means "this template rendered," and a reviewer still decides what that means.
- **Motion is measured between two sampled frames.** A clip that moves only between the samples, or only in a corner the differencing dilutes, can misread. Sample more timestamps (`--times`) for high-stakes checks.
- **`no-automated-flags` is not a pass.** Look at the frames.

## Development

```bash
python3 -m unittest discover -s tests -v
```

The test suite covers the statistics, the signature matcher, motion differencing, frame extraction, and the bundled real samples (the text-card frame must match the bundled signature; the scene frame must not).

## License

MIT — see `LICENSE`.

---

*framecheck is a DreamNet Code Studio project. More at [dreamnet.ink](https://dreamnet.ink).*
