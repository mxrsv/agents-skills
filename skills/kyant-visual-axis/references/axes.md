# The 11 axes

Four groups. Each axis: what it checks, how to measure it, the faults seen most. Rules quoted live in
`~/.claude/rules/frontend.md` and the repo's `DESIGN.md` (else its `AGENTS.md` and `docs/specs/`); the repo wins
where they differ.

## Position

1. **Grid and baselines.** Vertical edges shared across header, hero, bars, lists; gutters equal across rows;
   horizontal baselines shared along a row (a large figure and its unit, cells of a table row); icons centred
   optically on their text.
   Measure: `axis-lint.mjs --left/--right` on web and mocks; `measure.py --side left` and `--side right` on renders,
   `--rows` for baselines. Both sides every time: right edges are where values, buttons and bar ends drift.
   Faults: near-miss (edges 4–15 px apart read as a mistake; a clear offset or exact match reads as intent; an
   inset equal to a scale step, such as 16 px card padding, is padding, not a near-miss); a
   decorative tile pushing a figure off the list's column; two grids on one page with gutters that do not meet.
2. **Spacing (padding, margin, gap, vertical rhythm).** Every value on the scale; things in one group closer than
   the groups are to each other (card padding < gap between cards); the same card kind has the same padding on every
   page; header → hero → bar → list steps follow the scale.
   Measure: `page.mjs --boxes` on web; `measure.py --box` (ink padding: text line spacing adds 4–8 px above and
   below), `--cols` (vertical gaps); `scale-check.py` (literals in code).
   Faults: values off the scale (10, 14 on a 4/8/12/16 scale); a group gap smaller than its inner padding.
3. **Sizes.** Control heights, row heights, icon sizes, hit areas from one scale; hit area at least the platform
   minimum.
   Measure: `measure.py --cols` on a list; `scale-check.py --size`.
   Faults: many row heights for the same kind of row; fractional sizes (32.7) without a reason.

## Hierarchy

4. **Eye path.** What the eye hits first and second; the item that needs action is the largest or most contrasting;
   one primary action per surface in a fixed home.
   Measure: write first and second glance; draw it with `annotate.py` `eye` ops.
   Faults: the warning is the smallest thing on screen; the biggest coloured block carries the least news; the
   primary button sits in a different place on sibling pages.
5. **Type.** The repo's type scale only; two text styles per card (one prominent, one quiet); the figure larger and
   brighter than its label.
   Measure: read font size and weight from code or the DOM; compare with the scale.
   Faults: a third style inside a card; a bold number inside a quiet line.

## Surface

6. **Colour and contrast.** Every colour has one job: data, state, or category identity. Category tones share one
   band and keep clear of state colours and of each other. Text contrast 4.5:1, icons and bars 3:1.
   Measure: `oklch.py` with every colour that can share a screen, `--bg` for contrast. Text and icon contrast is
   not the whole colour check; fills are axis 7.
   Faults: two jobs on one hue (blue for both "press here" and "news"); a tone moved away from one neighbour into
   another; an identity tone between warning and ok.
7. **Shape (border, radius, fill, shadow).** One radius per level, growing outward (row < control < card <
   dialog); nested radius = outer radius − padding; borders only with a job, faint and the same everywhere; groups
   separate by a fill step, not divider lines; fill steps and shadows from one scale.
   Measure: `page.mjs --boxes` on web; `measure.py --corner` on native renders (filled boxes only, approximate);
   `scale-check.py --radius`; fills from code or the page. Required fill-step check: `oklch.py --close 0.04
   --bg PAGE` over every fill that can show at once (page, card, both ends if a gradient, input field, quiet or
   secondary control, selected tab or row, warning wash). Adjacent layers under dE 0.04 are a fault: the eye cannot
   separate them. The script's default `--close` is 0.10 (a looser CLOSE flag); pass 0.04 for this check.
   Faults: radius values off the token set; an inner radius equal to the outer one; a border around something that
   needs none; a gradient card whose bottom edge melts into the page; an input field that reads as a card;
   control, field and card in one lightness band.

## Meaning

8. **Components and icons.** The repo's shared controls only; one icon set, one stroke; icons named for the action
   (no sparkles); chips and badges only where they carry something the text does not.
   Measure: inventory per surface; compare with the shared set.
   Faults: the same action with two icons; label badges repeating a section title.
9. **Click signals.** What can be pressed looks different from what cannot, and each kind has one look (primary,
   secondary, text button, row, link).
   Measure: list every pressable and every look-alike non-pressable per surface.
   Faults: a status pill shaped like a button; a news dot in the button colour.
10. **Number display.** One rounding rule per unit across a list; units placed the same way; numbers right-aligned
    in tabular figures; bars in one list share one scale; a figure on a button comes from the real outcome.
    Measure: read every number on the surface; list the formats found.
    Faults: `2,58 GB`, `2,3 GB` and `14 GB` in one list; `11,8 GB` beside `0,60 GB`.
11. **Consistency across surfaces.** Popover, sheets, dialogs and first-run screens follow the main window's
    decisions (button colour, ticks, bars, icons, radius).
    Measure: render every surface the app shows and compare against the main window's decisions.
    Faults: a sheet still on an older look; a dialog with its own button colour rule.

## Condition matrix

Check every picked axis in each cell, or name the cells skipped:

- Appearance: dark, light, and any material look the owner uses (Liquid Glass).
- Size: the smallest supported window, the default, the widest; on web the breakpoints (mobile, tablet, desktop)
  and a 2× device pixel ratio.
- Data: real, worst case (long names, huge numbers), empty.
- State: loading, error, hover, disabled, done.

Out of scope here: motion (`review-animations`), deep accessibility (`accessibility`), copy wording.
