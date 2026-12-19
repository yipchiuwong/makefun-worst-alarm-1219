#!/usr/bin/env python3
"""World's worst alarm clock vs. impossibly sleepy orange cat.

Pure standard library. Draws at 2x supersampling with span-based shapes
(gradients, rotated ellipses, polygons, capsules, arcs), box-downsamples
to 1024x1024 and writes a PNG. No text, letters or digits in the picture.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
px = bytearray(W * H * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def mix(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


def span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        px[i:i + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = col
        for k in range(i, i + n * 3, 3):
            px[k] = int(px[k] * ia + r * a)
            px[k + 1] = int(px[k + 1] * ia + g * a)
            px[k + 2] = int(px[k + 2] * ia + b * a)


def S(v):
    return v * SS


def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=255, grad=None):
    """Filled (possibly rotated) ellipse; grad=(top_col, bottom_col)."""
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    th = math.radians(rot)
    ct, st = math.cos(th), math.sin(th)
    ext = math.sqrt((rx * ct) ** 2 + (ry * st) ** 2)
    exty = math.sqrt((rx * st) ** 2 + (ry * ct) ** 2)
    y0, y1 = int(cy - exty), int(cy + exty)
    # coefficients of A x^2 + B x + D <= 0 per row
    A = (ct / rx) ** 2 + (st / ry) ** 2
    for y in range(y0, y1 + 1):
        dy = y - cy
        # u = dx*ct + dy*st ; v = -dx*st + dy*ct ; (u/rx)^2+(v/ry)^2<=1
        B = 2.0 * dy * st * ct * (1.0 / rx ** 2 - 1.0 / ry ** 2)
        D = (dy * st / rx) ** 2 + (dy * ct / ry) ** 2 - 1.0
        disc = B * B - 4.0 * A * D
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        xa = cx + (-B - sq) / (2.0 * A)
        xb = cx + (-B + sq) / (2.0 * A)
        c = col
        if grad is not None:
            t = (y - (cy - exty)) / max(1.0, 2.0 * exty)
            c = mix(grad[0], grad[1], min(1.0, max(0.0, t)))
        span(y, xa, xb, c, alpha)


def circle(cx, cy, r, col, alpha=255, grad=None):
    ellipse(cx, cy, r, r, col, 0.0, alpha, grad)


def polygon(pts, col, alpha=255, grad=None):
    pts = [(S(x), S(y)) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if yy1 == yy2:
                continue
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        c = col
        if grad is not None:
            t = (y - y0) / max(1, y1 - y0)
            c = mix(grad[0], grad[1], t)
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], c, alpha)


def capsule(x1, y1, x2, y2, r, col, alpha=255):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(d / max(2.0, r * 0.45)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)


def polyline(pts, r, col, alpha=255):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=255, rot=0.0):
    th = math.radians(rot)
    pts = []
    steps = max(8, int(abs(a1 - a0) / 4))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * math.cos(th) - y * math.sin(th),
                    cy + x * math.sin(th) + y * math.cos(th)))
    polyline(pts, r, col, alpha)


def blob(cx, cy, rx, ry, wobble, col, alpha=255, grad=None, phase=0.0):
    pts = []
    for i in range(72):
        a = 2.0 * math.pi * i / 72
        k = 1.0 + wobble * math.sin(3 * a + phase) + 0.4 * wobble * math.sin(5 * a)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    polygon(pts, col, alpha, grad)


def outline_ellipse(cx, cy, rx, ry, r, col, rot=0.0, alpha=255):
    arc(cx, cy, rx, ry, 0, 360, r, col, alpha, rot)


INK = C("#263238")
# ---------------------------------------------------------------- background
for y in range(H):
    t = y / H
    c = mix(C("#79b5a6"), C("#f2dfba"), t ** 1.4)
    span(y, 0, W - 1, c)

# window with morning sun (top left)
polygon([(70, 360), (70, 200), (82, 140), (112, 96), (152, 74), (210, 74),
         (250, 96), (280, 140), (292, 200), (292, 360)], C("#fff6dd"))
polygon([(88, 344), (88, 202), (98, 150), (122, 114), (154, 94), (208, 94),
         (240, 114), (264, 150), (274, 202), (274, 344)], C("#aee3f5"),
        grad=(C("#cdeffb"), C("#8fd0ee")))
circle(181, 205, 52, C("#ffd23e"), grad=(C("#ffe873"), C("#ffb52e")))
for ang in range(0, 360, 45):
    a = math.radians(ang)
    capsule(181 + 64 * math.cos(a), 205 + 64 * math.sin(a),
            181 + 88 * math.cos(a), 205 + 88 * math.sin(a), 7, C("#ffb52e"))
capsule(181, 92, 181, 344, 6, C("#fff6dd"))
capsule(88, 252, 274, 252, 6, C("#fff6dd"))

# warm sunbeam slanting from the window onto the cat
polygon([(110, 350), (285, 350), (820, 760), (470, 830)], C("#ffdf8a"), alpha=86)
polygon([(150, 350), (250, 350), (760, 720), (540, 790)], C("#ffe9a8"), alpha=66)

# rug / bed base
polygon([(0, 1024), (0, 838), (180, 812), (520, 826), (860, 810), (1024, 834),
         (1024, 1024)], C("#146b7d"), grad=(C("#1a8296"), C("#0d4f63")))
for gx in range(70, 1000, 120):
    for gy in (900, 968):
        circle(gx + (30 if gy == 968 else 0), gy, 13, C("#2b93a8"), alpha=120)

# fluffy pillow under the cat
for (pxx, pyy, pr) in [(488, 796, 58), (596, 826, 66), (716, 838, 72),
                       (836, 826, 66), (936, 792, 56), (540, 758, 48),
                       (902, 750, 46)]:
    circle(pxx, pyy, pr, C("#f3e7ff"), grad=(C("#fbf4ff"), C("#dcc7f2")))
ellipse(716, 818, 238, 66, C("#e9d8fb"))

# clock contact shadow (it is airborne, so the shadow sits below, detached)
ellipse(300, 852, 168, 30, C("#08303d"), alpha=110)
ellipse(745, 858, 255, 30, C("#08303d"), alpha=90)

# ------------------------------------------------------------- alarm clock
CC = (302, 578)          # clock centre
TILT = -11.0


def T(x, y):
    th = math.radians(TILT)
    dx, dy = x - CC[0], y - CC[1]
    return (CC[0] + dx * math.cos(th) - dy * math.sin(th),
            CC[1] + dx * math.sin(th) + dy * math.cos(th))


# sound waves rolling toward the cat, then bouncing off its head
for (r, a) in [(205, 190), (248, 150), (291, 110)]:
    arc(CC[0], CC[1], r, r * 0.92, -52, 34, 9, C("#ffffff"), alpha=a)
arc(508, 412, 58, 58, 118, 226, 8, C("#ffffff"), alpha=200)
arc(518, 396, 88, 88, 132, 212, 7, C("#ffffff"), alpha=140)

# dangling legs + shoes (both feet off the ground)
for (lx, sx, sy) in [(238, 205, 792), (372, 398, 772)]:
    a, b = T(lx, 700), T(sx, sy - 18)
    capsule(a[0], a[1], b[0], b[1], 13, INK)
    e = T(sx, sy)
    ellipse(e[0], e[1], 52, 30, C("#d62839"), rot=TILT - 8,
            grad=(C("#ef476f"), C("#b5172e")))
    outline_ellipse(e[0], e[1], 52, 30, 5, INK, rot=TILT - 8)
    h = T(sx - 18, sy - 12)
    ellipse(h[0], h[1], 20, 9, C("#ffffff"), rot=TILT - 18, alpha=110)

# left arm raised, hammer about to smash the left bell
sh = T(168, 545)
hd = T(118, 438)
capsule(sh[0], sh[1], hd[0], hd[1], 14, INK)
ham_a, ham_b = T(108, 462), T(152, 332)      # hammer handle
capsule(ham_a[0], ham_a[1], ham_b[0], ham_b[1], 11, C("#a9713f"))
hh = [T(102, 288), T(192, 312), T(180, 360), T(94, 336)]   # hammer head
polygon(hh, C("#8d99ae"), grad=(C("#c3cedd"), C("#66788f")))
polyline(hh + [hh[0]], 5, INK)
circle(hd[0], hd[1], 24, C("#d62839"), grad=(C("#ef476f"), C("#b5172e")))
outline_ellipse(hd[0], hd[1], 24, 24, 5, INK)

# bell stems
for bx in (196, 408):
    a, b = T(bx, 452), T(bx, 402)
    capsule(a[0], a[1], b[0], b[1], 10, INK)
top = T(302, 414)
circle(top[0], top[1], 20, C("#d62839"), grad=(C("#ef476f"), C("#b5172e")))
outline_ellipse(top[0], top[1], 20, 20, 5, INK)

# left brass bell: cracked, spring and a gear bursting out
lb = T(192, 382)
ellipse(lb[0], lb[1], 84, 56, C("#f4b41a"), rot=TILT - 24,
        grad=(C("#ffe066"), C("#dd8f06")))
outline_ellipse(lb[0], lb[1], 84, 56, 6, INK, rot=TILT - 24)
hl = T(160, 356)
ellipse(hl[0], hl[1], 34, 14, C("#ffffff"), rot=TILT - 30, alpha=130)
crack = [T(196, 336), T(178, 362), T(204, 378), T(186, 404), T(208, 424)]
polyline(crack, 6, INK)
# escaped spring (coil) + flying gear
coil = []
for i in range(41):
    t = i / 40.0
    coil.append(T(196 - 72 * t, 330 - 58 * t + 15 * math.sin(t * math.pi * 7)))
polyline(coil, 6, C("#546e7a"))
gear = T(120, 254)
for k in range(8):
    a = math.radians(k * 45 + 12)
    capsule(gear[0] + 20 * math.cos(a), gear[1] + 20 * math.sin(a),
            gear[0] + 33 * math.cos(a), gear[1] + 33 * math.sin(a), 8, C("#90a4ae"))
circle(gear[0], gear[1], 24, C("#b0bec5"), grad=(C("#eceff1"), C("#90a4ae")))
circle(gear[0], gear[1], 9, C("#546e7a"))
# impact starburst where the hammer lands
imp = T(206, 336)
star = []
for k in range(16):
    a = math.radians(k * 22.5)
    rr = 46 if k % 2 == 0 else 18
    star.append((imp[0] + rr * math.cos(a), imp[1] + rr * math.sin(a)))
polygon(star, C("#ffd23e"))
polyline(star + [star[0]], 4, C("#e08a00"))
# hammer redrawn in front of the bell so the blow reads clearly
capsule(ham_a[0], ham_a[1], ham_b[0], ham_b[1], 12, C("#a9713f"))
polygon(hh, C("#8d99ae"), grad=(C("#c3cedd"), C("#66788f")))
polyline(hh + [hh[0]], 5, INK)
circle(hd[0], hd[1], 24, C("#d62839"), grad=(C("#ef476f"), C("#b5172e")))
outline_ellipse(hd[0], hd[1], 24, 24, 5, INK)

# right brass bell: squashed flat (the cat's paw lands on it later)
rb = T(412, 404)
ellipse(rb[0], rb[1], 114, 32, C("#f4b41a"), rot=TILT + 14,
        grad=(C("#ffe066"), C("#dd8f06")))
outline_ellipse(rb[0], rb[1], 114, 32, 6, INK, rot=TILT + 14)

# clock body + face
ellipse(CC[0], CC[1], 162, 162, C("#d62839"),
        grad=(C("#f2546b"), C("#a4132a")))
outline_ellipse(CC[0], CC[1], 162, 162, 7, INK)
ellipse(CC[0] - 62, CC[1] - 96, 62, 30, C("#ffffff"), rot=-32, alpha=90)
fc = T(CC[0], CC[1])
circle(fc[0], fc[1], 132, C("#fff3d6"), grad=(C("#fffaf0"), C("#ffe3ae")))
outline_ellipse(fc[0], fc[1], 132, 132, 5, INK)
# bold tick marks only (no numerals)
for ang in (0, 180):
    a = math.radians(ang)
    p1 = T(CC[0] + 104 * math.cos(a), CC[1] + 104 * math.sin(a))
    p2 = T(CC[0] + 122 * math.cos(a), CC[1] + 122 * math.sin(a))
    capsule(p1[0], p1[1], p2[0], p2[1], 8, INK)
# fat hands, spinning madly toward morning
for (ang, ln, r) in [(-118, 122, 9), (-32, 122, 9)]:
    a = math.radians(ang)
    p = T(CC[0] + ln * math.cos(a), CC[1] + ln * math.sin(a))
    capsule(fc[0], fc[1], p[0], p[1], r, INK)
# vibration arcs hugging the body
arc(CC[0], CC[1], 184, 184, 128, 214, 8, INK, alpha=200)
arc(CC[0], CC[1], 208, 208, 142, 200, 7, INK, alpha=140)
# sweat drops flying off
for (dx, dy, s) in [(-204, -16, 20), (-186, 84, 16), (-176, -142, 17),
                    (168, -150, 15)]:
    d = T(CC[0] + dx, CC[1] + dy)
    blob(d[0], d[1], s * 0.72, s, 0.18, C("#6ec6e8"), alpha=225, phase=1.2)
    circle(d[0] - s * 0.25, d[1] - s * 0.3, s * 0.22, C("#ffffff"), alpha=200)

# frantic face: eyes bulging toward the cat, screaming mouth
for ex in (252, 356):
    e = T(ex, 540)
    ellipse(e[0], e[1], 40, 47, C("#ffffff"), rot=TILT)
    outline_ellipse(e[0], e[1], 40, 47, 6, INK, rot=TILT)
    p = T(ex + 17, 534)
    circle(p[0], p[1], 15, INK)
    circle(p[0] + 5, p[1] - 6, 5, C("#ffffff"))
b1, b2 = T(216, 498), T(288, 484)
capsule(b1[0], b1[1], b2[0], b2[1], 8, INK)
b1, b2 = T(322, 482), T(392, 500)
capsule(b1[0], b1[1], b2[0], b2[1], 8, INK)
for bx in (222, 388):
    b = T(bx, 618)
    ellipse(b[0], b[1], 26, 15, C("#ff9fb2"), rot=TILT, alpha=200)
m = T(304, 648)
ellipse(m[0], m[1], 56, 48, C("#7f1d2d"), rot=TILT)
outline_ellipse(m[0], m[1], 56, 48, 6, INK, rot=TILT)
teeth = [T(262, 618), T(348, 618), T(342, 644), T(268, 644)]
polygon(teeth, C("#ffffff"))
tg = T(304, 676)
ellipse(tg[0], tg[1], 34, 19, C("#ff8fab"), rot=TILT)
circle(fc[0], fc[1], 13, C("#d62839"))
outline_ellipse(fc[0], fc[1], 13, 13, 4, INK)

# ---------------------------------------------------------------- the cat
ORANGE = (C("#ffb35c"), C("#f07f13"))
# liquid body, melted into the pillow (right edge well inside the canvas)
blob(730, 648, 236, 194, 0.04, C("#f68b1f"), grad=ORANGE, phase=0.6)
arc(730, 648, 236, 194, -38, 168, 6, INK, alpha=230)
# belly
ellipse(736, 706, 160, 120, C("#fff0d6"), grad=(C("#fff8ea"), C("#ffe0b3")))
# tail curled along the front, striped
arc(730, 742, 214, 124, 8, 172, 32, C("#f68b1f"))
for ang in (34, 66, 98, 130):
    a = math.radians(ang)
    x, y = 730 + 214 * math.cos(a), 742 + 124 * math.sin(a)
    capsule(x, y - 28, x + 8, y + 28, 9, C("#d96a06"))
arc(730, 742, 246, 156, 14, 166, 5, INK, alpha=220)

# the great paw arm reaching over to silence the right bell
polyline([(588, 648), (508, 518), (454, 396)], 42, C("#f68b1f"))
for (x, y) in [(528, 552), (492, 472)]:
    capsule(x - 24, y - 16, x + 18, y + 24, 9, C("#d96a06"))

# ears
for (pts, inner) in [([(566, 352), (540, 196), (668, 268)],
                      [(572, 322), (562, 238), (632, 280)]),
                     ([(806, 270), (916, 196), (886, 366)],
                      [(812, 292), (882, 240), (862, 330)])]:
    polygon(pts, C("#f68b1f"), grad=ORANGE)
    polyline(pts + [pts[0]], 6, INK)
    polygon(inner, C("#ff9fb2"))

# head
circle(716, 442, 184, C("#f68b1f"), grad=ORANGE)
arc(716, 442, 184, 184, -160, 205, 6, INK, alpha=235)
ellipse(648, 330, 92, 44, C("#ffffff"), rot=-24, alpha=64)   # sunlit sheen
# forehead stripes
for sx in (656, 716, 776):
    capsule(sx, 272, sx, 322, 11, C("#d96a06"))
# muzzle
ellipse(716, 530, 104, 72, C("#fff0d6"), grad=(C("#fff8ea"), C("#ffe0b3")))
# blissful crescent eyes
arc(634, 452, 44, 34, 18, 162, 10, INK)
arc(798, 452, 44, 34, 18, 162, 10, INK)
# blush
ellipse(586, 522, 34, 20, C("#ff9fb2"), alpha=190)
ellipse(846, 522, 34, 20, C("#ff9fb2"), alpha=190)
# nose + tiny contented mouth
ellipse(716, 508, 27, 19, C("#ff7d9c"))
outline_ellipse(716, 508, 27, 19, 5, INK)
arc(692, 528, 24, 17, 8, 150, 6, INK)
arc(740, 528, 24, 17, 30, 172, 6, INK)
# whiskers
for (x1, y1, x2, y2) in [(612, 512, 520, 496), (614, 538, 526, 544),
                          (820, 512, 912, 496), (818, 538, 906, 544)]:
    capsule(x1, y1, x2, y2, 4, INK, alpha=210)
# one big translucent sleep bubble at the nose, drool at the mouth corner
circle(772, 556, 46, C("#bfe9ff"), alpha=120)
outline_ellipse(772, 556, 46, 46, 5, C("#e8f7ff"), alpha=210)
ellipse(752, 534, 15, 10, C("#ffffff"), rot=-32, alpha=220)
blob(660, 576, 13, 20, 0.15, C("#8fd8f2"), alpha=225, phase=0.8)
circle(656, 566, 4, C("#ffffff"), alpha=210)

# big paw planted on the squashed right bell, pink pads up
paw = T(414, 362)
ellipse(paw[0], paw[1], 78, 54, C("#f68b1f"), rot=TILT + 16, grad=ORANGE)
outline_ellipse(paw[0], paw[1], 78, 54, 6, INK, rot=TILT + 16)
for (ox, oy, r) in [(-46, -26, 17), (-8, -40, 19), (32, -34, 18), (62, -14, 15)]:
    p = T(414 + ox, 362 + oy)
    circle(p[0], p[1], r, C("#ff9fb2"))
    outline_ellipse(p[0], p[1], r, r, 4, INK)
pad = T(412, 384)
ellipse(pad[0], pad[1], 34, 25, C("#ff9fb2"), rot=TILT + 16)
outline_ellipse(pad[0], pad[1], 34, 25, 4, INK, rot=TILT + 16)

# clock's other arm poking the cat's cheek (drawn last, on the cheek)
sh2 = T(446, 636)
capsule(sh2[0], sh2[1], 482, 614, 13, INK)
capsule(482, 614, 550, 554, 16, INK)                    # pointing finger
capsule(488, 610, 548, 556, 10, C("#ffcf9e"))
circle(476, 620, 25, C("#d62839"), grad=(C("#ef476f"), C("#b5172e")))
outline_ellipse(476, 620, 25, 25, 5, INK)
circle(554, 550, 16, C("#ffcf9e"))
outline_ellipse(554, 550, 16, 16, 4, INK)

# gentle warm wash where the sunbeam crosses the cat
ellipse(760, 640, 260, 190, C("#ffdf8a"), rot=24, alpha=26)

# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = r0 + W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
            o += 3
    return out


def png_bytes(rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    paths = [os.path.join(out_dir, "entry.png")]
    preview = os.environ.get("PREVIEW_PATH")
    if preview:
        paths.append(preview)
    for p in paths:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
    print("wrote", paths, len(data), "bytes")


if __name__ == "__main__":
    main()
