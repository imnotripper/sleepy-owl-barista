#!/usr/bin/env python3
"""Brewed to Perfection — a sleepy owl barista's first latte art.

A tiny owl in a teal cafe apron stands on the counter at dawn, one eye
half-shut, ear tufts ruffled, carefully pouring steamed milk from a steel
pitcher into a mug nearly as big as he is. The latte heart he reveals is
hilariously crooked: one lobe huge, the other a nub, the whole heart
tipped over and sliding toward the rim. Little Z's drift from his head.

Stdlib-only rasterizer (the grading image is a bare Python: no Pillow),
rendered at 2x and downscaled to exactly 1024x1024. Writes entry.png
into $MAKEFUN_OUTPUT_DIR (default /output).
"""

import math
import os
import struct
import zlib

S = 2
W = 1024 * S

INK = (74, 48, 38)
CREAM = (255, 243, 222)
WALL = (252, 231, 199)
WALL_LOW = (246, 214, 170)
WOOD = (166, 106, 62)
WOOD_DARK = (128, 78, 44)
WOOD_LIGHT = (196, 140, 88)
TEAL = (28, 138, 140)
TEAL_DARK = (18, 104, 110)
TEAL_LIGHT = (86, 186, 182)
BROWN = (146, 96, 62)
BROWN_DARK = (110, 68, 42)
BROWN_LIGHT = (186, 138, 92)
BELLY = (255, 238, 205)
FACE = (255, 246, 224)
ORANGE = (244, 140, 44)
ORANGE_DARK = (214, 104, 26)
BLUSH = (250, 156, 138)
COFFEE = (96, 54, 32)
COFFEE_LIGHT = (140, 88, 50)
MILK = (255, 250, 238)
STEEL = (196, 206, 214)
STEEL_DARK = (140, 156, 168)
STEEL_LIGHT = (232, 240, 244)
RED = (216, 74, 66)
MUG = (232, 96, 76)
MUG_DARK = (192, 64, 52)
SKY_TOP = (255, 196, 140)
SKY_LOW = (255, 232, 190)
SUN = (255, 214, 92)
GREEN = (96, 168, 96)
GREEN_DARK = (64, 132, 72)
BOARD = (64, 74, 70)
CHALK = (238, 244, 238)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, bg):
        self.px = bytearray(bytes(bg) * (W * W))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * S), int(y1 * S)):
            self.span(y, x0 * S, x1 * S, color)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        rows = max(1, int((y1 - y0) * S))
        for i in range(rows):
            y = int(y0 * S) + i
            self.span(y, x0 * S, x1 * S, lerp(top, bottom, i / rows))

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            t = ((yy / S - cy) / ry) ** 2
            if t >= 1:
                continue
            dx = rx * math.sqrt(1 - t)
            self.span(yy, (cx - dx) * S, (cx + dx) * S, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, rx, ry, width, color):
        self.ellipse(cx, cy, rx, ry, color)
        # inner cut is painted by caller when needed; here stroke via arcs
        pts = [(cx + rx * math.cos(a), cy + ry * math.sin(a))
               for a in [i * math.pi / 90 for i in range(181)]]
        self.polyline(pts, width, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * S, xs[i + 1] * S, color)

    def capsule(self, x1, y1, x2, y2, width, color):
        r = width / 2
        minx, maxx = min(x1, x2) - r, max(x1, x2) + r
        miny, maxy = min(y1, y2) - r, max(y1, y2) + r
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1
        for yy in range(int(miny * S), int(maxy * S) + 1):
            y = yy / S
            # scan x in runs: find span where distance <= r (convex)
            lo = None
            for xx in range(int(minx * S), int(maxx * S) + 1):
                x = xx / S
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
                ddx = x - (x1 + t * dx)
                ddy = y - (y1 + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    if lo is None:
                        lo = xx
                    hi = xx
                elif lo is not None:
                    break
            if lo is not None:
                self.span(yy, lo, hi, color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                         width, color)
        for x, y in pts:
            self.circle(x, y, width / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * 40))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color)

    def bezier(self, p0, p1, p2, p3, width, color):
        pts = []
        for i in range(41):
            t = i / 40
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] +
                 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] +
                 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, width, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)


