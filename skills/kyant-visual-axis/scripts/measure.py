#!/usr/bin/env python3
"""Measure axes on a screenshot: left-edge histogram and near-misses, edges on rows or columns,
padding inside a box, approximate corner radius.

Run: uv run --no-project --with pillow python -I measure.py IMAGE [mode] [options]

Modes (default: --edges):
  --edges            Scan every --step rows between --y0/--y1; take the first edge after --x0 on each
                     row (with --side right: the last edge before --x1, for values, buttons and bar ends);
                     print edge positions by frequency and flag near-misses (two edges more than
                     --tol and at most --near px apart). Run both sides: right edges drift as often as left.
  --rows Y,Y,...     Print every edge on each row between --x0 and --x1.
  --cols X,X,...     Print every edge down each column between --y0 and --y1 (vertical rhythm).
  --box X1,Y1,X2,Y2  Padding: the most common colour in the box is its fill; content is everything
                     else (left/right read from the middle third of the rows, so corners never count).
                     This is ink padding: text line spacing adds 4-8 px above and below a line, so
                     compare with the CSS/SwiftUI value before calling it off-scale.
  --corner X,Y       Approximate radius of a top-left rounded corner of a FILLED box; X,Y = the box's
                     left edge x and top edge y (read them with --rows/--cols). Native renders only:
                     on web pages read border-radius with page.mjs. --max-radius caps the search (40).

Retina: positions you pass are image pixels; distances printed (gaps, padding, radius, near-misses)
are design points = image px / --scale. --scale defaults from the PNG's dpi (macOS screenshots are
144 dpi = 2x); headless Chrome captures carry no dpi, so pass --scale to match page.mjs --dpr.

Options: --x0 --x1 --y0 --y1 (region), --step N (default 2), --thr N luminance jump that counts as
an edge (default 40; low-contrast cards and borders need about 8), --tol N edges this close
are one axis (default 3), --near N flag pairs closer than this (default 16, so a 16 px inset is
not flagged),
--min-count N rows an edge needs before it counts (default 3).
"""
import argparse
import sys
from collections import Counter

from PIL import Image


def lum(p):
    return (p[0] * 299 + p[1] * 587 + p[2] * 114) // 1000


def ints(s):
    return [int(float(v)) for v in s.split(",") if v.strip()]


def row_edges(im, y, x0, x1, thr):
    out, prev = [], None
    for x in range(x0, x1):
        v = lum(im.getpixel((x, y)))
        if prev is not None and abs(v - prev) >= thr:
            out.append(x)
        prev = v
    return out


def col_edges(im, x, y0, y1, thr):
    out, prev = [], None
    for y in range(y0, y1):
        v = lum(im.getpixel((x, y)))
        if prev is not None and abs(v - prev) >= thr:
            out.append(y)
        prev = v
    return out


def merge(edges, tol):
    """Collapse runs of edges within tol px into their first position."""
    out = []
    for e in edges:
        if not out or e - out[-1] > tol:
            out.append(e)
    return out


