#!/usr/bin/env python3
"""OKLCH of each colour, the pairs that read alike, and contrast against a background.

Run: python3 oklch.py [name=]COLOUR ... [--bg COLOUR] [--close 0.10] [--hue 25]
     COLOUR: hex (#rgb, #rrggbb, #rrggbbaa), rgb()/rgba(), oklch(), oklab(). Quote every value:
     zsh reads an unquoted " #..." as a comment.

Prints L, C, H per colour; every pair with its OKLab distance (dE) and hue gap; flags a pair as
close when dE < --close, or when both are chromatic and the hue gap < --hue with lightness within
0.08. A colour with alpha is blended over --bg first. With --bg, prints the WCAG contrast of each
colour against it and flags < 4.5 (text) and < 3 (icons, bars, borders that carry meaning). Stdlib only.
"""
import argparse
import itertools
import math


def channel(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def gamma(c):
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def lin_to_oklab(r, g, b):
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def oklab_to_lin(L, A, B):
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def num(v, scale=1.0):
    v = v.strip()
    return float(v[:-1]) / 100 * scale if v.endswith("%") else float(v)


def parse(text):
    """Colour -> (linear r, g, b, alpha). Takes #rgb, #rrggbb, #rrggbbaa, rgb()/rgba(), oklch(), oklab()."""
    t = text.strip().lower()
    if t.startswith(("oklch(", "oklab(", "rgb(", "rgba(")):
        fn, body = t.split("(", 1)
        body = body.rstrip(")").replace(",", " ")
        main, _, alpha = body.partition("/")
        parts = main.split()
        a = num(alpha, 1) if alpha.strip() else 1.0
        if fn == "oklch":
            L, C, H = num(parts[0], 1), num(parts[1], 0.4), float(parts[2].replace("deg", ""))
            return (*oklab_to_lin(L, C * math.cos(math.radians(H)), C * math.sin(math.radians(H))), a)
        if fn == "oklab":
            return (*oklab_to_lin(num(parts[0], 1), num(parts[1], 0.4), num(parts[2], 0.4)), a)
        rgb = [num(v, 255) for v in parts[:3]]
        if fn == "rgba" and len(parts) == 4:
            a = num(parts[3], 1)
        return (*(channel(v) for v in rgb), a)
    if t.startswith(("lab(", "lch(", "color(", "hsl(")):
        raise SystemExit(f"{text}: convert to hex, rgb(), oklch() or oklab() first")
    h = t.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(ch * 2 for ch in h)
    v = [int(h[i:i + 2], 16) for i in range(0, len(h), 2)]
    return (*(channel(x) for x in v[:3]), v[3] / 255 if len(v) == 4 else 1.0)


def over(fg, bg):
    """Blend a colour with alpha over an opaque background (in sRGB, as browsers do)."""
    a = fg[3]
    return tuple(channel(255 * (gamma(f) * a + gamma(b) * (1 - a))) for f, b in zip(fg[:3], bg[:3])) + (1.0,)


def to_hex(c):
    return "#" + "".join(f"{round(gamma(v) * 255):02x}" for v in c[:3])


def luminance(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("colours", nargs="+", help="name=COLOUR or COLOUR")
    ap.add_argument("--bg")
    ap.add_argument("--close", type=float, default=0.10)
    ap.add_argument("--hue", type=float, default=25)
    a = ap.parse_args()

    bg = parse(a.bg) if a.bg else None
    if bg and bg[3] < 1:
        raise SystemExit("--bg must be opaque")
    cols = []
    for arg in a.colours:
        name, sep, val = arg.partition("=")
        if not sep or name.startswith(("#", "oklch(", "oklab(", "rgb")):
            name, val = arg, arg
        c = parse(val)
        if c[3] < 1:
            if not bg:
                raise SystemExit(f"{arg}: has alpha; pass --bg so it can be blended over the background")
            c = over(c, bg)
            name += " (on bg)"
        L, A, B = lin_to_oklab(*c[:3])
        cols.append((name, to_hex(c), c, (L, A, B), math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360))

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
        bl = luminance(bg)
        print(f"\ncontrast against {a.bg} (text needs 4.5, icons and bars 3):")
        for n, hx, rgb, *_ in cols:
            fl = luminance(rgb)
            ratio = (max(fl, bl) + 0.05) / (min(fl, bl) + 0.05)
            note = "" if ratio >= 4.5 else ("  below text minimum" if ratio >= 3 else "  BELOW 3")
            print(f"  {n:<14}{ratio:5.2f}{note}")


if __name__ == "__main__":
    main()
