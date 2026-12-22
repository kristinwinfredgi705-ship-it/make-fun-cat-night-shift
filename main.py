#!/usr/bin/env python3
"""One Image: A Cat Working the Night Shift at a Convenience Store.

The whole picture is drawn by this program: flat vector-style shapes
rasterised at twice the final size and averaged down for smooth edges,
then encoded as a PNG by hand.  Pure Python standard library, no
network, no input files, and the output is identical on every run.

Writes entry.png (1024x1024) to /output/entry.png when that directory
can be created, plus a copy beside this script.  Set
MAKEFUN_OUTPUT_DIR to write the extra copy somewhere else instead.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final picture is SIZE x SIZE
SS = 2               # supersampling factor while drawing
W = SIZE * SS
H = SIZE * SS

# Palette -----------------------------------------------------------------
INK = (34, 48, 74)          # soft navy used for every outline
WALL_TOP = (250, 238, 205)
WALL_BOT = (243, 214, 168)
TEAL = (23, 126, 122)
TEAL_DARK = (15, 92, 94)
TEAL_LIGHT = (62, 168, 158)
CREAM = (255, 248, 230)
NIGHT_TOP = (18, 34, 72)
NIGHT_BOT = (44, 76, 122)
MOON = (255, 236, 170)
ORANGE = (242, 165, 65)
ORANGE_DARK = (217, 123, 47)
ORANGE_PALE = (252, 199, 120)
PINK = (244, 143, 160)
RED = (224, 84, 84)
YELLOW = (250, 201, 76)
GREEN = (110, 190, 110)
BLUE = (96, 150, 220)
PURPLE = (160, 125, 205)
SLATE = (52, 64, 84)
MINT = (178, 240, 205)
WOOD = (176, 122, 78)
GREY = (150, 158, 172)
GREY_DARK = (105, 114, 130)


class Canvas:
    """A tiny RGB rasteriser: rects, ellipses, polygons, thick lines."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    # -- low level ------------------------------------------------------
    def _row_span(self, y, x0, x1, colour, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(colour) * n
        else:
            inv = 255 - alpha
            r, g, b = colour
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = (r * alpha + px[i] * inv) // 255
                px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
                px[i + 2] = (b * alpha + px[i + 2] * inv) // 255

    # -- shapes (all coordinates in final 1024 space) -------------------
    def rect(self, x0, y0, x1, y1, colour, alpha=255):
        xa, xb = int(round(x0 * SS)), int(round(x1 * SS)) - 1
        for y in range(int(round(y0 * SS)), int(round(y1 * SS))):
            self._row_span(y, xa, xb, colour, alpha)

    def gradient_rect(self, x0, y0, x1, y1, top, bottom):
        ya, yb = int(round(y0 * SS)), int(round(y1 * SS))
        xa, xb = int(round(x0 * SS)), int(round(x1 * SS)) - 1
        span = max(1, yb - ya - 1)
        for y in range(ya, yb):
            t = (y - ya) / span
            colour = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                           for i in range(3))
            self._row_span(y, xa, xb, colour, 255)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=255):
        cxi, cyi = cx * SS, cy * SS
        rxi, ryi = rx * SS, ry * SS
        y_lo = int(math.floor(cyi - ryi))
        y_hi = int(math.ceil(cyi + ryi))
        for y in range(y_lo, y_hi + 1):
            dy = (y + 0.5 - cyi) / ryi
            if abs(dy) >= 1.0:
                continue
            half = rxi * math.sqrt(1.0 - dy * dy)
            self._row_span(y, int(math.ceil(cxi - half)),
                           int(math.floor(cxi + half)), colour, alpha)

    def circle(self, cx, cy, r, colour, alpha=255):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def polygon(self, points, colour, alpha=255):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo, y_hi = int(math.floor(min(ys))), int(math.ceil(max(ys)))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= yc < y_b) or (y_b <= yc < y_a):
                    nodes.append(x_a + (yc - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row_span(y, int(math.ceil(nodes[i])),
                               int(math.floor(nodes[i + 1])), colour, alpha)

    def rounded_rect(self, x0, y0, x1, y1, radius, colour, alpha=255):
        r = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        self.rect(x0 + r, y0, x1 - r, y1, colour, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, colour, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, colour, alpha)

    def line(self, x0, y0, x1, y1, width, colour, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2.0, colour, alpha)

    def polyline(self, points, width, colour, alpha=255):
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1],
                      width, colour, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour,
            alpha=255):
        steps = max(8, int(abs(end_deg - start_deg) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], width, colour, alpha)
            prev = pt

    # -- outlined variants ----------------------------------------------
    def o_ellipse(self, cx, cy, rx, ry, colour, outline=INK, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, colour)

    def o_circle(self, cx, cy, r, colour, outline=INK, ow=5):
        self.o_ellipse(cx, cy, r, r, colour, outline, ow)

    def o_rect(self, x0, y0, x1, y1, colour, outline=INK, ow=5, radius=0):
        if radius:
            self.rounded_rect(x0 - ow, y0 - ow, x1 + ow, y1 + ow,
                              radius + ow, outline)
            self.rounded_rect(x0, y0, x1, y1, radius, colour)
        else:
            self.rect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, outline)
            self.rect(x0, y0, x1, y1, colour)

    def o_polygon(self, points, colour, outline=INK, ow=5):
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        grown = []
        for x, y in points:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            grown.append((x + dx / d * ow, y + dy / d * ow))
        self.polygon(grown, outline)
        self.polygon(points, colour)


