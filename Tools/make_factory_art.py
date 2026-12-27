"""Draws the signs, labels and posters for the plant's new wings (the seed oil refinery and the Natural Flavors lab)
as PNGs in Art/textures (PIL), in the plant's look (Tools/make_posters.py). Then `Tools/assets.ps1 textures`.

  python Tools/make_factory_art.py            everything
  python Tools/make_factory_art.py steps bins just those jobs (see JOBS at the bottom)

Drawn at K x the saved size and scaled down so curves come out smooth; coordinates are saved-image pixels.
(The helpers are copied from make_street_art.py: importing that pulls in make_posters, which redraws the plant's
posters as a side effect.)
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "textures")
K = 2
INK = (43, 43, 53)
CREAM = (255, 246, 232)
WHITE = (255, 255, 255)
PINK = (255, 122, 162)
MINT = (126, 217, 195)
SUN = (255, 209, 102)
TEAL = (62, 110, 117)
TEAL_L = (79, 167, 154)
RED = (226, 68, 64)
GOLD = (242, 193, 78)
GOLD_D = (196, 140, 40)
CRUDE = (70, 44, 22)
YEL = (255, 201, 53)
NAVY = (46, 60, 110)
LAB = (140, 196, 220)
LILAC = (194, 143, 224)
GREY = (120, 124, 130)
SEEDS = [("CANOLA", (43, 35, 33)), ("CORN", (242, 194, 48)), ("COTTONSEED", (245, 241, 230)),
         ("SOYBEAN", (227, 201, 143)), ("SUNFLOWER", (91, 95, 102)), ("SAFFLOWER", (247, 243, 228)),
         ("GRAPESEED", (122, 74, 42)), ("RICE BRAN", (201, 168, 116))]

FONTS = "C:/Windows/Fonts/"
FACES = {
    "black": ["seguibl.ttf", "ariblk.ttf", "arialbd.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf"],
    "reg": ["segoeui.ttf", "arial.ttf"],
    "stencil": ["ariblk.ttf", "seguibl.ttf", "arialbd.ttf"],
    "hand": ["Inkfree.ttf", "segoeprb.ttf", "comicbd.ttf"],
    "serif": ["georgiab.ttf", "timesbd.ttf"],
}
_fonts = {}


def F(size, face="black"):
    key = (size, face)
    if key not in _fonts:
        fo = None
        for f in FACES[face]:
            try:
                fo = ImageFont.truetype(FONTS + f, round(size * K))
                break
            except OSError:
                pass
        _fonts[key] = fo or ImageFont.load_default()
    return _fonts[key]


class Pen:
    SCALED = ("width", "radius", "stroke_width")

    def __init__(self, im):
        self.im = im
        self.d = ImageDraw.Draw(im, "RGBA")

    @staticmethod
    def _xy(xy):
        return [tuple(c * K for c in v) if isinstance(v, (tuple, list)) else v * K for v in xy]

    def _kw(self, kw):
        for k in self.SCALED:
            if kw.get(k):
                kw[k] = max(1, round(kw[k] * K))
        return kw

    def __getattr__(self, name):
        def call(xy, *a, **kw):
            getattr(self.d, name)(self._xy(xy), *a, **self._kw(kw))
        return call

    def text(self, xy, text, f, **kw):
        self.d.text((xy[0] * K, xy[1] * K), text, font=f, **self._kw(kw))

    def bbox(self, text, f, **kw):
        kw.pop("stroke_fill", None)
        return [c / K for c in self.d.textbbox((0, 0), text, font=f, anchor="ls", **self._kw(kw))]


def canvas(W, H, bg):
    im = Image.new("RGBA", (W * K, H * K), bg + (255,))
    return im, Pen(im)


def save(im, name):
    out = im.resize((im.width // K, im.height // K), Image.LANCZOS).convert("RGB")
    out.save(os.path.join(OUT, name + ".png"))
    print(f"  {name}.png {out.width}x{out.height}")


def ctext(p, cx, cy, text, f, fill, **kw):
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((cx - (x0 + x1) / 2, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


def ltext(p, x, cy, text, f, fill, **kw):
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((x - x0, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


def fit(p, text, face, size, maxw, **kw):
    while size > 8:
        f = F(size, face)
        x0, _, x1, _ = p.bbox(text, f, **kw)
        if x1 - x0 <= maxw:
            return f
        size -= 2
    return F(size, face)


def card(W, H, bg, border=INK, rad=30, bw=12):
    im, p = canvas(W, H, border)
    p.rounded_rectangle([bw, bw, W - bw, H - bw], radius=rad, fill=bg)
    return im, p


def bolts(p, W, H, inset=34, r=9):
    for (x, y) in ((inset, inset), (W - inset, inset), (inset, H - inset), (W - inset, H - inset)):
        p.ellipse([x - r, y - r, x + r, y + r], fill=(200, 206, 212), outline=INK, width=3)
        p.line([x - r * 0.6, y, x + r * 0.6, y], fill=INK, width=3)


def hazard_band(p, x0, y0, x1, y1, period=40):
    p.rectangle([x0, y0, x1, y1], fill=YEL)
    for x in range(int(x0) - int(y1 - y0), int(x1) + period, period):
        p.polygon([(x, y1), (x + period / 2, y1), (x + period / 2 + (y1 - y0), y0), (x + (y1 - y0), y0)], fill=INK)
    p.rectangle([x0, y0, x1, y1], outline=INK, width=4)


def arrow(p, x0, y0, x1, y1, w=12, col=RED):
    """A fat arrow from (x0, y0) to (x1, y1) with an ink outline."""
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    h = min(L * 0.55, 26)
    bx, by = x1 - ux * h, y1 - uy * h
    pts = [(x0 + nx * w / 2, y0 + ny * w / 2), (bx + nx * w / 2, by + ny * w / 2), (bx + nx * w * 1.3, by + ny * w * 1.3), (x1, y1),
           (bx - nx * w * 1.3, by - ny * w * 1.3), (bx - nx * w / 2, by - ny * w / 2), (x0 - nx * w / 2, y0 - ny * w / 2)]
    p.polygon(pts, fill=col, outline=INK, width=4)


def heart(p, cx, cy, s, fill=RED, ow=5):
    r = s * 0.28
    pts = []
    for i in range(61):
        t = math.pi * 2 * i / 60
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 34, cy - y * s / 34))
    p.polygon(pts, fill=fill, outline=INK, width=ow)
    p.ellipse([cx - s * 0.28 - r * 0.3, cy - s * 0.3, cx - s * 0.28 + r * 0.4, cy - s * 0.3 + r * 0.6], fill=(255, 200, 200))


def bottle(p, cx, base, h, fill=GOLD, glass=(232, 244, 238)):
    """A cartoon oil bottle standing on base, h tall."""
    w = h * 0.36
    p.rounded_rectangle([cx - w / 2, base - h * 0.68, cx + w / 2, base], radius=w * 0.22, fill=glass, outline=INK, width=6)
    p.rounded_rectangle([cx - w / 2 + 8, base - h * 0.6, cx + w / 2 - 8, base - 8], radius=w * 0.18, fill=fill)
    p.polygon([(cx - w / 2 + 6, base - h * 0.66), (cx - w * 0.16, base - h * 0.86), (cx + w * 0.16, base - h * 0.86),
               (cx + w / 2 - 6, base - h * 0.66)], fill=glass, outline=INK, width=6)
    p.rounded_rectangle([cx - w * 0.2, base - h, cx + w * 0.2, base - h * 0.85], radius=6, fill=RED, outline=INK, width=5)
    p.rounded_rectangle([cx - w / 2 + 2, base - h * 0.48, cx + w / 2 - 2, base - h * 0.2], radius=8, fill=YEL, outline=INK, width=4)
    heart(p, cx, base - h * 0.34, h * 0.13, ow=3)
    p.line([cx - w * 0.32, base - h * 0.62, cx - w * 0.32, base - h * 0.52], fill=WHITE, width=8)


def seed(p, cx, cy, s, col):
    p.ellipse([cx - s, cy - s * 0.7, cx + s, cy + s * 0.7], fill=col, outline=INK, width=4)
    p.ellipse([cx - s * 0.5, cy - s * 0.45, cx - s * 0.05, cy - s * 0.15], fill=(255, 255, 255, 140))


def molecule(p, cx, cy, s, col=INK):
    """A cartoon vanillin: a benzene ring with three bits hanging off it."""
    pts = [(cx + s * math.cos(math.radians(30 + 60 * i)), cy + s * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    p.polygon(pts, outline=col, width=8)
    inner = [(cx + s * 0.68 * math.cos(math.radians(30 + 60 * i)), cy + s * 0.68 * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    for i in (0, 2, 4):
        p.line([inner[i], inner[(i + 1) % 6]], fill=col, width=6)
    for i, lab in ((5, "CHO"), (1, "OH"), (2, "OCH3")):
        a = math.radians(30 + 60 * i)
        x0, y0 = pts[i]
        x1, y1 = cx + s * 1.7 * math.cos(a), cy + s * 1.7 * math.sin(a)
        p.line([x0, y0, x1, y1], fill=col, width=8)
        ctext(p, cx + s * 2.15 * math.cos(a), cy + s * 2.1 * math.sin(a), lab, F(int(s * 0.36), "bold"), col)


# ======================================================================================================= refinery
def sign_refinery():
    W, H = 1024, 320
    im, p = card(W, H, GOLD, rad=36, bw=14)
    hazard_band(p, 14, H - 64, W - 14, H - 14)
    p.rounded_rectangle([14, H - 70, W - 14, H - 62], radius=2, fill=INK)
    ctext(p, W / 2 - 10, 96, "SEED OIL REFINERY", fit(p, "SEED OIL REFINERY", "black", 92, W - 340), INK)
    sub = "Heart Smart™ Vegetable Oils  ·  Line 3"
    ctext(p, W / 2 - 10, 178, sub, fit(p, sub, "bold", 40, W - 340), INK)
    # an arrow into the wall
    p.polygon([(W - 120, 70), (W - 60, 130), (W - 120, 190), (W - 120, 158), (W - 170, 158), (W - 170, 102), (W - 120, 102)],
              fill=RED, outline=INK, width=6)
    bottle(p, 70, 230, 150)
    save(im, "T_SignRefinery")


def sign_flavor_lab():
    W, H = 1024, 320
    im, p = card(W, H, (236, 246, 250), rad=36, bw=14)
    p.rectangle([14, 14, W - 14, 60], fill=LAB)
    p.rectangle([14, 58, W - 14, 64], fill=INK)
    ctext(p, W / 2, 38, "NATURAL FLAVORS DEPT.", F(30, "bold"), INK)
    ctext(p, W / 2 + 70, 150, "FLAVOR LAB", fit(p, "FLAVOR LAB", "black", 120, W - 320), INK)
    sub = "Authorized personnel only  ·  Hairnets  ·  No tasting"
    ctext(p, W / 2 + 70, 250, sub, fit(p, sub, "bold", 34, W - 330), (70, 80, 90))
    # a leaf with a little face
    cx, cy = 120, 180
    p.ellipse([cx - 60, cy - 90, cx + 60, cy + 70], fill=(126, 210, 110), outline=INK, width=6)
    p.line([cx, cy + 60, cx, cy - 70], fill=INK, width=5)
    for s in (-1, 1):
        p.ellipse([cx + s * 22 - 8, cy - 20, cx + s * 22 + 8, cy - 2], fill=INK)
    p.arc([cx - 22, cy, cx + 22, cy + 26], 20, 160, fill=INK, width=5)
    save(im, "T_SignFlavorLab")


STEPS = [("BLEND", "eight seeds, one oil"), ("FLAKE", "rolled flat as paper"), ("COOK", "steamed to 90\u00b0C"),
         ("PRESS", "squeeze out the easy oil"), ("SOLVENT BATH", "hexane gets the rest"),
         ("DEGUM", "lye + spin. soap on the side"), ("BLEACH", "clay takes the colour out"),
         ("DEODORIZE", "240\u00b0C, so it smells of nothing"), ("BOTTLE", "Heart Smart\u2122. Cholesterol free!*")]
STEP_COLS = [(201, 168, 116), (242, 194, 48), (255, 159, 67), (120, 84, 44), (226, 68, 64), (90, 120, 190),
             (150, 156, 160), (207, 214, 220), GOLD]


def oil_steps():
    for i, (name, note) in enumerate(STEPS):
        W, H = 512, 256
        im, p = card(W, H, CREAM, rad=26, bw=10)
        c = STEP_COLS[i]
        p.ellipse([26, 40, 196, 210], fill=c, outline=INK, width=8)
        num = str(i + 1)
        ctext(p, 111, 128, num, F(110, "black"), WHITE if sum(c) < 400 else INK, stroke_width=4, stroke_fill=INK)
        ctext(p, 350, 96, name, fit(p, name, "black", 58, 290), INK)
        ctext(p, 350, 170, note, fit(p, note, "bold", 30, 290), (80, 80, 92))
        save(im, "T_SignOil%d" % (i + 1))


def oil_poster():
    """The process poster: nine steps in a snake, seed to bottle."""
    W, H = 1400, 820
    im, p = card(W, H, CREAM, rad=36, bw=14)
    p.rectangle([14, 14, W - 14, 150], fill=GOLD)
    p.rectangle([14, 146, W - 14, 154], fill=INK)
    ctext(p, W / 2, 72, "FROM SEED TO HEART SMART\u2122", F(70, "black"), INK)
    ctext(p, W / 2, 126, "in nine easy steps", F(34, "bold"), INK)
    cols, bw_, bh = 3, 380, 170
    for i, (name, note) in enumerate(STEPS):
        r, cidx = divmod(i, cols)
        if r % 2 == 1:
            cidx = cols - 1 - cidx
        x = 70 + cidx * (bw_ + 70)
        y = 190 + r * (bh + 30)
        p.rounded_rectangle([x, y, x + bw_, y + bh], radius=24, fill=WHITE, outline=INK, width=6)
        p.ellipse([x + 16, y + 28, x + 126, y + 138], fill=STEP_COLS[i], outline=INK, width=6)
        ctext(p, x + 71, y + 83, str(i + 1), F(64, "black"), INK)
        ctext(p, x + 252, y + 66, name, fit(p, name, "black", 44, 230), INK)
        ctext(p, x + 252, y + 118, note, fit(p, note, "bold", 22, 230), (90, 90, 100))
        if i < len(STEPS) - 1:
            nr = (i + 1) // cols
            if nr == r:
                d = 1 if r % 2 == 0 else -1
                xa = x + bw_ + 6 if d > 0 else x - 6
                arrow(p, xa, y + bh / 2, xa + d * 58, y + bh / 2)
            else:
                arrow(p, x + bw_ / 2, y + bh + 4, x + bw_ / 2, y + bh + 28)
    ctext(p, W / 2, H - 44, "Pure.  Natural.  Heart Smart.*          *results not typical", F(30, "bold"), (90, 90, 100))
    save(im, "T_PosterOilSteps")


def seed_bin_labels():
    W, H = 1600, 200
    im, p = canvas(W, H, INK)
    for i, (name, col) in enumerate(SEEDS):
        x0 = i * 200
        p.rounded_rectangle([x0 + 8, 8, x0 + 192, H - 8], radius=16, fill=CREAM, outline=INK, width=4)
        p.rounded_rectangle([x0 + 8, 8, x0 + 192, 62], radius=16, fill=col, outline=INK, width=4)
        p.rectangle([x0 + 10, 40, x0 + 190, 62], fill=col)
        for k in range(5):
            seed(p, x0 + 40 + k * 30, 36, 10, tuple(min(255, int(v * 0.8 + 30)) for v in col) if sum(col) > 600 else col)
        ctext(p, x0 + 100, 118, name, fit(p, name, "black", 40, 170), INK)
        ctext(p, x0 + 100, 164, "#%d" % (i + 1), F(28, "bold"), (110, 110, 120))
    save(im, "T_SignSeedBins")


def blend_board():
    W, H = 800, 500
    im, p = card(W, H, (250, 250, 246), border=(150, 156, 164), rad=12, bw=18)
    ltext(p, 50, 70, "TODAY'S BLEND:", F(52, "black"), INK)
    for i, (t, c) in enumerate((("soy 40%", (40, 80, 200)), ("canola 35%", (40, 80, 200)), ("corn 25%", (40, 80, 200)))):
        y = 150 + i * 56
        ltext(p, 70, y, t, F(44, "hand"), c)
        p.line([60, y + 4, 330, y - 4], fill=RED, width=6)
    ltext(p, 360, 210, "whatever's", F(66, "hand"), RED)
    ltext(p, 380, 290, "cheapest!!", F(66, "hand"), RED)
    ltext(p, 60, 420, "- mgmt", F(34, "hand"), (40, 80, 200))
    p.rectangle([W - 210, H - 50, W - 60, H - 30], fill=(80, 80, 90))
    save(im, "T_SignBlend")


def hexane_sign():
    W, H = 600, 700
    im, p = card(W, H, WHITE, rad=20, bw=12)
    p.rectangle([12, 12, W - 12, 150], fill=RED)
    ctext(p, W / 2, 82, "HEXANE", F(96, "black"), WHITE, stroke_width=3, stroke_fill=INK)
    cx, cy, s = W / 2, 330, 140
    p.polygon([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], fill=WHITE, outline=INK, width=8)
    for (dx, dy, col, n) in ((0, -s / 2, RED, "3"), (-s / 2, 0, (40, 110, 220), "2"), (s / 2, 0, YEL, "0"), (0, s / 2, WHITE, "")):
        q = s / 2 - 6
        p.polygon([(cx + dx, cy + dy - q), (cx + dx + q, cy + dy), (cx + dx, cy + dy + q), (cx + dx - q, cy + dy)], fill=col,
                  outline=INK, width=5)
        if n:
            ctext(p, cx + dx, cy + dy, n, F(64, "black"), INK)
    ctext(p, W / 2, 520, "Highly flammable \u00b7 Neurotoxin", F(36, "bold"), INK)
    ctext(p, W / 2, 580, "Residual solvent in product:", F(30, "bold"), (90, 90, 100))
    ctext(p, W / 2, 625, "within limits*      *our limits", F(30, "bold"), RED)
    save(im, "T_SignHexane")


def small_sign(name, W, H, title, sub, bg, fg=INK, band=None, face="black"):
    im, p = card(W, H, bg, rad=18, bw=10)
    if band:
        hazard_band(p, 10, H - 46, W - 10, H - 10)
    top = H - (46 if band else 0)
    if sub:
        ctext(p, W / 2, top * 0.40, title, fit(p, title, face, int(H * 0.30), W - 70), fg)
        ctext(p, W / 2, top * 0.76, sub, fit(p, sub, "bold", int(H * 0.15), W - 70), fg)
    else:
        ctext(p, W / 2, top * 0.52, title, fit(p, title, face, int(H * 0.42), W - 70), fg)
    save(im, name)


def poster_heart_smart():
    W, H = 640, 900
    im, p = card(W, H, (255, 236, 170), rad=40, bw=14)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    q = Pen(lay)
    for i in range(-W, W + 2 * H, 80):
        q.polygon([(W / 2, H * 0.55), (i - H, -10), (i - H + 40, -10)], fill=(255, 226, 140))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([14 * K, 14 * K, (W - 14) * K, (H - 14) * K], radius=40 * K, fill=255)
    im.paste(lay, (0, 0), Image.composite(lay.getchannel("A"), Image.new("L", im.size, 0), m))
    ctext(p, W / 2, 80, "HEART SMART\u2122", F(76, "black"), RED, stroke_width=4, stroke_fill=INK)
    ctext(p, W / 2, 140, "100% Pure Vegetable Oil", F(36, "bold"), INK)
    bottle(p, W / 2 - 100, 640, 420)
    heart(p, W / 2 + 140, 400, 170)
    p.rounded_rectangle([60, 680, W - 60, 830], radius=30, fill=CREAM, outline=INK, width=6)
    ctext(p, W / 2, 728, "Cholesterol free!*", F(48, "black"), INK)
    ctext(p, W / 2, 790, "*it never had any", F(30, "bold"), (110, 110, 120))
    save(im, "T_PosterHeartSmart")


def poster_canola():
    W, H = 640, 900
    im, p = card(W, H, (255, 248, 200), rad=40, bw=14)
    ctext(p, W / 2, 96, "CANOLA\u2122", F(110, "black"), (60, 140, 60), stroke_width=4, stroke_fill=INK)
    ctext(p, W / 2, 168, "the oil with a brand-new name!", F(34, "bold"), INK)
    cx, cy = W / 2, 440
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p.ellipse([cx + 92 * math.cos(a) - 70, cy + 92 * math.sin(a) - 70, cx + 92 * math.cos(a) + 70, cy + 92 * math.sin(a) + 70],
                  fill=(255, 220, 40), outline=INK, width=6)
    p.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(250, 180, 30), outline=INK, width=6)
    for s in (-1, 1):
        p.ellipse([cx + s * 22 - 9, cy - 22, cx + s * 22 + 9, cy], fill=INK)
    p.arc([cx - 26, cy, cx + 26, cy + 30], 20, 160, fill=INK, width=6)
    p.line([cx, cy + 160, cx, cy + 300], fill=(60, 140, 60), width=14)
    p.rounded_rectangle([50, 720, W - 50, 850], radius=26, fill=WHITE, outline=INK, width=6)
    ctext(p, W / 2, 764, "(formerly rapeseed)", F(42, "black"), INK)
    ctext(p, W / 2, 818, "Same plant! New name. Renamed 1978.", F(28, "bold"), (110, 110, 120))
    save(im, "T_PosterCanola")


# ======================================================================================================= the lab
FLAVORS = [("STRAWBERRY", "contains no strawberries", (255, 110, 140)), ("VANILLA", "source: beaver (castoreum)", (236, 214, 160)),
           ("BEEF", "contains no beef", (170, 80, 60)), ("SMOKE", "it's sawdust", (150, 150, 156)),
           ("CHICKEN", "vegan!", (250, 200, 90)), ("BUTTER", "dairy-adjacent", (255, 226, 110)),
           ("CHERRY", "from tree bark", (200, 40, 70)), ("FLAVORS", "please stop asking", (160, 220, 170))]


def flavor_labels():
    for i, (name, note, col) in enumerate(FLAVORS):
        W, H = 400, 150
        im, p = card(W, H, WHITE, rad=12, bw=6)
        p.rectangle([6, 6, 70, H - 6], fill=col)
        p.rectangle([66, 6, 72, H - 6], fill=INK)
        ltext(p, 90, 36, "NATURAL", F(26, "black"), (90, 140, 80))
        ltext(p, 90, 76, name + ("" if name == "FLAVORS" else " FLAVOR"), fit(p, name + " FLAVOR", "black", 38, 290), INK)
        ltext(p, 90, 118, note, fit(p, note, "bold", 24, 290), (110, 110, 120))
        save(im, "T_FlavorLabel%d" % (i + 1))


def poster_natural():
    W, H = 640, 900
    im, p = card(W, H, (214, 240, 206), rad=40, bw=14)
    ctext(p, W / 2, 90, "NATURAL", F(110, "black"), (60, 140, 60), stroke_width=4, stroke_fill=INK)
    ctext(p, W / 2, 190, "FLAVOR", F(96, "black"), INK)
    cx, cy = W / 2, 450
    p.ellipse([cx - 140, cy - 190, cx + 140, cy + 150], fill=(126, 210, 110), outline=INK, width=8)
    p.line([cx, cy + 140, cx, cy - 170], fill=INK, width=6)
    for k in range(4):
        y = cy - 110 + k * 60
        p.line([cx, y + 30, cx + 80 - k * 8, y], fill=INK, width=4)
        p.line([cx, y + 30, cx - 80 + k * 8, y], fill=INK, width=4)
    for s in (-1, 1):
        p.ellipse([cx + s * 50 - 16, cy - 50, cx + s * 50 + 16, cy - 10], fill=WHITE, outline=INK, width=5)
        p.ellipse([cx + s * 50 - 7, cy - 36, cx + s * 50 + 7, cy - 18], fill=INK)
    p.arc([cx - 50, cy + 10, cx + 50, cy + 70], 20, 160, fill=INK, width=7)
    p.line([cx, cy + 150, cx, cy + 230], fill=(90, 70, 40), width=14)
    p.rounded_rectangle([50, 700, W - 50, 850], radius=26, fill=WHITE, outline=INK, width=6)
    ctext(p, W / 2, 742, "If it was ever natural,", F(40, "black"), INK)
    ctext(p, W / 2, 800, "it still counts!", F(40, "black"), INK)
    save(im, "T_PosterNatural")


def poster_molecule():
    W, H = 900, 640
    im, p = card(W, H, CREAM, rad=34, bw=14)
    p.rectangle([14, 14, W / 2, H - 14], fill=(214, 240, 206))
    p.rectangle([W / 2, 14, W - 14, H - 14], fill=(226, 228, 236))
    p.rectangle([W / 2 - 4, 14, W / 2 + 4, H - 14], fill=INK)
    ctext(p, W / 4, 70, "NATURAL", F(56, "black"), (60, 140, 60))
    ctext(p, 3 * W / 4, 70, "ARTIFICIAL", F(56, "black"), (90, 90, 110))
    molecule(p, W / 4, 280, 70)
    molecule(p, 3 * W / 4, 280, 70)
    ctext(p, W / 2, 470, "=", F(120, "black"), RED, stroke_width=4, stroke_fill=INK)
    p.rounded_rectangle([60, 520, W - 60, 610], radius=24, fill=WHITE, outline=INK, width=6)
    ctext(p, W / 2, 566, "Same molecule.  Different paperwork.", F(40, "black"), INK)
    save(im, "T_PosterMolecule")


def sign_flavor9():
    W, H = 700, 500
    im, p = card(W, H, (40, 30, 54), border=INK, rad=20, bw=12)
    hazard_band(p, 12, 12, W - 12, 56)
    ctext(p, W / 2, 140, "NATURAL FLAVOR #9", fit(p, "NATURAL FLAVOR #9", "black", 70, W - 80), LILAC)
    for i, t in enumerate(("DO NOT TAP ON THE GLASS", "DO NOT MAKE EYE CONTACT", "DO NOT SING BACK")):
        ctext(p, W / 2, 250 + i * 64, t, F(40, "black"), WHITE)
    hazard_band(p, 12, H - 56, W - 12, H - 12)
    save(im, "T_SignFlavor9")


def poster_taste():
    W, H = 640, 900
    im, p = card(W, H, (255, 214, 226), rad=40, bw=14)
    ctext(p, W / 2, 90, "TASTE IT!", F(100, "black"), RED, stroke_width=4, stroke_fill=INK)
    ctext(p, W / 2, 168, "Flavor #9 is everyone's favorite", F(34, "bold"), INK)
    cx, cy = W / 2, 470
    p.ellipse([cx - 170, cy - 170, cx + 170, cy + 170], fill=(255, 236, 150), outline=INK, width=8)
    for s in (-1, 1):
        p.arc([cx + s * 60 - 40, cy - 70, cx + s * 60 + 40, cy - 10], 200, 340, fill=INK, width=10)
    p.chord([cx - 100, cy - 10, cx + 100, cy + 120], 0, 180, fill=(200, 60, 80), outline=INK, width=8)
    p.ellipse([cx - 40, cy + 50, cx + 40, cy + 110], fill=(255, 120, 150))
    p.rounded_rectangle([50, 700, W - 50, 850], radius=26, fill=WHITE, outline=INK, width=6)
    ctext(p, W / 2, 748, "You'll keep coming back.", F(40, "black"), INK)
    ctext(p, W / 2, 806, "(you will)", F(30, "bold"), (110, 110, 120))
    save(im, "T_PosterTaste")


JOBS = {
    "doors": lambda: (sign_refinery(), sign_flavor_lab()),
    "steps": oil_steps, "poster": oil_poster, "bins": seed_bin_labels, "blend": blend_board, "hexane": hexane_sign,
    "smalls": lambda: (
        small_sign("T_SignNoSparks", 800, 240, "NO SPARKS \u00b7 NO PHONES \u00b7 NO QUESTIONS", None, YEL, band=True),
        small_sign("T_SignCowFeed", 600, 240, "PRESS CAKE \u2192 COW FEED", "back to the Line 3 pens", CREAM),
        small_sign("T_SignVitaminE", 600, 240, "DISTILLATE \u2192 VITAMIN E", "the good part. sold separately", CREAM),
        small_sign("T_SignSoapstock", 600, 240, "SOAPSTOCK \u2192 SOAP", "same stuff, other aisle", CREAM),
        small_sign("T_SignSteam", 480, 160, "STEAM \u2192", None, (60, 64, 72), fg=YEL, face="stencil"),
        small_sign("T_SignOilToLine", 560, 200, "OIL \u2192 LINE 3", "into the meat", GOLD),
        small_sign("T_SignToDoser", 560, 200, "FLAVOR \u2192 LINE 3", "pneumatic, to the doser", (236, 246, 250)),
        small_sign("T_SignSprayDryer", 560, 200, "SPRAY DRYER", "liquid in, powder out", (236, 246, 250)),
        small_sign("T_SignStill", 560, 200, "EXTRACTION", "source material: various", (236, 246, 250)),
        small_sign("T_SignToaster", 560, 200, "DESOLVENTIZER", "cooks the hexane back out", CREAM),
    ),
    "hearts": lambda: (poster_heart_smart(), poster_canola()),
    "labels": flavor_labels, "natural": poster_natural, "molecule": poster_molecule, "flavor9": sign_flavor9,
    "taste": poster_taste,
}

if __name__ == "__main__":
    for name in sys.argv[1:] or JOBS:
        JOBS[name]()
    print("factory art done")
