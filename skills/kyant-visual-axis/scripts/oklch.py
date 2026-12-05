#!/usr/bin/env python3
"""OKLCH of each colour, the pairs that read alike, and contrast against a background.

Run: python3 oklch.py [name=]#hex ... [--bg #hex] [--close 0.10] [--hue 25]

Prints L, C, H per colour; every pair with its OKLab distance (dE) and hue gap; flags a pair as
close when dE < --close, or when both are chromatic and the hue gap < --hue with lightness within
0.08. With --bg, prints the WCAG contrast of each colour against it and flags < 4.5 (text) and
< 3 (icons, bars, borders that carry meaning). Stdlib only.
"""
import argparse
import itertools
import math


def channel(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def parse(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def oklab(rgb):
    r, g, b = (channel(v) for v in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def luminance(rgb):
    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("colours", nargs="+", help="name=#hex or #hex")
    ap.add_argument("--bg")
    ap.add_argument("--close", type=float, default=0.10)
    ap.add_argument("--hue", type=float, default=25)
    a = ap.parse_args()

    cols = []
    for arg in a.colours:
        name, _, hx = arg.rpartition("=")
        rgb = parse(hx)
        L, A, B = oklab(rgb)
        cols.append((name or "#" + hx.lstrip("#"), "#" + hx.lstrip("#"), rgb, (L, A, B), math.hypot(A, B),
                     math.degrees(math.atan2(B, A)) % 360))

    print(f"{'colour':<14}{'hex':<10}{'L':>6}{'C':>7}{'H':>7}")
    for n, hx, _, (L, _, _), C, Hh in cols:
        print(f"{n:<14}{hx:<10}{L:6.3f}{C:7.3f}{Hh:7.1f}")

    print("\npairs (dE = OKLab distance; hue gap in degrees):")
    flagged = []
    for x, y in itertools.combinations(cols, 2):
        de = math.dist(x[3], y[3])
        gap = abs(x[5] - y[5]) % 360
        gap = min(gap, 360 - gap)
        chromatic = x[4] > 0.05 and y[4] > 0.05
        close = de < a.close or (chromatic and gap < a.hue and abs(x[3][0] - y[3][0]) < 0.08)
        mark = "  CLOSE" if close else ""
        print(f"  {x[0]} / {y[0]}: dE {de:.3f}, hue gap {gap:5.1f}{mark}")
        if close:
            flagged.append((x[0], y[0]))
    print(f"\nclose pairs: {len(flagged)}" + ("" if not flagged else " -> " + ", ".join(f"{p}/{q}" for p, q in flagged)))

    if a.bg:
        bl = luminance(parse(a.bg))
        print(f"\ncontrast against {a.bg} (text needs 4.5, icons and bars 3):")
        for n, hx, rgb, *_ in cols:
            fl = luminance(rgb)
            ratio = (max(fl, bl) + 0.05) / (min(fl, bl) + 0.05)
            note = "" if ratio >= 4.5 else ("  below text minimum" if ratio >= 3 else "  BELOW 3")
            print(f"  {n:<14}{ratio:5.2f}{note}")


if __name__ == "__main__":
    main()