def paw(c, cx, cy, scale, colour):
    """A little paw print: one pad and four toes."""
    c.ellipse(cx, cy + 6 * scale, 13 * scale, 10 * scale, colour)
    for dx, dy in ((-16, -6), (-6, -12), (6, -12), (16, -6)):
        c.ellipse(cx + dx * scale, cy + dy * scale,
                  5.5 * scale, 7 * scale, colour)


def draw_store(c):
    """Wall, sign band, night window, snack shelves and the 3 a.m. clock."""
    c.gradient_rect(0, 0, SIZE, SIZE, WALL_TOP, WALL_BOT)

    # Sign band across the top with a paw logo and stripes (no words).
    c.rect(0, 0, SIZE, 118, TEAL)
    c.rect(0, 118, SIZE, 130, TEAL_DARK)
    c.o_circle(96, 59, 40, CREAM, ow=4)
    paw(c, 96, 62, 1.15, TEAL)
    # Shop-sign medallions (fish, onigiri, coffee, paw) instead of
    # abstract bars, so the band reads as a store sign at a glance.
    for i, colour in enumerate((YELLOW, RED, CREAM, YELLOW, RED)):
        mx = 232 + i * 148
        c.o_circle(mx, 59, 37, colour, ow=4)
        if i % 4 == 0:                         # fish
            c.ellipse(mx - 4, 59, 20, 11, TEAL_DARK)
            c.polygon([(mx + 12, 59), (mx + 26, 47), (mx + 26, 71)],
                      TEAL_DARK)
            c.circle(mx - 14, 55, 3.5, CREAM)
        elif i % 4 == 1:                       # onigiri
            c.o_polygon([(mx, 34), (mx + 24, 78), (mx - 24, 78)],
                        CREAM, ow=3)
            c.rounded_rect(mx - 10, 62, mx + 10, 80, 4, TEAL_DARK)
        elif i % 4 == 2:                       # coffee cup
            c.o_polygon([(mx - 16, 42), (mx + 16, 42), (mx + 12, 78),
                         (mx - 12, 78)], TEAL, ow=3)
            c.rect(mx - 18, 34, mx + 18, 44, TEAL_DARK)
            c.rect(mx - 14, 56, mx + 14, 66, CREAM)
        else:                                  # paw
            paw(c, mx, 62, 0.95, TEAL_DARK)
    # Scalloped awning edge under the sign band.
    for i in range(16):
        c.circle(32 + i * 64, 122, 22, TEAL if i % 2 else CREAM)

    # Hanging lamps.
    for lx in (220, 804):
        c.line(lx, 130, lx, 168, 5, INK)
        c.o_polygon([(lx - 46, 196), (lx + 46, 196), (lx + 20, 164),
                     (lx - 20, 164)], YELLOW, ow=4)
        c.circle(lx, 200, 13, (255, 244, 190))

    # Night window, left: moon, stars and rooftops say how late it is.
    c.o_rect(52, 222, 352, 596, NIGHT_BOT, ow=7, radius=18)
    c.gradient_rect(60, 230, 344, 588, NIGHT_TOP, NIGHT_BOT)
    for i in range(46):
        sx = 76 + (i * 67) % 252
        sy = 248 + (i * 43) % 240
        c.circle(sx, sy, 2.6 if i % 3 else 4.0, (255, 250, 215),
                 alpha=200)
    c.circle(272, 306, 40, MOON)
    c.circle(294, 292, 36, (30, 52, 96))
    for bx, bw, bh in ((60, 66, 120), (126, 54, 86), (180, 74, 142),
                       (254, 90, 100)):
        c.rect(bx, 588 - bh, bx + bw, 588, (22, 38, 70))
        for wy in range(588 - bh + 16, 572, 26):
            for wx in range(bx + 10, bx + bw - 8, 20):
                if (wx * 7 + wy * 3) % 5:
                    c.rect(wx, wy, wx + 9, wy + 12, (255, 214, 120))
    c.polygon([(96, 588), (196, 230), (252, 230), (152, 588)],
              (255, 255, 255), alpha=36)
    c.line(202, 230, 202, 588, 7, INK)
    # Little hanging paw sign in the window: open all night.
    c.line(118, 230, 104, 262, 4, CREAM)
    c.line(118, 230, 132, 262, 4, CREAM)
    c.o_rect(82, 262, 154, 322, CREAM, ow=4, radius=12)
    paw(c, 118, 294, 0.85, RED)

    # Snack shelves, right.
    c.o_rect(676, 222, 972, 596, (255, 243, 214), ow=7, radius=14)
    packet_colours = (RED, YELLOW, GREEN, BLUE, PURPLE, PINK)
    for shelf in range(3):
        top = 248 + shelf * 118
        for i in range(5):
            px = 698 + i * 54
            colour = packet_colours[(i + shelf * 2) % len(packet_colours)]
            if shelf == 1 and i % 2 == 0:      # drink bottles
                c.o_rect(px + 8, top + 22, px + 38, top + 88, colour,
                         ow=3, radius=9)
                c.rect(px + 17, top + 6, px + 29, top + 24, colour)
                c.rect(px + 8, top + 48, px + 38, top + 66, CREAM)
            else:                              # snack packets and cans
                c.o_rect(px, top + 14, px + 44, top + 88, colour,
                         ow=3, radius=7)
                c.circle(px + 22, top + 46, 13, CREAM)
                c.rect(px + 6, top + 68, px + 38, top + 78,
                        (255, 255, 255), alpha=150)
        c.rect(688, top + 92, 960, top + 104, WOOD)
        c.rect(688, top + 92, 960, top + 97, (205, 155, 105))
        for i in range(5):                     # yellow price tags
            tx = 706 + i * 54
            c.rounded_rect(tx, top + 94, tx + 28, top + 106, 4, YELLOW)

    # Wall clock in the middle, hands at three in the morning,
    # lifted clear of the cap so the time reads instantly.
    c.o_circle(512, 176, 42, CREAM, ow=6)
    for hour in range(12):
        a = math.radians(hour * 30 - 90)
        r0 = 31 if hour % 3 else 28
        c.line(512 + r0 * math.cos(a), 176 + r0 * math.sin(a),
               512 + 36 * math.cos(a), 176 + 36 * math.sin(a), 5, INK)
    c.line(512, 176, 512, 148, 7, INK)         # minute hand: twelve
    c.line(512, 176, 536, 176, 9, RED)         # hour hand: three
    c.circle(512, 176, 7, INK)

    # Warm cone of light over the till.
    c.polygon([(430, 210), (594, 210), (760, 740), (264, 740)],
              (255, 226, 140), alpha=42)


