#!/usr/bin/env python3
"""Draw axis lines, boxes, ghost targets and the eye path on a screenshot.

Run: uv run --no-project --with pillow python -I annotate.py IMAGE OPS.json OUT.png

OPS.json (coordinates in the source image's pixels; the output is upscaled by "scale"):
{
  "scale": 2,
  "title": "Smart Clean, hero",                       # optional band under the image
  "verdict": "Figure 14 px off the list column",       # optional
  "verdict_kind": "bad",                               # bad | good
  "legend": {"eye": "eye path", "axis": "axis", "bad": "off", "good": "right", "ghost": "should be"},
  "ops": [
    ["v", 242, "left edge"],                           # vertical axis line, optional label (+ label y)
    ["h", 150, null],                                  # horizontal axis line (baselines)
    ["box", [242, 95, 700, 250], "label", "bad", [250, 60]],   # bad|warn|good; label position optional
    ["ghost", [316, 95, 400, 160], "label", [320, 170]],       # dashed target box; label position optional
    ["dot", [880, 140]],                               # ring around a small spot
    ["eye", [400, 130], [400, 190], "number first"]    # eye stop: target, bubble position, note
  ]
}
Labels are drawn as given: write them in the owner's reply language. Eye stops are numbered in order
and joined by arrows.
"""
import json
import math
import sys

from PIL import Image, ImageDraw, ImageFont

AXIS, EYE, BAD, GOOD, GHOST = (56, 214, 255), (255, 214, 10), (255, 69, 58), (48, 209, 88), (255, 255, 255)
KINDS = {"bad": BAD, "warn": (255, 159, 10), "good": GOOD}
FONTS = ["/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc"]


