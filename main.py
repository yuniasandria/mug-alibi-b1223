"""Caught Red-Handed: The Guilty Cat.

A wordless, deterministic 1024x1024 PNG rendered with the Python standard
library only.  The single sight gag: a large orange cat sits rigidly beside
a toppled coffee mug, one paw still frozen above it, while a trail of
coffee paw prints leads straight from the spill to its wet paw.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def blend(self, x, y, color, alpha=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if alpha >= 0.999:
                self.px[i:i + 3] = bytes(color)
            elif alpha > 0.0:
                inv = 1.0 - alpha
                self.px[i] = clamp(self.px[i] * inv + color[0] * alpha)
                self.px[i + 1] = clamp(self.px[i + 1] * inv + color[1] * alpha)
                self.px[i + 2] = clamp(self.px[i + 2] * inv + color[2] * alpha)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        if alpha >= 0.999:
            start = (y * self.w + x0) * 3
            self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, color, alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            self.span(y, x0, x1, color, alpha)

    def gradient_rect(self, x0, y0, x1, y1, top, bottom):
        span_y = max(1, y1 - y0)
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            self.span(y, x0, x1, mix(top, bottom, (y - y0) / span_y))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            self.span(y, cx - dx, cx + dx, color, alpha)

    def gradient_ellipse(self, cx, cy, rx, ry, left, right, top_light=0.0):
        """Ellipse shaded left-to-right, with an optional top highlight."""
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            x_start = max(0, int(cx - dx))
            x_end = min(self.w - 1, int(cx + dx))
            for x in range(x_start, x_end + 1):
                u = (x - (cx - rx)) / (2.0 * rx)
                color = mix(left, right, u)
                if top_light:
                    glow = top_light * max(0.0, 1.0 - abs(t + 0.45)) * max(0.0, 1.0 - abs(u - 0.38) * 2.2)
                    color = mix(color, (255, 244, 214), min(0.55, glow))
                self.blend(x, y, color)

    def ring(self, cx, cy, rx, ry, width, color, alpha=1.0):
        steps = max(48, int((rx + ry) * 1.4))
        for i in range(steps + 1):
            a = 2.0 * math.pi * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width, width, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        ys = [p[1] for p in points]
        for y in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            nodes = []
            n = len(points)
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=1.0):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, width * 0.45)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         width / 2.0, width / 2.0, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], width, color, alpha)

    def curve(self, p0, p1, p2, width, color, alpha=1.0):
        steps = 42
        prev = p0
        for i in range(1, steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.line(prev[0], prev[1], x, y, width, color, alpha)
            prev = (x, y)

    def soft_shadow(self, cx, cy, rx, ry, strength=0.30):
        for i in range(7, 0, -1):
            grow = 1.0 + i * 0.055
            self.ellipse(cx, cy, rx * grow, ry * grow,
                         (58, 34, 22), strength / 7.0)


def paw_print(c, cx, cy, scale, angle, color=(92, 48, 24), alpha=0.82):
    """A coffee paw print: one pad plus four toes, rotated as a group."""
    ca, sa = math.cos(angle), math.sin(angle)

    def place(dx, dy, rx, ry):
        c.ellipse(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca,
                  rx, ry, color, alpha)

    place(0, 8 * scale, 17 * scale, 13 * scale)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        place(dx * scale, dy * scale, 6.5 * scale, 8.5 * scale)


def draw_kitchen(c):
    # Warm morning wall, tiled splashback, then the wooden counter.
    c.gradient_rect(0, 0, W - 1, 650, (250, 226, 188), (238, 196, 152))
    for y in range(468, 652, 46):
        c.line(0, y, W, y, 3, (214, 170, 128), 0.55)
    for x in range(40, W, 92):
        c.line(x, 468, x, 650, 3, (214, 170, 128), 0.40)

    # Window at upper left with soft daylight.
    c.rect(56, 52, 356, 402, (255, 250, 232))
    c.gradient_rect(74, 70, 338, 384, (255, 244, 196), (188, 224, 232))
    c.ellipse(150, 138, 52, 52, (255, 214, 110), 0.95)
    c.ellipse(150, 138, 78, 78, (255, 226, 140), 0.28)
    c.polygon([(74, 384), (150, 300), (226, 384)], (151, 190, 158), 0.75)
    c.polygon([(190, 384), (272, 286), (338, 384)], (126, 172, 143), 0.75)
    c.rect(196, 70, 214, 384, (255, 250, 232))
    c.rect(74, 216, 338, 232, (255, 250, 232))
    c.rect(48, 394, 364, 416, (222, 182, 140))
    # Sun rays slanting across the scene toward the cat.
    c.polygon([(330, 120), (760, 470), (860, 470), (356, 210)],
              (255, 238, 190), 0.13)
    c.polygon([(340, 260), (700, 560), (790, 560), (356, 330)],
              (255, 238, 190), 0.10)

    # Simple cabinets upper right, deliberately quiet.
    c.rect(742, 64, 972, 330, (176, 128, 92))
    c.rect(762, 84, 844, 310, (196, 148, 108))
    c.rect(862, 84, 952, 310, (196, 148, 108))
    c.ellipse(830, 202, 7, 7, (92, 60, 38))
    c.ellipse(876, 202, 7, 7, (92, 60, 38))
    c.rect(742, 330, 972, 348, (146, 102, 70))

    # Counter top and front edge.
    c.gradient_rect(0, 648, W - 1, 930, (196, 138, 90), (166, 108, 66))
    c.gradient_rect(0, 930, W - 1, H - 1, (132, 84, 52), (104, 64, 40))
    c.line(0, 648, W, 648, 6, (226, 172, 116))
    for i, y in enumerate(range(692, 922, 38)):
        wave = [(x, y + 5 * math.sin(x / 130.0 + i)) for x in range(-10, 1034, 64)]
        c.polyline(wave, 3, (148, 96, 58), 0.35)

    # Small potted plant, knocked slightly askew at the back left.
    c.polygon([(96, 648), (112, 586), (176, 586), (192, 648)], (184, 96, 64))
    c.rect(104, 574, 184, 592, (202, 112, 76))
    for tip in ((96, 500), (132, 472), (172, 486), (198, 526), (116, 532)):
        c.curve((144, 580), ((144 + tip[0]) / 2 + 12, (580 + tip[1]) / 2),
                tip, 9, (74, 140, 84), 0.95)
        c.ellipse(tip[0], tip[1], 20, 11, (92, 164, 98), 0.95)


def draw_props(c):
    # Damp papers at the right edge, coffee creeping across the corner.
    c.polygon([(806, 800), (982, 772), (1004, 902), (830, 936)],
              (250, 246, 236))
    c.polygon([(792, 822), (962, 796), (984, 920), (814, 952)],
              (255, 252, 244))
    for i in range(5):
        y = 838 + i * 20
        c.line(832, y, 950 - i * 9, y - 12, 4, (176, 182, 190), 0.65)
    c.ellipse(826, 908, 62, 30, (122, 70, 36), 0.42)
    c.ellipse(806, 896, 34, 17, (92, 48, 24), 0.40)

    # Fallen spoon beside the spill.
    c.line(176, 902, 282, 850, 13, (196, 204, 212))
    c.line(176, 902, 282, 850, 5, (238, 244, 248))
    c.ellipse(306, 842, 34, 20, (206, 214, 222))
    c.ellipse(306, 842, 24, 13, (160, 170, 180))
    c.ellipse(298, 837, 12, 6, (242, 248, 252), 0.9)


def draw_spill_and_mug(c):
    # Big irregular coffee pool pouring from the mug toward the viewer.
    cx, cy = 300, 838
    blob = []
    for i in range(44):
        a = 2.0 * math.pi * i / 44
        r = 1.0 + 0.16 * math.sin(a * 3 + 0.7) + 0.10 * math.sin(a * 5)
        blob.append((cx + 252 * r * math.cos(a), cy + 92 * r * math.sin(a)))
    c.polygon(blob, (96, 52, 26), 0.96)
    inner = [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.78) for x, y in blob]
    c.polygon(inner, (122, 68, 34), 0.95)
    # Glossy reflections on the pool.
    c.ellipse(226, 806, 104, 24, (196, 126, 72), 0.45)
    c.ellipse(392, 872, 76, 16, (196, 126, 72), 0.35)
    c.ellipse(180, 796, 42, 10, (255, 226, 180), 0.50)
    # Splashes and droplets flung outward.
    for x, y, r in ((66, 764, 13), (96, 716, 8), (128, 934, 11),
                    (520, 806, 9), (556, 872, 13), (472, 930, 8),
                    (64, 862, 8), (214, 958, 9)):
        c.ellipse(x, y, r, r * 0.72, (104, 56, 28), 0.92)
    for x1, y1, x2, y2 in ((150, 790, 92, 742), (430, 786, 500, 748),
                           (470, 862, 548, 848), (170, 884, 104, 922)):
        c.line(x1, y1, x2, y2, 7, (104, 56, 28), 0.85)

    # The incriminating trail: prints march from the pool to the cat.
    paw_print(c, 512, 884, 0.92, -0.35)
    paw_print(c, 578, 842, 0.98, 0.25)
    paw_print(c, 640, 892, 1.02, -0.20)
    paw_print(c, 706, 850, 1.05, 0.30)

    # Toppled mug, mouth toward the spill, handle kicked up behind it.
    c.soft_shadow(300, 782, 150, 34, 0.34)
    c.curve((392, 690), (486, 640), (472, 742), 30, (64, 128, 150))
    c.curve((392, 690), (486, 640), (472, 742), 13, (104, 170, 192))
    body = [(212, 664), (398, 622), (438, 748), (252, 798)]
    c.polygon(body, (74, 144, 168))
    c.polygon([(212, 664), (398, 622), (412, 676), (232, 720)],
              (118, 186, 206), 0.85)
    c.polygon([(252, 798), (438, 748), (424, 776), (268, 820)],
              (50, 104, 126), 0.9)
    # Open mouth of the mug with the last dark coffee inside.
    c.ellipse(232, 730, 58, 74, (240, 248, 250))
    c.ellipse(232, 730, 46, 62, (52, 28, 16))
    c.ellipse(218, 706, 20, 28, (122, 70, 36), 0.9)
    c.ellipse(206, 690, 9, 14, (255, 240, 214), 0.75)
    # Coffee still dribbling from the lip into the pool.
    c.curve((214, 792), (196, 824), (204, 852), 13, (92, 48, 24), 0.95)
    # Steam curls rising from the warm spill.
    for base_x, sway in ((238, -26), (330, 24), (414, -18)):
        c.curve((base_x, 742), (base_x + sway, 682),
                (base_x - sway, 620), 11, (255, 252, 246), 0.42)
        c.curve((base_x, 742), (base_x + sway, 682),
                (base_x - sway, 620), 5, (255, 255, 255), 0.45)


def draw_tail(c):
    # Tail curls around the front, hopelessly trying to cover a print.
    path = [(828, 842), (880, 902), (820, 956), (700, 966),
            (596, 944), (540, 908)]
    for i in range(len(path) - 1):
        c.line(path[i][0], path[i][1], path[i + 1][0], path[i + 1][1],
               62, (232, 132, 52))
    for i in range(len(path) - 1):
        c.line(path[i][0], path[i][1] - 12, path[i + 1][0],
               path[i + 1][1] - 12, 26, (248, 164, 82), 0.8)
    for x, y in ((856, 884), (792, 940), (682, 956), (584, 930)):
        c.line(x - 8, y - 26, x + 10, y + 24, 15, (196, 96, 36), 0.85)
    c.ellipse(532, 904, 36, 30, (250, 196, 130))
    # One print peeks out from under the tail anyway.
    paw_print(c, 664, 934, 0.9, 0.15, alpha=0.75)


def draw_cat(c):
    orange_dark = (206, 104, 38)
    orange = (240, 146, 58)
    orange_light = (252, 186, 104)
    cream = (255, 232, 196)
    stripe = (198, 94, 34)

    c.soft_shadow(648, 902, 286, 52, 0.36)

    # Haunches and the big upright body, sitting far too stiffly.
    c.gradient_ellipse(500, 796, 118, 132, orange_dark, orange, 0.25)
    c.gradient_ellipse(800, 796, 118, 132, orange, orange_dark, 0.25)
    c.gradient_ellipse(650, 700, 238, 262, orange_light, orange_dark, 0.5)
    # Cream chest and belly.
    c.gradient_ellipse(642, 716, 128, 196, (255, 240, 210), (246, 214, 168), 0.35)
    c.ellipse(642, 612, 92, 74, cream, 0.9)

    # Body stripes following the curve of the flanks.
    for side in (-1, 1):
        for i, y in enumerate((586, 646, 706, 766)):
            x = 650 + side * (196 - i * 12)
            c.curve((x, y), (x - side * 34, y + 26),
                    (x - side * 8, y + 62), 17, stripe, 0.72)
    # Fine fur strokes on the chest.
    for i in range(26):
        x = 560 + (i * 37) % 170
        y = 620 + (i * 53) % 240
        c.line(x, y, x + 8, y + 22, 3, (238, 206, 160), 0.55)

    # Planted front leg, its paw still wet with coffee.
    c.line(724, 742, 736, 884, 74, orange)
    c.line(712, 752, 722, 872, 30, orange_light, 0.75)
    c.ellipse(742, 902, 62, 36, orange_light)
    for dx in (-34, -12, 12, 34):
        c.line(742 + dx, 880, 742 + dx, 914, 5, stripe, 0.8)
    c.ellipse(724, 916, 40, 17, (104, 56, 28), 0.78)
    c.ellipse(756, 906, 22, 11, (92, 48, 24), 0.7)

    # The frozen raised arm, hovering exactly over the fallen mug.
    c.line(540, 640, 438, 650, 76, orange)
    c.line(438, 650, 352, 612, 66, orange)
    c.line(532, 622, 438, 630, 28, orange_light, 0.8)
    c.line(430, 632, 356, 596, 24, orange_light, 0.8)
    for x, y in ((486, 640), (414, 640)):
        c.line(x, y - 30, x + 12, y + 28, 14, stripe, 0.75)
    # Raised paw with spread toes and a guilty coffee drip.
    c.ellipse(326, 600, 58, 48, orange_light)
    for dx, dy in ((-44, -26), (-16, -40), (16, -40), (44, -24)):
        c.ellipse(326 + dx, 600 + dy, 17, 20, orange_light)
        c.ellipse(326 + dx, 606 + dy, 8, 9, (246, 168, 158))
    c.ellipse(326, 612, 24, 17, (246, 168, 158))
    c.ellipse(300, 632, 30, 13, (104, 56, 28), 0.8)
    c.line(292, 640, 290, 676, 8, (104, 56, 28), 0.9)
    c.ellipse(290, 684, 8, 11, (92, 48, 24), 0.95)

    draw_head(c, orange_dark, orange, orange_light, cream, stripe)


def draw_head(c, orange_dark, orange, orange_light, cream, stripe):
    cx, cy = 650, 398

    # Flattened guilty ears, splayed sideways and down.
    c.polygon([(522, 330), (392, 282), (452, 408), (536, 420)], orange_dark)
    c.polygon([(778, 330), (908, 282), (848, 408), (764, 420)], orange_dark)
    c.polygon([(516, 342), (430, 310), (468, 392), (528, 402)],
              (246, 168, 158))
    c.polygon([(784, 342), (870, 310), (832, 392), (772, 402)],
              (246, 168, 158))

    # Cheek fur tufts.
    c.polygon([(492, 430), (428, 492), (506, 512)], orange)
    c.polygon([(808, 430), (872, 492), (794, 512)], orange)

    # Head, turned a fraction away while the eyes betray everything.
    c.gradient_ellipse(cx, cy, 196, 172, orange_light, orange_dark, 0.55)
    c.ellipse(cx - 58, cy + 96, 128, 82, cream, 0.96)
    c.ellipse(cx + 66, cy + 100, 104, 76, cream, 0.9)

    # Forehead stripes.
    for dx, tilt in ((-92, -18), (-46, -8), (0, 0), (46, 8), (92, 18)):
        c.curve((cx + dx, cy - 158), (cx + dx + tilt, cy - 116),
                (cx + dx + tilt, cy - 78), 15, stripe, 0.8)
    for side in (-1, 1):
        for i, dy in enumerate((-38, 2, 42)):
            x = cx + side * 168
            c.curve((x, cy + dy), (x - side * 40, cy + dy + 12),
                    (x - side * 66, cy + dy + 6), 13, stripe, 0.7)

    # Raised, slanted guilty brows.
    c.line(cx - 138, cy - 74, cx - 52, cy - 48, 15, stripe, 0.95)
    c.line(cx + 138, cy - 74, cx + 52, cy - 48, 15, stripe, 0.95)

    # Huge eyes glancing sideways at the viewer.
    for side in (-1, 1):
        ex = cx + side * 84
        ey = cy + 8
        c.ellipse(ex, ey, 52, 58, (255, 252, 244))
        c.ellipse(ex - 14, ey + 4, 34, 42, (64, 150, 92))
        c.ellipse(ex - 14, ey + 4, 27, 35, (38, 118, 70))
        c.ellipse(ex - 16, ey + 6, 11, 27, (24, 22, 20))
        c.ellipse(ex - 28, ey - 16, 11, 11, (255, 255, 255))
        c.ellipse(ex - 4, ey + 22, 6, 6, (255, 255, 255), 0.9)
        # Heavy upper lids pressing down in a caught-in-the-act squint.
        c.polygon([(ex - 54, ey - 34), (ex + 54, ey - 40),
                   (ex + 48, ey - 12), (ex - 48, ey - 6)], orange)
        c.curve((ex - 52, ey - 8), (ex, ey - 22), (ex + 52, ey - 14),
                7, stripe, 0.9)

    # Small nose and a tight, lopsided, lying mouth.
    c.polygon([(cx - 26, cy + 74), (cx + 26, cy + 74), (cx, cy + 100)],
              (238, 120, 128))
    c.ellipse(cx - 8, cy + 80, 9, 5, (255, 190, 190), 0.9)
    c.line(cx, cy + 100, cx - 4, cy + 116, 6, (150, 84, 62))
    c.curve((cx - 4, cy + 116), (cx - 34, cy + 128), (cx - 58, cy + 112),
            7, (150, 84, 62))
    c.curve((cx - 4, cy + 116), (cx + 26, cy + 108), (cx + 52, cy + 124),
            7, (150, 84, 62))
    # One tiny fang of panic.
    c.polygon([(cx + 34, cy + 118), (cx + 46, cy + 116), (cx + 40, cy + 138)],
              (255, 252, 244))

    # Drooping whiskers, all innocence performed badly.
    for side in (-1, 1):
        for i, dy in enumerate((66, 88, 110)):
            c.curve((cx + side * 44, cy + dy),
                    (cx + side * 150, cy + dy - 8 + i * 8),
                    (cx + side * 232, cy + dy + 26 + i * 16),
                    5, (255, 250, 238), 0.92)
    # Freckle dots where the whiskers root.
    for side in (-1, 1):
        for dx, dy in ((44, 72), (62, 84), (48, 96), (70, 100)):
            c.ellipse(cx + side * dx, cy + dy, 4, 4, stripe, 0.75)

    # Nervous sweat drops flying off the forehead sell the panic at a glance.
    for x, y, r in ((cx - 196, cy - 128, 15), (cx + 202, cy - 104, 12),
                    (cx - 228, cy - 52, 10)):
        c.polygon([(x, y - r * 1.7), (x - r * 0.78, y + r * 0.35),
                   (x + r * 0.78, y + r * 0.35)], (126, 196, 228), 0.92)
        c.ellipse(x, y + r * 0.38, r * 0.8, r * 0.72, (126, 196, 228), 0.92)
        c.ellipse(x - r * 0.3, y + r * 0.2, r * 0.26, r * 0.34,
                  (238, 250, 255), 0.95)


def render():
    c = Canvas(W, H)
    draw_kitchen(c)
    draw_props(c)
    draw_spill_and_mug(c)
    draw_tail(c)
    draw_cat(c)
    return c


def write_png(canvas, path):
    raw = bytearray()
    row_bytes = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw.extend(canvas.px[y * row_bytes:(y + 1) * row_bytes])

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h,
                                      8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out = os.environ.get("ENTRY_OUT") or "/output/entry.png"
    write_png(render(), out)


if __name__ == "__main__":
    main()