def draw_cat(c):
    """The cashier: an orange tabby in uniform, half asleep on duty."""
    # No visible tail: behind the counter it only ever read as a
    # third raised arm, whichever side it curled out on.

    # Body in a teal uniform vest over a cream belly.
    c.o_ellipse(512, 668, 158, 128, ORANGE, ow=6)
    c.ellipse(512, 700, 92, 82, CREAM)
    c.polygon([(392, 586), (472, 560), (486, 760), (386, 760)],
              TEAL)
    c.polygon([(632, 586), (552, 560), (538, 760), (638, 760)],
              TEAL)
    c.polyline([(392, 586), (472, 560), (486, 760)], 6, INK)
    c.polyline([(632, 586), (552, 560), (538, 760)], 6, INK)
    for by in (624, 668, 712):                 # vest buttons
        c.o_circle(512, by, 9, YELLOW, ow=3)
    # Name tag with a paw on it.
    c.o_rect(560, 606, 626, 648, CREAM, ow=4, radius=9)
    paw(c, 593, 628, 0.62, RED)

    # Ears, then the big round head.
    c.o_polygon([(378, 356), (402, 218), (486, 300)], ORANGE, ow=6)
    c.o_polygon([(646, 356), (622, 218), (538, 300)], ORANGE, ow=6)
    c.polygon([(404, 330), (416, 256), (458, 302)], PINK)
    c.polygon([(620, 330), (608, 256), (566, 302)], PINK)
    c.o_ellipse(512, 428, 184, 162, ORANGE, ow=7)
    # Forehead and cheek stripes.
    for sx, tilt in ((452, -8), (512, 0), (572, 8)):
        c.line(sx, 282, sx + tilt, 330, 13, ORANGE_DARK)
    for sx, sy, ex in ((348, 452, 392), (352, 496, 394),
                       (676, 452, 632), (672, 496, 630)):
        c.line(sx, sy, ex, sy + 8, 11, ORANGE_DARK)

    # Uniform cap, tipped a little with tiredness.
    c.polygon([(404, 322), (420, 252), (512, 222), (604, 252),
               (620, 322)], TEAL)
    c.polyline([(404, 322), (420, 252), (512, 222), (604, 252),
                (620, 322)], 6, INK)
    c.o_ellipse(512, 330, 128, 30, TEAL_DARK, ow=5)
    c.o_circle(512, 272, 27, CREAM, ow=4)
    paw(c, 512, 275, 0.78, TEAL)

    # Sleepy eyes: amber, half-lidded, glancing toward the customer.
    for ex in (440, 584):
        c.o_ellipse(ex, 438, 34, 40, (255, 252, 240), ow=5)
        c.ellipse(ex - 8, 446, 20, 27, (146, 92, 32))
        c.ellipse(ex - 8, 448, 10, 19, INK)
        c.circle(ex - 15, 434, 6, (255, 255, 255))
        # Heavy eyelid covering the top half.
        c.polygon([(ex - 38, 404), (ex + 38, 404), (ex + 34, 438),
                   (ex, 428), (ex - 34, 438)], ORANGE)
        c.polyline([(ex - 36, 436), (ex, 426), (ex + 36, 436)], 7, INK)
        c.arc(ex, 492, 30, 14, 25, 155, 5, ORANGE_DARK)   # eye bag
    # Raised, patient brows.
    c.arc(440, 392, 34, 16, 200, 335, 7, ORANGE_DARK)
    c.arc(584, 392, 34, 16, 205, 340, 7, ORANGE_DARK)

    # Muzzle, nose and a small polite mouth mid-yawn.
    c.ellipse(512, 526, 96, 58, CREAM)
    c.o_polygon([(492, 500), (532, 500), (512, 522)], PINK, ow=4)
    c.arc(488, 524, 26, 20, 15, 150, 6, INK)
    c.arc(536, 524, 26, 20, 30, 165, 6, INK)
    c.o_ellipse(512, 560, 20, 14, (146, 62, 72), ow=4)    # yawn
    c.ellipse(512, 566, 12, 7, PINK)
    for side in (-1, 1):                                  # whiskers
        for wy, tilt in ((508, -14), (530, 2), (552, 18)):
            c.line(512 + side * 74, wy, 512 + side * 168, wy + tilt,
                   5, (255, 255, 255))
    c.ellipse(386, 512, 30, 17, PINK, alpha=150)          # blush
    c.ellipse(638, 512, 30, 17, PINK, alpha=150)

    # (No floating Zzz: the half-lidded eyes, the yawn and the
    # three-o'clock clock already say how tired this cashier is.)


