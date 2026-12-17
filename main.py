#!/usr/bin/env python3
"""A friendly kitchen robot proudly holding a hilariously lopsided loaf.

Pure standard library. Deterministic. Draws a 1024x1024 PNG procedurally
with signed-distance shapes and anti-aliased edges.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
OUT = os.environ.get("OUTPUT_DIR", "/output")

# Palette
INK = (74, 44, 32)          # warm brown outline
WALL_TOP = (250, 214, 170)
WALL_BOT = (244, 172, 122)
ARCH = (255, 238, 205)
ARCH_EDGE = (232, 164, 110)
COUNTER = (146, 84, 52)
COUNTER_TOP = (178, 112, 70)
MINT = (126, 205, 190)
MINT_DARK = (74, 160, 150)
MINT_LIGHT = (178, 232, 218)
CREAM = (255, 246, 226)
TEAL = (43, 133, 140)
TEAL_DARK = (30, 102, 112)
PINK = (250, 150, 140)
EYE = (46, 34, 40)
GOLD_LIGHT = (246, 190, 96)
GOLD = (222, 144, 58)
GOLD_DARK = (176, 96, 38)
FLOUR = (255, 252, 244)
STEEL = (150, 164, 172)
STEEL_DARK = (104, 122, 132)
RED = (226, 92, 78)

canvas = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def blend(x, y, color, alpha):
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        canvas[i], canvas[i + 1], canvas[i + 2] = color
    else:
        inv = 1.0 - alpha
        canvas[i] = int(canvas[i] * inv + color[0] * alpha)
        canvas[i + 1] = int(canvas[i + 1] * inv + color[1] * alpha)
        canvas[i + 2] = int(canvas[i + 2] * inv + color[2] * alpha)


def paint(bbox, dist_fn, color, alpha=1.0):
    """Fill where signed distance < 0, with a 1px anti-aliased edge.

    color may be an RGB tuple or a callable(x, y) -> RGB tuple.
    """
    x0, y0, x1, y1 = bbox
    x0 = max(0, int(math.floor(x0)))
    y0 = max(0, int(math.floor(y0)))
    x1 = min(W - 1, int(math.ceil(x1)))
    y1 = min(H - 1, int(math.ceil(y1)))
    callable_color = callable(color)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = dist_fn(x + 0.5, y + 0.5)
            a = clamp(0.5 - d) * alpha
            if a > 0.0:
                blend(x, y, color(x, y) if callable_color else color, a)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    def d(x, y):
        nx = (x - cx) / rx
        ny = (y - cy) / ry
        return (math.sqrt(nx * nx + ny * ny) - 1.0) * min(rx, ry)
    paint((cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2), d, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def rrect(cx, cy, hw, hh, rad, color, alpha=1.0):
    def d(x, y):
        qx = abs(x - cx) - (hw - rad)
        qy = abs(y - cy) - (hh - rad)
        ax = max(qx, 0.0)
        ay = max(qy, 0.0)
        return math.sqrt(ax * ax + ay * ay) + min(max(qx, qy), 0.0) - rad
    paint((cx - hw - 2, cy - hh - 2, cx + hw + 2, cy + hh + 2), d, color, alpha)


def capsule(xa, ya, xb, yb, r, color, alpha=1.0):
    dx, dy = xb - xa, yb - ya
    length2 = dx * dx + dy * dy

    def d(x, y):
        t = 0.0 if length2 == 0 else clamp(((x - xa) * dx + (y - ya) * dy) / length2)
        px, py = xa + dx * t, ya + dy * t
        return math.hypot(x - px, y - py) - r
    paint((min(xa, xb) - r - 2, min(ya, yb) - r - 2,
           max(xa, xb) + r + 2, max(ya, yb) + r + 2), d, color, alpha)


def polyline(points, r, color, alpha=1.0):
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        capsule(xa, ya, xb, yb, r, color, alpha)


def smooth_closed(points, samples_per=6):
    """Catmull-Rom smoothing of a closed polygon."""
    out = []
    n = len(points)
    for i in range(n):
        p0, p1, p2, p3 = (points[(i - 1) % n], points[i],
                          points[(i + 1) % n], points[(i + 2) % n])
        for s in range(samples_per):
            t = s / samples_per
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return out


def polygon(points, color, alpha=1.0, stroke=None, stroke_r=5.0):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    segs = list(zip(points, points[1:] + points[:1]))

    def d(x, y):
        best = 1e18
        inside = False
        for (xa, ya), (xb, yb) in segs:
            dx, dy = xb - xa, yb - ya
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0 else clamp(((x - xa) * dx + (y - ya) * dy) / l2)
            px, py = xa + dx * t, ya + dy * t
            dd = (x - px) * (x - px) + (y - py) * (y - py)
            if dd < best:
                best = dd
            if (ya > y) != (yb > y):
                if x < (xb - xa) * (y - ya) / (yb - ya) + xa:
                    inside = not inside
        dist = math.sqrt(best)
        return -dist if inside else dist

    pad = stroke_r + 2 if stroke else 2
    paint((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad),
          d, color, alpha)
    if stroke:
        paint((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad),
              lambda x, y: abs(d(x, y)) - stroke_r, stroke, alpha)


def soft_ellipse(cx, cy, rx, ry, color, alpha):
    """Blurred ellipse for shadows and glows."""
    def d(x, y):
        nx = (x - cx) / rx
        ny = (y - cy) / ry
        return math.sqrt(nx * nx + ny * ny)
    x0, x1 = int(cx - rx), int(cx + rx)
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(max(0, y0), min(H, y1 + 1)):
        for x in range(max(0, x0), min(W, x1 + 1)):
            r = d(x + 0.5, y + 0.5)
            if r < 1.0:
                blend(x, y, color, alpha * (1.0 - r * r))


def flour_blob(cx, cy, scale, alpha=0.95):
    """A small cluster of white puffs: flour dusting."""
    for dx, dy, r in ((0, 0, 26), (-24, 8, 18), (24, 6, 20), (2, -16, 17),
                      (-12, -10, 14), (16, -12, 13)):
        circle(cx + dx * scale, cy + dy * scale, r * scale, FLOUR, alpha)


def steam_curl(cx, cy, height, sway, alpha=0.55):
    pts = []
    for i in range(25):
        t = i / 24.0
        pts.append((cx + math.sin(t * math.pi * 1.6) * sway * t,
                    cy - height * t))
    polyline(pts, 7, (255, 250, 238), alpha)


def draw():
    rng = random.Random(20261217)

    # --- Background: warm kitchen wall ---
    for y in range(H):
        t = y / (H - 1)
        c = lerp(WALL_TOP, WALL_BOT, t)
        row = bytes(c) * W
        canvas[y * W * 3:(y + 1) * W * 3] = row

    # Big cream arch behind the robot (spotlight shape, keeps it uncluttered)
    rrect(512, 500, 392, 470, 392, ARCH_EDGE)
    rrect(512, 500, 372, 450, 372, ARCH)
    soft_ellipse(512, 430, 360, 360, (255, 255, 240), 0.35)

    # Two small pendant lamps
    for lx in (128, 896):
        capsule(lx, 0, lx, 96, 5, INK)
        polygon([(lx - 52, 150), (lx + 52, 150), (lx + 26, 92), (lx - 26, 92)],
                RED, stroke=INK, stroke_r=4)
        circle(lx, 158, 17, (255, 226, 140))
        soft_ellipse(lx, 175, 90, 70, (255, 220, 150), 0.30)

    # Little shelf with jars, upper left inside the arch
    rrect(196, 300, 80, 10, 8, COUNTER)
    for jx, jh, jc in ((152, 58, (240, 200, 120)), (198, 76, (200, 226, 210)),
                       (240, 50, (246, 178, 150))):
        rrect(jx, 292 - jh / 2, 24, jh / 2, 10, jc)
        rrect(jx, 292 - jh - 4, 26, 8, 6, COUNTER)

    # Hanging whisk / spoon silhouettes, upper right (simple, readable)
    capsule(806, 238, 806, 300, 7, STEEL_DARK)
    ellipse(806, 336, 26, 40, STEEL)
    ellipse(806, 336, 15, 30, ARCH)
    capsule(862, 238, 862, 306, 7, COUNTER)
    ellipse(862, 338, 24, 34, (196, 128, 80))

    # --- Robot body (behind the counter) ---
    # Torso
    rrect(512, 700, 178, 168, 70, INK)
    rrect(512, 700, 166, 156, 62, TEAL)
    ellipse(512, 640, 150, 90, TEAL_DARK, 0.35)
    # Apron
    apron = smooth_closed([(420, 600), (604, 600), (648, 830), (376, 830)], 5)
    polygon(apron, CREAM, stroke=INK, stroke_r=5)
    capsule(452, 600, 470, 548, 13, CREAM)   # apron straps
    capsule(572, 600, 554, 548, 13, CREAM)
    capsule(452, 600, 470, 548, 13, INK, 0.0)  # no-op keeps order obvious
    # Apron pocket with a tiny heart
    rrect(512, 768, 58, 40, 14, (255, 238, 205))
    rrect(512, 768, 58, 40, 14, INK, 0.0)
    circle(496, 756, 15, RED)
    circle(528, 756, 15, RED)
    polygon([(482, 762), (542, 762), (512, 800)], RED)
    # Chest buttons above apron
    circle(512, 580, 11, (255, 214, 110))
    circle(512, 580, 11, INK, 0.0)

    # Neck
    rrect(512, 548, 52, 34, 14, STEEL_DARK)
    for nx in (484, 512, 540):
        capsule(nx, 526, nx, 570, 5, STEEL)

    # --- Arms reaching forward to the tray ---
    # Left arm (viewer left): shoulder to tray edge
    polyline([(368, 636), (272, 714), (256, 792)], 34, INK)
    polyline([(368, 636), (272, 714), (256, 792)], 25, MINT)
    # Right arm
    polyline([(656, 636), (752, 710), (768, 792)], 34, INK)
    polyline([(656, 636), (752, 710), (768, 792)], 25, MINT)
    # Elbow joints
    circle(272, 714, 30, MINT_DARK)
    circle(752, 710, 30, MINT_DARK)
    circle(272, 714, 13, STEEL)
    circle(752, 710, 13, STEEL)

    # --- Head ---
    # Ears / side dials
    for ex in (296, 728):
        circle(ex, 392, 52, INK)
        circle(ex, 392, 43, RED)
        circle(ex, 392, 24, (255, 196, 120))
        circle(ex, 392, 10, INK)
    # Antenna with a glowing bulb
    capsule(512, 196, 512, 128, 9, STEEL_DARK)
    soft_ellipse(512, 108, 62, 62, (255, 226, 140), 0.45)
    circle(512, 108, 30, INK)
    circle(512, 108, 23, (255, 214, 110))
    circle(503, 99, 8, (255, 246, 200))
    # Head shell
    rrect(512, 384, 216, 196, 96, INK)
    rrect(512, 384, 204, 184, 88, MINT)
    ellipse(430, 262, 130, 62, MINT_LIGHT, 0.55)   # top sheen
    # Face plate
    rrect(512, 404, 168, 142, 76, INK)
    rrect(512, 404, 157, 131, 68, CREAM)

    # Brows: raised, earnest
    polyline([(372, 336), (414, 318), (454, 332)], 9, INK)
    polyline([(570, 332), (610, 318), (652, 336)], 9, INK)
    # Big shiny eyes, glancing proudly down at the loaf
    for ex in (414, 610):
        ellipse(ex, 392, 42, 54, EYE)
        circle(ex + 15, 416, 11, (255, 255, 255))   # pupil glint low = looking down
        circle(ex - 13, 368, 10, (255, 255, 255))
        circle(ex + 20, 376, 5, (255, 255, 255))
    # Rosy cheeks
    ellipse(366, 458, 40, 24, PINK, 0.75)
    ellipse(658, 458, 40, 24, PINK, 0.75)
    # Tiny nose
    ellipse(512, 438, 15, 11, (240, 170, 110))
    # Open proud smile
    mouth = smooth_closed([(462, 462), (562, 462), (548, 516), (512, 530),
                           (476, 516)], 5)
    polygon(mouth, (122, 52, 48), stroke=INK, stroke_r=4)
    ellipse(512, 516, 30, 14, (240, 120, 120))      # tongue

    # Flour dusted all over the robot: head, cheek, nose, apron, arms
    flour_blob(640, 240, 0.75)
    flour_blob(700, 300, 0.55, 0.9)
    flour_blob(352, 470, 0.62, 0.9)
    circle(512, 430, 13, FLOUR, 0.95)               # flour on the nose
    flour_blob(452, 690, 0.95, 0.9)
    flour_blob(596, 726, 0.7, 0.85)
    flour_blob(300, 740, 0.6, 0.9)
    flour_blob(736, 736, 0.6, 0.9)
    for _ in range(90):                              # stray flour specks
        sx = rng.uniform(300, 724)
        sy = rng.uniform(210, 800)
        circle(sx, sy, rng.uniform(2, 5), FLOUR, rng.uniform(0.35, 0.8))

    # Tilted chef hat, slipping a little (drawn after flour so it sits on top)
    hat_band = smooth_closed([(330, 262), (452, 222), (470, 272), (348, 312)], 4)
    polygon(hat_band, FLOUR, stroke=INK, stroke_r=5)
    for hx, hy, hr in ((356, 232, 44), (410, 202, 54), (462, 226, 42),
                       (388, 238, 40), (440, 240, 38)):
        circle(hx, hy, hr, INK)
    for hx, hy, hr in ((356, 232, 37), (410, 202, 47), (462, 226, 35),
                       (388, 238, 33), (440, 240, 31)):
        circle(hx, hy, hr, FLOUR)
    flour_blob(410, 196, 0.6, 0.9)

    # --- Counter ---
    rrect(512, 940, 560, 110, 30, COUNTER)
    rrect(512, 852, 560, 26, 20, COUNTER_TOP)
    for px in (150, 360, 570, 780):                  # counter front panels
        rrect(px + 60, 950, 78, 52, 16, (128, 72, 44))
    # Flour spill on the counter
    ellipse(196, 848, 90, 16, FLOUR, 0.9)
    ellipse(836, 848, 76, 14, FLOUR, 0.85)
    for _ in range(40):
        circle(rng.uniform(90, 934), rng.uniform(836, 862),
               rng.uniform(2, 4.5), FLOUR, rng.uniform(0.4, 0.85))

    # Rolling pin resting on the counter, left
    capsule(96, 814, 216, 814, 24, INK)
    capsule(96, 814, 216, 814, 17, (232, 190, 140))
    capsule(62, 814, 98, 814, 10, COUNTER)
    capsule(214, 814, 248, 814, 10, COUNTER)
    flour_blob(156, 802, 0.55, 0.9)

    # --- Tray and the hilariously lopsided loaf ---
    soft_ellipse(512, 852, 300, 34, (90, 48, 28), 0.35)
    ellipse(512, 838, 306, 42, INK)
    ellipse(512, 832, 296, 38, STEEL)
    ellipse(512, 826, 262, 28, (196, 210, 216))

    # Loaf silhouette: tall proud dome on the left, right side sagging and
    # drooping down over the tray edge like it is melting.
    loaf_pts = [
        (306, 816), (292, 748), (322, 676), (388, 622), (468, 598),
        (544, 606), (612, 642), (668, 700), (712, 772), (738, 838),
        (700, 872), (632, 850), (578, 830), (492, 836), (402, 834),
        (340, 832),
    ]
    loaf = smooth_closed(loaf_pts, 6)

    def loaf_color(x, y):
        t = clamp((y - 590) / 290.0)
        c = lerp(GOLD_LIGHT, GOLD_DARK, t * t * 0.9)
        # Warm highlight on the proud dome
        d = math.hypot(x - 440, y - 660)
        if d < 190:
            c = lerp((255, 222, 150), c, clamp(d / 190.0))
        return c

    polygon(loaf, loaf_color, stroke=INK, stroke_r=6)

    # Sag fold lines on the drooping right side
    polyline([(648, 688), (690, 762), (698, 828)], 6, GOLD_DARK, 0.55)
    polyline([(604, 652), (644, 732), (650, 806)], 6, GOLD_DARK, 0.45)
    # A drip of dough hanging off the droop
    flap = smooth_closed([(664, 790), (730, 812), (744, 884), (706, 916),
                          (668, 884), (652, 832)], 5)
    polygon(flap, lerp(GOLD, GOLD_DARK, 0.35), stroke=INK, stroke_r=5)
    polyline([(676, 820), (700, 866), (702, 898)], 5, GOLD_DARK, 0.6)

    # Flour dusting on top of the loaf
    flour_blob(430, 622, 1.05, 0.9)
    flour_blob(520, 630, 0.8, 0.85)
    flour_blob(356, 662, 0.65, 0.85)
    flour_blob(604, 664, 0.55, 0.8)

    # Sourdough score slashes (pale cuts opening on the dome)
    for (xa, ya, xb, yb) in ((386, 688, 452, 656), (420, 732, 492, 698),
                             (462, 772, 530, 740)):
        capsule(xa, ya, xb, yb, 11, (255, 238, 196))
        capsule(xa, ya, xb, yb, 5, (255, 250, 232))

    # Hands gripping the tray edges (drawn over tray, under nothing else)
    for hx in (252, 772):
        circle(hx, 812, 40, INK)
        circle(hx, 812, 32, MINT)
        for fx in (-16, 0, 16):                      # stubby fingers
            capsule(hx + fx, 794, hx + fx, 824, 9, MINT)
        for fx in (-8, 8):                           # finger grooves
            capsule(hx + fx, 796, hx + fx, 822, 3, MINT_DARK)
        flour_blob(hx, 786, 0.5, 0.9)

    # Steam curls rising off the loaf
    steam_curl(348, 640, 74, 20, 0.45)
    steam_curl(676, 676, 66, 18, 0.4)

    # Floating flour dust in the warm light
    for _ in range(70):
        circle(rng.uniform(120, 904), rng.uniform(140, 820),
               rng.uniform(1.6, 4.2), (255, 252, 240), rng.uniform(0.25, 0.6))


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(canvas[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    os.makedirs(OUT, exist_ok=True)
    write_png(os.path.join(OUT, "entry.png"))


if __name__ == "__main__":
    main()