def cluster(counter, tol):
    """Group nearby positions; each group is (position with most hits, total hits)."""
    groups = []
    for pos in sorted(counter):
        if groups and pos - groups[-1][-1] <= tol:
            groups[-1].append(pos)
        else:
            groups.append([pos])
    return [(max(g, key=lambda p: counter[p]), sum(counter[p] for p in g)) for g in groups]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    m = ap.add_mutually_exclusive_group()
    m.add_argument("--edges", action="store_true")
    m.add_argument("--rows")
    m.add_argument("--cols")
    m.add_argument("--box")
    m.add_argument("--corner")
    for k in ("x0", "x1", "y0", "y1"):
        ap.add_argument("--" + k, type=int)
    ap.add_argument("--side", choices=["left", "right"], default="left")
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--thr", type=int, default=40)
    ap.add_argument("--tol", type=int, default=3)
    ap.add_argument("--near", type=int, default=16)
    ap.add_argument("--min-count", type=int, default=3)
    ap.add_argument("--max-radius", type=int, default=40)
    ap.add_argument("--scale", type=float, help="image pixels per design point (2 for Retina); default: from the PNG's dpi, else 1")
    a = ap.parse_args()

    raw = Image.open(a.image)
    dpi = (raw.info.get("dpi") or (72, 72))[0]
    k = a.scale or (round(dpi / 72) if dpi >= 100 else 1)
    src = "--scale" if a.scale else (f"PNG dpi {dpi:.0f}" if dpi >= 100 else "no Retina dpi in the file; pass --scale 2 for a 2x capture")
    im = raw.convert("RGB")
    W, H = im.size
    x0, x1 = a.x0 or 0, a.x1 or W
    y0, y1 = a.y0 or 0, a.y1 or H
    # Inputs (--x0, --rows, --box, ...) are image pixels; every distance printed is in design points
    # (image px / scale), and --tol, --near, --max-radius are design points too.
    pt = lambda v: f"{v / k:g}" if k == 1 else f"{v / k:.1f}".rstrip("0").rstrip(".")
    a.tol, a.near, a.max_radius = a.tol * k, a.near * k, a.max_radius * k
    print(f"{a.image}: {W}x{H} px, scale {k:g} ({src}); distances in points; region x {x0}-{x1}, y {y0}-{y1}")

    if a.rows:
        for y in ints(a.rows):
            print(f"row y={y}: {merge(row_edges(im, y, x0, x1, a.thr), a.tol)}")
        return
    if a.cols:
        for x in ints(a.cols):
            e = merge(col_edges(im, x, y0, y1, a.thr), a.tol)
            gaps = [pt(b - c) for c, b in zip(e, e[1:])]
            print(f"col x={x}: edges {e}\n  gaps {gaps}")
        return
    if a.box:
        bx1, by1, bx2, by2 = ints(a.box)
        h, w = by2 - by1, bx2 - bx1
        px = [im.getpixel((x, y)) for y in range(by1, by2) for x in range(bx1, bx2)]
        fill = Counter(px).most_common(1)[0][0]
        ink = lambda x, y: abs(lum(im.getpixel((x, y))) - lum(fill)) >= a.thr // 2
        # Left/right from the middle third of the rows, so rounded corners never count as content;
        # top/bottom from the columns between the content's left and right. A line that is ink almost
        # end to end is the box's own border, not content, and is skipped; the 3 pt next to each edge are
        # skipped too (anti-aliasing).
        band = range(by1 + h // 3, by2 - h // 3)
        edge = round(3 * k)  # anti-aliased edge, in image pixels
        cols = [x for x in range(bx1 + edge, bx2 - edge) if 0 < sum(ink(x, y) for y in band) < 0.9 * len(band)]
        if not cols:
            sys.exit("box: no content in the middle third; lower --thr or check the box")
        cx1, cx2 = min(cols), max(cols)
        span = range(cx1, cx2 + 1)
        rows = [y for y in range(by1 + edge, by2 - edge) if 0 < sum(ink(x, y) for x in span) < 0.9 * len(span)]
        cy1, cy2 = min(rows), max(rows)
        print(f"fill #{fill[0]:02x}{fill[1]:02x}{fill[2]:02x}; content {cx1},{cy1}-{cx2},{cy2}")
        print(f"padding left {pt(cx1 - bx1)}, top {pt(cy1 - by1)}, right {pt(bx2 - 1 - cx2)}, bottom {pt(by2 - 1 - cy2)}")
        return
    if a.corner:
        cx, cy = ints(a.corner)
        # Walk the diagonal from the point where the straight edges would meet. For radius r the
        # curve crosses the diagonal at t = r * (1 - 1/sqrt(2)); find t at half the bg->fill step.
        v = [lum(im.getpixel((cx + i, cy + i))) for i in range(min(120, W - cx, H - cy))]
        bg = v[0]
        limit = a.max_radius * (1 - 2 ** -0.5) + 2
        for i in range(len(v) - 3):
            if i > limit:
                break
            if abs(v[i] - bg) >= a.thr // 2 and max(v[i:i + 3]) - min(v[i:i + 3]) <= 6:
                half = bg + (v[i + 2] - bg) / 2
                j = next(k for k in range(1, i + 3) if (v[k] - half) * (v[0] - half) <= 0)
                t = j - 1 + (half - v[j - 1]) / ((v[j] - v[j - 1]) or 1)
                print(f"approx radius {t / (1 - 2 ** -0.5) / k:.1f} pt (diagonal crossing at {t:.2f} image px; "
                      f"give the exact edge x and y from --rows/--cols)")
                return
        sys.exit(f"corner: no fill within a {pt(a.max_radius)} pt radius; the point may be off, the box may be "
                 "border-only, or text sits in the corner. On web pages read border-radius with page.mjs.")

    # Default: edge histogram.
    hits = Counter()
    for y in range(y0, y1, a.step):
        e = row_edges(im, y, x0, x1, a.thr)
        if e:
            hits[e[0] if a.side == "left" else e[-1]] += 1
    groups = [(p, n) for p, n in cluster(hits, a.tol) if n >= a.min_count]
    print(f"{a.side} edges (position: rows):")
    for p, n in groups:
        print(f"  x={p}: {n}")
    near = [(p, q) for (p, _), (q, _) in zip(groups, groups[1:]) if a.tol < q - p < a.near]
    if near:
        print("near-misses to check (an inset equal to a scale step is padding, not a fault; edges from\n"
              "  charts, gradients or letter shapes are noise; confirm each on the image):")
        for p, q in near:
            print(f"  x={p} vs x={q}: {pt(q - p)} pt")
    else:
        print(f"no near-misses within {pt(a.near)} pt")


if __name__ == "__main__":
    main()
