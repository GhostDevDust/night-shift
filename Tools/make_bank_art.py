"""Draws the bank's signs and posters (Unity Savings & Loan) as PNGs in Art/textures (PIL). Same look as the plant's
(Tools/make_posters.py). Then `Tools/assets.ps1 textures` imports them."""
import os
import random

from PIL import Image, ImageDraw

import make_posters as mp

OUT = mp.OUT
INK, CREAM, PINK, MINT, SUN, RED = mp.INK, mp.CREAM, mp.PINK, mp.MINT, mp.SUN, mp.RED
GREEN = (31, 77, 58)
GOLD = (222, 178, 66)
centered, font = mp.centered, mp.font


def coin_face(d, cx, cy, r):
    """A smiling gold coin with a dollar-ish swirl for a nose."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD, outline=INK, width=max(4, r // 16))
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82], outline=(190, 140, 40), width=max(3, r // 22))
    for s in (-1, 1):
        ex = cx + s * r * 0.33
        d.ellipse([ex - r * 0.12, cy - r * 0.32, ex + r * 0.12, cy - r * 0.02], fill=INK)
        d.ellipse([ex - r * 0.04, cy - r * 0.27, ex + r * 0.04, cy - r * 0.17], fill=(255, 255, 255))
    d.arc([cx - r * 0.45, cy - r * 0.05, cx + r * 0.45, cy + r * 0.55], 20, 160, fill=INK, width=max(4, r // 14))
    for s in (-1, 1):
        d.ellipse([cx + s * r * 0.55 - r * 0.12, cy + r * 0.05, cx + s * r * 0.55 + r * 0.12, cy + r * 0.2], fill=(255, 160, 140))


def sign_bank():
    W, H = 1600, 420
    im, d = mp.rounded_card(W, H, GREEN, border=GOLD, rad=36, bw=18)
    d.rounded_rectangle([40, 40, W - 40, H - 40], radius=24, outline=GOLD, width=5)
    coin_face(d, 135, H / 2, 92)
    coin_face(d, W - 135, H / 2, 92)
    centered(d, 78, "UNITY SAVINGS & LOAN", font(92), GOLD, W)
    centered(d, 230, "We're all in this together.", font(64, False), CREAM, W)
    centered(d, 318, "est. recently", font(40, False), (190, 210, 195), W)
    im.save(os.path.join(OUT, "T_SignBank.png"))


def sign_staff():
    W, H = 800, 300
    im, d = mp.rounded_card(W, H, (250, 246, 238), border=RED, rad=24, bw=16)
    centered(d, 40, "STAFF ONLY", font(110), RED, W)
    centered(d, 175, "RESTRICTED AREA  -  NO CUSTODIANS", font(40, False), INK, W)
    centered(d, 225, "violators will be reported", font(32, False), (120, 120, 130), W)
    im.save(os.path.join(OUT, "T_SignStaff.png"))


def plaque(name, lines, W=800, H=240):
    im, d = mp.rounded_card(W, H, (196, 154, 62), border=(110, 80, 30), rad=20, bw=12)
    d.rounded_rectangle([28, 28, W - 28, H - 28], radius=14, outline=(120, 88, 34), width=4)
    y = H / 2 - len(lines) * 40
    for (text, size) in lines:
        centered(d, y, text, font(size), (60, 40, 14), W)
        y += size + 22
    im.save(os.path.join(OUT, name + ".png"))


def poster_safe():
    W, H = 640, 900
    im, d = mp.rounded_card(W, H, SUN)
    coin_face(d, W / 2, 380, 190)
    centered(d, 44, "YOUR SAVINGS", font(68), INK, W)
    centered(d, 120, "are SAFE with us", font(52, False), INK, W)
    centered(d, 620, "We know where", font(58, False), INK, W)
    centered(d, 700, "EVERYTHING IS", font(76), RED, W)
    centered(d, 810, "- Unity Savings & Loan", font(28, False), INK, W)
    im.save(os.path.join(OUT, "T_PosterSafe.png"))


def poster_unity():
    W, H = 640, 900
    im, d = mp.rounded_card(W, H, MINT)
    # a row of identical smiling people holding hands
    for i in range(5):
        cx = 90 + i * 115
        d.ellipse([cx - 40, 230, cx + 40, 310], fill=(250, 226, 200), outline=INK, width=6)
        for s in (-1, 1):
            d.ellipse([cx + s * 14 - 7, 255, cx + s * 14 + 7, 272], fill=INK)
        d.arc([cx - 22, 262, cx + 22, 296], 20, 160, fill=INK, width=5)
        d.rounded_rectangle([cx - 34, 316, cx + 34, 450], radius=18, fill=(47, 63, 110), outline=INK, width=6)
        if i < 4:
            d.line([(cx + 34, 360), (cx + 81, 360)], fill=INK, width=10)
    centered(d, 40, "UNITY", font(120), INK, W)
    centered(d, 520, "Everyone the same.", font(52, False), INK, W)
    centered(d, 600, "Everyone", font(68, False), INK, W)
    centered(d, 690, "HAPPY.", font(110), PINK, W)
    centered(d, 820, "- Unity Savings & Loan", font(28, False), INK, W)
    im.save(os.path.join(OUT, "T_PosterUnity.png"))


def sign_closed():
    W, H = 600, 360
    im, d = mp.rounded_card(W, H, (250, 246, 238), border=INK, rad=24, bw=14)
    centered(d, 50, "CLOSED", font(120), RED, W)
    centered(d, 200, "Please come again.", font(48, False), INK, W)
    centered(d, 270, "We'll be watching for you :)", font(34, False), (120, 120, 130), W)
    im.save(os.path.join(OUT, "T_SignClosed.png"))


def deposit_boxes():
    """A wall of safe deposit boxes: brass doors with numbers and keyholes."""
    W, H = 1024, 768
    im = Image.new("RGB", (W, H), (80, 66, 40))
    d = ImageDraw.Draw(im)
    random.seed(9)
    cw, ch = 128, 96
    n = 100
    for y in range(0, H, ch):
        for x in range(0, W, cw):
            g = random.randint(-14, 14)
            d.rectangle([x + 4, y + 4, x + cw - 4, y + ch - 4], fill=(186 + g, 146 + g, 64 + g // 2), outline=(110, 80, 30), width=3)
            d.ellipse([x + cw / 2 - 8, y + ch / 2 - 8, x + cw / 2 + 8, y + ch / 2 + 8], fill=(60, 40, 14))
            d.rectangle([x + cw / 2 - 3, y + ch / 2, x + cw / 2 + 3, y + ch / 2 + 16], fill=(60, 40, 14))
            d.text((x + 12, y + 8), str(n), font=font(22, False), fill=(70, 50, 20))
            n += 1
    im.save(os.path.join(OUT, "T_DepositBoxes.png"))


for fn in (sign_bank, sign_staff, poster_safe, poster_unity, sign_closed, deposit_boxes):
    fn()
plaque("T_SignChairman", [("OFFICE OF THE", 44), ("CHAIRMAN", 86)])
plaque("T_SignVault", [("VAULT", 92), ("authorised personnel", 36)])
plaque("T_SignSecurity", [("SECURITY", 80), ("no visitors", 36)])
plaque("T_SignSupply", [("SUPPLY", 80), ("staff only", 36)])
print("bank art done")
