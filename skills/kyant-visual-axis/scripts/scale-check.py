#!/usr/bin/env python3
"""Find hand-typed spacing, radius and size numbers that sit off the repo's scale.

Run: python3 scale-check.py PATH... [--space 4,8,12] [--radius 4,8,12] [--size 24,28,32]
                            [--allow 0,1] [--exclude Snapshot --exclude Tests] [--list]

Reads Swift (.padding(N), .padding(.edge, N), spacing: N, cornerRadius: N, .frame(width|height: N)),
CSS/SCSS/HTML (padding, margin, gap, border-radius, width, height in px), and TSX/JSX/Vue/Svelte/Astro
(Tailwind classes p-3, gap-1.5, w-[30px], rounded-[14px] at 4 px per unit; inline style objects).
Token references (Theme.Space.s3, var(--gap), rounded-lg) are not literals and are not counted.

--space   spacing scale; default: multiples of 4
--radius  radius scale; without it radius values are listed but not judged
--size    size scale for frame/width/height; without it sizes are skipped
--allow   values always fine (default 0,1)
--exclude extra path substring to skip, added to the defaults: Snapshot, Tests, test/,
          node_modules, .build, dist, .next, out/, build/, coverage
--list    print file:line for every off-scale literal
Stdlib only.
"""
import argparse
import os
import re
from collections import Counter, defaultdict

NUM = r"(\d+(?:\.\d+)?)"
SWIFT = {
    "space": [re.compile(r"\.padding\(\s*(?:\[?\.[A-Za-z, .]+\]?\s*,\s*)?" + NUM + r"\s*\)"),
              re.compile(r"\bspacing:\s*" + NUM)],
    "radius": [re.compile(r"cornerRadius:\s*" + NUM)],
    "size": [re.compile(r"\.frame\([^)]*?\b(?:width|height|minWidth|minHeight|idealHeight):\s*" + NUM)],
}
CSS_PROP = re.compile(r"(?<![-\w])(padding|margin|gap|row-gap|column-gap|border-radius|width|height|min-height|min-width)"
                      r"(?:-(?:top|right|bottom|left|inline|block)(?:-start|-end)?)?\s*:\s*([^;}\"]+)")
PX = re.compile(NUM + r"px")
CSS_KIND = {"border-radius": "radius", "width": "size", "height": "size", "min-height": "size", "min-width": "size"}
# Tailwind: numeric classes are 4 px per unit (default theme); arbitrary values are read as written.
TW_SPACE = re.compile(r"(?<![\w-])-?(?:p|px|py|pt|pr|pb|pl|ps|pe|m|mx|my|mt|mr|mb|ml|ms|me|gap|gap-x|gap-y|space-x|space-y)"
                      r"-(?:" + NUM + r"(?![\w.%/])|\[" + NUM + r"px\])")
TW_RADIUS = re.compile(r"(?<![\w-])rounded(?:-[a-z]{1,2})?-\[" + NUM + r"px\]")
TW_SIZE = re.compile(r"(?<![\w-])(?:w|h|size|min-w|min-h)-(?:" + NUM + r"(?![\w.%/])|\[" + NUM + r"px\])")
# JSX/Vue inline style objects: numbers are px.
JS_PROP = re.compile(r"(?<![\w-])(padding|margin|gap|rowGap|columnGap|borderRadius|width|height|minHeight|minWidth)"
                     r"(?:Top|Right|Bottom|Left|Inline|Block)?\s*:\s*['\"]?" + NUM + r"(?:px)?['\"]?\s*[,}]")
JS_KIND = {"borderRadius": "radius", "width": "size", "height": "size", "minHeight": "size", "minWidth": "size"}
EXTS = {".swift": "swift", ".css": "css", ".scss": "css", ".html": "css",
        ".tsx": "web", ".jsx": "web", ".vue": "web", ".svelte": "web", ".astro": "web"}
DEFAULT_EXCLUDE = ["Snapshot", "Tests", "test/", "node_modules", ".build", "dist", ".next", "out/", "build/", "coverage"]


def tw(m):
    """Tailwind match -> px: a numeric unit is 4 px, an arbitrary [Npx] is N."""
    unit, px = m.group(1), m.group(2)
    return float(unit) * 4 if unit is not None else float(px)


def nums(s):
    return {float(v) for v in s.split(",") if v.strip()}


def fmt(v):
    return str(int(v)) if v == int(v) else str(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--space")
    ap.add_argument("--radius")
    ap.add_argument("--size")
    ap.add_argument("--allow", default="0,1")
    ap.add_argument("--exclude", action="append")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    allow = nums(a.allow)
    scales = {"space": nums(a.space) if a.space else None,
              "radius": nums(a.radius) if a.radius else None,
              "size": nums(a.size) if a.size else None}
    exclude = DEFAULT_EXCLUDE + (a.exclude or [])

    found = defaultdict(list)  # kind -> [(value, file, line)]
    files = 0
    for root in a.paths:
        walk = [(root, [], [os.path.basename(root)])] if os.path.isfile(root) else os.walk(root)
        for d, _, names in walk:
            for n in names:
                p = root if os.path.isfile(root) else os.path.join(d, n)
                lang = EXTS.get(os.path.splitext(p)[1])
                if not lang or any(x in p for x in exclude):
                    continue
                files += 1
                for i, line in enumerate(open(p, errors="ignore"), 1):
                    if lang == "swift":
                        for kind, pats in SWIFT.items():
                            for pat in pats:
                                for m in pat.finditer(line):
                                    found[kind].append((float(m.group(1)), p, i))
                    if lang == "web":
                        for m in TW_SPACE.finditer(line):
                            found["space"].append((tw(m), p, i))
                        for m in TW_SIZE.finditer(line):
                            found["size"].append((tw(m), p, i))
                        for m in TW_RADIUS.finditer(line):
                            found["radius"].append((float(m.group(1)), p, i))
                        for m in JS_PROP.finditer(line):
                            found[JS_KIND.get(m.group(1), "space")].append((float(m.group(2)), p, i))
                    if lang in ("css", "web"):
                        for m in CSS_PROP.finditer(line):
                            kind = CSS_KIND.get(m.group(1), "space")
                            for v in PX.findall(m.group(2)):
                                found[kind].append((float(v), p, i))

    print(f"{files} files scanned (excluded: {', '.join(exclude)})")
    if files and not any(found.values()):
        print("WARNING: no literals found; this code may style in a way the script does not read (check by hand)")
    for kind in ("space", "radius", "size"):
        hits = found.get(kind, [])
        scale = scales[kind]
        if kind == "size" and scale is None:
            continue
        if kind == "space" and scale is None:
            ok = lambda v: v in allow or v % 4 == 0
            rule = "multiples of 4"
        elif scale is None:
            print(f"\n{kind}: {len(hits)} literals, no scale given; values: "
                  + ", ".join(f"{fmt(v)}×{c}" for v, c in Counter(h[0] for h in hits).most_common()))
            continue
        else:
            ok = lambda v, s=scale: v in allow or v in s
            rule = ",".join(fmt(v) for v in sorted(scale))
        off = [h for h in hits if not ok(h[0])]
        off_files = len({h[1] for h in off})
        print(f"\n{kind} (scale {rule}): {len(hits)} literals, {len(off)} off-scale in {off_files} files")
        if off:
            print("  off-scale values: " + ", ".join(f"{fmt(v)}×{c}" for v, c in Counter(h[0] for h in off).most_common()))
        if a.list:
            for v, p, i in sorted(off, key=lambda h: (h[1], h[2])):
                print(f"  {p}:{i}  {fmt(v)}")


if __name__ == "__main__":
    main()