def heart_points(cx, cy, scale, rot_deg, skew=1.0, yscale=1.0):
    """Parametric heart; skew > 1 makes the left lobe much bigger."""
    pts = []
    rot = math.radians(rot_deg)
    for i in range(72):
        t = i / 72 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t) -
             2 * math.cos(3 * t) - math.cos(4 * t))
        if x < 0:
            x *= skew
        else:
            x *= (2 - skew) * 0.72
        x *= scale
        y *= -scale * yscale
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    return pts


def draw():
    c = Canvas(WALL)

    # --- cafe wall, dawn window (left), menu board (right) ---
    c.vgrad(0, 0, 1024, 800, WALL, WALL_LOW)
    # arched window: sky clipped to the arch, frame stroked on top
    def arch_pts(x0, y0, x1, y1):
        r = (x1 - x0) / 2
        pts = [(x0, y1), (x0, y0 + r)]
        for i in range(25):
            a = math.pi - i / 24 * math.pi
            pts.append(((x0 + x1) / 2 + r * math.cos(a), y0 + r - r * math.sin(a)))
        pts.append((x1, y1))
        return pts
    c.polygon(arch_pts(76, 114, 312, 452), SKY_LOW)
    for i in range(30):
        y0 = 120 + i * 6
        half = 112 if y0 > 232 else 112 * math.sqrt(max(0.0, 1 - ((232 - y0) / 118) ** 2))
        c.rect(194 - half, y0, 194 + half, y0 + 7, lerp(SKY_TOP, SKY_LOW, i / 30))
    c.circle(152, 336, 62, lerp(SUN, SKY_LOW, 0.5))
    c.circle(152, 336, 48, SUN)
    c.polygon([(76, 452), (76, 420), (150, 398), (230, 424), (312, 406),
               (312, 452)], (244, 190, 140))
    c.rect(188, 122, 202, 452, WOOD_DARK)
    c.rect(76, 280, 312, 294, WOOD_DARK)
    c.polyline(arch_pts(67, 105, 321, 461), 17, WOOD_DARK)
    c.rect(52, 452, 336, 472, WOOD_DARK)

    # menu board with chalk cup doodle (no text)
    c.rrect(756, 92, 968, 330, 18, WOOD_DARK)
    c.rrect(772, 108, 952, 314, 12, BOARD)
    c.arc(862, 196, 44, 34, 0, math.pi, 6, CHALK)
    c.polyline([(818, 196), (906, 196)], 6, CHALK)
    c.arc(918, 206, 20, 16, -math.pi / 2, math.pi / 2, 6, CHALK)
    c.bezier((842, 168), (830, 146), (854, 138), (844, 118), 5, CHALK)
    c.bezier((880, 168), (868, 146), (892, 138), (882, 118), 5, CHALK)
    for i, wlen in enumerate((120, 88, 104)):
        c.polyline([(802, 262 + i * 22), (802 + wlen, 262 + i * 22)], 6,
                   lerp(CHALK, BOARD, 0.35))

    # string of warm bulbs across the top
    c.bezier((-20, 30), (300, 110), (700, 110), (1044, 24), 5, WOOD_DARK)
    for i in range(9):
        t = (i + 0.5) / 9
        mt = 1 - t
        x = mt**3 * -20 + 3 * mt*mt*t*300 + 3*mt*t*t*700 + t**3*1044
        y = mt**3 * 30 + 3 * mt*mt*t*110 + 3*mt*t*t*110 + t**3*24
        c.capsule(x, y, x, y + 22, 5, WOOD_DARK)
        c.circle(x, y + 38, 17, lerp(SUN, CREAM, 0.25))
        c.circle(x - 5, y + 32, 6, CREAM)

    # shelf with jars and cups (right, mid)
    c.rect(742, 452, 982, 470, WOOD)
    c.rect(742, 470, 982, 480, WOOD_DARK)
    for jx, jc in ((772, TEAL), (830, RED), (888, ORANGE)):
        c.rrect(jx, 398, jx + 44, 452, 8, jc)
        c.rect(jx + 4, 388, jx + 40, 400, WOOD_DARK)
        c.ellipse(jx + 22, 428, 12, 16, lerp(jc, CREAM, 0.45))
    c.rrect(944, 416, 978, 452, 6, CREAM)
    c.arc(982, 434, 12, 10, -math.pi / 2, math.pi / 2, 6, CREAM)

    # --- counter ---
    c.rect(0, 792, 1024, 1024, WOOD)
    c.rect(0, 792, 1024, 824, WOOD_LIGHT)
    c.rect(0, 824, 1024, 836, WOOD_DARK)
    for i in range(6):
        c.rect(0, 868 + i * 26, 1024, 872 + i * 26, lerp(WOOD, WOOD_DARK, 0.5))
    c.ellipse(430, 816, 210, 20, lerp(WOOD_LIGHT, WOOD_DARK, 0.35))
    c.ellipse(742, 880, 190, 22, lerp(WOOD, WOOD_DARK, 0.45))

    # scattered coffee beans on the counter
    for bx, by, ba in ((150, 852, 0.6), (196, 884, -0.4), (120, 912, 1.2),
                       (928, 846, 0.3), (966, 896, -0.9), (560, 906, 0.8)):
        pts = [(bx + 17 * math.cos(a) * math.cos(ba) - 11 * math.sin(a) * math.sin(ba),
                by + 17 * math.cos(a) * math.sin(ba) + 11 * math.sin(a) * math.cos(ba))
               for a in [i * math.pi / 12 for i in range(24)]]
        c.polygon(pts, COFFEE)
        c.capsule(bx - 13 * math.cos(ba), by - 13 * math.sin(ba),
                  bx + 13 * math.cos(ba), by + 13 * math.sin(ba), 4, COFFEE_LIGHT)

    # ================= OWL (tiny, standing on counter) =================
    ox, oy = 408, 560          # body centre
    # tail feathers peeking left
    c.polygon([(300, 700), (238, 762), (286, 776), (322, 730)], BROWN_DARK)
    c.polygon([(306, 724), (252, 788), (306, 792), (334, 748)], BROWN)
    # body
    c.ellipse(ox, oy + 40, 168, 212, INK)
    c.ellipse(ox, oy + 36, 160, 204, BROWN)
    # ruffled ear tufts (zigzag feathers)
    c.polygon([(292, 392), (266, 316), (310, 340), (330, 300), (356, 348),
               (388, 300), (398, 384)], BROWN_DARK)
    c.polygon([(524, 392), (552, 320), (508, 344), (494, 302), (464, 350),
               (434, 304), (422, 384)], BROWN_DARK)
    c.polygon([(300, 384), (278, 316), (316, 352), (330, 302), (356, 360)],
              BROWN_LIGHT)
    c.polygon([(516, 384), (540, 320), (504, 354), (492, 306), (464, 360)],
              BROWN_LIGHT)
    # head / face disc
    c.ellipse(ox, 470, 156, 140, INK)
    c.ellipse(ox, 466, 148, 132, BROWN)
    c.ellipse(ox - 62, 482, 76, 88, FACE)
    c.ellipse(ox + 62, 482, 76, 88, FACE)
    c.ellipse(ox, 540, 62, 52, FACE)
    # speckles on crown
    for sx, sy in ((340, 386), (408, 368), (476, 386), (374, 402), (444, 402)):
        c.ellipse(sx, sy, 13, 8, BROWN_LIGHT)
    # belly + apron
    c.ellipse(ox, 668, 118, 128, BELLY)
    c.polygon([(322, 596), (494, 596), (516, 792), (300, 792)], TEAL)
    c.polygon([(322, 596), (494, 596), (500, 640), (316, 640)], TEAL_DARK)
    c.capsule(348, 596, 360, 548, 14, TEAL_DARK)   # apron straps
    c.capsule(468, 596, 456, 548, 14, TEAL_DARK)
    c.rrect(362, 700, 454, 772, 14, TEAL_DARK)      # pocket
    c.rrect(370, 708, 446, 764, 10, TEAL_LIGHT)
    c.polygon(heart_points(408, 738, 1.15, -8, 1.25), CREAM)  # stitched heart
    # apron side ties / bow
    c.polygon([(308, 660), (252, 632), (262, 686), (306, 690)], TEAL_DARK)
    c.circle(310, 662, 14, TEAL_DARK)
    # left wing hanging, droopy with sleep
    c.polygon([(272, 576), (222, 622), (200, 686), (214, 742), (254, 766),
               (292, 740), (304, 656)], BROWN_DARK)
    c.polygon([(276, 600), (238, 636), (222, 688), (234, 730), (262, 744),
               (288, 722), (294, 656)], BROWN)
    for i in range(3):
        c.arc(252, 676 + i * 22, 26, 14, 0.15 * math.pi, 0.85 * math.pi, 5,
              BROWN_LIGHT)
    # feet on the counter
    for fx in (352, 464):
        for toe in (-26, 0, 26):
            c.capsule(fx, 786, fx + toe, 812, 15, ORANGE)
        c.ellipse(fx, 788, 30, 14, ORANGE_DARK)

    # --- face: one eye half-shut, the other barely open ---
    def sleepy_eye(cx, lid_drop):
        """White oval, pupil glancing down at the mug, heavy curved lid."""
        c.ellipse(cx, 480, 41, 45, INK)
        c.ellipse(cx, 480, 35, 39, (255, 255, 255))
        c.circle(cx + 9, 494, 17, INK)
        c.circle(cx + 15, 487, 6, (255, 255, 255))
        # lid: cap of the eye disc above a sagging curve
        lid_y = 480 - 39 + lid_drop
        pts = []
        for i in range(25):
            a = math.pi + i / 24 * math.pi
            pts.append((cx + 36 * math.cos(a), 480 + 40 * math.sin(a)))
        for i in range(24, -1, -1):
            t = i / 24
            x = cx - 36 + 72 * t
            pts.append((x, lid_y + 13 * math.sin(t * math.pi)))
        c.polygon(pts, BROWN_LIGHT)
        edge = [(cx - 36 + 72 * (i / 24),
                 lid_y + 13 * math.sin(i / 24 * math.pi)) for i in range(25)]
        c.polyline(edge, 7, INK)
        for lx in (cx - 24, cx, cx + 24):               # droopy lashes
            c.capsule(lx, lid_y + 12, lx - 3, lid_y + 27, 6, INK)
    sleepy_eye(346, 46)   # left eye: half-shut, only a sliver shows
    sleepy_eye(470, 30)   # right eye: open, but the lid is winning
    # beak: small, slightly open in a yawn
    c.polygon([(384, 524), (432, 524), (408, 556)], ORANGE)
    c.polygon([(392, 544), (424, 544), (408, 566)], ORANGE_DARK)
    c.ellipse(408, 548, 12, 7, (146, 62, 52))
    # blush
    c.ellipse(302, 540, 30, 17, BLUSH)
    c.ellipse(514, 540, 30, 17, BLUSH)
    # sleepy Z's drifting up-left
    for zx, zy, zs in ((252, 352, 15), (220, 302, 21), (180, 240, 28)):
        c.polyline([(zx - zs, zy - zs), (zx + zs, zy - zs),
                    (zx - zs, zy + zs), (zx + zs, zy + zs)], 9,
                   lerp(TEAL_DARK, WALL, 0.25))

    # ================= PITCHER + POUR =================
    # right wing reaching out, holding the pitcher
    c.polygon([(520, 596), (612, 540), (646, 576), (566, 664), (516, 652)],
              BROWN_DARK)
    c.polygon([(526, 604), (606, 556), (630, 580), (562, 646), (524, 640)],
              BROWN)
    # steel pitcher, tilted toward the mug (spout right-down)
    c.polygon([(602, 478), (690, 516), (668, 610), (592, 584)], STEEL)
    c.polygon([(602, 478), (640, 492), (622, 598), (592, 584)], STEEL_LIGHT)
    c.polygon([(690, 516), (724, 540), (676, 562)], STEEL_DARK)  # spout
    c.arc(596, 536, 34, 44, 0.55 * math.pi, 1.55 * math.pi, 13, STEEL_DARK)
    c.ellipse(646, 496, 50, 15, STEEL_DARK)                      # milk surface
    c.ellipse(646, 494, 42, 11, MILK)
    # wing tip gripping pitcher
    c.ellipse(606, 584, 34, 26, BROWN_DARK)
    c.ellipse(612, 578, 26, 19, BROWN)
    # milk stream arcing into the mug
    c.bezier((716, 548), (742, 596), (736, 640), (724, 686), 13, MILK)
    c.bezier((716, 548), (742, 596), (736, 640), (724, 686), 6,
             lerp(MILK, STEEL, 0.35))
    c.circle(724, 694, 12, MILK)
    c.circle(700, 706, 7, MILK)
    c.circle(748, 710, 6, MILK)

    # ================= MUG with crooked latte heart =================
    # saucer
    c.ellipse(742, 884, 196, 34, INK)
    c.ellipse(742, 878, 188, 32, CREAM)
    c.ellipse(742, 876, 132, 21, lerp(CREAM, WOOD_LIGHT, 0.35))
    # handle
    c.arc(896, 772, 62, 74, -0.52 * math.pi, 0.52 * math.pi, 30, MUG_DARK)
    c.arc(896, 772, 62, 74, -0.52 * math.pi, 0.52 * math.pi, 20, MUG)
    # mug body
    c.polygon([(586, 692), (898, 692), (872, 866), (612, 866)], INK)
    c.polygon([(594, 700), (890, 700), (866, 858), (618, 858)], MUG)
    c.polygon([(594, 700), (650, 700), (640, 858), (618, 858)],
              lerp(MUG, CREAM, 0.35))
    c.polygon(heart_points(742, 792, 1.7, 10, 1.2), lerp(MUG, CREAM, 0.55))
    # coffee surface
    c.ellipse(742, 700, 156, 48, INK)
    c.ellipse(742, 698, 148, 43, COFFEE)
    c.ellipse(742, 696, 132, 36, COFFEE_LIGHT)
    c.ellipse(742, 697, 124, 33, COFFEE)
    # THE crooked heart: huge left lobe, nub right lobe, tipped over,
    # sliding toward the rim with a drip escaping
    c.polygon(heart_points(756, 692, 4.1, -13, 1.18, yscale=0.62), MILK)
    c.polygon(heart_points(750, 690, 2.8, -13, 1.18, yscale=0.62),
              lerp(MILK, COFFEE_LIGHT, 0.15))
    c.bezier((812, 716), (838, 724), (852, 716), (862, 702), 9, MILK)
    c.circle(866, 700, 8, MILK)
    # steam curls
    for sx in (742, 820):
        c.bezier((sx, 648), (sx - 26, 606), (sx + 26, 578), (sx - 6, 534),
                 10, lerp(CREAM, WALL_LOW, 0.25))
    # milk splashes on counter
    c.ellipse(612, 902, 26, 8, MILK)
    c.circle(652, 916, 7, MILK)
    c.circle(580, 922, 5, MILK)

    # little potted plant, far left on counter
    c.polygon([(66, 792), (146, 792), (134, 862), (78, 862)], RED)
    c.rect(60, 776, 152, 796, MUG_DARK)
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex = 106 + 62 * math.sin(ang)
        ey = 776 - 84 * math.cos(ang)
        c.capsule(106, 780, ex, ey, 9, GREEN_DARK)
        c.ellipse(ex, ey, 24, 14, GREEN)
    return c


def downscale(canvas):
    """Box-downscale the 2x canvas to 1024x1024 RGB bytes."""
    src = canvas.px
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        base = (2 * y) * row
        obase = y * 1024 * 3
        for x in range(1024):
            i = base + 6 * x
            o = obase + 3 * x
            out[o] = (src[i] + src[i + 3] + src[i + row] + src[i + row + 3]) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[i + row + 1] +
                          src[i + row + 4]) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[i + row + 2] +
                          src[i + row + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downscale(draw()))


if __name__ == "__main__":
    main()
