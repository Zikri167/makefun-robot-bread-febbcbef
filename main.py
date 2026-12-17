#!/usr/bin/env python3
"""A tiny flour-dusted robot proudly hoisting a hilariously lopsided loaf.

Pure standard library. Draws at 2x supersampling with a small scanline
rasterizer, box-downsamples to 1024x1024, and writes a PNG with zlib.
Deterministic: every speckle comes from a fixed-seed generator.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS


def mix(a, b, t):
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= W:
            x1 = W - 1
        if x1 < x0:
            return
        n = x1 - x0 + 1
        i = (y * W + x0) * 3
        self.buf[i:i + n * 3] = bytes(col) * n

    def vgrad(self, top, bottom, y0=0, y1=SIZE):
        ya, yb = int(y0 * SS), int(y1 * SS)
        for y in range(ya, yb):
            t = (y - ya) / max(1, yb - ya - 1)
            self.span(y, 0, W - 1, mix(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, col):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if dy < -1.0 or dy > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, int(cx - dx), int(cx + dx), col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def capsule(self, x1, y1, x2, y2, r, col):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(2.0, r * 0.45)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col)

    def bezier(self, p0, p1, p2, p3, r0, r1, col):
        steps = 42
        for i in range(steps + 1):
            t = i / steps
            u = 1.0 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            self.circle(x, y, r0 + (r1 - r0) * t, col)

    def poly(self, pts, col):
        scaled = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in scaled]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(scaled)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                ax, ay = scaled[i]
                bx, by = scaled[(i + 1) % n]
                if ay == by:
                    continue
                if (ay <= y < by) or (by <= y < ay):
                    nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]), col)

    def rot_ellipse(self, cx, cy, rx, ry, deg, top, bottom):
        """Rotated ellipse filled with a vertical two-stop gradient."""
        ang = math.radians(deg)
        ca, sa = math.cos(ang), math.sin(ang)
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        ext = math.hypot(rx, ry)
        y0, y1 = int(cy - ext), int(cy + ext)
        # (u/rx)^2 + (v/ry)^2 <= 1 with u = ca*px + sa*py, v = -sa*px + ca*py
        # => A*px^2 + B*px + C <= 0 for each row (py known).
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        for y in range(y0, y1 + 1):
            py = y - cy
            B = 2.0 * py * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            C = (sa * py / rx) ** 2 + (ca * py / ry) ** 2 - 1.0
            disc = B * B - 4.0 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            xa = cx + (-B - root) / (2.0 * A)
            xb = cx + (-B + root) / (2.0 * A)
            t = (y - (cy - ry)) / (2.0 * ry)
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            self.span(y, int(xa), int(xb), mix(top, bottom, t ** 1.15))


# Palette
CREAM_TOP = (250, 238, 210)
CREAM_BOT = (244, 217, 170)
FLOOR = (233, 196, 143)
FLOOR_LINE = (205, 158, 102)
TEAL_DARK = (18, 105, 110)
TEAL = (45, 168, 166)
TEAL_LIGHT = (110, 214, 203)
MINT = (196, 242, 228)
CORAL = (244, 114, 92)
INK = (33, 52, 58)
WHITE = (255, 253, 246)
APRON = (252, 240, 214)
APRON_SHADE = (238, 216, 178)
CRUST_DARK = (146, 82, 32)
CRUST_TOP = (238, 172, 84)
CRUST_BOT = (184, 108, 42)
CRUST_PALE = (250, 216, 150)
SLASH = (252, 231, 188)
BLUSH = (250, 160, 140)
STEAM = (255, 250, 238)


def draw_background(c):
    c.vgrad(CREAM_TOP, CREAM_BOT, 0, 806)
    c.vgrad(FLOOR, (222, 178, 120), 806, SIZE)
    # counter edge
    for i in range(5):
        c.ellipse(512, 806, 560, 3, FLOOR_LINE)
    # soft warm glow behind the loaf
    for r, col in ((440, (248, 231, 196)), (368, (249, 234, 202)),
                   (296, (250, 237, 208))):
        c.ellipse(516, 322, r, r * 0.82, col)
    # ground shadow, layered for softness
    for rx, ry, col in ((330, 46, (226, 188, 134)), (290, 40, (214, 170, 112)),
                        (245, 34, (200, 152, 96))):
        c.ellipse(512, 902, rx, ry, col)


def draw_props(c, rng):
    # flour sack at lower left: squat rounded body, folded cuff, flour mound
    c.ellipse(196, 856, 76, 52, (206, 178, 134))
    c.ellipse(196, 850, 70, 48, (226, 202, 162))
    c.ellipse(168, 838, 34, 30, (238, 218, 182))
    c.poly([(140, 818), (252, 818), (262, 786), (132, 786)], (196, 166, 122))
    c.poly([(140, 818), (252, 818), (256, 800), (136, 800)], (222, 198, 158))
    c.ellipse(196, 788, 58, 16, (240, 222, 188))
    c.ellipse(196, 784, 46, 13, WHITE)
    c.circle(182, 776, 12, WHITE)
    c.circle(210, 778, 10, WHITE)
    # spilled flour puddle + footprints trailing to the robot
    c.ellipse(300, 906, 86, 18, (250, 242, 224))
    c.ellipse(268, 898, 40, 12, WHITE)
    for x, y, r in ((368, 918, 13), (416, 906, 12), (462, 920, 11)):
        c.ellipse(x, y, r, r * 0.55, (250, 242, 224))
    # rolling pin at lower right
    c.capsule(742, 912, 902, 884, 24, (170, 116, 66))
    c.capsule(742, 912, 902, 884, 21, (196, 140, 86))
    c.capsule(742, 912, 902, 884, 15, (222, 172, 116))
    c.capsule(706, 918, 748, 911, 10, (160, 104, 60))
    c.capsule(896, 885, 940, 877, 10, (160, 104, 60))
    c.ellipse(812, 892, 34, 8, (250, 242, 224))


def draw_loaf(c, rng):
    # The joke: one huge proud dome, one shriveled little end, tilted hard.
    # dark rim first, slightly larger, for a crisp silhouette
    c.rot_ellipse(578, 288, 316, 202, 17, CRUST_DARK, CRUST_DARK)
    c.rot_ellipse(292, 414, 138, 92, 17, CRUST_DARK, CRUST_DARK)
    # shriveled end drooping low on the left (drawn first, dome overlaps seam)
    c.rot_ellipse(292, 414, 128, 84, 17, (226, 152, 72), (172, 100, 40))
    # main dome swelling high on the right
    c.rot_ellipse(578, 288, 306, 193, 17, CRUST_TOP, CRUST_BOT)
    # pale floury crown highlight, nested for softness
    for k, col in ((1.0, (240, 182, 98)), (0.78, (244, 192, 112)),
                   (0.55, (248, 204, 130))):
        c.rot_ellipse(632, 216, 196 * k, 96 * k, 17, col, col)
    # crease where the shriveled end gives up
    c.bezier((396, 344), (368, 398), (374, 452), (412, 494), 9, 6,
             (160, 92, 36))
    c.bezier((344, 384), (326, 422), (332, 458), (360, 488), 6, 4,
             (166, 98, 40))
    # scoring slashes curving like a grin, shrinking toward the sad end
    slashes = [
        ((756, 292), (688, 228), (588, 210), (500, 252), 17),
        ((696, 386), (624, 328), (536, 318), (462, 354), 14),
        ((462, 412), (412, 382), (364, 382), (328, 404), 9),
    ]
    for x0, x1, x2, x3, r in slashes:
        c.bezier(x0, x1, x2, x3, r, r * 0.55, (198, 124, 52))
        c.bezier((x0[0], x0[1] - 7), (x1[0], x1[1] - 9),
                 (x2[0], x2[1] - 9), (x3[0], x3[1] - 7),
                 r * 0.72, r * 0.4, SLASH)
    # crust speckle
    for _ in range(340):
        x = rng.uniform(190, 850)
        y = rng.uniform(120, 500)
        # keep speckles roughly inside the loaf silhouette
        dx, dy = x - 578, y - 288
        u = dx * 0.956 + dy * 0.292
        v = -dx * 0.292 + dy * 0.956
        in_dome = (u / 296) ** 2 + (v / 184) ** 2 < 1.0
        dx2, dy2 = x - 292, y - 414
        u2 = dx2 * 0.956 + dy2 * 0.292
        v2 = -dx2 * 0.292 + dy2 * 0.956
        in_end = (u2 / 120) ** 2 + (v2 / 76) ** 2 < 1.0
        if in_dome or in_end:
            r = rng.uniform(2.0, 5.0)
            col = (206, 134, 58) if rng.random() < 0.6 else (244, 196, 118)
            c.circle(x, y, r, col)
    # a dusting of flour on the crown
    for _ in range(60):
        x = rng.uniform(440, 780)
        y = rng.uniform(130, 240)
        c.circle(x, y, rng.uniform(2.0, 4.5), (252, 238, 210))


def draw_steam(c):
    # two curls and one small heart of steam
    c.bezier((700, 108), (672, 76), (726, 54), (700, 20), 11, 6, STEAM)
    c.bezier((470, 88), (444, 58), (496, 40), (472, 10), 10, 5, STEAM)
    hx, hy = 588, 58
    c.circle(hx - 17, hy - 8, 19, (250, 196, 178))
    c.circle(hx + 17, hy - 8, 19, (250, 196, 178))
    c.poly([(hx - 34, hy - 2), (hx + 34, hy - 2), (hx, hy + 40)],
           (250, 196, 178))


def draw_robot(c, rng):
    # legs: one planted, one tiptoeing under the load
    c.capsule(468, 806, 452, 872, 21, TEAL_DARK)
    c.capsule(468, 806, 452, 872, 14, TEAL)
    c.capsule(556, 806, 592, 862, 21, TEAL_DARK)
    c.capsule(556, 806, 592, 862, 14, TEAL)
    # feet: flat shoe left, pointed tiptoe right
    c.ellipse(438, 890, 52, 22, TEAL_DARK)
    c.ellipse(438, 884, 48, 19, (24, 128, 134))
    c.rot_ellipse(612, 884, 46, 19, 32, TEAL_DARK, TEAL_DARK)
    c.rot_ellipse(610, 879, 42, 16, 32, (24, 128, 134), (24, 128, 134))

    # arms reaching up to the loaf underside (behind body, over loaf bottom)
    c.capsule(428, 688, 330, 512, 24, TEAL_DARK)
    c.capsule(428, 688, 330, 512, 16, TEAL)
    c.capsule(596, 688, 688, 520, 24, TEAL_DARK)
    c.capsule(596, 688, 688, 520, 16, TEAL)
    # left hand: three stubby fingers spread under the droopy end
    for fx, fy in ((296, 500), (322, 486), (350, 492)):
        c.capsule(326, 514, fx, fy, 13, TEAL_DARK)
        c.capsule(326, 514, fx, fy, 8, TEAL_LIGHT)
    # right hand: one comically oversized oven mitt
    c.rot_ellipse(700, 500, 58, 74, -24, (196, 74, 58), (196, 74, 58))
    c.rot_ellipse(700, 500, 50, 66, -24, CORAL, (232, 96, 76))
    c.rot_ellipse(652, 528, 26, 34, 38, CORAL, CORAL)  # thumb
    for i in range(3):  # mitt quilting
        c.bezier((664 + i * 8, 452 + i * 34), (700, 470 + i * 34),
                 (724, 470 + i * 34), (742, 452 + i * 34), 4, 4,
                 (214, 88, 70))
    c.rot_ellipse(684, 552, 42, 17, -24, APRON_SHADE, APRON_SHADE)
    c.rot_ellipse(684, 548, 38, 13, -24, APRON, APRON)  # mitt cuff band

    # body, leaning a touch against the tilt
    c.ellipse(512, 726, 128, 118, TEAL_DARK)
    c.ellipse(512, 720, 120, 110, TEAL)
    c.ellipse(470, 676, 62, 52, TEAL_LIGHT)
    # apron
    c.poly([(446, 668), (578, 668), (604, 822), (420, 822)], APRON_SHADE)
    c.poly([(454, 668), (570, 668), (594, 814), (430, 814)], APRON)
    c.capsule(446, 668, 578, 668, 9, CORAL)          # waist strap
    c.poly([(484, 744), (544, 744), (538, 796), (490, 796)], APRON_SHADE)
    c.poly([(490, 750), (538, 750), (533, 790), (495, 790)], (255, 248, 230))
    c.circle(512, 700, 10, CORAL)                    # apron button heart-ish
    c.circle(504, 694, 7, CORAL)
    c.circle(520, 694, 7, CORAL)

    # neck + head
    c.ellipse(512, 622, 34, 26, TEAL_DARK)
    c.ellipse(512, 540, 138, 122, TEAL_DARK)
    c.ellipse(512, 534, 130, 114, TEAL)
    c.ellipse(452, 486, 66, 46, TEAL_LIGHT)
    # ear knobs
    c.circle(380, 548, 24, TEAL_DARK)
    c.circle(380, 548, 16, CORAL)
    c.circle(644, 548, 24, TEAL_DARK)
    c.circle(644, 548, 16, CORAL)
    # face plate
    c.ellipse(512, 556, 104, 88, MINT)
    # eyes looking up at the loaf, huge and proud
    for ex in (466, 558):
        c.ellipse(ex, 540, 30, 38, WHITE)
        c.ellipse(ex + 3, 524, 19, 26, INK)
        c.circle(ex - 3, 512, 7, WHITE)
        c.circle(ex + 10, 534, 4, WHITE)
    # raised happy brows
    c.bezier((434, 492), (458, 476), (482, 476), (498, 490), 6, 6, INK)
    c.bezier((526, 490), (542, 476), (566, 476), (590, 492), 6, 6, INK)
    # open proud grin
    c.bezier((470, 592), (492, 624), (534, 624), (556, 590), 9, 9, INK)
    c.poly([(482, 600), (544, 600), (530, 622), (496, 622)], (146, 62, 62))
    c.ellipse(513, 616, 18, 8, (240, 130, 130))
    # blush
    c.ellipse(424, 584, 24, 14, BLUSH)
    c.ellipse(600, 584, 24, 14, BLUSH)

    # chef hat, slipped sideways over one side of the dome
    c.rot_ellipse(428, 442, 86, 30, -18, (232, 224, 208), (232, 224, 208))
    for hx, hy, hr in ((382, 404, 44), (430, 380, 54), (480, 402, 42),
                       (428, 416, 48)):
        c.circle(hx, hy, hr, (238, 232, 218))
    for hx, hy, hr in ((386, 398, 40), (432, 374, 50), (480, 396, 38),
                       (430, 410, 44)):
        c.circle(hx, hy, hr, WHITE)
    c.rot_ellipse(430, 438, 82, 26, -18, WHITE, (244, 238, 224))
    # hat fold creases so it reads as cloth, not a cloud
    c.bezier((398, 420), (404, 398), (402, 382), (392, 368), 4, 3,
             (226, 218, 200))
    c.bezier((452, 414), (458, 392), (456, 374), (446, 360), 4, 3,
             (226, 218, 200))

    # antenna poking out the other side, ball glowing with pride
    c.capsule(596, 452, 640, 398, 8, TEAL_DARK)
    c.circle(646, 390, 20, CORAL)
    c.circle(639, 382, 7, (255, 196, 178))

    # flour dust: a smudge on one cheek edge, a dab on the nose, splats
    c.ellipse(602, 574, 20, 14, WHITE)
    c.ellipse(618, 556, 11, 9, WHITE)
    c.circle(512, 568, 7, WHITE)
    c.ellipse(440, 402, 26, 16, (252, 246, 232))
    for _ in range(46):
        x = rng.uniform(448, 582)
        y = rng.uniform(676, 812)
        c.circle(x, y, rng.uniform(2.5, 6.0), WHITE)
    for _ in range(22):
        x = rng.uniform(392, 640)
        y = rng.uniform(440, 640)
        if (x - 512) ** 2 / 130 ** 2 + (y - 534) ** 2 / 114 ** 2 < 1.0:
            c.circle(x, y, rng.uniform(2.0, 4.5), (252, 248, 236))
    # one flying sweat drop: this loaf is HEAVY
    c.poly([(618, 414), (604, 450), (632, 450)], (140, 205, 235))
    c.circle(618, 452, 15, (140, 205, 235))
    c.circle(612, 446, 5, (205, 238, 252))
    # little flour cloud at the feet
    for fx, fy, fr in ((404, 896, 22), (452, 906, 17), (636, 894, 20),
                       (592, 908, 15)):
        c.ellipse(fx, fy, fr, fr * 0.55, (252, 246, 230))


def render():
    rng = random.Random(20261217)
    c = Canvas()
    draw_background(c)
    draw_props(c, rng)
    draw_loaf(c, rng)
    draw_steam(c)
    draw_robot(c, rng)
    return downsample(c.buf)


def downsample(buf):
    out = bytearray(SIZE * SIZE * 3)
    stride = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1]
                          + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2]
                          + buf[i1 + 5]) >> 2
            o += 3
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    row = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    rgb = render()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", rgb)
    except OSError:
        write_png(os.path.join(os.getcwd(), "entry.png"), rgb)


if __name__ == "__main__":
    main()
