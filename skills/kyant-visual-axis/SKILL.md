---
name: kyant-visual-axis
description: Measure a UI's visual axes with numbers and drawn lines — grid and baselines, spacing, sizes, eye path, type, colour and contrast, shape (border, radius, fill), components, click signals, number display, consistency across surfaces — then fix them in a mock with one switch per axis. Use when the owner asks about "trục thiết kế", "visual axis", alignment, things looking off or misaligned, spacing or radius drift, colour clashes, or to analyse a screen before a redesign. Not a rulebook pass/fail (kyant-ui-rules), a mock flow review (mock-review) or motion (review-animations).
---

# kyant-visual-axis

Find where a screen breaks its axes, prove it with measurements, show it drawn on the image, then fix it in a mock.
The axes, what to measure and the usual faults: [references/axes.md](references/axes.md). Traps already hit:
[references/traps.md](references/traps.md) — read it before step 1.

## Steps

1. **Get the surface the app shows today.** Render or screenshot through the repo's own way (its `verify` skill, scene
   renders, the dev build), never a release, an old scene or a guess. Confirm the view is the one the running app
   routes to before measuring. HTML mock: screenshot with `?capture=1` after `data-ready`.
2. **Pick the axes.** Default: all 11 in [axes.md](references/axes.md); say which groups were checked. Run each picked
   axis under the condition matrix there (appearances, window sizes, worst data, states) or name the cells skipped.
3. **Measure.** Pixels: `scripts/measure.py` (edges, near-misses, padding, corner radius). Colours:
   `scripts/oklch.py` (hue gaps, close pairs, contrast). Code: `scripts/scale-check.py` (hand-typed spacing, radius
   and size off the repo's scale). HTML mock: read boxes from the DOM (`getBoundingClientRect`), not pixels. Write the
   first and second thing the eye hits.
4. **Draw.** `scripts/annotate.py` puts axis lines, bad/good boxes, ghost targets and the eye path on the image; make a
   before/after pair for every fix. Open the images for the owner.
5. **Report** in the reply language, faults first, in the order the eye meets them. Each fault: axis, element, the
   numbers (`x=316 vs 330, 14 px near-miss`), why it reads wrong, at most 2 fixes with a pick. Name the condition
   cells not checked.
6. **Fix in a mock, not the app.** Mock shell rules in `~/.claude/rules/frontend.md` §9; one switch per axis under
   decision, recommended preset first, `check-mock-shell.sh` green. App code only on the owner's command. Settled picks
   go to the spec's `## Decisions`; after a pick, remove the options not picked.

## Scripts

Pillow scripts run with `uv run --no-project --with pillow python -I <script> ...`; the others are stdlib.

| Script | Does | Example |
| --- | --- | --- |
| `measure.py` | Left edges histogram and near-misses (default), edges on given rows or columns, padding inside a box, approximate corner radius | `measure.py shot.png --x0 230 --x1 700` · `--box 242,180,1118,700` · `--corner 242,180` |
| `annotate.py` | Draws a JSON list of ops on an image (2× upscale), legend and verdict band | `annotate.py shot.png ops.json out.png` |
| `oklch.py` | OKLCH per colour, pairwise ΔE and hue gap, close pairs, WCAG contrast against `--bg` | `oklch.py cpu=#22c3d6 disk=#1f8dfb --bg #1c1e22` |
| `scale-check.py` | Hand-typed padding, spacing, gap, radius, size literals in Swift and CSS vs the scale | `scale-check.py macos/Sources --space 4,8,12,16,20,24 --radius 3,4,6,8,12,20,22` |

Each script prints its full usage with `--help`.

## Related

Rulebook pass/fail: `kyant-ui-rules`. Mock flow and dead elements: `mock-review`. Detail polish (concentric radius,
optical alignment, `tabular-nums`, hit areas): `make-interfaces-feel-better`. Motion: `review-animations`. Deep
accessibility: `accessibility`.
