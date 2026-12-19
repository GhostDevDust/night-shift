"""Draws the plant's signs, posters and the big TV screen as PNGs in Art/textures (PIL)."""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "textures")
os.makedirs(OUT, exist_ok=True)
FONTS = "C:/Windows/Fonts/"


def font(size, black=True):
    for f in (["seguibl.ttf", "ariblk.ttf", "arialbd.ttf"] if black else ["segoeuib.ttf", "arialbd.ttf"]):
        try:
            return ImageFont.truetype(FONTS + f, size)
        except OSError:
            pass
    return ImageFont.load_default()


INK = (43, 43, 53)
CREAM = (255, 246, 232)
PINK = (255, 122, 162)
MINT = (126, 217, 195)
SUN = (255, 209, 102)
TEAL = (62, 110, 117)
RED = (235, 80, 80)


def centered(d, y, text, f, fill, W):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)


def cow_face(d, cx, cy, r, happy=True):
    """A round, cute cow face: cream head, spots, pink snout, big eyes."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r * 0.95], fill=(250, 246, 236), outline=INK, width=max(3, r // 18))
    d.ellipse([cx - r * 0.9, cy - r * 0.85, cx - r * 0.25, cy - r * 0.2], fill=INK)
    d.ellipse([cx + r * 0.45, cy - r * 0.7, cx + r * 0.85, cy - r * 0.3], fill=INK)
    for s in (-1, 1):   # ears + horns
        d.ellipse([cx + s * r * 1.25 - r * 0.32, cy - r * 0.55, cx + s * r * 1.25 + r * 0.32, cy - r * 0.25], fill=(250, 246, 236), outline=INK, width=max(3, r // 18))
        d.polygon([(cx + s * r * 0.45, cy - r * 0.85), (cx + s * r * 0.62, cy - r * 1.25), (cx + s * r * 0.75, cy - r * 0.8)], fill=(245, 225, 180), outline=INK)
    for s in (-1, 1):   # eyes
        ex = cx + s * r * 0.38
        d.ellipse([ex - r * 0.17, cy - r * 0.25, ex + r * 0.17, cy + r * 0.12], fill=INK)
        d.ellipse([ex - r * 0.07 + s * 0.02 * r, cy - r * 0.2, ex + r * 0.03, cy - r * 0.1], fill=(255, 255, 255))
        d.ellipse([ex + s * r * 0.12 - r * 0.12, cy + r * 0.15, ex + s * r * 0.12 + r * 0.12, cy + r * 0.27], fill=(255, 170, 185))
    d.ellipse([cx - r * 0.55, cy + r * 0.2, cx + r * 0.55, cy + r * 0.85], fill=(255, 175, 190), outline=INK, width=max(3, r // 18))
    for s in (-1, 1):
        d.ellipse([cx + s * r * 0.22 - r * 0.07, cy + r * 0.42, cx + s * r * 0.22 + r * 0.07, cy + r * 0.56], fill=(200, 90, 120))
    if happy:
        d.arc([cx - r * 0.2, cy + r * 0.5, cx + r * 0.2, cy + r * 0.75], 20, 160, fill=INK, width=max(3, r // 20))


def rounded_card(W, H, bg, border=INK, rad=40, bw=14):
    im = Image.new("RGB", (W, H), border)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([bw, bw, W - bw, H - bw], radius=rad, fill=bg)
    return im, d


def screen_happy():
    W, H = 1280, 720
    im = Image.new("RGB", (W, H), (255, 190, 210))
    d = ImageDraw.Draw(im)
    for i in range(-W, W + 2 * H, 90):   # sunburst stripes
        d.polygon([(W / 2, H * 1.15), (i - H, -10), (i - H + 45, -10)], fill=(255, 205, 222))
    cow_face(d, W / 2, H * 0.47, 170)
    centered(d, 20, "HAPPY ACRES", font(96), INK, W)
    d.rounded_rectangle([W / 2 - 430, H - 150, W / 2 + 430, H - 50], radius=40, fill=CREAM, outline=INK, width=6)
    centered(d, H - 140, "The product is happy. You are happy.", font(46, False), INK, W)
    im.save(os.path.join(OUT, "T_ScreenHappy.png"))


def poster_smile():
    W, H = 640, 900
    im, d = rounded_card(W, H, SUN)
    d.ellipse([W / 2 - 200, 170, W / 2 + 200, 570], fill=(255, 236, 150), outline=INK, width=12)
    d.ellipse([W / 2 - 90, 290, W / 2 - 40, 380], fill=INK)
    d.ellipse([W / 2 + 40, 290, W / 2 + 90, 380], fill=INK)
    d.arc([W / 2 - 130, 330, W / 2 + 130, 500], 15, 165, fill=INK, width=16)
    centered(d, 40, "SMILE!", font(110), INK, W)
    centered(d, 620, "Happiness is", font(64, False), INK, W)
    centered(d, 700, "MANDATORY", font(82), RED, W)
    centered(d, 810, "- Happy Acres Management", font(28, False), INK, W)
    im.save(os.path.join(OUT, "T_PosterSmile.png"))


def poster_cow():
    W, H = 640, 900
    im, d = rounded_card(W, H, MINT)
    cow_face(d, W / 2, 400, 170)
    centered(d, 40, "HAPPY COWS", font(84), INK, W)
    centered(d, 120, "make", font(50, False), INK, W)
    centered(d, 650, "HAPPY", font(110), PINK, W)
    centered(d, 770, "MEAT", font(110), INK, W)
    im.save(os.path.join(OUT, "T_PosterCow.png"))


def sign_days():
    W, H = 1024, 420
    im, d = rounded_card(W, H, CREAM, rad=36)
    d.rounded_rectangle([60, 70, 330, 350], radius=30, fill=INK)
    centered_x = 195
    f = font(230)
    w = d.textlength("0", font=f)
    d.text((centered_x - w / 2, 55), "0", font=f, fill=(255, 90, 90))
    d.text((380, 90), "DAYS WITHOUT", font=font(74), fill=INK)
    d.text((380, 180), "AN INCIDENT", font=font(74), fill=INK)
    d.text((385, 285), "keep smiling, team!", font=font(40, False), fill=TEAL)
    im.save(os.path.join(OUT, "T_SignDays.png"))


def sign_grinder():
    W, H = 1024, 360
    im = Image.new("RGB", (W, H), SUN)
    d = ImageDraw.Draw(im)
    for x in range(-H, W + H, 80):
        d.polygon([(x, 0), (x + 40, 0), (x + 40 - H, H), (x - H, H)], fill=INK)
    d.rounded_rectangle([40, 40, W - 40, H - 40], radius=30, fill=SUN, outline=INK, width=8)
    centered(d, 70, "LINE 3  GRINDER", font(110), INK, W)
    centered(d, 210, "keep hands, feet & feelings clear", font(44, False), INK, W)
    im.save(os.path.join(OUT, "T_SignGrinder.png"))


def poster_employee():
    W, H = 640, 860
    im, d = rounded_card(W, H, CREAM, border=(200, 150, 90))
    centered(d, 40, "EMPLOYEE", font(78), INK, W)
    centered(d, 120, "OF THE MONTH", font(58), PINK, W)
    d.rounded_rectangle([170, 220, 470, 560], radius=24, fill=(210, 230, 240), outline=INK, width=8)
    d.ellipse([245, 270, 395, 420], fill=(250, 215, 180), outline=INK, width=6)   # face
    d.rectangle([230, 250, 410, 300], fill=(90, 120, 170))                         # cap
    d.ellipse([290, 330, 305, 345], fill=INK)
    d.ellipse([335, 330, 350, 345], fill=INK)
    d.arc([290, 350, 350, 390], 20, 160, fill=INK, width=5)
    d.rounded_rectangle([215, 430, 425, 560], radius=20, fill=(90, 120, 170))
    centered(d, 600, "(it's you)", font(54, False), INK, W)
    centered(d, 690, "now get back to work", font(40, False), TEAL, W)
    im.save(os.path.join(OUT, "T_PosterEmployee.png"))


def sign_exit():
    W, H = 512, 200
    im = Image.new("RGB", (W, H), (40, 170, 100))
    d = ImageDraw.Draw(im)
    centered(d, 20, "EXIT", font(140), (240, 255, 240), W)
    im.save(os.path.join(OUT, "T_SignExit.png"))


def moon_window():
    W, H = 512, 512
    im = Image.new("RGB", (W, H), (30, 36, 80))
    d = ImageDraw.Draw(im)
    import random
    random.seed(4)
    for _ in range(70):
        x, y = random.randint(0, W), random.randint(0, H)
        r = random.choice([1, 1, 2, 3])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(220, 225, 255))
    d.ellipse([300, 70, 440, 210], fill=(255, 245, 210))
    d.ellipse([270, 60, 400, 190], fill=(30, 36, 80))
    im.save(os.path.join(OUT, "T_NightSky.png"))


for fn in (screen_happy, poster_smile, poster_cow, sign_days, sign_grinder, poster_employee, sign_exit, moon_window):
    fn()
print("posters:", sorted(os.listdir(OUT)))
