#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam: draw one 1024x1024 PNG of the cutest
tiny robot buddy holding a cup of coffee, and write it to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png).

Pure Python 3 standard library only: no Pillow, no fonts, no network.
A small raster canvas (drawn at 2x and downsampled for smooth edges) plus a
hand-rolled PNG encoder produce the image deterministically.
"""
import math
import os
import struct
import zlib

W = 1024
SS = 2
BW = W * SS
buf = bytearray(BW * BW * 3)


def _span(y, x0, x1, r, g, b, a):
    """Fill one horizontal span of the supersampled buffer."""
    if y < 0 or y >= BW:
        return
    x0 = max(0, x0)
    x1 = min(BW - 1, x1)
    if x1 < x0:
        return
    if a >= 1.0:
        i = (y * BW + x0) * 3
        buf[i:(y * BW + x1 + 1) * 3] = bytes((r, g, b)) * (x1 - x0 + 1)
    else:
        ia = 1.0 - a
        for x in range(x0, x1 + 1):
            i = (y * BW + x) * 3
            buf[i] = int(buf[i] * ia + r * a)
            buf[i + 1] = int(buf[i + 1] * ia + g * a)
            buf[i + 2] = int(buf[i + 2] * ia + b * a)


def _S(v):
    return int(round(v * SS))


def fill_rect(x0, y0, x1, y1, color, a=1.0):
    r, g, b = color
    for y in range(_S(y0), _S(y1) + 1):
        _span(y, _S(x0), _S(x1), r, g, b, a)


def circle(cx, cy, rad, color, a=1.0):
    ellipse(cx, cy, rad, rad, color, a)


def ellipse(cx, cy, rx, ry, color, a=1.0):
    r, g, b = color
    cx, cy, rx, ry = _S(cx), _S(cy), _S(rx), _S(ry)
    if rx <= 0 or ry <= 0:
        return
    for y in range(cy - ry, cy + ry + 1):
        dy = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        _span(y, int(cx - dx), int(cx + dx), r, g, b, a)


def rrect(x0, y0, x1, y1, rad, color, a=1.0):
    fill_rect(x0 + rad, y0, x1 - rad, y1, color, a)
    fill_rect(x0, y0 + rad, x1, y1 - rad, color, a)
    circle(x0 + rad, y0 + rad, rad, color, a)
    circle(x1 - rad, y0 + rad, rad, color, a)
    circle(x0 + rad, y1 - rad, rad, color, a)
    circle(x1 - rad, y1 - rad, rad, color, a)


def poly(points, color, a=1.0):
    """Scanline polygon fill. points: list of (x, y) in 1024-space."""
    r, g, b = color
    pts = [(_S(x), _S(y)) for x, y in points]
    if len(pts) < 3:
        return
    ymin = min(y for _, y in pts)
    ymax = max(y for _, y in pts)
    n = len(pts)
    for y in range(ymin, ymax + 1):
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), r, g, b, a)


def thick_line(x0, y0, x1, y1, w, color, a=1.0):
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, color, a)


def arc(cx, cy, rad, a0, a1, color, w, a=1.0):
    n = int(abs(a1 - a0) * rad) + 4
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        circle(cx + rad * math.cos(t), cy + rad * math.sin(t), w / 2, color, a)


def heart(cx, cy, s, color, a=1.0):
    circle(cx - 0.34 * s, cy - 0.18 * s, 0.36 * s, color, a)
    circle(cx + 0.34 * s, cy - 0.18 * s, 0.36 * s, color, a)
    poly([(cx - 0.68 * s, cy - 0.05 * s), (cx + 0.68 * s, cy - 0.05 * s),
          (cx, cy + 0.78 * s)], color, a)


def star4(cx, cy, r, color, a=1.0):
    k = 0.26 * r
    poly([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
          (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)],
         color, a)


def png_bytes(rgb, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def downsample():
    out = bytearray(W * W * 3)
    for y in range(W):
        sy = y * 2
        for x in range(W):
            sx = x * 2
            i0 = (sy * BW + sx) * 3
            i1 = i0 + 3
            i2 = ((sy + 1) * BW + sx) * 3
            i3 = i2 + 3
            o = (y * W + x) * 3
            out[o] = (buf[i0] + buf[i1] + buf[i2] + buf[i3]) // 4
            out[o + 1] = (buf[i0 + 1] + buf[i1 + 1] + buf[i2 + 1] + buf[i3 + 1]) // 4
            out[o + 2] = (buf[i0 + 2] + buf[i1 + 2] + buf[i2 + 2] + buf[i3 + 2]) // 4
    return out


# ---- palette ----
CREAM = (255, 253, 247)
CREAM_EDGE = (234, 201, 160)
MINT = (143, 216, 200)
MINT_DARK = (95, 179, 162)
MINT_SHOE = (62, 142, 126)
CORAL = (255, 122, 89)
INK = (38, 35, 46)
COFFEE = (107, 66, 38)
COFFEE_LT = (139, 90, 43)
SUNNY = (255, 197, 61)
BLUSH = (255, 150, 150)
TEAL_BAND = (87, 184, 165)


def background():
    # Warm cafe gradient: honey cream at the top to soft peach at the bottom.
    top = (255, 232, 199)
    mid = (255, 217, 172)
    bot = (246, 190, 143)
    for y in range(BW):
        t = y / BW
        if t < 0.55:
            f = t / 0.55
            c = tuple(int(top[i] + (mid[i] - top[i]) * f) for i in range(3))
        else:
            f = (t - 0.55) / 0.45
            c = tuple(int(mid[i] + (bot[i] - mid[i]) * f) for i in range(3))
        _span(y, 0, BW - 1, c[0], c[1], c[2], 1.0)
    # Soft bokeh dots, low alpha, keep the centre clear for the subject.
    for (x, y, r, a) in [(140, 150, 46, 0.14), (880, 130, 60, 0.12),
                         (920, 830, 52, 0.12), (110, 830, 40, 0.14),
                         (830, 250, 26, 0.16), (180, 300, 22, 0.16),
                         (940, 520, 30, 0.10), (80, 540, 26, 0.12)]:
        circle(x, y, r, (255, 246, 224), a)
    # Wooden counter along the bottom.
    fill_rect(0, 850, 1024, 1024, (238, 170, 116))
    fill_rect(0, 850, 1024, 856, (250, 196, 144))
    fill_rect(0, 872, 1024, 876, (224, 152, 100), 0.6)
    # Soft shadow under the robot.
    ellipse(512, 872, 215, 30, (120, 70, 30), 0.20)
    ellipse(512, 872, 175, 22, (120, 70, 30), 0.18)


def coffee_bean(x, y, s):
    ellipse(x, y, 17 * s, 12 * s, COFFEE, 1.0)
    thick_line(x - 11 * s, y, x + 11 * s, y, 3, (60, 35, 18), 1.0)


def draw_robot():
    # ---- antenna (behind head) ----
    circle(512, 196, 46, SUNNY, 0.25)
    thick_line(512, 296, 512, 214, 12, MINT_DARK, 1.0)
    circle(512, 200, 30, SUNNY, 1.0)
    circle(522, 190, 9, (255, 240, 180), 1.0)
    # ---- side ear bolts ----
    circle(322, 425, 26, MINT, 1.0)
    circle(322, 425, 12, MINT_DARK, 1.0)
    circle(702, 425, 26, MINT, 1.0)
    circle(702, 425, 12, MINT_DARK, 1.0)
    # ---- head ----
    rrect(320, 280, 704, 570, 80, CREAM_EDGE, 1.0)
    rrect(328, 288, 696, 562, 74, CREAM, 1.0)
    # ---- body ----
    rrect(384, 548, 640, 792, 62, MINT_DARK, 1.0)
    rrect(390, 554, 634, 786, 56, MINT, 1.0)
    # belly panel
    ellipse(512, 692, 92, 82, (201, 242, 232), 1.0)
    heart(512, 668, 34, CORAL, 1.0)
    circle(512, 742, 7, MINT_DARK, 1.0)
    circle(488, 742, 7, MINT_DARK, 1.0)
    circle(536, 742, 7, MINT_DARK, 1.0)
    # ---- feet ----
    rrect(414, 782, 490, 838, 18, MINT_SHOE, 1.0)
    rrect(534, 782, 610, 838, 18, MINT_SHOE, 1.0)
    # ---- face ----
    # big glossy eyes
    ellipse(448, 428, 30, 42, INK, 1.0)
    ellipse(576, 428, 30, 42, INK, 1.0)
    circle(458, 412, 10, (255, 255, 255), 1.0)
    circle(586, 412, 10, (255, 255, 255), 1.0)
    circle(438, 444, 5, (255, 255, 255), 1.0)
    circle(566, 444, 5, (255, 255, 255), 1.0)
    # happy raised brows
    arc(448, 372, 26, math.pi * 1.15, math.pi * 1.85, INK, 7, 1.0)
    arc(576, 372, 26, math.pi * 1.15, math.pi * 1.85, INK, 7, 1.0)
    # blush cheeks
    ellipse(402, 500, 30, 17, BLUSH, 0.55)
    ellipse(622, 500, 30, 17, BLUSH, 0.55)
    # open smile with a little tongue, lifted clear of the scarf below
    ellipse(512, 499, 13, 9, (255, 140, 140), 1.0)
    arc(512, 477, 34, math.pi * 0.15, math.pi * 0.85, INK, 7, 1.0)
    # ---- scarf ----
    rrect(378, 536, 646, 592, 24, CORAL, 1.0)
    circle(606, 592, 24, CORAL, 1.0)
    poly([(592, 600), (622, 600), (630, 668), (600, 668)], CORAL, 1.0)
    poly([(566, 602), (592, 602), (586, 656), (562, 656)], (255, 143, 112), 1.0)
    # ---- arms reaching forward to the cup ----
    thick_line(404, 622, 452, 692, 36, MINT_DARK, 1.0)
    thick_line(620, 622, 572, 692, 36, MINT_DARK, 1.0)
    thick_line(404, 622, 452, 692, 28, MINT, 1.0)
    thick_line(620, 622, 572, 692, 28, MINT, 1.0)
    # ---- coffee cup, held up front and centre ----
    # handle (right side): pushed out past the gripping hand so it reads
    arc(588, 700, 36, -math.pi * 0.45, math.pi * 0.45, CREAM_EDGE, 17, 1.0)
    arc(588, 700, 36, -math.pi * 0.45, math.pi * 0.45, CREAM, 10, 1.0)
    # cup body
    poly([(452, 648), (572, 648), (560, 772), (464, 772)], CREAM_EDGE, 1.0)
    poly([(458, 652), (566, 652), (556, 766), (468, 766)], CREAM, 1.0)
    # glossy highlight stripe down the cup's left side
    poly([(468, 660), (480, 660), (474, 758), (466, 758)], (255, 255, 255), 0.35)
    # teal band with a heart
    poly([(456, 694), (568, 694), (564, 728), (460, 728)], TEAL_BAND, 1.0)
    heart(512, 711, 15, CREAM, 1.0)
    # coffee surface
    ellipse(512, 650, 52, 13, COFFEE, 1.0)
    ellipse(512, 650, 40, 9, COFFEE_LT, 1.0)
    # little mitt hands gripping the cup sides
    circle(452, 700, 27, CREAM, 1.0)
    circle(452, 700, 27, CREAM_EDGE, 0.0)  # no-op keeps shape order clear
    circle(572, 700, 27, CREAM, 1.0)
    # ---- steam: two wavy wisps + a floating heart ----
    for k, x0 in enumerate((492, 530)):
        for i in range(26):
            t = i / 25
            y = 640 - t * 42
            x = x0 + math.sin(t * math.pi * 2 + k * 1.6) * 7
            circle(x, y, 6, (255, 255, 255), 0.55)
    heart(512, 528, 22, (255, 122, 140), 0.85)
    heart(566, 566, 13, (255, 122, 140), 0.7)


def decorations():
    # floating hearts and sparkles around the subject
    heart(252, 430, 20, (255, 122, 140), 0.75)
    heart(782, 452, 16, (255, 122, 140), 0.7)
    heart(742, 700, 13, (255, 150, 150), 0.65)
    star4(296, 300, 22, SUNNY, 0.9)
    star4(736, 312, 18, SUNNY, 0.9)
    star4(762, 620, 15, SUNNY, 0.85)
    star4(268, 640, 16, SUNNY, 0.85)
    star4(660, 250, 12, (255, 255, 255), 0.9)
    coffee_bean(322, 918, 1.0)
    coffee_bean(712, 928, 0.85)
    coffee_bean(668, 900, 0.6)


def main():
    background()
    draw_robot()
    decorations()
    rgb = downsample()
    data = png_bytes(rgb, W, W)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        outdir = "output"
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    print(f"wrote {path} {len(data)} bytes 1024x1024")


if __name__ == "__main__":
    main()