def draw_counter(c):
    """Counter, till, scanner, the shopping and one tiny customer."""
    # Counter front and worktop.
    c.rect(0, 764, SIZE, SIZE, TEAL_DARK)
    for px in (128, 384, 640, 896):
        c.o_rect(px - 104, 812, px + 104, 972, TEAL, ow=5, radius=16)
    # Picture posters on the outer panels so the counter front is
    # part of the store, not blank space: milk bottle and onigiri.
    c.o_rect(58, 836, 198, 948, CREAM, ow=4, radius=12)
    c.o_rect(104, 866, 152, 930, BLUE, ow=4, radius=10)
    c.rect(118, 848, 138, 868, BLUE)
    c.rect(104, 892, 152, 912, CREAM)
    paw(c, 128, 903, 0.5, RED)
    c.o_rect(826, 836, 966, 948, CREAM, ow=4, radius=12)
    c.o_polygon([(896, 852), (944, 928), (848, 928)], (255, 255, 255),
                ow=4)
    c.rounded_rect(874, 896, 918, 930, 6, TEAL_DARK)
    c.circle(896, 880, 9, RED)
    for px in (384, 640):                      # hanging price tags
        c.line(px, 812, px, 838, 4, CREAM)
        c.o_polygon([(px - 30, 838), (px + 30, 838), (px + 30, 884),
                     (px, 906), (px - 30, 884)], YELLOW, ow=4)
        c.circle(px, 852, 6, TEAL_DARK)
        paw(c, px, 874, 0.55, TEAL_DARK)
    c.o_circle(512, 892, 54, CREAM, ow=5)
    paw(c, 512, 898, 1.7, TEAL)
    c.o_rect(-8, 712, SIZE + 8, 772, CREAM, ow=6, radius=10)
    c.rect(0, 756, SIZE, 772, (232, 205, 160))

    # Soft shadows on the worktop.
    for sx, sr in ((196, 96), (404, 62), (668, 84), (832, 116)):
        c.ellipse(sx, 744, sr, 15, (120, 90, 60), alpha=70)

    # Left arm resting on the counter beside a coffee.
    c.polyline([(404, 640), (356, 700), (366, 736)], 52, INK)
    c.polyline([(404, 640), (356, 700), (366, 736)], 40, ORANGE)
    c.o_ellipse(368, 740, 36, 20, ORANGE_PALE, ow=5)
    for tx in (348, 368, 388):
        c.line(tx, 728, tx, 744, 5, ORANGE_DARK)
    c.o_polygon([(424, 668), (478, 668), (470, 742), (432, 742)],
                CREAM, ow=5)                              # coffee cup
    c.rect(428, 694, 474, 720, RED)
    c.o_rect(418, 652, 484, 672, SLATE, ow=4, radius=8)
    paw(c, 451, 708, 0.5, CREAM)
    # Two wavy steam wisps rising vertically from the lid.
    for sx, alpha in ((438, 190), (464, 150)):
        pts = [(sx + 7 * math.sin((646 - y) / 13.0), y)
               for y in range(646, 600, -6)]
        c.polyline(pts, 6, (255, 255, 255), alpha=alpha)

    # The only customer all night: a mouse with a coin, buying cheese.
    c.polyline([(96, 736), (52, 724), (40, 688)], 9, PINK)   # tail
    c.o_ellipse(140, 692, 52, 46, GREY, ow=5)                 # body
    c.o_circle(108, 634, 27, GREY, ow=5)                      # ear
    c.circle(108, 634, 15, PINK)
    c.o_circle(162, 640, 40, GREY, ow=5)                      # head
    c.ellipse(196, 656, 22, 15, (232, 220, 220))              # snout
    c.circle(214, 650, 7, PINK)                               # nose
    c.circle(168, 632, 8, INK)                                # eye
    c.circle(171, 629, 3, (255, 255, 255))
    c.arc(168, 618, 16, 8, 200, 330, 5, GREY_DARK)            # sleepy lid
    for wy in (650, 662):
        c.line(202, wy, 244, wy - 6, 4, (255, 255, 255))
    c.o_ellipse(150, 740, 30, 13, GREY_DARK, ow=4)            # feet
    # Sleepy-customer kit: droopy nightcap and a red scarf, so the
    # mouse reads as someone who came out in the middle of the night.
    c.o_polygon([(126, 616), (158, 568), (196, 554), (222, 586),
                 (198, 610), (150, 626)], PURPLE, ow=4)
    c.o_circle(224, 588, 13, CREAM, ow=3)
    c.rounded_rect(120, 602, 200, 626, 10, (126, 96, 178))
    c.o_rect(118, 674, 198, 698, RED, ow=4, radius=11)        # scarf
    c.o_rect(126, 694, 152, 736, RED, ow=4, radius=8)
    c.line(126, 724, 152, 724, 5, YELLOW)
    c.polyline([(176, 690), (222, 676)], 20, GREY)            # arm
    c.o_circle(238, 668, 21, YELLOW, ow=4)                    # coin
    paw(c, 238, 670, 0.55, (190, 140, 40))

    # Cheese wedge waiting to be scanned, big enough to read as
    # cheese (not a stray triangle) next to the mouse's coin.
    c.o_polygon([(262, 744), (262, 672), (352, 744)], YELLOW, ow=5)
    c.line(262, 744, 352, 744, 7, (232, 170, 52))
    for hx, hy, hr in ((290, 720, 12), (322, 732, 8), (284, 696, 7),
                       (306, 706, 5)):
        c.circle(hx, hy, hr, (232, 170, 52))

    # Scanner plate with its red light, cat's paw pressing the fish tin.
    c.o_rect(592, 716, 742, 758, SLATE, ow=5, radius=12)
    c.rect(612, 728, 722, 746, (90, 108, 132))
    for lx in range(624, 720, 16):
        c.line(lx, 730, lx + 8, 744, 5, RED)
    c.polyline([(622, 648), (664, 690), (672, 716)], 52, INK)
    c.polyline([(622, 648), (664, 690), (672, 716)], 40, ORANGE)
    c.o_rect(626, 684, 718, 730, BLUE, ow=5, radius=14)   # fish tin
    c.ellipse(672, 707, 30, 15, CREAM)
    c.polygon([(690, 707), (710, 694), (710, 720)], CREAM)  # fish tail
    c.circle(652, 702, 4, INK)                              # fish eye
    c.o_ellipse(674, 672, 36, 19, ORANGE_PALE, ow=5)        # paw on top
    for tx in (652, 674, 696):
        c.line(tx, 658, tx, 676, 5, ORANGE_DARK)
    # Scanner glow under the tin plus four-point beep sparkles.
    c.ellipse(672, 740, 62, 12, RED, alpha=90)
    for bx, by, br in ((602, 662, 17), (740, 652, 14), (668, 624, 12)):
        c.o_polygon([(bx, by - br), (bx + br // 3, by - br // 3),
                     (bx + br, by), (bx + br // 3, by + br // 3),
                     (bx, by + br), (bx - br // 3, by + br // 3),
                     (bx - br, by), (bx - br // 3, by - br // 3)],
                    YELLOW, ow=3)

    # Till: screen with barcode bars, keypad and a curling receipt.
    c.o_polygon([(916, 612), (956, 516), (982, 602), (938, 634)],
                CREAM, ow=4)                              # receipt
    for ry in (556, 580, 604):
        c.line(934, ry, 962, ry - 14, 5, GREY)
    c.o_rect(742, 468, 934, 632, SLATE, ow=6, radius=18)  # screen
    c.rounded_rect(762, 488, 914, 612, 12, MINT)
    for i, bw in enumerate((7, 4, 10, 4, 6, 12, 4, 7, 5, 9)):
        bx = 792 + i * 13
        c.rect(bx, 522, bx + bw, 578, INK)
    paw(c, 838, 506, 0.6, TEAL_DARK)
    for dx in (-36, -12, 12, 36):              # total-price dots
        c.circle(838 + dx, 596, 7, TEAL_DARK)
    c.o_rect(724, 632, 952, 748, SLATE, ow=6, radius=14)  # base
    for row in range(2):
        for col in range(5):
            c.rounded_rect(746 + col * 40, 652 + row * 38,
                           778 + col * 40, 680 + row * 38, 7,
                           (232, 238, 246))
    c.rounded_rect(746, 652, 778, 680, 7, GREEN)          # big green key
    c.o_rect(848, 700, 932, 732, (38, 48, 66), ow=4, radius=8)
    c.circle(890, 716, 9, YELLOW)


def render():
    c = Canvas()
    draw_store(c)
    draw_cat(c)
    draw_counter(c)
    # Average each 2x2 block down to the final 1024x1024 picture.
    out = bytearray(SIZE * SIZE * 3)
    px = c.px
    row = W * 3
    for y in range(SIZE):
        top = (2 * y) * row
        bot = top + row
        dst = y * SIZE * 3
        for x in range(SIZE):
            i = top + x * 6
            j = bot + x * 6
            o = dst + x * 3
            out[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            out[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            out[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
    return bytes(out)


def encode_png(rgb):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    png = encode_png(render())
    targets = []
    extra = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if extra:
        targets.append(extra)
    else:
        targets.append("/output")
        targets.append(os.path.dirname(os.path.abspath(__file__)))
    written = []
    for folder in targets:
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "entry.png")
            with open(path, "wb") as fh:
                fh.write(png)
            written.append(path)
        except OSError:
            continue
    if not written:
        raise SystemExit("could not write entry.png anywhere")
    for path in written:
        print("wrote", path, len(png), "bytes")


if __name__ == "__main__":
    main()
