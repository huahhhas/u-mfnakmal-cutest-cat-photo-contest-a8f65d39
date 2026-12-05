#!/usr/bin/env python3
"""Cutest Cat Photo Contest - procedural cute kitten portrait.
Pure stdlib only. Deterministic: fixed geometry, no randomness, no time.
Writes /output/entry.png, 1024x1024, <= 1 MiB.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024

# --- palette ---
BG_TOP = (255, 233, 214)
BG_BOT = (255, 203, 164)
BLOB1 = (255, 219, 190)
BLOB2 = (255, 226, 178)
SHADOW = (238, 178, 138)
FUR = (247, 189, 128)        # light ginger
FUR_DARK = (231, 148, 84)    # ginger stripes / patches
FUR_LIGHT = (255, 238, 210)  # cream muzzle / chest
EAR_INNER = (255, 172, 182)
NOSE = (238, 118, 138)
NOSE_DARK = (210, 90, 110)
BLUSH = (255, 178, 168)
IRIS = (72, 158, 108)        # green eyes
PUPIL = (28, 22, 22)
HIGHLIGHT = (255, 255, 255)
OUTLINE = (96, 62, 38)
WHISKER = (150, 108, 82)

# canvas: list of bytearray rows, 3 bytes per pixel
rows = []


def _lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def init_background():
    for y in range(H):
        t = y / (H - 1)
        c = (_lerp(BG_TOP[0], BG_BOT[0], t),
             _lerp(BG_TOP[1], BG_BOT[1], t),
             _lerp(BG_TOP[2], BG_BOT[2], t))
        rows.append(bytearray(bytes(c) * W))


def set_px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        r = rows[y]
        i = x * 3
        r[i] = color[0]
        r[i + 1] = color[1]
        r[i + 2] = color[2]


def fill_ellipse(cx, cy, rx, ry, color):
    if rx <= 0 or ry <= 0:
        return
    pat = bytes(color)
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        v = 1.0 - dy * dy
        if v < 0:
            continue
        dx = rx * math.sqrt(v)
        x0 = max(0, int(math.ceil(cx - dx)))
        x1 = min(W - 1, int(math.floor(cx + dx)))
        if x1 < x0:
            continue
        n = x1 - x0 + 1
        rows[y][x0 * 3:(x1 + 1) * 3] = pat * n


def fill_circle(cx, cy, r, color):
    fill_ellipse(cx, cy, r, r, color)


def fill_triangle(p1, p2, p3, color):
    pts = sorted([p1, p2, p3], key=lambda p: p[1])
    (x1, y1), (x2, y2), (x3, y3) = pts
    pat = bytes(color)
    # scanline interpolation
    def interp(xa, ya, xb, yb, y):
        if yb == ya:
            return xa
        return xa + (xb - xa) * (y - ya) / (yb - ya)
    y_lo = max(0, y1)
    y_hi = min(H - 1, y3)
    for y in range(y_lo, y_hi + 1):
        if y < y2:
            xa = interp(x1, y1, x2, y2, y)
            xb = interp(x1, y1, x3, y3, y)
        else:
            xa = interp(x2, y2, x3, y3, y)
            xb = interp(x1, y1, x3, y3, y)
        x0 = max(0, int(math.ceil(min(xa, xb))))
        x1_ = min(W - 1, int(math.floor(max(xa, xb))))
        if x1_ < x0:
            continue
        rows[y][x0 * 3:(x1_ + 1) * 3] = pat * (x1_ - x0 + 1)


def draw_line(x0, y0, x1, y1, color, width=2):
    dx = x1 - x0
    dy = y1 - y0
    steps = max(abs(dx), abs(dy), 1)
    half = width // 2
    for i in range(steps + 1):
        x = int(round(x0 + dx * i / steps))
        y = int(round(y0 + dy * i / steps))
        for ox in range(-half, half + 1):
            for oy in range(-half, half + 1):
                set_px(x + ox, y + oy, color)


def draw_arc(cx, cy, rx, ry, a0, a1, color, width=3):
    steps = 90
    half = width // 2
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x = int(round(cx + rx * math.cos(a)))
        y = int(round(cy + ry * math.sin(a)))
        for ox in range(-half, half + 1):
            for oy in range(-half, half + 1):
                set_px(x + ox, y + oy, color)


def draw_eye(cx, cy, r):
    # eye white / outline, iris, pupil, highlights
    fill_circle(cx, cy, r + 6, OUTLINE)
    fill_circle(cx, cy, r, (255, 252, 244))
    fill_circle(cx, cy, int(r * 0.82), IRIS)
    # iris shading: darker lower half crescent
    fill_ellipse(cx, cy + int(r * 0.28), int(r * 0.62), int(r * 0.42),
                 (52, 128, 86))
    fill_ellipse(cx, cy, int(r * 0.34), int(r * 0.72), PUPIL)
    fill_circle(cx - int(r * 0.32), cy - int(r * 0.34), int(r * 0.26), HIGHLIGHT)
    fill_circle(cx + int(r * 0.28), cy + int(r * 0.30), int(r * 0.10), HIGHLIGHT)


def main():
    init_background()

    # soft background blobs (very pale, uncluttered)
    fill_circle(150, 150, 105, BLOB1)
    fill_circle(880, 130, 85, BLOB2)
    fill_circle(920, 830, 115, BLOB1)
    fill_circle(90, 850, 90, BLOB2)
    # soft sun glow top centre
    fill_circle(512, 90, 70, (255, 240, 205))

    # ground shadow
    fill_ellipse(512, 985, 330, 42, SHADOW)

    # tail curling up on the right: smooth tapering tube via dense circles
    tail_pts = [(820, 920), (860, 860), (880, 780), (872, 700), (840, 640)]
    tail_r = [58, 52, 46, 40, 34]
    for i in range(len(tail_pts) - 1):
        (x0, y0), (x1, y1) = tail_pts[i], tail_pts[i + 1]
        r0, r1 = tail_r[i], tail_r[i + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(seg / 12))
        for s in range(steps + 1):
            t = s / steps
            fill_circle(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                        int(r0 + (r1 - r0) * t), FUR)
    fill_circle(840, 640, 34, FUR)
    # tail stripes
    fill_ellipse(868, 800, 42, 14, FUR_DARK)
    fill_ellipse(862, 720, 38, 12, FUR_DARK)

    # body
    fill_ellipse(512, 905, 335, 215, FUR)
    # body stripes (soft ginger)
    fill_ellipse(300, 850, 60, 18, FUR_DARK)
    fill_ellipse(724, 850, 60, 18, FUR_DARK)
    fill_ellipse(320, 930, 55, 15, FUR_DARK)
    fill_ellipse(704, 930, 55, 15, FUR_DARK)
    # cream chest
    fill_ellipse(512, 880, 205, 165, FUR_LIGHT)
    fill_ellipse(512, 900, 150, 120, (255, 246, 226))

    # ---- ears (behind head), slight head tilt: left ear a touch lower ----
    # left ear
    fill_triangle((288, 330), (368, 168), (478, 322), FUR)
    fill_triangle((322, 308), (372, 212), (442, 300), EAR_INNER)
    # right ear
    fill_triangle((736, 312), (656, 152), (546, 306), FUR)
    fill_triangle((702, 292), (652, 196), (582, 284), EAR_INNER)
    # ear edge shading
    draw_line(288, 330, 368, 168, FUR_DARK, 3)
    draw_line(736, 312, 656, 152, FUR_DARK, 3)

    # ---- head ----
    fill_ellipse(512, 470, 272, 252, FUR)
    # forehead tabby stripes (short, directly on the fur)
    fill_ellipse(452, 272, 13, 36, FUR_DARK)
    fill_ellipse(512, 262, 13, 40, FUR_DARK)
    fill_ellipse(572, 272, 13, 36, FUR_DARK)
    # cheek fur tufts at sides of head
    fill_triangle((250, 470), (292, 440), (288, 510), FUR)
    fill_triangle((774, 452), (732, 424), (736, 494), FUR)

    # cream muzzle / face patch
    fill_ellipse(512, 545, 158, 96, FUR_LIGHT)
    fill_ellipse(512, 565, 120, 70, (255, 246, 226))

    # blush
    fill_ellipse(352, 545, 52, 28, BLUSH)
    fill_ellipse(672, 530, 52, 28, BLUSH)

    # ---- eyes: big, round, slight tilt (left a touch higher) ----
    draw_eye(405, 438, 62)
    draw_eye(619, 452, 62)
    # eyelashes / upper lids
    draw_arc(405, 438, 70, 66, math.pi * 1.05, math.pi * 1.95, OUTLINE, 4)
    draw_arc(619, 452, 70, 66, math.pi * 1.05, math.pi * 1.95, OUTLINE, 4)
    # tiny lashes
    draw_line(348, 392, 330, 372, OUTLINE, 3)
    draw_line(676, 406, 694, 386, OUTLINE, 3)

    # ---- nose ----
    fill_triangle((482, 532), (542, 532), (512, 568), NOSE)
    fill_triangle((498, 540), (526, 540), (512, 560), NOSE_DARK)
    # mouth: two small arcs below nose
    draw_arc(488, 572, 26, 18, 0.15, math.pi - 0.15, OUTLINE, 4)
    draw_arc(536, 572, 26, 18, 0.15, math.pi - 0.15, OUTLINE, 4)
    # chin dot
    fill_circle(512, 606, 5, OUTLINE)

    # ---- whiskers ----
    for (sx, sy, ex, ey) in [
        (372, 528, 196, 492), (374, 552, 200, 552), (376, 576, 210, 612),
        (652, 522, 828, 486), (650, 546, 824, 546), (648, 570, 814, 606),
    ]:
        draw_line(sx, sy, ex, ey, WHISKER, 2)
    # whisker dots
    for (dx_, dy_) in [(390, 530), (392, 556), (634, 524), (632, 550)]:
        fill_circle(dx_, dy_, 3, (120, 85, 60))

    # ---- paws at bottom ----
    fill_ellipse(398, 978, 92, 56, FUR_LIGHT)
    fill_ellipse(626, 978, 92, 56, FUR_LIGHT)
    # toe lines
    draw_line(378, 950, 378, 1000, (200, 150, 110), 3)
    draw_line(418, 950, 418, 1000, (200, 150, 110), 3)
    draw_line(606, 950, 606, 1000, (200, 150, 110), 3)
    draw_line(646, 950, 646, 1000, (200, 150, 110), 3)

    # ---- PNG encode (filter 0, zlib level 9, no timestamps) ----
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(rows[y])
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")

    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
