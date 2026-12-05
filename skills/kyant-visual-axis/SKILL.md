---
name: kyant-visual-axis
description: Measure a UI's visual axes with numbers and drawn lines — grid and baselines, spacing (padding, margin, gap), sizes, eye path, type, colour and contrast, shape (border, radius, fill), components, click signals, number display, consistency across surfaces — then fix them in a mock with one switch per decision. Use when the owner asks about "trục thiết kế", "visual axis", "màn này trông lệch", "soát khoảng cách", "padding không đều", "bo góc lệch", alignment, misaligned or off-looking screens, spacing or radius drift, or colour clashes. Not a rulebook pass/fail (kyant-ui-rules), a mock flow review (mock-review), detail polish (make-interfaces-feel-better) or motion (review-animations).
---

# kyant-visual-axis

Find where a screen breaks its axes, prove it with measurements, show it drawn on the image, then fix it in a mock.
The axes, what to measure and the usual faults: [references/axes.md](references/axes.md). Traps already hit:
[references/traps.md](references/traps.md) — read it before step 1.

## Steps

1. **Get the surface the product shows today.**
   - Native app: the repo's own way (its `verify` skill, scene renders, the dev build), never a release or an old
     scene; confirm from the routing code that the view is the one the app shows.
   - Web: reuse a running dev server (`lsof -iTCP -sTCP:LISTEN`) or start one per the repo's `AGENTS.md`, headless,
     and stop what you started. Capture with `scripts/page.mjs URL --size WxH --shot out.png`; it waits for load and
     fonts and hides dev overlays (pass `--wait SELECTOR` when content loads late).
   - HTML mock: screenshot with `?capture=1` after `data-ready`.
   - The product's own design rules: `DESIGN.md`, else `AGENTS.md` and `docs/specs/` (a "dark only" decision lives
     there, for example).
2. **Pick the axes.** Default: all 11 in [axes.md](references/axes.md); say which groups were checked. Run each picked
   axis under the condition matrix there (appearances, sizes, worst data, states) or name the cells skipped.
3. **Measure.**
   - Web and HTML mocks: `axis-lint.mjs` first (left and right edge groups, spacing and type scale, concentric radius;
     exits 1 on a fault; the repo's `DESIGN.md` may give its own command), then `page.mjs --boxes SELECTOR` for the rest.
   - Native renders: `measure.py` (edges and near-misses, padding, corner radius).
   - Edges: always both sides. Right edges (values, buttons, bar ends) drift as often as left ones and were missed when
     only left edges were measured.
   - Colours: `oklch.py` (hue gaps, close pairs, contrast; also every fill layer, axis 7). Code: `scale-check.py` (hand-typed spacing, radius and
     size off the repo's scale, Tailwind included).
   - Write the first and second thing the eye hits.
4. **Draw.** `annotate.py` puts axis lines, bad/warn/good boxes, ghost targets and the eye path on the image; make a
   before/after pair for every fix. Open the images per `~/.claude/rules/frontend.md` §9 "Open it yourself" (skip
   when nobody is at the machine, subagents included).
5. **Report** in the reply language, faults first, in the order the eye meets them. Each fault: axis, element, the
   numbers (`x=316 vs 329, 13 px near-miss`), why it reads wrong, at most 2 fixes with a pick. Name the condition
   cells not checked and any number that is approximate.
6. **Fix in a mock, not the product.** Mock shell rules in `~/.claude/rules/frontend.md` §9; one mock switch per
   decision still open, recommended preset first, `check-mock-shell.sh` green. Product code only on the owner's
   command. Settled picks go to the spec's `## Decisions` if a spec exists, else stay in chat; after a pick, remove
   the switch options not picked. For a redesign, measure the old UI only after the new directions render
   (`frontend.md` §9 "Redesign from product truth").

## Scripts

Pillow scripts run with `uv run --no-project --with pillow python -I <script> ...`; `page.mjs` and `axis-lint.mjs` (both on `cdp.mjs`) need Node 22+ and
Google Chrome; the rest are stdlib. Quote colour values: zsh reads an unquoted ` #...` as a comment.

| Script | Does | Example |
| --- | --- | --- |
| `axis-lint.mjs` | Live page or mock: pass/fail on edge groups, spacing scale, type scale, concentric radius; exit 1 on a fault | `node axis-lint.mjs URL --root '#stage' --left '.title, .list' --right '.value' --type 12,14 --radius` |
| `page.mjs` | Live page: screenshot and real box values per selector | `node page.mjs http://localhost:3000/ --boxes 'main section' --shot s.png` |
| `measure.py` | Edge histogram and near-misses (default; `--side left` or `right`), edges on rows or columns, ink padding in a box, corner radius of a filled box | `measure.py s.png --x0 230 --x1 700 --side right` · `--box 242,180,1118,700` · `--corner 242,180` |
| `annotate.py` | Draws a JSON list of ops on an image, legend and verdict band | `annotate.py s.png ops.json out.png` |
| `oklch.py` | OKLCH per colour, pairwise ΔE and hue gap, close pairs, WCAG contrast; hex, `rgb()`, `oklch()`, `oklab()`, alpha blended over `--bg` | `oklch.py 'cpu=#22c3d6' 'disk=oklch(0.65 0.19 254)' --bg '#1c1e22'` |
| `scale-check.py` | Hand-typed padding, spacing, gap, radius, size in Swift, CSS and Tailwind/TSX vs the scale | `scale-check.py src --space 4,8,12,16,20,24 --radius 4,8,12` |

Each script prints its usage with `--help`. Retina: `measure.py` prints distances in design points; it reads the
scale from a macOS screenshot's 144 dpi, and a headless capture needs `--scale` equal to `page.mjs --dpr`.

## Related

Rulebook pass/fail: `kyant-ui-rules`. Mock flow and dead elements: `mock-review`. Detail polish (concentric radius,
optical alignment, `tabular-nums`, hit areas): `make-interfaces-feel-better`. Motion: `review-animations`. Deep
accessibility: `accessibility`.
