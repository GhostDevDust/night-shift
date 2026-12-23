"""Grime/stain decals (RGBA PNG, alpha = coverage) and small plant signs (opaque) into Art/textures.

Decals are T_Decal*.png and get an MI_Decal_<Name> (M_Decal) from ns_assets.import_textures; signs are T_Sign*.png
and get the usual M_Image instance.
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from make_posters import OUT, font, INK, CREAM, PINK, MINT, SUN, TEAL, RED, centered, rounded_card

rng = np.random.default_rng(11)


def vnoise(w, h, cell, seed=0):
    """Smooth value noise in [0,1], size h x w, feature size ~cell px."""
    r = np.random.default_rng(seed)
    gw, gh = w // cell + 2, h // cell + 2
    g = r.random((gh, gw))
    y, x = np.mgrid[0:h, 0:w] / cell
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = x - x0, y - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = g[y0, x0], g[y0, x0 + 1]
    c, d = g[y0 + 1, x0], g[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(w, h, cell, seed=0, oct=4):
    s, amp, tot = np.zeros((h, w)), 1.0, 0.0
    for i in range(oct):
        s += amp * vnoise(w, h, max(2, cell >> i), seed + i)
        tot += amp
        amp *= 0.5
    return s / tot


def save_rgba(name, rgb, alpha):
    a = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    img = np.dstack([np.broadcast_to(np.asarray(rgb, np.uint8), a.shape + (3,)), a]) if np.ndim(rgb) == 1 else \
        np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), a])
    Image.fromarray(img, "RGBA").save(os.path.join(OUT, name + ".png"))


def grime():
    w, h = 1024, 256
    n = fbm(w, h, 64, 1)
    y = np.linspace(0, 1, h)[:, None]                  # 0 top .. 1 bottom
    edge = 0.35 + 0.35 * fbm(w, 1, 96, 2)[0][None, :]   # irregular top edge
    a = np.clip((y - edge) / (1 - edge + 1e-3), 0, 1) ** 1.3 * (0.55 + 0.45 * n)
    a *= np.clip(y * 6, 0, 1)
    col = np.dstack([40 + 30 * n, 34 + 24 * n, 28 + 18 * n])
    save_rgba("T_DecalGrime", col, a * 0.85)


def drips():
    w, h = 256, 512
    a = np.zeros((h, w))
    for _ in range(9):
        x = rng.integers(20, w - 20)
        L = rng.integers(140, 480)
        wd = rng.uniform(3, 9)
        xs = np.arange(w)[None, :]
        ys = np.arange(h)[:, None]
        wob = x + 4 * np.sin(ys / rng.uniform(20, 40))
        t = np.clip(1 - ys / L, 0, 1)
        a = np.maximum(a, np.exp(-((xs - wob) / (wd * (0.4 + 0.6 * t))) ** 2) * t ** 0.6 * rng.uniform(0.5, 1))
    a *= np.clip(np.arange(h)[:, None] / 30, 0, 1) * 0.5 + 0.5
    n = fbm(w, h, 32, 3)
    col = np.dstack([120 + 50 * n, 70 + 30 * n, 35 + 20 * n])
    save_rgba("T_DecalStainDrip", col, a * 0.8)


def splotch(name, base, seed, thr=0.48, ring=True, alpha=0.8):
    s = 512
    y, x = np.mgrid[0:s, 0:s] / s - 0.5
    r = np.hypot(x, y)
    n = fbm(s, s, 96, seed)
    f = (0.42 - r) * 2.2 + (n - 0.5) * 0.9
    a = np.clip((f - (thr - 0.5)) * 6, 0, 1)
    if ring:      # dried edges are darker
        a = a * 0.55 + np.clip(1 - np.abs(f - (thr - 0.5)) * 18, 0, 1) * 0.45
    col = np.dstack([base[0] * (0.8 + 0.4 * n), base[1] * (0.8 + 0.4 * n), base[2] * (0.8 + 0.4 * n)])
    save_rgba(name, col, a * alpha)


def scuffs():
    w, h = 512, 256
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    for _ in range(26):
        x, y = rng.integers(0, w), rng.integers(30, h - 30)
        L = rng.integers(20, 90)
        ang = rng.uniform(-0.4, 0.4)
        d.line([(x, y), (x + L * np.cos(ang), y + L * np.sin(ang))], fill=int(rng.integers(90, 220)), width=int(rng.integers(2, 6)))
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(1.6)), float) / 255
    save_rgba("T_DecalScuff", np.array([25, 22, 24]), a * 0.85)


def cracks():
    s = 512
    img = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(img)

    def branch(x, y, ang, L, wd, depth):
        pts = [(x, y)]
        for _ in range(int(L / 8)):
            ang += rng.uniform(-0.5, 0.5)
            x, y = x + 8 * np.cos(ang), y + 8 * np.sin(ang)
            pts.append((x, y))
            if depth < 3 and rng.random() < 0.08:
                branch(x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2), L * 0.45, max(1, wd - 1), depth + 1)
        d.line(pts, fill=255, width=wd)
    for _ in range(3):
        branch(s / 2 + rng.uniform(-40, 40), s / 2 + rng.uniform(-40, 40), rng.uniform(0, 6.28), 260, 3, 0)
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(0.8)), float) / 255
    save_rgba("T_DecalCrack", np.array([30, 28, 30]), a * 0.9)


def footprints():
    s = 512
    img = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(img)
    for i in range(7):                                  # a hoof trail (two halves per print)
        cx = 90 + i * 55 + (12 if i % 2 else -12)
        cy = 120 + i * 45 + (18 if i % 2 else -18)
        for o in (-7, 7):
            d.ellipse([cx + o - 6, cy - 10, cx + o + 6, cy + 10], fill=int(150 - i * 12))
    for i in range(6):                                  # a boot trail
        cx = 380 - i * 60 + (10 if i % 2 else -10)
        cy = 80 + i * 70
        d.rounded_rectangle([cx - 11, cy - 22, cx + 11, cy + 22], radius=9, fill=int(120 - i * 12))
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(2.2)), float) / 255
    n = fbm(s, s, 16, 8)
    save_rgba("T_DecalFootprints", np.dstack([90 + 40 * n, 68 + 30 * n, 50 + 20 * n]), a * (0.5 + 0.5 * n))


def pink_splat():
    s = 512
    img = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(img)
    d.ellipse([170, 170, 340, 330], fill=255)
    for _ in range(14):                                 # cartoon blob arms + droplets
        ang = rng.uniform(0, 6.28)
        L = rng.uniform(90, 200)
        x, y = 256 + L * np.cos(ang), 256 + L * np.sin(ang)
        d.line([(256, 256), (x, y)], fill=255, width=int(rng.uniform(16, 34)))
        r = rng.uniform(10, 24)
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    for _ in range(18):
        ang, L = rng.uniform(0, 6.28), rng.uniform(150, 240)
        x, y = 256 + L * np.cos(ang), 256 + L * np.sin(ang)
        r = rng.uniform(4, 10)
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(1.5)), float) / 255
    y, x = np.mgrid[0:s, 0:s]
    hl = np.clip(1 - np.hypot(x - 230, y - 220) / 90, 0, 1) * 0.35
    col = np.dstack([255 - 10 * (1 - hl), 140 + 80 * hl, 165 + 60 * hl])
    save_rgba("T_DecalPinkSplat", col, a * 0.95)


def oil():
    splotch("T_DecalOil", (32, 30, 38), 21, thr=0.5, ring=False, alpha=0.75)


# ------------------------------------------------------------------------------------------ signs
def sign(name, W, H, bg, lines, border=INK, rad=26, icon=None):
    im, d = rounded_card(W, H, bg, border=border, rad=rad, bw=10)
    y = H * 0.12 if icon is None else H * 0.42
    if icon:
        icon(d, W, H)
    for text, size, col, black in lines:
        f = font(size, black)
        centered(d, y, text, f, col, W)
        y += size * 1.15
    im.save(os.path.join(OUT, name + ".png"))


def ico_hands(d, W, H):
    for s in (-1, 1):
        d.rounded_rectangle([W / 2 + s * 40 - 28, 50, W / 2 + s * 40 + 28, 150], radius=26, fill=(250, 214, 180), outline=INK, width=6)
    for i in range(5):
        d.ellipse([W / 2 - 70 + i * 30, 165, W / 2 - 58 + i * 30, 177], fill=(120, 190, 255))


def ico_nosmoke(d, W, H):
    cx, cy, r = W / 2, 115, 80
    d.rectangle([cx - 55, cy - 9, cx + 45, cy + 9], fill=(250, 250, 245), outline=INK, width=4)
    d.rectangle([cx + 30, cy - 9, cx + 45, cy + 9], fill=(255, 140, 60))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(220, 50, 50), width=14)
    d.line([(cx - r * 0.7, cy - r * 0.7), (cx + r * 0.7, cy + r * 0.7)], fill=(220, 50, 50), width=14)


def ico_gear(d, W, H):
    cx, cy = W / 2, 110
    for i in range(8):
        a = i * np.pi / 4
        d.rectangle([cx + 62 * np.cos(a) - 13, cy + 62 * np.sin(a) - 13, cx + 62 * np.cos(a) + 13, cy + 62 * np.sin(a) + 13], fill=INK)
    d.ellipse([cx - 60, cy - 60, cx + 60, cy + 60], fill=INK)
    d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=SUN)


def ico_eye(d, W, H):
    cx, cy = W / 2, 110
    d.ellipse([cx - 80, cy - 45, cx + 80, cy + 45], fill=(250, 250, 245), outline=INK, width=6)
    d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], fill=(60, 140, 90))
    d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=INK)
    for i in range(4):
        d.line([(cx - 45 + i * 30, cy - 70), (cx - 50 + i * 30, cy - 95)], fill=(90, 170, 255), width=8)


def signs():
    sign("T_SignWashHands", 512, 640, (230, 244, 255), [("WASH", 70, INK, True), ("YOUR HANDS", 54, INK, True),
                                                         ("then wash them again", 30, TEAL, False)], icon=ico_hands)
    sign("T_SignHairnets", 640, 400, SUN, [("HAIRNETS", 96, INK, True), ("REQUIRED", 80, RED, True),
                                           ("beyond this point", 34, INK, False)])
    sign("T_SignNoSmoking", 512, 640, (250, 250, 245), [("NO", 80, (220, 50, 50), True), ("SMOKING", 70, INK, True)], icon=ico_nosmoke)
    sign("T_SignEStop", 640, 300, (220, 50, 50), [("EMERGENCY", 92, (255, 255, 255), True), ("STOP", 92, SUN, True)], border=SUN)
    sign("T_SignMachinery", 640, 640, SUN, [("CAUTION", 86, INK, True), ("MOVING", 64, INK, True), ("MACHINERY", 64, INK, True)], icon=ico_gear)
    sign("T_SignEyeWash", 512, 640, (60, 160, 90), [("EYE WASH", 66, (255, 255, 255), True), ("STATION", 56, (255, 255, 255), True)],
         border=(255, 255, 255), icon=ico_eye)
    sign("T_SignQuota", 800, 400, CREAM, [("LINE 3 QUOTA", 84, INK, True), ("400", 120, PINK, True),
                                          ("HAPPY UNITS / HR", 52, INK, True)])
    sign("T_SignHappyViolations", 640, 820, (255, 214, 226), [("REPORT ALL", 64, INK, True), ("HAPPINESS", 76, PINK, True),
                                                             ("VIOLATIONS", 76, PINK, True), ("TO", 50, INK, True),
                                                             ("MANAGEMENT", 64, INK, True), ("they're listening :)", 32, TEAL, False)])
    sign("T_SignCustodian", 512, 160, (60, 70, 90), [("CUSTODIAL", 84, (240, 240, 235), True)], border=(30, 34, 44), rad=16)
    sign("T_SignExecTour", 900, 360, MINT, [("EXECUTIVE TOUR", 84, INK, True), ("TONIGHT", 74, INK, True),
                                            ("SMILE!", 70, PINK, True)])
    sign("T_SignPersonnel", 512, 680, (238, 236, 228), [("NOTICE", 56, (110, 110, 110), True),
                                                        ("Personnel transfers:", 30, (90, 90, 90), False),
                                                        ("see Line 3", 30, (90, 90, 90), False), ("", 20, INK, False),
                                                        ("- B. Plimpton", 26, (120, 120, 120), False)], border=(150, 150, 150))

    # the filling line
    sign("T_SignCans", 512, 256, CREAM, [("EMPTY CANS", 76, INK, True), ("fill me", 40, TEAL, False)], rad=20)
    for (name, step, what, size, col, small) in (("T_SignStep1", "STEP 1", "CHEMICALS", 74, (70, 150, 60), "the green kind"),
                                                 ("T_SignStep2", "STEP 2", "FLAVOR DUST", 64, INK, "do not inhale"),
                                                 ("T_SignStep3", "STEP 3", "MEAT", 96, PINK, "just a little"),
                                                 ("T_SignStep4", "STEP 4", "LID", 96, INK, "no peeking")):
        sign(name, 512, 384, CREAM, [(step, 54, TEAL, True), (what, size, col, True), (small, 36, INK, False)], rad=20)
    sign("T_SignShipping", 880, 240, SUN, [("TO SHIPPING", 104, INK, True)], rad=20)


if __name__ == "__main__":
    grime(); drips(); splotch("T_DecalStainSplotch", (110, 92, 60), 5); scuffs(); cracks(); footprints(); pink_splat(); oil()
    signs()
    print("decals + signs:", sorted(f for f in os.listdir(OUT) if f.startswith(("T_Decal", "T_Sign"))))