def font(size):
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def dashed(d, p1, p2, col, w=3, dash=16, gap=10):
    (x1, y1), (x2, y2) = p1, p2
    length = math.hypot(x2 - x1, y2 - y1) or 1
    for i in range(int(length // (dash + gap)) + 1):
        a = i * (dash + gap) / length
        b = min((i * (dash + gap) + dash) / length, 1)
        d.line([(x1 + (x2 - x1) * a, y1 + (y2 - y1) * a), (x1 + (x2 - x1) * b, y1 + (y2 - y1) * b)], fill=col, width=w)


def label(d, xy, text, col, size=26):
    f = font(size)
    bb = d.textbbox(xy, text, font=f)
    d.rounded_rectangle((bb[0] - 10, bb[1] - 7, bb[2] + 10, bb[3] + 7), radius=8, fill=(0, 0, 0, 215), outline=col, width=2)
    d.text(xy, text, font=f, fill=col)


def arrow(d, p1, p2, col, w=5):
    d.line([p1, p2], fill=col, width=w)
    a, n = math.atan2(p2[1] - p1[1], p2[0] - p1[0]), 26
    d.polygon([p2, (p2[0] - n * math.cos(a - 0.4), p2[1] - n * math.sin(a - 0.4)),
               (p2[0] - n * math.cos(a + 0.4), p2[1] - n * math.sin(a + 0.4))], fill=col)


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    src, spec_path, out = sys.argv[1:]
    spec = json.load(open(spec_path))
    s = spec.get("scale", 2)
    im = Image.open(src).convert("RGBA")
    im = im.resize((im.width * s, im.height * s), Image.LANCZOS)
    W, H = im.size
    band = 170 if spec.get("title") or spec.get("verdict") else 0
    canvas = Image.new("RGBA", (W, H + band), (14, 14, 16, 255))
    canvas.paste(im, (0, 0))
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    S = lambda v: v * s
    eyes, v_labels = [], []
    for op in spec.get("ops", []):
        k = op[0]
        if k == "v":
            x = S(op[1])
            dashed(d, (x, 0), (x, H), AXIS + (150,), 2)
            if len(op) > 2 and op[2]:
                # Stagger labels of lines that sit close together so they never overlap.
                row = sum(1 for px in v_labels if abs(px - x) < 140)
                v_labels.append(x)
                y = op[3] * s if len(op) > 3 else 20 + 50 * row  # optional 4th item: label y
                label(d, (x + 12, y), op[2], AXIS, 24)
        elif k == "h":
            y = S(op[1])
            dashed(d, (0, y), (W, y), AXIS + (110,), 2)
            if len(op) > 2 and op[2]:
                label(d, (20, y + 8), op[2], AXIS, 24)
        elif k == "box":
            x1, y1, x2, y2 = map(S, op[1])
            kind = op[3] if len(op) > 3 else "bad"
            if kind not in KINDS:
                sys.exit(f"box kind must be one of {', '.join(KINDS)}, got {kind!r}")
            col = KINDS[kind]
            d.rounded_rectangle((x1, y1, x2, y2), radius=10, outline=col, width=5)
            pos = (S(op[4][0]), S(op[4][1])) if len(op) > 4 else (x1, max(y1 - 44, 0))
            label(d, pos, op[2], col)
        elif k == "ghost":
            x1, y1, x2, y2 = map(S, op[1])
            # A dark line under the white dashes keeps the ghost visible on light surfaces.
            sides = [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]
            for a, b in sides:
                d.line([a, b], fill=(0, 0, 0, 170), width=5)
            for a, b in sides:
                dashed(d, a, b, GHOST, 3, 12, 8)
            pos = (S(op[3][0]), S(op[3][1])) if len(op) > 3 else (x1, y2 + 8)
            label(d, pos, op[2], GHOST, 24)
        elif k == "dot":
            x, y = S(op[1][0]), S(op[1][1])
            d.ellipse((x - 24, y - 24, x + 24, y + 24), outline=BAD, width=5)
        elif k == "eye":
            t, b = op[1], (op[2] if len(op) > 2 and op[2] else op[1])
            eyes.append((S(t[0]), S(t[1]), S(b[0]), S(b[1]), op[3] if len(op) > 3 else None))
        else:
            sys.exit(f"unknown op: {k}")
    for i in range(len(eyes) - 1):
        x1, y1 = eyes[i][2:4]
        x2, y2 = eyes[i + 1][2:4]
        n = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / n, (y2 - y1) / n
        arrow(d, (x1 + ux * 30, y1 + uy * 30), (x2 - ux * 32, y2 - uy * 32), EYE + (200,))
    for i, (tx, ty, bx, by, t) in enumerate(eyes):
        d.ellipse((tx - 46, ty - 46, tx + 46, ty + 46), outline=EYE, width=4)
        d.ellipse((bx - 26, by - 26, bx + 26, by + 26), fill=EYE)
        d.text((bx, by), str(i + 1), font=font(32), fill=(0, 0, 0), anchor="mm")
        if t:
            label(d, (bx + 36, by - 16), t, EYE, 24)
    if band:
        d.text((30, H + 28), spec.get("title", ""), font=font(36), fill=(255, 255, 255))
        d.text((30, H + 80), spec.get("verdict", ""), font=font(28), fill=BAD if spec.get("verdict_kind") == "bad" else GOOD)
        leg = {"eye": "eye path", "axis": "axis", "bad": "off", "good": "right", "ghost": "should be"} | spec.get("legend", {})
        lx, ly, f24 = 30, H + 128, font(24)
        for kind, col in (("eye", EYE), ("axis", AXIS), ("bad", BAD), ("good", GOOD), ("ghost", GHOST)):
            if kind == "eye":
                d.ellipse((lx, ly, lx + 28, ly + 28), fill=col)
            elif kind in ("axis", "ghost"):
                dashed(d, (lx, ly + 14), (lx + 40, ly + 14), col, 3, 10, 6)
            else:
                d.rounded_rectangle((lx, ly + 2, lx + 36, ly + 26), radius=5, outline=col, width=4)
            lx += 52
            d.text((lx, ly + 14), leg[kind], font=f24, fill=col, anchor="lm")
            lx += d.textlength(leg[kind], font=f24) + 50
    Image.alpha_composite(canvas, ov).convert("RGB").save(out)
    print(out)


if __name__ == "__main__":
    main()
