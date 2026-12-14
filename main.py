"""Loaf Achieved: a flour-dusted robot's first sourdough.

Draws one 1024x1024 picture with a tiny standard-library rasteriser
(no Pillow in the scoring environment) and writes it as a PNG.
Scene: a small earnest kitchen robot, apron and face dusted white,
one glowing eye squinting with pride, hoisting a lopsided sourdough
loaf that sags over the edge of its board in a warm kitchen.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024

# palette
INK = (74, 44, 32)
CREAM = (255, 243, 220)
TEAL = (43, 138, 140)
TEAL_D = (30, 102, 108)
FACE = (38, 58, 66)
AMBER = (255, 190, 64)
PINK = (244, 140, 130)
RED = (201, 74, 60)
WOOD = (150, 94, 52)
WOOD_D = (116, 68, 38)
CRUST = (190, 110, 48)
CRUST_L = (226, 154, 76)
CRUST_XL = (242, 186, 110)
FLOUR = (255, 252, 244)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def hline(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(self.px[i] * (1 - a) + r * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + g * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + b * a)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            self.hline(y, x0, x1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.hline(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, rad, color, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + rad:
                dy = (y0 + rad) - y
                inset = rad - math.sqrt(max(0, rad * rad - dy * dy))
            elif y > y1 - rad:
                dy = y - (y1 - rad)
                inset = rad - math.sqrt(max(0, rad * rad - dy * dy))
            else:
                inset = 0
            self.hline(y, x0 + inset, x1 - inset, color, alpha)

    def polygon(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(y, xs[i], xs[i + 1], color, alpha)

    def thick_line(self, p1, p2, width, color, alpha=255):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(1, int(dist / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p1[0] + (p2[0] - p1[0]) * t,
                        p1[1] + (p2[1] - p1[1]) * t, width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i], pts[i + 1], width, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.thick_line(prev, p, width, color, alpha)
            prev = p

    def star(self, cx, cy, r, color, alpha=255):
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.polygon(pts, color, alpha)


def smooth_closed(pts, samples=14):
    """Catmull-Rom through closed control points, for the loaf blob."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return out


def scaled(pts, cx, cy, fx, fy=None, dx=0, dy=0):
    fy = fx if fy is None else fy
    return [(cx + (x - cx) * fx + dx, cy + (y - cy) * fy + dy) for x, y in pts]


def lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def draw():
    c = Canvas()
    rng = random.Random(20261214)

    # ---- warm kitchen wall ----
    for y in range(H):
        c.hline(y, 0, W - 1, lerp((255, 231, 190), (246, 178, 116), y / H))
    for y in range(120, 820, 92):  # faint tiles
        c.rect(0, y, W - 1, y + 3, (255, 244, 220), 70)
    for x in range(60, W, 128):
        c.rect(x, 0, x + 3, 815, (255, 244, 220), 45)

    # arched window, back left, morning light
    c.rounded_rect(66, 92, 330, 470, 120, INK)
    c.rounded_rect(78, 104, 318, 458, 110, (196, 228, 222))
    c.circle(258, 196, 46, (255, 214, 110))
    c.circle(258, 196, 62, (255, 226, 150), 90)
    c.polygon([(92, 446), (92, 402), (150, 374), (228, 410), (306, 390),
               (306, 446)], (146, 190, 150))
    c.polygon([(92, 446), (170, 420), (252, 440), (306, 424), (306, 446)],
              (120, 172, 134))
    c.rect(192, 104, 204, 458, INK)
    c.rect(78, 282, 318, 294, INK)

    # shelf with jars, back right
    c.rect(742, 300, 986, 318, WOOD_D)
    c.rect(742, 300, 986, 308, WOOD)
    for jx, jw, jh, col in [(762, 52, 92, (214, 120, 92)),
                            (832, 62, 118, (120, 168, 160)),
                            (912, 54, 84, (232, 180, 96))]:
        c.rounded_rect(jx, 300 - jh, jx + jw, 300, 12, col)
        c.rect(jx + 6, 300 - jh - 14, jx + jw - 6, 300 - jh, WOOD_D)
        c.ellipse(jx + jw / 2, 300 - jh / 2, jw * 0.3, jh * 0.26, FLOUR, 160)
    # hanging lamp
    c.thick_line((872, 0), (872, 92), 7, INK)
    c.polygon([(812, 152), (932, 152), (896, 88), (848, 88)], RED)
    for r, a in [(120, 26), (88, 36), (58, 48)]:
        c.circle(872, 168, r, (255, 220, 140), a)
    c.circle(872, 156, 20, (255, 232, 160))

    # small bunting in the top-left corner, clear of the loaf
    for i, col in enumerate([RED, TEAL, AMBER]):
        bx, by = 36 + i * 52, 30 + i * 10
        c.polygon([(bx, by), (bx + 40, by + 6), (bx + 16, by + 46)], col)

    # ---- counter ----
    c.polygon([(0, 812), (W, 812), (W, H), (0, H)], WOOD_D)
    c.polygon([(0, 812), (W, 812), (W, 862), (0, 862)], WOOD)
    c.rect(0, 858, W - 1, 866, INK, 90)
    for gx in range(40, W, 150):
        c.thick_line((gx, 824), (gx + 96, 824), 4, WOOD_D, 120)
    c.ellipse(472, 902, 300, 42, (60, 32, 20), 110)  # robot shadow
    c.ellipse(472, 884, 330, 34, FLOUR, 120)          # spilt flour

    # flour sack, right of robot
    c.polygon([(792, 884), (806, 756), (884, 742), (916, 884)], (226, 196, 150))
    c.polygon([(792, 884), (806, 756), (884, 742), (916, 884)], INK, 0)
    c.ellipse(848, 752, 44, 18, FLOUR)
    c.ellipse(848, 748, 30, 12, (255, 255, 255))
    c.rounded_rect(822, 796, 884, 846, 8, (250, 238, 210))
    c.star(853, 821, 15, CRUST)
    # rolling pin, left
    c.thick_line((86, 866), (252, 838), 40, (222, 178, 124))
    c.thick_line((62, 872), (96, 864), 18, WOOD_D)
    c.thick_line((240, 840), (276, 832), 18, WOOD_D)
    c.ellipse(168, 846, 62, 12, FLOUR, 170)

    # ---- robot arms (behind board, reaching up) ----
    for shoulder, elbow, hand in [((368, 664), (212, 528), (262, 318)),
                                  ((576, 664), (738, 508), (692, 272))]:
        c.polyline([shoulder, elbow, hand], 58, INK)
        c.polyline([shoulder, elbow, hand], 44, TEAL)
        c.circle(elbow[0], elbow[1], 30, TEAL_D)
        c.circle(elbow[0], elbow[1], 13, AMBER)
        c.circle(hand[0], hand[1], 34, INK)
        c.circle(hand[0], hand[1], 27, CREAM)
        for fx in (-16, 0, 16):  # stubby fingers gripping the board
            c.circle(hand[0] + fx, hand[1] - 24, 11, CREAM)

    # ---- board, tilted, loaf about to slide right ----
    board = [(148, 318), (858, 238), (872, 274), (164, 356)]
    c.polygon(scaled(board, 510, 297, 1.02, 1.3), INK)
    c.polygon(board, WOOD)
    c.polyline([(180, 320), (838, 248)], 5, WOOD_D, 150)
    c.polyline([(188, 340), (828, 268)], 5, WOOD_D, 110)
    c.ellipse(420, 300, 190, 14, FLOUR, 150)

    # ---- the lopsided loaf: high left, sagging droop on the right ----
    loaf_ctrl = [(262, 290), (252, 202), (330, 124), (462, 84),
                 (592, 102), (694, 160), (760, 250), (748, 344),
                 (678, 392), (612, 332), (520, 302), (392, 306)]
    loaf = smooth_closed(loaf_ctrl)
    c.polygon(scaled(loaf, 505, 232, 1.035, 1.05), INK)
    c.polygon(loaf, CRUST)
    c.polygon(scaled(loaf, 505, 232, 0.94, 0.90, -12, -16), CRUST_L)
    c.polygon(scaled(loaf, 505, 232, 0.78, 0.70, -34, -34), CRUST_XL)
    c.ellipse(408, 152, 150, 52, (255, 214, 150), 130)
    # sagging fold + creases on the droop, hanging past the board edge
    c.arc(670, 300, 62, 0.2, 2.5, 9, (146, 78, 34), 190)
    c.arc(642, 284, 88, 0.3, 2.2, 7, (146, 78, 34), 130)
    c.ellipse(702, 364, 44, 26, CRUST_L)
    # floury scoring slashes
    for sx, sy in [(356, 160), (468, 130), (576, 150)]:
        c.polyline([(sx - 44, sy + 26), (sx, sy), (sx + 48, sy - 20)], 17,
                   (146, 78, 34), 160)
        c.polyline([(sx - 44, sy + 20), (sx, sy - 6), (sx + 48, sy - 26)], 15,
                   (255, 240, 210))
    for _ in range(40):  # flour dust on crust
        c.circle(rng.uniform(300, 700), rng.uniform(104, 286),
                 rng.uniform(2, 5), FLOUR, 140)
    # steam curls, short so they stay in frame above the raised loaf
    for sx in (372, 512, 640):
        pts = [(sx + 18 * math.sin(t / 22), 76 - t) for t in range(0, 58, 6)]
        c.polyline(pts, 10, FLOUR, 170)

    # ---- robot body ----
    c.rounded_rect(348, 596, 596, 846, 84, INK)
    c.rounded_rect(360, 608, 584, 838, 76, TEAL)
    c.ellipse(472, 640, 104, 40, (96, 186, 182), 160)
    # apron, dusted white
    apron = [(402, 636), (542, 636), (574, 838), (370, 838)]
    c.polygon(scaled(apron, 472, 737, 1.04, 1.02), INK)
    c.polygon(apron, (250, 244, 228))
    c.thick_line((424, 636), (448, 584), 20, (250, 244, 228))
    c.thick_line((520, 636), (496, 584), 20, (250, 244, 228))
    c.rounded_rect(424, 748, 520, 812, 14, (238, 230, 208))
    c.arc(472, 742, 17, 0.15 * math.pi, 0.85 * math.pi, 6, RED)  # pocket stitch smile
    # little red heart on the apron bib
    c.circle(452, 686, 17, RED)
    c.circle(492, 686, 17, RED)
    c.polygon([(438, 694), (506, 694), (472, 736)], RED)
    for _ in range(44):  # flour all over the apron
        c.circle(rng.uniform(386, 560), rng.uniform(648, 830),
                 rng.uniform(2, 7), FLOUR, rng.randint(80, 180))
    # flour handprint
    for hx, hy, hr in [(404, 716, 13), (388, 692, 7), (402, 686, 7),
                       (418, 690, 7), (428, 702, 6)]:
        c.circle(hx, hy, hr, FLOUR, 220)

    # legs and big shoes, planted proudly
    c.rect(404, 830, 446, 880, TEAL_D)
    c.rect(498, 830, 540, 880, TEAL_D)
    for fx in (425, 519):
        c.ellipse(fx, 892, 62, 30, INK)
        c.ellipse(fx, 886, 56, 26, RED)
        c.ellipse(fx - 18, 876, 26, 10, (232, 120, 104))
        c.ellipse(fx + 8, 884, 30, 9, FLOUR, 180)

    # ---- robot head ----
    # no antenna: the hoisted loaf sits where it would be, and a bulb
    # poking into the crust read as a button on the bread
    c.circle(268, 486, 40, INK)                          # ear knobs
    c.circle(268, 486, 32, TEAL)
    c.circle(268, 486, 14, AMBER)
    c.circle(676, 486, 40, INK)
    c.circle(676, 486, 32, TEAL)
    c.circle(676, 486, 14, AMBER)
    c.ellipse(472, 486, 212, 158, INK)
    c.ellipse(472, 486, 200, 147, CREAM)
    c.ellipse(410, 398, 120, 44, (255, 252, 240), 170)
    # face screen
    c.rounded_rect(330, 402, 614, 574, 78, INK)
    c.rounded_rect(340, 412, 604, 564, 70, FACE)
    c.ellipse(472, 438, 118, 30, (84, 116, 122), 130)
    # left eye: wide, glowing, hopeful
    for r, a in [(58, 50), (44, 80)]:
        c.circle(416, 486, r, AMBER, a)
    c.circle(416, 486, 34, AMBER)
    c.circle(416, 490, 17, INK)
    c.circle(404, 472, 10, FLOUR)
    c.circle(430, 500, 5, FLOUR, 200)
    # right eye: squinting with pride (happy arc)
    for r, a in [(52, 45)]:
        c.circle(532, 486, r, AMBER, a)
    c.arc(532, 500, 34, math.pi * 1.08, math.pi * 1.92, 17, AMBER)
    # raised brows
    c.arc(416, 446, 42, math.pi * 1.15, math.pi * 1.8, 10, FLOUR, 220)
    c.arc(532, 446, 42, math.pi * 1.2, math.pi * 1.85, 10, FLOUR, 220)
    # proud little open smile
    c.ellipse(474, 540, 34, 24, INK)
    c.ellipse(474, 550, 22, 12, PINK)
    c.rect(446, 518, 502, 536, FACE)
    c.arc(474, 522, 34, 0.1 * math.pi, 0.9 * math.pi, 9, FLOUR)
    # cheeks
    c.ellipse(372, 534, 28, 16, PINK, 190)
    c.ellipse(578, 534, 28, 16, PINK, 190)
    # flour dusted all over the face and head
    for _ in range(36):
        ang, rad = rng.uniform(0, 6.28), rng.uniform(0, 1)
        c.circle(472 + 196 * rad * math.cos(ang), 486 + 142 * rad * math.sin(ang),
                 rng.uniform(2, 7), FLOUR, rng.randint(60, 150))
    c.ellipse(356, 398, 58, 26, FLOUR, 215)   # big splodge, top-left of head
    c.ellipse(596, 566, 46, 20, FLOUR, 200)
    c.ellipse(388, 556, 34, 15, FLOUR, 190)

    # flour cloud puffs around the triumph
    for cx, cy, r in [(238, 640, 40), (286, 676, 30), (706, 648, 42),
                      (664, 690, 28), (322, 872, 34), (636, 876, 36)]:
        c.ellipse(cx, cy, r, r * 0.62, FLOUR, 100)
        c.ellipse(cx - r // 3, cy - r // 4, r * 2 // 3, r * 0.42, FLOUR, 110)
    for _ in range(90):  # drifting flour motes
        c.circle(rng.uniform(180, 780), rng.uniform(120, 880),
                 rng.uniform(2, 5), FLOUR, rng.randint(70, 170))

    # sparkles: the punchline glints
    for sx, sy, sr in [(196, 168, 30), (806, 196, 34), (852, 452, 24),
                       (150, 470, 22), (724, 92, 22)]:
        c.star(sx, sy, sr, (255, 205, 84))
        c.star(sx, sy, sr * 0.55, (255, 238, 170))

    return c


def write_png(canvas, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += canvas.px[y * W * 3:(y + 1) * W * 3]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    if len(png) > 1024 * 1024:
        raise ValueError("PNG is %d bytes, over the 1 MiB gate" % len(png))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(draw(), os.path.join(out_dir, "entry.png"))
    print("wrote entry.png: %dx%d, %d bytes" % (W, H, size))


if __name__ == "__main__":
    main()
