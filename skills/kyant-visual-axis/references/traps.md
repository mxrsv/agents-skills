# Traps already hit

Each line: what went wrong, then what to do. From the TinySift visual-axis pass, 2026-12-05.

- **Measuring a retired look.** Old snapshot scenes still rendered views the app no longer showed, so a whole
  "old-look" analysis and mock were built on them. Confirm from the routing code (or the repo's live-scene list)
  that the view is what the app shows before measuring; put this rule in every subagent brief, since subagents do
  not read memory.
- **Trusting a stale rule.** A memory note said "use `-v2` scenes" after the suffix was gone. Check a rule's names
  against the code before following it.
- **Proposing a colour against the rulebook.** A blue primary button was picked, then withdrawn because the rulebook
  and `DESIGN.md` both say primary is neutral and colour's jobs are data, state and identity. Read both before
  proposing a colour job.
- **Moving one tone into another.** Shifting a bar tone away from the blue button would have hit Memory's violet.
  Run `oklch.py` over every colour that can share the screen, not only the pair in question.
- **Glyph side bearings.** Text edges read 1–3 px right of their box; treat edges within 3 px as one axis.
- **Pixel edges on gradients, glass or anti-aliased charts** give noise. For HTML mocks read the DOM boxes; for
  native renders measure on flat areas or read the values from code.
- **Shell loops.** In zsh, `set -- $var` does not split; call the screenshot command once per URL through a function.
- **Unreadable annotations.** Upscale 2× before drawing; labels in a dark pill, never over the numbers being judged;
  axis lines translucent.
- **Text line spacing read as padding.** Pixel padding runs to the ink, so a 16 px CSS padding reads 22 px above a
  line of text. Read the real value from the page or code before calling it off-scale.
- **Live pages caught mid-load.** A first screenshot showed "Loading…" and a dev-overlay badge measured as an edge.
  `page.mjs` waits for load and fonts and hides overlays; pass `--wait` for late content.
- **Low-contrast cards.** Dark cards one step above the page, or light cards drawn only by a 1 px border, give no
  edges at the default threshold; use `--thr 8`, or read the boxes from the page.
- **Wrong totals from a filter.** Counting literals with `grep -h | grep -v Snapshot` filters lines, not files.
  `scale-check.py` filters by path, and `--exclude` adds to its defaults (`node_modules`, `.next`, build output).
- **A clean result from a tool that read nothing.** The first `scale-check.py` saw no Tailwind and reported zero
  faults on a site with hundreds. Treat "0 found" as a question; the script now warns when it reads no literals.
- **Retina doubling.** A 2× capture doubles every pixel distance: 16 pt padding reads 32 and a 6 pt step reads as a
  12 px near-miss. `measure.py` reports points and reads the scale from the PNG's dpi; pass `--scale` otherwise.
- **Fills left unmeasured because only text contrast was checked.** A menu bar audit passed 4.5:1 and 3:1 while card
  (#1c2029 → #161a21), field (#21242c) and quiet button (#272b33) sat dE 0.017–0.04 from the page (#0f1117). Run the
  axis 7 fill-step check (`oklch.py --close 0.04 --bg PAGE` over every fill) in every colour pass.
- **Switch explosion.** Every switch multiplies the mock check's combinations; after the owner picks, delete the
  options not picked.
