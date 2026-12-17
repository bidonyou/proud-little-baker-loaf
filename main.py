#!/usr/bin/env python3
"""Proud Little Baker: a tiny flour-dusted kitchen robot hoists a
hilariously lopsided sourdough loaf overhead like a trophy.

Pure standard library. Draws a 1024x1024 PNG (rendered at 2x and
box-downsampled for anti-aliasing) and writes it to /output/entry.png
(or to argv[1] when given, for local testing).
"""
import math
import os
import random
import struct
import sys
import zlib

W = H = 1024
S = 2                      # supersample factor
CW, CH = W * S, H * S

# palette -----------------------------------------------------------------
INK      = (58, 44, 40)    # warm outline brown
WALL_TOP = (247, 205, 150)
WALL_BOT = (252, 236, 205)
FLOOR    = (176, 122, 79)
FLOOR_D  = (150, 100, 62)
RUG      = (224, 122, 95)
RUG_D    = (198, 96, 74)
TEAL     = (43, 138, 140)
TEAL_D   = (30, 104, 110)
TEAL_L   = (110, 196, 190)
CREAM    = (255, 246, 226)
FACE     = (38, 74, 82)
CORAL    = (232, 102, 84)
PINK     = (248, 168, 152)
GOLD     = (222, 158, 74)
GOLD_D   = (186, 116, 48)
GOLD_L   = (244, 198, 120)
CRUMB    = (250, 228, 178)
WHITE    = (255, 252, 246)
WOOD     = (146, 96, 58)
WOOD_D   = (116, 72, 40)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)
        self.mask = None          # optional {y: (x0, x1)} clip, supersampled

    def set_mask(self, pts):
        """Clip later drawing to the polygon through pts (1024-space)."""
        pts = [(x * S, y * S) for x, y in pts]
        self.mask = {}
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) >= 2:
                self.mask[yy] = (int(min(xs)), int(max(xs)))

    def clear_mask(self):
        self.mask = None

    def _span(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= CH:
            return
        if self.mask is not None:
            m = self.mask.get(y)
            if m is None:
                return
            x0 = max(x0, m[0]); x1 = min(x1, m[1])
        x0 = max(0, x0); x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(rgb) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = rgb
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i]     = int(r * a + px[i] * ia)
                px[i + 1] = int(g * a + px[i + 1] * ia)
                px[i + 2] = int(b * a + px[i + 2] * ia)

    def vgrad(self, y0, y1, top, bot):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, (y1 - y0))
            rgb = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self._span(yy, 0, CW - 1, rgb, 255)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=255):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def rrect(self, x, y, w, h, r, rgb, alpha=255):
        x, y, w, h, r = x * S, y * S, w * S, h * S, r * S
        for yy in range(int(y), int(y + h) + 1):
            if yy < y + r:
                dy = (y + r) - yy
            elif yy > y + h - r:
                dy = yy - (y + h - r)
            else:
                dy = 0
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
            self._span(yy, int(x + inset), int(x + w - inset), rgb, alpha)

    def poly(self, pts, rgb, alpha=255):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i]), int(xs[i + 1]), rgb, alpha)

    def capsule(self, x1, y1, x2, y2, w, rgb, alpha=255):
        # thick line: sample circles along the segment (cheap, smooth)
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / (w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, rgb, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, w, rgb, alpha=255):
        steps = 48
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], w, rgb, alpha)
            prev = p

    def blob(self, segs, rgb, alpha=255, grow=0.0):
        """Closed shape from cubic bezier segments [(p0,c1,c2,p1), ...]."""
        pts = []
        for p0, c1, c2, p1 in segs:
            for i in range(28):
                t = i / 28
                mt = 1 - t
                x = mt**3*p0[0] + 3*mt*mt*t*c1[0] + 3*mt*t*t*c2[0] + t**3*p1[0]
                y = mt**3*p0[1] + 3*mt*mt*t*c1[1] + 3*mt*t*t*c2[1] + t**3*p1[1]
                pts.append((x, y))
        if grow:
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            pts = [(cx + (x - cx) * (1 + grow), cy + (y - cy) * (1 + grow))
                   for x, y in pts]
        self.poly(pts, rgb, alpha)
        return pts

    def sparkle(self, cx, cy, r, rgb, alpha=255):
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, rgb, alpha)

    def downsample(self):
        out = bytearray(W * H * 3)
        px = self.px
        for y in range(H):
            r0 = (2 * y) * CW * 3
            r1 = (2 * y + 1) * CW * 3
            o = y * W * 3
            for x in range(W):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                j = o + 3 * x
                out[j]     = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
                out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
                out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def draw():
    c = Canvas()
    rng = random.Random(20261217)

    # ---- room ------------------------------------------------------------
    c.vgrad(0, 830, WALL_TOP, WALL_BOT)
    c.vgrad(830, 1024, FLOOR, FLOOR_D)
    for i in range(6):                       # floor plank seams
        y = 856 + i * 32
        c.capsule(0, y, 1024, y, 3, FLOOR_D, 120)
    # round window, top left
    c.circle(150, 170, 104, INK)
    c.circle(150, 170, 94, (178, 224, 228))
    c.circle(112, 132, 30, (255, 224, 130))
    c.ellipse(180, 196, 52, 20, WHITE, 200)
    c.ellipse(112, 216, 40, 16, WHITE, 170)
    c.capsule(150, 76, 150, 264, 10, INK)
    c.capsule(56, 170, 244, 170, 10, INK)
    # shelf with jars, right
    c.rrect(792, 300, 196, 16, 7, WOOD)
    c.rrect(792, 300, 196, 16, 7, INK, 0)
    for jx, jh, jc in ((820, 62, TEAL_L), (878, 80, CORAL), (934, 54, GOLD_L)):
        c.rrect(jx - 24, 300 - jh, 48, jh, 12, jc)
        c.rrect(jx - 26, 292 - jh, 52, 14, 6, WOOD_D)
        c.ellipse(jx, 300 - jh / 2, 15, jh / 3, WHITE, 70)
    # bunting peeking in at the top corners only (loaf owns the middle)
    for i, x in enumerate((262, 318, 662, 718)):
        y = 18 + (14 if i % 2 else 0)
        col = (CORAL, TEAL, GOLD, CORAL)[i]
        c.poly([(x, y), (x + 42, y + 2), (x + 21, y + 42)], col, 235)
    # warm spotlight + rug
    c.ellipse(512, 560, 430, 460, WHITE, 44)
    c.ellipse(512, 930, 360, 74, RUG_D)
    c.ellipse(512, 922, 340, 66, RUG)
    c.ellipse(512, 922, 250, 44, (236, 150, 122))

    # ---- stool ------------------------------------------------------------
    c.ellipse(512, 952, 190, 26, INK, 60)          # ground shadow
    for lx, tilt in ((430, -26), (594, 26)):
        c.capsule(lx, 800, lx + tilt, 946, 26, WOOD_D)
        c.capsule(lx, 800, lx + tilt, 946, 15, WOOD)
    c.capsule(420, 892, 604, 892, 13, WOOD_D)
    c.ellipse(512, 792, 168, 34, INK)
    c.ellipse(512, 784, 168, 34, WOOD)
    c.ellipse(512, 778, 140, 25, (172, 118, 72))

    # ---- robot legs (one tiptoe on stool, one kicked back) ---------------
    c.capsule(478, 716, 486, 786, 40, INK)          # standing leg
    c.capsule(478, 716, 486, 786, 29, TEAL_D)
    c.capsule(466, 770, 522, 792, 34, INK)          # tiptoe shoe, heel up
    c.capsule(468, 766, 520, 788, 25, CORAL)
    c.capsule(552, 714, 640, 762, 40, INK)          # kicked leg
    c.capsule(552, 714, 640, 762, 29, TEAL_D)
    c.capsule(640, 762, 688, 724, 40, INK)
    c.capsule(640, 762, 688, 724, 29, TEAL_D)
    c.ellipse(700, 716, 42, 18, INK)                # kicked shoe
    c.ellipse(702, 712, 40, 16, CORAL)

    # ---- arms reaching up (behind loaf, in front of body sides) ----------
    for sx, hx, hy in ((402, 322, 318), (622, 712, 374)):
        c.capsule(sx, 596, (sx + hx) / 2 - 14, 452, 46, INK)
        c.capsule(sx, 596, (sx + hx) / 2 - 14, 452, 34, TEAL)
        c.capsule((sx + hx) / 2 - 14, 452, hx, hy, 42, INK)
        c.capsule((sx + hx) / 2 - 14, 452, hx, hy, 30, TEAL_L)

    # ---- body -------------------------------------------------------------
    body = [((412, 560), (404, 660), (424, 726), (470, 742)),
            ((470, 742), (520, 754), (566, 750), (596, 730)),
            ((596, 730), (626, 700), (624, 612), (606, 556)),
            ((606, 556), (560, 528), (452, 530), (412, 560))]
    c.blob(body, INK, grow=0.035)
    c.blob(body, TEAL)
    c.ellipse(462, 620, 52, 96, TEAL_L, 90)         # side light
    # apron
    apron = [((452, 586), (446, 668), (458, 718), (492, 730)),
             ((492, 730), (534, 738), (566, 726), (576, 700)),
             ((576, 700), (584, 650), (580, 606), (568, 584)),
             ((568, 584), (528, 570), (486, 572), (452, 586))]
    c.blob(apron, CREAM)
    c.capsule(452, 590, 420, 548, 12, CREAM)         # apron straps
    c.capsule(570, 588, 602, 548, 12, CREAM)
    c.rrect(478, 664, 66, 46, 10, (244, 230, 198))  # pocket
    c.arc(511, 664, 33, 12, 0, 180, 5, (214, 196, 158))
    # flour handprint on the apron (pale gold so it reads on cream)
    c.ellipse(512, 626, 17, 20, (233, 205, 160), 255)
    for fx, fy in ((490, 600), (503, 592), (517, 592), (530, 600)):
        c.capsule(fx, fy + 16, fx, fy, 9, (233, 205, 160), 255)
    c.ellipse(512, 626, 12, 15, WHITE, 200)
    # neckerchief
    c.poly([(452, 540), (574, 540), (512, 596)], CORAL)
    c.circle(512, 544, 17, (206, 80, 64))
    c.circle(506, 538, 6, (240, 140, 120))

    # ---- head -------------------------------------------------------------
    c.capsule(512, 402, 512, 372, 12, TEAL_D)        # antenna stem (squished)
    c.ellipse(356, 486, 30, 44, INK)                # ears
    c.ellipse(668, 486, 30, 44, INK)
    c.ellipse(358, 486, 20, 34, CORAL)
    c.ellipse(666, 486, 20, 34, CORAL)
    c.rrect(362, 382, 300, 196, 92, INK)
    c.rrect(370, 390, 284, 180, 86, CREAM)
    c.ellipse(440, 428, 96, 40, WHITE, 160)         # head sheen
    c.rrect(398, 416, 228, 132, 60, FACE)           # face screen
    # eyes looking up at the loaf, sparkling with pride
    for ex in (462, 562):
        c.ellipse(ex, 468, 30, 38, WHITE)
        c.ellipse(ex, 446, 17, 23, (26, 34, 40))
        c.circle(ex - 6, 437, 7, WHITE)
        c.circle(ex + 7, 456, 4, WHITE)
    c.arc(462, 428, 36, 18, 205, 335, 7, CREAM)      # raised brows
    c.arc(562, 428, 36, 18, 205, 335, 7, CREAM)
    # open proud grin
    c.blob([((472, 502), (486, 544), (538, 544), (552, 502)),
            ((552, 502), (530, 516), (494, 516), (472, 502))], (120, 52, 44))
    c.ellipse(512, 528, 22, 10, (236, 128, 116))    # tongue
    # one bead of effort by the temple
    c.blob([((634, 430), (646, 452), (648, 466), (634, 472)),
            ((634, 472), (620, 466), (622, 452), (634, 430))], (140, 205, 225))
    c.ellipse(428, 512, 24, 14, PINK, 220)          # cheeks
    c.ellipse(596, 512, 24, 14, PINK, 220)

    # ---- squished chef hat, slipping sideways under the loaf -------------
    for hx, hy, hr in ((424, 392, 48), (512, 360, 58), (600, 386, 50),
                       (648, 410, 34)):
        c.circle(hx, hy, hr + 5, INK)
    for hx, hy, hr in ((424, 392, 48), (512, 360, 58), (600, 386, 50),
                       (648, 410, 34)):
        c.circle(hx, hy, hr, WHITE)
    c.ellipse(486, 344, 30, 16, WHITE, 170)
    c.capsule(436, 408, 602, 394, 36, INK)          # slipping hat band
    c.capsule(438, 406, 600, 392, 27, (238, 232, 220))
    for i in range(5):                              # hat band pleats
        px = 466 + i * 32
        py = 404 - i * 2.6
        c.capsule(px, py - 9, px + 2, py + 9, 5, (206, 198, 182))

    # ---- the lopsided loaf, hoisted like a trophy -------------------------
    # lopsided on purpose: proud high dome on the left, the right side
    # bulging out and drooping well below the left, bottom sagging
    loaf = [((262, 296), (232, 188), (308, 102), (438, 90)),
            ((438, 90), (552, 80), (632, 112), (700, 168)),
            ((700, 168), (792, 232), (806, 336), (748, 394)),
            ((748, 394), (688, 430), (596, 392), (500, 366)),
            ((500, 366), (408, 342), (282, 340), (262, 296))]
    c.blob(loaf, INK, grow=0.022)
    loaf_pts = c.blob(loaf, GOLD)
    c.set_mask(loaf_pts)
    # drooping right bulge shading + top light + flour dusting
    c.ellipse(712, 318, 100, 82, GOLD_D, 140)
    c.ellipse(440, 142, 200, 60, GOLD_L, 150)
    c.ellipse(348, 232, 90, 86, GOLD_L, 80)
    c.ellipse(560, 374, 230, 34, GOLD_D, 72)
    c.ellipse(430, 118, 130, 30, WHITE, 110)
    c.ellipse(586, 140, 84, 24, WHITE, 80)
    # scoring slashes (pale crumb showing through), tilting with the loaf
    for sx, sy, ang in ((364, 176, -34), (482, 148, -26), (598, 170, -14)):
        dx, dy = 58 * math.cos(math.radians(ang)), 58 * math.sin(math.radians(ang))
        c.capsule(sx - dx, sy - dy, sx + dx, sy + dy, 30, GOLD_D, 160)
        c.capsule(sx - dx, sy - dy - 4, sx + dx, sy + dy - 4, 19, CRUMB)
    # a crack where the bulge is giving up
    c.capsule(664, 252, 702, 292, 8, GOLD_D, 210)
    c.capsule(702, 292, 688, 334, 8, GOLD_D, 210)
    c.capsule(688, 334, 706, 362, 6, GOLD_D, 180)
    c.clear_mask()
    # wobble lines: the whole loaf is teetering
    c.arc(512, 260, 322, 205, -36, -16, 6, (150, 110, 80), 130)
    c.arc(512, 260, 346, 226, -33, -19, 5, (150, 110, 80), 90)
    # hands gripping the loaf
    for hx, hy in ((322, 318), (712, 374)):
        c.circle(hx, hy, 30, INK)
        c.circle(hx, hy, 24, CREAM)
        for f in (-14, 0, 14):
            c.capsule(hx + f, hy - 8, hx + f, hy - 30, 11, CREAM)
    # soft steam puffs + sparkles of triumph
    for sx, sy, sr in ((404, 58, 20), (548, 44, 24), (676, 64, 17)):
        c.ellipse(sx, sy, sr * 1.5, sr * 0.62, WHITE, 120)
        c.ellipse(sx + 8, sy - 12, sr, sr * 0.5, WHITE, 90)
    for sx, sy, sr in ((226, 140, 26), (848, 168, 30), (872, 428, 20),
                       (188, 330, 18), (776, 74, 18), (150, 470, 14)):
        c.sparkle(sx, sy, sr, (255, 205, 92))
        c.sparkle(sx, sy, sr * 0.45, WHITE)

    # ---- flour dust: on the robot, in the air, on the floor --------------
    for _ in range(70):
        x = rng.uniform(330, 700)
        y = rng.uniform(340, 760)
        c.circle(x, y, rng.uniform(2.5, 6), WHITE, rng.randint(70, 165))
    for _ in range(46):
        x = rng.uniform(180, 850)
        y = rng.uniform(90, 560)
        c.circle(x, y, rng.uniform(2, 5), WHITE, rng.randint(60, 150))
    for _ in range(38):
        x = rng.uniform(240, 790)
        y = rng.uniform(880, 990)
        c.ellipse(x, y, rng.uniform(6, 20), rng.uniform(2.5, 5), WHITE,
                  rng.randint(70, 160))
    c.ellipse(512, 356, 90, 20, WHITE, 120)         # flour cap on the hat

    # ---- props: flour sack + rolling pin ----------------------------------
    sack = [((118, 962), (104, 884), (128, 842), (176, 836)),
            ((176, 836), (224, 830), (248, 884), (240, 962)),
            ((240, 962), (196, 976), (152, 974), (118, 962))]
    c.blob(sack, INK, grow=0.03)
    c.blob(sack, (238, 222, 192))
    c.ellipse(178, 842, 52, 17, WHITE)              # flour mound
    c.ellipse(178, 838, 34, 12, WHITE)
    c.rrect(140, 892, 76, 44, 8, CORAL)             # sack label
    c.ellipse(178, 914, 22, 13, CRUMB)
    c.capsule(162, 914, 194, 914, 5, GOLD_D)
    c.capsule(806, 946, 946, 918, 30, INK)          # rolling pin
    c.capsule(806, 946, 946, 918, 21, (196, 148, 96))
    c.capsule(780, 952, 812, 944, 15, WOOD_D)
    c.capsule(940, 920, 972, 912, 15, WOOD_D)
    # one brave little dough blob watching from the floor
    c.ellipse(330, 956, 40, 30, INK)
    c.ellipse(330, 950, 38, 28, CRUMB)
    c.circle(318, 944, 4.5, INK)
    c.circle(342, 944, 4.5, INK)
    c.arc(330, 950, 10, 8, 20, 160, 4, INK)
    c.ellipse(306, 954, 8, 5, PINK, 220)
    c.ellipse(354, 954, 8, 5, PINK, 220)

    return c.downsample()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    size = write_png(out, draw())
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
