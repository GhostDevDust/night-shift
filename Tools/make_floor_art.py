"""Draws the art for the two new floors (Dec 30) as PNGs in Art/textures (PIL), in the plant's look
(Tools/make_posters.py, Tools/make_factory_art.py): the freight lift, Sub-level B (Containment: the gallery over
Arena 1 and Specimen H-7, "the Hound") and Level 2 (Administration, Personnel, Signal & Imaging).
Then `Tools/assets.ps1 textures`.

  python Tools/make_floor_art.py               everything
  python Tools/make_floor_art.py badges crt    just those jobs (see JOBS at the bottom)

Every image has the aspect of the card it goes on (T_SignFreight is 100 x 50 cm -> 1024 x 512, and so on; see
CARDS). Drawn at K x the saved size and scaled down so curves come out smooth; coordinates are saved-image pixels.

The staff ID badges (T_BadgeBoard, T_RejectBadges) crop their photos out of the people's model sheets
(Art/people/sheets/<Name>.png: panel 0 is the human from the front, panel 5 the true form). A missing sheet just
leaves that person's badge out, so once a new person is built (Hatch) run `python Tools/make_floor_art.py badges`.

T_SignPersonnel is already taken (the plant's transfer notice, make_decals.py), so the Level 2 door plate is
T_SignPersonnel2. The helpers are copied from make_factory_art.py / make_street_art.py (importing those redraws
their art as a side effect).
"""
import math
import os
import random
import sys
import zlib

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Art", "textures")
SHEETS = os.path.join(ROOT, "Art", "people", "sheets")
K = 2   # supersampling

INK = (43, 43, 53)
CREAM = (255, 246, 232)
WHITE = (255, 255, 255)
PINK = (255, 122, 162)
MINT = (126, 217, 195)
SUN = (255, 209, 102)
TEAL = (62, 110, 117)
RED = (226, 68, 64)
GOLD = (242, 193, 78)
YEL = (255, 201, 53)
NAVY = (46, 60, 110)
GREY = (120, 124, 130)
SKIN = (250, 214, 180)
BLUE = (70, 112, 190)
STALL = (0x7F, 0xA7, 0xB8)     # the restroom stalls
STEEL = (176, 184, 194)
# marker / pen inks
M_BLACK = (30, 32, 40)
M_BLUE = (34, 70, 186)
M_RED = (212, 38, 46)
M_GREEN = (26, 140, 70)
STAMP_RED = (206, 34, 44)

# the card sizes the game shows these on (w x h cm); each PNG is drawn at that aspect
CARDS = {
    "T_SignFreight": (100, 50), "T_LiftDirectory": (50, 60), "T_SignLevelB": (150, 50), "T_SignLevel1": (150, 50),
    "T_SignLevel2": (150, 50), "T_SignContainment": (120, 60), "T_SignDecon": (100, 50), "T_SignArena": (150, 50),
    "T_SignSpecimen": (80, 60), "T_PosterLimbs": (60, 80), "T_TrialLog": (160, 120), "T_SignDummies": (120, 40),
    "T_SignSI": (120, 60), "T_SignPersonnel2": (60, 20), "T_SignHatch": (60, 20), "T_SignCustodial2": (60, 20),
    "T_SignDirectory2": (120, 60), "T_PosterPromotion": (60, 80), "T_PosterTransfer": (60, 80),
    "T_BadgeBoard": (120, 90), "T_RejectBadges": (100, 75), "T_SignReject": (60, 30), "T_ScreenUplink": (48, 30),
    "T_ScreenHerd": (48, 30), "T_ScreenCh6": (48, 30), "T_ScreenArena": (48, 30), "T_ScreenStatic": (48, 30),
    "T_PersonnelFile": (60, 80), "T_GusGraffiti": (100, 50),
}

# ------------------------------------------------------------------------------------------------ drawing helpers
FONTS = "C:/Windows/Fonts/"
FACES = {
    "black": ["seguibl.ttf", "ariblk.ttf", "arialbd.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf"],
    "reg": ["segoeui.ttf", "arial.ttf"],
    "italic": ["segoeuiz.ttf", "segoeuii.ttf", "arialbi.ttf"],
    "stencil": ["ariblk.ttf", "seguibl.ttf", "arialbd.ttf"],
    "hand": ["IndieFlower.ttf", "Inkfree.ttf", "segoepr.ttf"],     # handwriting / marker (as make_maps.py)
    "marker": ["Inkfree.ttf", "IndieFlower.ttf", "segoeprb.ttf"],
    "type": ["courbd.ttf", "cour.ttf"],                             # typewriter
    "mono": ["consolab.ttf", "lucon.ttf", "courbd.ttf"],            # terminal
    "serif": ["georgiab.ttf", "timesbd.ttf"],
    "sign": ["bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf"],     # DIN-ish office wayfinding
}
_fonts = {}


def F(size, face="black"):
    """A font of `size` saved-image pixels (rendered at K x)."""
    key = (size, face)
    if key not in _fonts:
        fo = None
        for f in FACES[face]:
            try:
                fo = ImageFont.truetype(FONTS + f, max(1, round(size * K)))
                if f == "bahnschrift.ttf":
                    fo.set_variation_by_name("Bold")
                break
            except OSError:
                fo = None
        _fonts[key] = fo or ImageFont.load_default()
    return _fonts[key]


class Pen:
    """ImageDraw that takes saved-image coordinates and draws at K x."""
    SCALED = ("width", "radius", "stroke_width")

    def __init__(self, im):
        self.im = im
        self.d = ImageDraw.Draw(im)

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
            kw = self._kw(kw)
            fill = kw.get("fill")
            if self.im.mode == "RGBA" and isinstance(fill, tuple) and len(fill) == 4 and fill[3] < 255:
                lay = Image.new("RGBA", self.im.size, fill[:3] + (0,))   # PIL replaces RGBA pixels; blend instead
                getattr(ImageDraw.Draw(lay), name)(self._xy(xy), *a, **kw)
                self.im.alpha_composite(lay)
            else:
                getattr(self.d, name)(self._xy(xy), *a, **kw)
        return call

    def text(self, xy, text, f, **kw):
        self.d.text((xy[0] * K, xy[1] * K), text, font=f, **self._kw(kw))

    def tlen(self, text, f):
        return self.d.textlength(text, font=f) / K

    def bbox(self, text, f, **kw):
        kw.pop("stroke_fill", None)
        return [c / K for c in self.d.textbbox((0, 0), text, font=f, anchor="ls", **self._kw(kw))]


def canvas(W, H, bg=(0, 0, 0, 0)):
    im = Image.new("RGBA", (round(W * K), round(H * K)), bg if len(bg) == 4 else bg + (255,))
    return im, Pen(im)


def layer(im, col=(0, 0, 0)):
    lay = Image.new("RGBA", im.size, col + (0,))
    return lay, Pen(lay)


def mask_of(im, draw):
    m = Image.new("L", im.size, 0)
    draw(Pen(m))
    return m


def grow(m, r):
    """Dilate (r > 0) or erode (r < 0) a mask by about r saved-image pixels."""
    b = m.filter(ImageFilter.GaussianBlur(abs(r) * K))
    return b.point(lambda v: 255 if v > 30 else 0) if r > 0 else b.point(lambda v: 255 if v > 225 else 0)


def rr_mask(w, h, r):
    m = Image.new("L", (round(w * K), round(h * K)), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], radius=r * K, fill=255)
    return m


def lighten(c, t):
    return tuple(round(a + (255 - a) * t) for a in c)


def darken(c, t):
    return tuple(round(a * (1 - t)) for a in c)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def paint(im, m, color, opacity=1.0):
    """Composite a flat colour through mask m (L, im-sized)."""
    lay = Image.new("RGBA", im.size, color[:3] + (0,))
    lay.putalpha(m if opacity >= 1 else m.point(lambda v: int(v * opacity)))
    im.alpha_composite(lay)


def comp(im, lay, ox, oy):
    """Alpha-composite lay onto im with its top-left at (ox, oy) K-pixels (may hang off any edge)."""
    ox, oy = int(round(ox)), int(round(oy))
    sx0, sy0 = max(0, -ox), max(0, -oy)
    dx0, dy0 = max(0, ox), max(0, oy)
    w = min(lay.width - sx0, im.width - dx0)
    h = min(lay.height - sy0, im.height - dy0)
    if w > 0 and h > 0:
        im.alpha_composite(lay, (dx0, dy0), (sx0, sy0, sx0 + w, sy0 + h))


def place(im, sub, cx, cy, angle=0.0, shadow=None):
    """Composite an RGBA sub-image (K-scaled) centred on (cx, cy), turned angle degrees (anticlockwise), with an
    optional drop shadow (dx, dy, blur, opacity)."""
    if shadow:
        sub = ImageOps.expand(sub, border=int(shadow[2] * 3 * K) + 2, fill=(0, 0, 0, 0))
    r = sub.rotate(angle, resample=Image.BICUBIC, expand=True) if angle else sub
    if shadow:
        dx, dy, blur, op = shadow
        a = r.getchannel("A").filter(ImageFilter.GaussianBlur(blur * K)).point(lambda v: int(v * op))
        sh = Image.new("RGBA", r.size, (22, 16, 12, 0))
        sh.putalpha(a)
        comp(im, sh, cx * K - r.width / 2 + dx * K, cy * K - r.height / 2 + dy * K)
    comp(im, r, cx * K - r.width / 2, cy * K - r.height / 2)


def rot_pt(x, y, cx, cy, angle):
    """Where (x, y) goes when the picture turns angle degrees anticlockwise about (cx, cy)."""
    th = math.radians(angle)
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(th) + dy * math.sin(th), cy - dx * math.sin(th) + dy * math.cos(th)


def save(im, name, wear=0.0, seed=0, post=None):
    assert name in CARDS, name + " is not one of this script's images (it must not overwrite other scripts' art)"
    out = im.resize((im.width // K, im.height // K), Image.LANCZOS).convert("RGB")
    if post:
        out = post(out)
    if wear:
        out = worn(out, wear, seed or zlib.crc32(name.encode()) % 1000)
    out.save(os.path.join(OUT, name + ".png"))
    print(f"  {name}.png {out.width}x{out.height}")


def ctext(p, cx, cy, text, f, fill, **kw):
    """Text whose ink is centred on (cx, cy)."""
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((cx - (x0 + x1) / 2, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


def ltext(p, x, cy, text, f, fill, **kw):
    """Text whose ink starts at x, centred on cy."""
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((x - x0, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


def rtext_r(p, x, cy, text, f, fill, **kw):
    """Text whose ink ends at x, centred on cy."""
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((x - x1, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


def mtext(p, cx, cy, parts):
    """One line in several fonts/colours [(text, font, colour)], centred on (cx, cy), sharing a baseline."""
    widths = [p.tlen(t, f) for t, f, _ in parts]
    tops = [p.bbox(t, f)[1] for t, f, _ in parts]
    bots = [p.bbox(t, f)[3] for t, f, _ in parts]
    x = cx - sum(widths) / 2
    base = cy - (min(tops) + max(bots)) / 2
    for (t, f, c), w in zip(parts, widths):
        p.text((x, base), t, f, fill=c, anchor="ls")
        x += w


def fit(p, text, face, size, maxw, **kw):
    """The biggest font <= size whose ink is at most maxw wide."""
    while size > 8:
        f = F(size, face)
        x0, _, x1, _ = p.bbox(text, f, **kw)
        if x1 - x0 <= maxw:
            return f
        size -= 2
    return F(size, face)


def ink_text(p, cx, cy, text, f, fill, ow=6, ink=INK):
    """Bold cartoon lettering: fill colour with a thick ink outline."""
    ctext(p, cx, cy, text, f, fill, stroke_width=ow, stroke_fill=ink)


def rtext(im, x, y, text, f, fill, angle=0.0, anchor="mm", stroke=0.0, opacity=1.0, under=0, ucol=None, uw=3.0,
          marks=(), seed=0):
    """Text turned angle degrees about its anchor (x, y) (hand lettering). under = that many wobbly underlines;
    marks = [(start, end, colour, kind)] underline ('u') or box ('box') just that slice of the text."""
    sw = max(0, round(stroke * K))
    d0 = ImageDraw.Draw(im)
    bx0, by0, bx1, by1 = d0.textbbox((0, 0), text, font=f, anchor=anchor, stroke_width=sw)
    pad = int((14 + 12 * under) * K)
    lay = Image.new("RGBA", (bx1 - bx0 + 2 * pad, by1 - by0 + 2 * pad), fill[:3] + (0,))
    ax, ay = pad - bx0, pad - by0
    d = ImageDraw.Draw(lay)
    d.text((ax, ay), text, font=f, fill=fill[:3] + (255,), anchor=anchor, stroke_width=sw, stroke_fill=fill[:3] + (255,))
    r = random.Random(seed or zlib.crc32(text.encode()))

    def wobbly(x0, x1, yb, col, w):
        n = max(3, int((x1 - x0) / (30 * K)))
        pts = [(x0 + (x1 - x0) * i / n, yb + r.uniform(-1.4, 1.4) * K + (i / n) * r.uniform(-2, 2) * K) for i in range(n + 1)]
        d.line(pts, fill=col[:3] + (255,), width=round(w * K), joint="curve")

    for k in range(under):
        yb = ay + by1 + (5 + 9 * k) * K
        wobbly(ax + bx0 - 4 * K, ax + bx1 + 6 * K, yb, ucol or fill, uw)
    base = d0.textbbox((0, 0), "x", font=f, anchor=anchor)[3] - d0.textbbox((0, 0), "x", font=f, anchor="ls")[3]   # baseline
    for (s, e, col, kind) in marks:
        x0 = ax + bx0 + d0.textlength(text[:s], font=f)
        x1 = ax + bx0 + d0.textlength(text[:e], font=f)
        if kind == "u":
            wobbly(x0 - 2 * K, x1 + 2 * K, ay + base + 7 * K, col, uw)
        else:
            d.rounded_rectangle([x0 - 8 * K, ay + by0 - 6 * K, x1 + 8 * K, ay + by1 + 8 * K], radius=10 * K, outline=col[:3] + (255,),
                                width=round(uw * K))
    if opacity < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * opacity)))
    w, h = lay.size
    rot = lay.rotate(angle, resample=Image.BICUBIC, expand=True) if angle else lay
    th = math.radians(angle)
    dx, dy = ax - w / 2, ay - h / 2
    nx = dx * math.cos(th) + dy * math.sin(th)
    ny = -dx * math.sin(th) + dy * math.cos(th)
    comp(im, rot, x * K - (rot.width / 2 + nx), y * K - (rot.height / 2 + ny))
    return (bx0 / K, by0 / K, bx1 / K, by1 / K)


def smooth_noise(w, h, cell, seed):
    """Value noise in [0, 1], h x w, feature size ~cell px (a random grid scaled up bicubically)."""
    r = np.random.default_rng(seed)
    cell = max(1, int(cell))
    gw, gh = w // cell + 3, h // cell + 3
    g = Image.fromarray((r.random((gh, gw)) * 255).astype(np.uint8)).resize((gw * cell, gh * cell), Image.BICUBIC)
    return np.asarray(g.crop((cell, cell, cell + w, cell + h)), np.float32) / 255.0


def fbm(w, h, cell, seed, octaves=4):
    s, amp, tot = 0.0, 1.0, 0.0
    for i in range(octaves):
        s = s + amp * smooth_noise(w, h, max(2, cell / 2 ** i), seed + i)
        tot += amp
        amp *= 0.5
    return s / tot


def worn(img, amt, seed=0):
    """A slightly worn print: blotchy fade, grain, a yellowed lift and a few faint scuffs. amt ~0.3 .. 1."""
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    blot = fbm(w, h, 70, seed + 50, 3) - 0.5
    grain = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32)
    a = a * (1 + amt * 0.11 * blot)[..., None] + (amt * 3.2 * grain)[..., None]
    a = a * (1 - 0.05 * amt) + 0.05 * amt * np.array([236, 228, 212], np.float32)
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    lay = Image.new("RGBA", out.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(lay)
    r = random.Random(seed)
    for _ in range(int(16 * amt)):
        x, y = r.uniform(0, w), r.uniform(0, h)
        L, ang = r.uniform(15, 110), r.uniform(-0.6, 0.6) + (math.pi if r.random() < 0.5 else 0)
        d.line([(x, y), (x + L * math.cos(ang), y + L * math.sin(ang))], fill=(255, 255, 255, int(34 * amt)), width=1)
    out.alpha_composite(lay)
    return out.convert("RGB")


def card(W, H, bg, border=INK, rad=30, bw=12):
    im, p = canvas(W, H, border)
    p.rounded_rectangle([bw, bw, W - bw, H - bw], radius=rad, fill=bg)
    return im, p


def bolts(p, W, H, inset=34, r=9):
    for (x, y) in ((inset, inset), (W - inset, inset), (inset, H - inset), (W - inset, H - inset)):
        p.ellipse([x - r, y - r, x + r, y + r], fill=(200, 206, 212), outline=INK, width=3)
        p.line([x - r * 0.6, y, x + r * 0.6, y], fill=INK, width=3)


def hazard_band(im, x0, y0, x1, y1, period=40, rad=0, ow=4):
    """Black and yellow stripes, clipped to the band."""
    w, h = x1 - x0, y1 - y0
    sub, q = canvas(w, h, YEL)
    for x in range(-int(h) - period, int(w) + period, period):
        q.polygon([(x, h), (x + period / 2, h), (x + period / 2 + h, 0), (x + h, 0)], fill=INK)
    im.paste(sub, (round(x0 * K), round(y0 * K)), rr_mask(w, h, rad))
    Pen(im).rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=INK, width=ow)


def fat_arrow(p, x0, y0, x1, y1, w=24, col=SUN, ow=4, head=None):
    """A fat arrow from (x0, y0) to (x1, y1) with an ink outline."""
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    h = head or min(L * 0.55, w * 1.6)
    bx, by = x1 - ux * h, y1 - uy * h
    pts = [(x0 + nx * w / 2, y0 + ny * w / 2), (bx + nx * w / 2, by + ny * w / 2), (bx + nx * w * 1.25, by + ny * w * 1.25), (x1, y1),
           (bx - nx * w * 1.25, by - ny * w * 1.25), (bx - nx * w / 2, by - ny * w / 2), (x0 - nx * w / 2, y0 - ny * w / 2)]
    p.polygon(pts, fill=col, outline=INK if ow else None, width=ow or None)


def stencil_mask(im, x, y, text, f, bridge=0.07):
    """Text as a mask with stencil bridges cut through the closed letters, left/baseline at (x, y)."""
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    d.text((x * K, y * K), text, font=f, fill=255, anchor="ls")
    bw = max(3, f.size * bridge)
    both, top = set("ODQ0CGB8693o"), set("PRAaebdgpq")
    for i, ch in enumerate(text):
        if ch not in both and ch not in top:
            continue
        x0 = x * K + d.textlength(text[:i], font=f)
        bx0, by0, bx1, by1 = f.getbbox(ch, anchor="ls")
        mx = x0 + (bx0 + bx1) / 2
        hgt = by1 - by0
        d.rectangle([mx - bw / 2, y * K + by0 - 2, mx + bw / 2, y * K + by0 + hgt * 0.24], fill=0)
        if ch in both:
            d.rectangle([mx - bw / 2, y * K + by1 - hgt * 0.24, mx + bw / 2, y * K + by1 + 2], fill=0)
    return m


def stencil_at(im, p, cx, cy, text, f, bridge=0.07, left=False):
    """stencil_mask placed by its ink: centred on (cx, cy), or starting at cx when left."""
    x0, y0, x1, y1 = p.bbox(text, f)
    return stencil_mask(im, (cx - x0) if left else (cx - (x0 + x1) / 2), cy - (y0 + y1) / 2, text, f, bridge)


def spray_paint(base, m, color, opacity=0.95, over=7, seed=1, drips=0):
    """Composite paint through mask m onto base, with overspray haze, speckle and (optionally) drips."""
    rng = np.random.default_rng(seed)
    a = np.asarray(m).astype(np.float32) / 255.0
    halo = np.asarray(m.filter(ImageFilter.GaussianBlur(over * K))).astype(np.float32) / 255.0
    speck = (rng.random(a.shape) < halo * 0.08).astype(np.float32)
    if drips:
        h, w = a.shape
        cols = np.nonzero(a.max(axis=0) > 0.5)[0]
        dm = Image.new("L", (w, h), 0)
        dd = ImageDraw.Draw(dm)
        for x in rng.choice(cols, size=min(drips, len(cols)), replace=False):
            ys = np.nonzero(a[:, x] > 0.5)[0]
            y = ys.max()
            ln = rng.uniform(25, 120) * K
            wd = rng.uniform(4, 8) * K
            dd.rectangle([x - wd / 2, y - 4, x + wd / 2, y + ln], fill=255)
            dd.ellipse([x - wd * 0.8, y + ln - wd * 0.8, x + wd * 0.8, y + ln + wd * 0.8], fill=255)
        a = np.maximum(a, np.asarray(dm).astype(np.float32) / 255.0)
    core = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9 * K))).astype(np.float32) / 255.0
    alpha = np.clip(np.maximum.reduce([core, halo * 0.22, speck * 0.8]), 0, 1) * opacity
    lay = Image.new("RGBA", base.size, color + (0,))
    lay.putalpha(Image.fromarray((alpha * 255).astype(np.uint8)))
    base.alpha_composite(lay)


def scuffed(m, seed, amt=0.2, cell=30, scratches=12):
    """Paint mask m with bits worn off: blotches where the noise dips (amt 0.15 light .. 0.3 heavy), plus scrapes."""
    w, h = m.size
    n = fbm(w, h, cell * K, seed, 3)
    keep = np.clip((n - amt) * 12, 0, 1)
    s = Image.new("L", m.size, 0)
    d = ImageDraw.Draw(s)
    r = random.Random(seed)
    for _ in range(scratches):
        x, y = r.uniform(0, w), r.uniform(0, h)
        L, ang = r.uniform(40, 220) * K, r.uniform(-0.3, 0.3)
        d.line([(x, y), (x + L * math.cos(ang), y + L * math.sin(ang))], fill=r.randint(90, 200), width=K)
    keep = keep * (1 - np.asarray(s.filter(ImageFilter.GaussianBlur(0.5 * K)), np.float32) / 255.0)
    return Image.fromarray((np.asarray(m, np.float32) * keep).astype(np.uint8))


def hand_line(p, pts, col, w=4, seed=1, wob=1.6):
    """A wobbly marker line through pts."""
    r = random.Random(seed)
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 26))
        for i in range(n):
            t = i / n
            out.append((x0 + (x1 - x0) * t + r.uniform(-wob, wob) * 0.5, y0 + (y1 - y0) * t + r.uniform(-wob, wob)))
    out.append(pts[-1])
    p.line(out, fill=col, width=w, joint="curve")


def hand_ellipse(p, box, col, w=4, seed=1, turns=1.12):
    """A hand-drawn loop round box: an ellipse that overshoots where it closes."""
    r = random.Random(seed)
    x0, y0, x1, y1 = box
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    start = r.uniform(0, 2 * math.pi)
    pts = []
    n = 60
    for i in range(int(n * turns) + 1):
        t = start + 2 * math.pi * i / n
        k = 1 + 0.06 * math.sin(t * 2 + start) + 0.05 * i / n
        pts.append((cx + a * k * math.cos(t), cy + b * k * math.sin(t)))
    p.line(pts, fill=col, width=w, joint="curve")


def union_outline(im, shapes, col, lw, fill=None):
    """Draw the outline of the union of shapes (a function drawing them white on a mask): one stroke round the
    whole silhouette, like a marker doodle. fill paints the inside first."""
    m = mask_of(im, shapes)
    if fill:
        paint(im, m, fill)
    edge = ImageChops.subtract(grow(m, lw / 2), grow(m, -lw / 2))
    paint(im, edge.filter(ImageFilter.GaussianBlur(0.5 * K)), col)


# -------------------------------------------------------------------------------------------- textures + motifs
def concrete(W, H, seed=1, base=(150, 150, 146)):
    """Poured concrete: mottled grey, fine grit, pores, a few darker blotches (K-scaled RGBA)."""
    w, h = round(W * K), round(H * K)
    n = fbm(w, h, 180 * K, seed, 4)
    grit = smooth_noise(w, h, 2 * K, seed + 7)
    blot = smooth_noise(w, h, 300 * K, seed + 13)
    r = np.random.default_rng(seed)
    shade = 0.86 + 0.30 * (n - 0.5) + 0.10 * (grit - 0.5) - 0.25 * np.clip(blot - 0.6, 0, 1)
    shade = np.where(r.random((h, w)) < 0.002, shade * 0.7, shade)
    rgb = np.clip(np.asarray(base, np.float32)[None, None, :] * shade[..., None], 0, 255).astype(np.uint8)
    return Image.fromarray(rgb, "RGB").filter(ImageFilter.GaussianBlur(0.45 * K)).convert("RGBA")


def cork(W, H, seed=7):
    """Pressed cork, as sd_painting.py makes T_Cork (K-scaled RGBA)."""
    w, h = round(W * K), round(H * K)
    a = 0.5 * smooth_noise(w, h, 3 * K, seed) + 0.3 * smooth_noise(w, h, 7 * K, seed + 1) + 0.2 * smooth_noise(w, h, 19 * K, seed + 2)
    a = (a - a.min()) / (a.max() - a.min())
    rgb = np.array([196, 142, 88], np.float32)[None, None, :] / 255.0 * (0.72 + 0.5 * a[..., None])
    rgb[np.random.default_rng(seed).random((h, w)) > 0.9965] *= 0.45
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6 * K)).convert("RGBA")
    d = ImageDraw.Draw(im)
    r = random.Random(seed)
    for _ in range(int(W * H / 9000)):   # old pin holes
        x, y = r.uniform(0, w), r.uniform(0, h)
        d.ellipse([x - 2 * K, y - 2 * K, x + 2 * K, y + 2 * K], fill=(70, 46, 28))
    return im


def paper(W, H, col=(248, 245, 236), seed=3, fiber=0.05):
    """Paper with a faint fibre and slight uneven tone (K-scaled RGBA)."""
    w, h = round(W * K), round(H * K)
    n = fbm(w, h, 60 * K, seed, 3)
    fine = smooth_noise(w, h, 1.5 * K, seed + 3)
    shade = 1 + fiber * (n - 0.5) + 0.03 * (fine - 0.5)
    rgb = np.clip(np.asarray(col, np.float32)[None, None, :] * shade[..., None], 0, 255).astype(np.uint8)
    return Image.fromarray(rgb, "RGB").convert("RGBA")


def chips(im, x0, y0, x1, y1, seed, amount=1.0, under=(92, 94, 102), reach=30, rad=0):
    """Paint chipped off a plate (box in saved px, corner radius rad) along its edges: the metal underneath shows
    through, with a dark rim. amount ~0.5 .. 1.5."""
    w, h = im.size
    n = fbm(w, h, 22 * K, seed, 3)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.minimum.reduce([xx - x0 * K, yy - y0 * K, x1 * K - xx, y1 * K - yy]) / K
    edge = np.clip(1 - d / reach, 0, 1) ** 1.5
    plate = Image.new("L", im.size, 0)
    ImageDraw.Draw(plate).rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=rad * K, fill=255)
    m = ((n + edge * 0.4 * amount) > 0.95) & (np.asarray(grow(plate, -2)) > 0)
    mi = Image.fromarray((m * 255).astype(np.uint8))
    paint(im, ImageChops.multiply(grow(mi, 1.6), plate), darken(under, 0.45))
    paint(im, mi, under)


def cow_face(p, cx, cy, r, happy=True):
    """Happy Acres' cow (make_posters.cow_face), on a Pen."""
    ow = max(1.2, r / 18)
    COW = (250, 246, 236)
    p.ellipse([cx - r, cy - r, cx + r, cy + r * 0.95], fill=COW, outline=INK, width=ow)
    p.ellipse([cx - r * 0.9, cy - r * 0.85, cx - r * 0.25, cy - r * 0.2], fill=INK)
    p.ellipse([cx + r * 0.45, cy - r * 0.7, cx + r * 0.85, cy - r * 0.3], fill=INK)
    for s in (-1, 1):   # ears + horns
        p.ellipse([cx + s * r * 1.25 - r * 0.32, cy - r * 0.55, cx + s * r * 1.25 + r * 0.32, cy - r * 0.25], fill=COW, outline=INK, width=ow)
        p.polygon([(cx + s * r * 0.45, cy - r * 0.85), (cx + s * r * 0.62, cy - r * 1.25), (cx + s * r * 0.75, cy - r * 0.8)],
                  fill=(245, 225, 180), outline=INK, width=ow * 0.7)
    for s in (-1, 1):   # eyes
        ex = cx + s * r * 0.38
        p.ellipse([ex - r * 0.17, cy - r * 0.25, ex + r * 0.17, cy + r * 0.12], fill=INK)
        p.ellipse([ex - r * 0.07 + s * 0.02 * r, cy - r * 0.2, ex + r * 0.03, cy - r * 0.1], fill=WHITE)
        p.ellipse([ex + s * r * 0.12 - r * 0.12, cy + r * 0.15, ex + s * r * 0.12 + r * 0.12, cy + r * 0.27], fill=(255, 170, 185))
    p.ellipse([cx - r * 0.55, cy + r * 0.2, cx + r * 0.55, cy + r * 0.85], fill=(255, 175, 190), outline=INK, width=ow)
    for s in (-1, 1):
        p.ellipse([cx + s * r * 0.22 - r * 0.07, cy + r * 0.42, cx + s * r * 0.22 + r * 0.07, cy + r * 0.56], fill=(200, 90, 120))
    if happy:
        p.arc([cx - r * 0.2, cy + r * 0.5, cx + r * 0.2, cy + r * 0.75], 20, 160, fill=INK, width=max(1.2, r / 20))


def logo6(p, cx, cy, L, badge=SUN, ink=INK, iris=(70, 150, 230), tv=True):
    """Channel 6's logo (make_street_art.logo6): a TV-set badge with a fat 6 whose bowl is an eye."""
    if tv:
        for s in (-1, 1):
            p.line([(cx, cy - 0.82 * L), (cx + s * 0.55 * L, cy - 1.32 * L)], fill=ink, width=L * 0.07)
            ex, ey = cx + s * 0.55 * L, cy - 1.32 * L
            p.ellipse([ex - 0.08 * L, ey - 0.08 * L, ex + 0.08 * L, ey + 0.08 * L], fill=RED, outline=ink, width=L * 0.03)
        p.ellipse([cx - 0.16 * L, cy - 0.94 * L, cx + 0.16 * L, cy - 0.74 * L], fill=ink)
        p.rounded_rectangle([cx - L, cy - 0.85 * L, cx + L, cy + 0.85 * L], radius=0.32 * L, fill=badge, outline=ink, width=L * 0.07)
    else:
        p.ellipse([cx - L, cy - L, cx + L, cy + L], fill=badge, outline=ink, width=L * 0.07)
    t = 0.2 * L
    rb = 0.36 * L
    bx, by = cx - 0.04 * L, cy + 0.2 * L
    sx, sy, sr = bx + 0.55 * rb, by, 1.55 * rb
    p.arc([sx - sr - t / 2, sy - sr - t / 2, sx + sr + t / 2, sy + sr + t / 2], 180, 282, fill=ink, width=t)
    a = math.radians(282)
    ex, ey = sx + sr * math.cos(a), sy + sr * math.sin(a)
    p.ellipse([ex - t / 2, ey - t / 2, ex + t / 2, ey + t / 2], fill=ink)
    p.ellipse([bx - rb - t / 2, by - rb - t / 2, bx + rb + t / 2, by + rb + t / 2], fill=ink)
    p.ellipse([bx - rb + t / 2, by - rb + t / 2, bx + rb - t / 2, by + rb - t / 2], fill=WHITE)
    ir = 0.17 * L
    p.ellipse([bx - ir, by - ir, bx + ir, by + ir], fill=iris, outline=ink, width=L * 0.025)
    p.ellipse([bx - ir * 0.5, by - ir * 0.5, bx + ir * 0.5, by + ir * 0.5], fill=ink)
    p.ellipse([bx - ir * 0.7, by - ir * 0.75, bx - ir * 0.15, by - ir * 0.2], fill=WHITE)


def horn(p, x0, y0, cx, cy, x1, y1, w0, fill, outline=None, ow=0):
    """A tapering horn along a quadratic curve from (x0, y0) (w0 thick) to its tip (x1, y1)."""
    left, right = [], []
    for i in range(25):
        t = i / 24
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1
        dx = 2 * (1 - t) * (cx - x0) + 2 * t * (x1 - cx)
        dy = 2 * (1 - t) * (cy - y0) + 2 * t * (y1 - cy)
        L = math.hypot(dx, dy) or 1
        w = w0 * (1 - t) ** 0.85 / 2 + 0.6
        left.append((x - dy / L * w, y + dx / L * w))
        right.append((x + dy / L * w, y - dx / L * w))
    p.polygon(left + right[::-1], fill=fill, outline=outline, width=ow or None)


def horned_skull(p, cx, cy, s, ink=INK, hole=YEL):
    """The containment pictogram: a round cartoon skull with cow horns and a third eye."""
    for sg in (-1, 1):
        horn(p, cx + sg * 0.4 * s, cy - 0.48 * s, cx + sg * 1.08 * s, cy - 0.55 * s, cx + sg * 1.0 * s, cy - 1.1 * s, 0.42 * s, ink)
    p.ellipse([cx - 0.66 * s, cy - 0.78 * s, cx + 0.66 * s, cy + 0.36 * s], fill=ink)
    p.rounded_rectangle([cx - 0.42 * s, cy + 0.05 * s, cx + 0.42 * s, cy + 0.66 * s], radius=0.14 * s, fill=ink)
    for sg in (-1, 1):
        p.ellipse([cx + sg * 0.27 * s - 0.19 * s, cy - 0.34 * s, cx + sg * 0.27 * s + 0.19 * s, cy + 0.04 * s], fill=hole)
    p.ellipse([cx - 0.09 * s, cy - 0.62 * s, cx + 0.09 * s, cy - 0.44 * s], fill=hole)
    p.polygon([(cx - 0.08 * s, cy + 0.12 * s), (cx + 0.08 * s, cy + 0.12 * s), (cx, cy + 0.24 * s)], fill=hole)
    p.line([(cx - 0.36 * s, cy + 0.44 * s), (cx + 0.36 * s, cy + 0.44 * s)], fill=hole, width=0.05 * s)
    for i in range(1, 5):
        x = cx - 0.36 * s + i * 0.72 * s / 5
        p.line([(x, cy + 0.32 * s), (x, cy + 0.58 * s)], fill=hole, width=0.045 * s)


def hound_shapes(q, cx, cy, s):
    """Specimen H-7's silhouette on a mask, facing right: a bull-shouldered hound with a big blocky head, cow
    horns, a heavy jaw, a ridge of spikes and a tufted tail. About 3.2 s wide, 2.4 s tall, centred on (cx, cy)."""
    q.ellipse([cx - 1.25 * s, cy - 0.5 * s, cx - 0.35 * s, cy + 0.42 * s], fill=255)           # haunch
    q.ellipse([cx - 0.9 * s, cy - 0.52 * s, cx + 0.5 * s, cy + 0.38 * s], fill=255)            # barrel
    q.ellipse([cx - 0.2 * s, cy - 0.78 * s, cx + 0.82 * s, cy + 0.36 * s], fill=255)           # hump of the shoulders
    for (x, w, bot) in ((-1.2, 0.28, 0.98), (-0.66, 0.28, 0.94), (0.02, 0.3, 1.0), (0.56, 0.3, 0.96)):   # stubby legs, big paws
        q.rounded_rectangle([cx + x * s, cy, cx + (x + w) * s, cy + bot * s], radius=0.1 * s, fill=255)
        q.rounded_rectangle([cx + (x - 0.04) * s, cy + (bot - 0.16) * s, cx + (x + w + 0.06) * s, cy + (bot + 0.04) * s], radius=0.08 * s, fill=255)
    q.ellipse([cx + 0.5 * s, cy - 1.12 * s, cx + 1.42 * s, cy - 0.12 * s], fill=255)           # head
    q.rounded_rectangle([cx + 1.0 * s, cy - 0.68 * s, cx + 1.72 * s, cy - 0.1 * s], radius=0.2 * s, fill=255)   # muzzle
    q.rounded_rectangle([cx + 0.9 * s, cy - 0.3 * s, cx + 1.62 * s, cy + 0.02 * s], radius=0.12 * s, fill=255)  # jaw
    horn(q, cx + 0.72 * s, cy - 0.98 * s, cx + 0.32 * s, cy - 1.38 * s, cx + 0.58 * s, cy - 1.72 * s, 0.24 * s, 255)   # far horn
    horn(q, cx + 1.12 * s, cy - 1.02 * s, cx + 1.5 * s, cy - 1.42 * s, cx + 1.24 * s, cy - 1.74 * s, 0.26 * s, 255)    # near horn
    for i in range(6):                                                                           # ridge of spikes
        x = -0.95 + i * 0.27
        y = -0.46 - 0.3 * math.sin(math.pi * (i + 0.8) / 6.6)
        q.polygon([(cx + (x - 0.13) * s, cy + (y + 0.34) * s), (cx + (x - 0.02) * s, cy + (y - 0.24) * s), (cx + (x + 0.13) * s, cy + (y + 0.34) * s)],
                  fill=255)
    q.line([(cx - 1.18 * s, cy - 0.15 * s), (cx - 1.5 * s, cy - 0.32 * s), (cx - 1.62 * s, cy - 0.66 * s)], fill=255, width=0.13 * s, joint="curve")
    q.ellipse([cx - 1.76 * s, cy - 0.98 * s, cx - 1.44 * s, cy - 0.6 * s], fill=255)             # tail tuft


HOUND_EYES = [(0.78, -0.84, 0.1), (1.02, -0.9, 0.12), (1.24, -0.74, 0.1), (0.88, -0.6, 0.12), (1.12, -0.52, 0.09),
              (0.66, -0.56, 0.07), (1.32, -0.92, 0.065)]


def hound_face(p, cx, cy, s, eye, ink, lw, teeth=WHITE):
    """The Hound's many eyes and its zigzag of teeth, on top of its silhouette."""
    for (x, y, r) in HOUND_EYES:
        p.ellipse([cx + (x - r) * s, cy + (y - r) * s, cx + (x + r) * s, cy + (y + r) * s], fill=eye, outline=ink, width=lw * 0.6)
        p.ellipse([cx + (x - r * 0.38) * s, cy + (y - r * 0.38) * s, cx + (x + r * 0.38) * s, cy + (y + r * 0.38) * s], fill=ink)
    pts = [(cx + (0.98 + i * 0.085) * s, cy + (-0.3 if i % 2 == 0 else -0.17) * s) for i in range(9)]
    p.line(pts, fill=teeth, width=lw, joint="curve")


def target(p, cx, cy, r, a=YEL, b=INK, ow=4):
    """A crash-test dummy's target: a circle in alternating quarters."""
    for i in range(4):
        p.pieslice([cx - r, cy - r, cx + r, cy + r], i * 90, i * 90 + 90, fill=a if i % 2 else b)
    p.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=ow)


def sparkle(p, x, y, r, fill=WHITE):
    p.polygon([(x, y - r), (x + r * 0.22, y - r * 0.22), (x + r, y), (x + r * 0.22, y + r * 0.22), (x, y + r),
               (x - r * 0.22, y + r * 0.22), (x - r, y), (x - r * 0.22, y - r * 0.22)], fill=fill)


def heart(p, cx, cy, s, fill=RED, ow=5):
    pts = []
    for i in range(61):
        t = math.pi * 2 * i / 60
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 34, cy - y * s / 34))
    p.polygon(pts, fill=fill, outline=INK, width=ow)


def capsule(p, x0, y0, x1, y1, w, fill):
    """A thick round-ended bar from (x0, y0) to (x1, y1)."""
    L = math.hypot(x1 - x0, y1 - y0) or 1
    nx, ny = -(y1 - y0) / L * w / 2, (x1 - x0) / L * w / 2
    p.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], fill=fill)
    for (x, y) in ((x0, y0), (x1, y1)):
        p.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill)


def key_shape(p, x, y, L, ang, col):
    """A key hanging from (x, y) at angle ang (radians, 0 = straight down), L long."""
    ux, uy = math.sin(ang), math.cos(ang)
    nx, ny = uy, -ux
    br = L * 0.2
    bx, by = x + ux * br, y + uy * br
    sx, sy = x + ux * br * 1.8, y + uy * br * 1.8
    ex, ey = x + ux * L, y + uy * L
    w = L * 0.11
    p.polygon([(sx + nx * w, sy + ny * w), (ex + nx * w, ey + ny * w), (ex - nx * w, ey - ny * w), (sx - nx * w, sy - ny * w)], fill=col,
              outline=INK, width=2.5)
    for k in range(3):   # the bitting
        t = 0.62 + k * 0.12
        tx, ty = x + ux * L * t, y + uy * L * t
        p.polygon([(tx + nx * w, ty + ny * w), (tx + nx * w * 2.1 + ux * L * 0.04, ty + ny * w * 2.1 + uy * L * 0.04),
                   (tx + nx * w + ux * L * 0.08, ty + ny * w + uy * L * 0.08)], fill=col, outline=INK, width=2)
    p.ellipse([bx - br, by - br, bx + br, by + br], fill=col, outline=INK, width=3)
    p.ellipse([bx - br * 0.35 - ux * br * 0.35, by - br * 0.35 - uy * br * 0.35, bx + br * 0.35 - ux * br * 0.35, by + br * 0.35 - uy * br * 0.35],
              fill=INK)


def rubber_stamp(im, cx, cy, w, h, lines, color=STAMP_RED, angle=0.0, seed=1, opacity=0.86, double=True, rad=12, grunge=1.0):
    """An inked rubber stamp: border(s) and lines [(text, face, size, y)], patchy ink (grunge 0 solid .. 1 worn),
    turned angle degrees."""
    m = Image.new("L", (round(w * K), round(h * K)), 0)
    q = Pen(m)
    q.rounded_rectangle([3, 3, w - 3, h - 3], radius=rad, outline=255, width=max(3, h * 0.05))
    if double:
        q.rounded_rectangle([3 + h * 0.1, 3 + h * 0.1, w - 3 - h * 0.1, h - 3 - h * 0.1], radius=rad * 0.6, outline=255, width=max(1.5, h * 0.02))
    for (text, face, size, y) in lines:
        ctext(q, w / 2, y, text, fit(q, text, face, size, w * 0.8), 255)
    a = np.asarray(m, np.float32) / 255.0
    n = fbm(m.width, m.height, 9 * K, seed, 3)
    rr = np.random.default_rng(seed)
    ink = (np.clip((n - 0.3 * grunge) * 4.5 + (1 - grunge) * 0.6, 0, 1) * (rr.random(a.shape) > 0.07 * grunge) *
           (1 - 0.25 * grunge + 0.25 * grunge * smooth_noise(m.width, m.height, 40 * K, seed + 5)))
    lay = Image.new("RGBA", m.size, color + (0,))
    lay.putalpha(Image.fromarray((np.clip(a * ink * opacity, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.4 * K)))
    place(im, lay, cx, cy, angle)


def pin(p, x, y, col, r=12):
    """A push pin seen from the front: a shadow, a round head, a shine."""
    p.ellipse([x - r + 5, y - r + 7, x + r + 5, y + r + 7], fill=(30, 20, 10, 90))
    p.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=INK, width=2.5)
    p.ellipse([x - r * 0.55, y - r * 0.6, x - r * 0.05, y - r * 0.15], fill=lighten(col, 0.6))


def tape(im, cx, cy, w, h, angle, seed=1):
    """A strip of masking tape: translucent beige with torn ends."""
    sub, q = canvas(w, h, (0, 0, 0, 0))
    r = random.Random(seed)
    pts = [(0, 0)]
    for i in range(1, 7):
        pts.append((r.uniform(-3, 3), h * i / 6))
    pts += [(w + r.uniform(-3, 3), h * i / 6) for i in range(6, -1, -1)]
    q.polygon(pts, fill=(236, 222, 180, 200))
    a = np.asarray(sub.getchannel("A"), np.float32) * (0.85 + 0.15 * smooth_noise(sub.width, sub.height, 6 * K, seed))
    sub.putalpha(Image.fromarray(a.astype(np.uint8)))
    place(im, sub, cx, cy, angle, shadow=(1, 1.5, 1.5, 0.25))


def poster_base(W, H, bg, ray, center, n=28, rad=40, bw=14):
    """A poster card with a sunburst behind everything."""
    im, p = card(W, H, bg, rad=rad, bw=bw)
    lay, q = layer(im)
    cx, cy = center
    R = (W + H) * 2
    for i in range(n):
        t0 = 2 * math.pi * i / n
        t1 = t0 + math.pi / n
        q.polygon([(cx, cy), (cx + R * math.cos(t0), cy + R * math.sin(t0)), (cx + R * math.cos(t1), cy + R * math.sin(t1))], fill=ray)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([bw * K, bw * K, (W - bw) * K, (H - bw) * K], radius=rad * K, fill=255)
    im.paste(lay, (0, 0), ImageChops.multiply(lay.getchannel("A"), m))
    return im, Pen(im)


# =========================================================================================================== lift
def sign_freight():
    W, H = 1024, 512
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([8, 8, W - 8, H - 8], radius=30, fill=YEL)
    steel = fbm(im.width, im.height, 3 * K, 41, 2)   # a faint brushed grain in the paint
    grain = Image.fromarray((np.clip(0.5 + (steel - 0.5) * 2.0, 0, 1) * 255).astype(np.uint8)).resize(im.size)
    paint(im, ImageChops.multiply(grain, mask_of(im, lambda q: q.rounded_rectangle([8, 8, W - 8, H - 8], radius=30, fill=34))), INK)
    chips(im, 8, 8, W - 8, H - 8, seed=5, amount=1.0, rad=30)
    bolts(p, W, H, inset=36, r=12)
    f = fit(p, "FREIGHT LIFT", "stencil", 200, W - 150)
    spray_paint(im, stencil_at(im, p, W / 2, 168, "FREIGHT LIFT", f), INK, opacity=0.96, over=2.5, seed=3)
    small = "KEY OPERATED  \u00b7  CAPACITY 2000 KG  \u00b7  NO RIDING ON THE ROOF"
    ctext(p, W / 2, 312, small, fit(p, small, "bold", 34, W - 150), INK)
    hazard_band(im, 44, 368, W - 44, 446, period=56, rad=10)
    save(im, "T_SignFreight", wear=0.7)


def lift_directory():
    W, H = 640, 768
    ENAMEL = (30, 58, 124)
    im, p = canvas(W, H, (40, 40, 46))
    p.rounded_rectangle([3, 3, W - 3, H - 3], radius=44, fill=ENAMEL)
    lay, q = layer(im, (255, 255, 255))   # a soft glaze highlight
    q.ellipse([-300, -420, W * 0.95, H * 0.42], fill=(255, 255, 255, 26))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(30 * K)))
    p.rounded_rectangle([22, 22, W - 22, H - 22], radius=30, outline=CREAM, width=6)
    for (x, y) in ((48, 48), (W - 48, 48), (48, H - 48), (W - 48, H - 48)):
        p.ellipse([x - 13, y - 13, x + 13, y + 13], fill=(196, 200, 206), outline=INK, width=3)
        p.line([x - 8, y - 8, x + 8, y + 8], fill=INK, width=3)
    # the header: the cow in a cream roundel, HAPPY ACRES
    p.ellipse([W / 2 - 74, 44, W / 2 + 74, 192], fill=CREAM, outline=INK, width=5)
    cow_face(p, W / 2, 126, 50)
    ctext(p, W / 2, 226, "HAPPY ACRES MEAT CO.", fit(p, "HAPPY ACRES MEAT CO.", "black", 40, W - 150), CREAM)
    rows = [("2", ["ADMINISTRATION", "PERSONNEL", "SIGNAL & IMAGING"], [CREAM] * 3),
            ("1", ["PLANT FLOOR", "LINE 3 \u00b7 REFINERY", "FLAVOR LAB"], [CREAM] * 3),
            ("B", ["CONTAINMENT", "(AUTHORIZED STAFF)"], [CREAM, (255, 156, 140)])]
    tf = min((fit(p, t, "bold", 36, W - 250) for _, ls, _ in rows for t in ls), key=lambda f: f.size)
    y0, rh = 262, 152
    for i, (glyph, lines, cols) in enumerate(rows):
        p.line([(58, y0 + i * rh), (W - 58, y0 + i * rh)], fill=CREAM, width=3)
        cy = y0 + i * rh + rh / 2
        p.ellipse([62, cy - 54, 170, cy + 54], fill=CREAM, outline=INK, width=4)
        ctext(p, 116, cy, glyph, F(78, "black"), ENAMEL)
        n = len(lines)
        for k, (t, c) in enumerate(zip(lines, cols)):
            ltext(p, 200, cy + (k - (n - 1) / 2) * 42, t, tf, c)
    chips(im, 3, 3, W - 3, H - 3, seed=9, amount=0.9, under=(36, 34, 36), reach=24, rad=44)
    save(im, "T_LiftDirectory", wear=0.45)


FLOORS = [("T_SignLevelB", "B", "SUB-LEVEL B", "CONTAINMENT", (226, 76, 56)),
          ("T_SignLevel1", "1", "LEVEL 1", "PLANT FLOOR", YEL),
          ("T_SignLevel2", "2", "LEVEL 2", "ADMINISTRATION", (84, 156, 226))]


def floor_marks():
    for i, (name, glyph, small, big, col) in enumerate(FLOORS):
        W, H = 1536, 512
        im = concrete(W, H, seed=30 + i)
        p = Pen(im)
        bx0, by0, bx1, by1 = 64, 52, 468, 460
        block = mask_of(im, lambda q: q.rectangle([bx0, by0, bx1, by1], fill=255))
        spray_paint(im, scuffed(block, 60 + i, amt=0.17), col, opacity=0.95, over=3, seed=11 + i)
        gf = F(470, "stencil")
        spray_paint(im, scuffed(stencil_at(im, p, (bx0 + bx1) / 2, (by0 + by1) / 2 + 4, glyph, gf), 70 + i, amt=0.17), INK, opacity=0.95,
                    over=2.5, seed=21 + i)
        fs = fit(p, small, "stencil", 92, 920)
        spray_paint(im, scuffed(stencil_at(im, p, 540, 150, small, fs, left=True), 80 + i, amt=0.15), lighten(col, 0.22), opacity=0.95, over=2.5,
                    seed=31 + i)
        fb = fit(p, big, "stencil", 172, 930)
        spray_paint(im, scuffed(stencil_at(im, p, 540, 318, big, fb, left=True), 90 + i, amt=0.15), (238, 236, 228), opacity=0.93, over=2.5,
                    seed=41 + i)
        stripe = mask_of(im, lambda q: q.rectangle([540, 418, W - 64, 446], fill=255))
        spray_paint(im, scuffed(stripe, 100 + i, amt=0.22), col, opacity=0.9, over=3, seed=51 + i)
        save(im, name)


# ===================================================================================================== sub-level B
def warning_triangle(p, cx, cy, R, fill=YEL, ow=16):
    pts = [(cx + R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a))) for a in (-90, 30, 150)]
    p.polygon(pts, fill=INK)
    p.line(pts + pts[:2], fill=INK, width=ow, joint="curve")
    r2 = R - 2 * ow * 1.25
    p.polygon([(cx + r2 * math.cos(math.radians(a)), cy + r2 * math.sin(math.radians(a))) for a in (-90, 30, 150)], fill=fill)


def sign_containment():
    W, H = 1024, 512
    im, p = card(W, H, WHITE, rad=22, bw=12)
    warning_triangle(p, 196, 236, 186)
    horned_skull(p, 196, 268, 64)
    tx = 680
    ctext(p, tx, 96, "CONTAINMENT AREA", fit(p, "CONTAINMENT AREA", "black", 76, 580), INK)
    p.rounded_rectangle([392, 158, W - 40, 238], radius=14, fill=RED, outline=INK, width=4)
    ctext(p, (392 + W - 40) / 2, 198, "AUTHORIZED PERSONNEL ONLY", fit(p, "AUTHORIZED PERSONNEL ONLY", "black", 44, W - 472), WHITE)
    ctext(p, tx, 312, "SPECIMENS ARE NOT PETS", fit(p, "SPECIMENS ARE NOT PETS", "black", 50, 580), INK)
    hazard_band(im, 30, H - 92, W - 30, H - 32, period=48, rad=8)
    save(im, "T_SignContainment", wear=0.55)


def sign_decon():
    W, H = 1024, 512
    DECON = (34, 138, 150)
    im, p = card(W, H, DECON, rad=26, bw=12)
    p.rounded_rectangle([28, 28, W - 28, H - 28], radius=16, outline=WHITE, width=5)
    # the icon: three nozzles, a mist, a person walking slowly through it
    ix0, iy0, ix1, iy1 = 64, 70, 344, 440
    p.rounded_rectangle([ix0, iy0, ix1, iy1], radius=26, fill=WHITE, outline=INK, width=5)
    for k in range(3):
        nx = ix0 + 60 + k * 80
        p.rounded_rectangle([nx - 20, iy0 + 22, nx + 20, iy0 + 44], radius=6, fill=DECON)
        p.polygon([(nx - 12, iy0 + 44), (nx + 12, iy0 + 44), (nx + 24, iy0 + 58), (nx - 24, iy0 + 58)], fill=DECON)
    r = random.Random(4)
    for _ in range(46):
        x, y = r.uniform(ix0 + 26, ix1 - 26), r.uniform(iy0 + 70, iy1 - 40)
        rr = r.uniform(3, 7)
        p.ellipse([x - rr, y - rr, x + rr, y + rr], fill=lighten(DECON, 0.55))
    cx, cy = (ix0 + ix1) / 2, 270
    p.ellipse([cx - 26, cy - 104, cx + 26, cy - 52], fill=DECON)                     # head
    capsule(p, cx, cy - 34, cx + 4, cy + 52, 52, DECON)                              # body
    capsule(p, cx - 4, cy + 54, cx - 38, cy + 140, 26, DECON)                        # legs, mid-step
    capsule(p, cx + 6, cy + 54, cx + 34, cy + 136, 26, DECON)
    capsule(p, cx - 10, cy - 20, cx - 44, cy + 40, 22, DECON)                        # arms
    capsule(p, cx + 12, cy - 20, cx + 46, cy + 34, 22, DECON)
    ctext(p, 668, 190, "DECONTAMINATION", fit(p, "DECONTAMINATION", "black", 86, 590), WHITE)
    ctext(p, 668, 300, "WALK SLOWLY \u00b7 DO NOT INHALE", fit(p, "WALK SLOWLY \u00b7 DO NOT INHALE", "black", 46, 590), SUN)
    for k in range(6):   # footprints, walking slowly
        fx, fy = 420 + k * 92, 396 + (12 if k % 2 else -12)
        p.ellipse([fx - 30, fy - 8, fx - 12, fy + 8], fill=lighten(DECON, 0.35))
        p.rounded_rectangle([fx - 6, fy - 11, fx + 26, fy + 11], radius=10, fill=lighten(DECON, 0.35))
    save(im, "T_SignDecon", wear=0.5)


def red_lamp(im, p, cx, cy, s, lit=True):
    """A caged red warning lamp on a wall plate."""
    if lit:
        g = mask_of(im, lambda q: q.ellipse([cx - s * 1.0, cy - s * 1.1, cx + s * 1.0, cy + s * 0.7], fill=255))
        paint(im, g.filter(ImageFilter.GaussianBlur(s * 0.7 * K)), (255, 60, 50), 0.85)
    p.rounded_rectangle([cx - s * 0.95, cy + s * 0.45, cx + s * 0.95, cy + s * 0.75], radius=s * 0.08, fill=(150, 156, 166), outline=INK, width=5)
    p.chord([cx - s * 0.72, cy - s * 0.85, cx + s * 0.72, cy + s * 0.9], 180, 360, fill=(255, 76, 60) if lit else (150, 40, 40), outline=INK,
            width=5)
    p.rectangle([cx - s * 0.72, cy + s * 0.02, cx + s * 0.72, cy + s * 0.46], fill=(255, 76, 60) if lit else (150, 40, 40), outline=INK, width=5)
    p.ellipse([cx - s * 0.42, cy - s * 0.62, cx - s * 0.1, cy - s * 0.3], fill=(255, 200, 190))
    for k in range(-2, 3):   # the wire cage
        x = cx + k * s * 0.3
        top = cy - s * 0.85 * math.sqrt(max(0.0, 1 - (k * 0.3 / 0.72) ** 2)) - s * 0.06
        p.line([(x, top), (x, cy + s * 0.46)], fill=INK, width=4)
    p.arc([cx - s * 0.78, cy - s * 0.92, cx + s * 0.78, cy + s * 0.98], 180, 360, fill=INK, width=5)
    p.line([(cx - s * 0.78, cy + s * 0.05), (cx + s * 0.78, cy + s * 0.05)], fill=INK, width=4)


def sign_arena():
    W, H = 1536, 512
    im, p = card(W, H, (36, 34, 46), rad=26, bw=12)
    hazard_band(im, 12, 12, W - 12, 52, period=44, rad=0)
    hazard_band(im, 12, H - 52, W - 12, H - 12, period=44, rad=0)
    red_lamp(im, p, 214, 262, 120)
    ctext(p, 872, 214, "ARENA 1", fit(p, "ARENA 1", "black", 230, 1000, stroke_width=6), SUN, stroke_width=6, stroke_fill=INK)
    ctext(p, 872, 382, "TRIAL IN PROGRESS WHEN RED LIGHT IS ON", fit(p, "TRIAL IN PROGRESS WHEN RED LIGHT IS ON", "black", 50, 1040), WHITE)
    save(im, "T_SignArena", wear=0.5)


def sign_specimen():
    W, H = 1024, 768
    MAROON = (150, 30, 44)
    im, p = card(W, H, CREAM, rad=24, bw=12)
    p.rounded_rectangle([12, 12, W - 12, 190], radius=24, fill=MAROON)
    p.rectangle([12, 120, W - 12, 172], fill=MAROON)
    p.rectangle([12, 172, W - 12, 180], fill=INK)
    ctext(p, W / 2, 96, "SPECIMEN H-7", fit(p, "SPECIMEN H-7", "black", 116, W - 120), WHITE)
    ctext(p, W / 2, 248, "\u201cTHE HOUND\u201d", F(70, "black"), INK)
    rules = ["DO NOT TAP GLASS", "DO NOT FEED", "DO NOT MAKE EYE CONTACT", "IF IT SPEAKS, LEAVE."]
    rf = fit(p, "DO NOT MAKE EYE CONTACT", "black", 44, 560)
    for k, t in enumerate(rules):
        y = 340 + k * 74
        last = k == len(rules) - 1
        p.ellipse([70, y - 24, 118, y + 24], fill=RED if last else INK)
        p.line([(84, y - 10), (104, y + 10)], fill=WHITE, width=6)
        p.line([(104, y - 10), (84, y + 10)], fill=WHITE, width=6)
        ltext(p, 140, y, t, rf, RED if last else INK)
    # the specimen, small: a silhouette with glowing eyes
    union_outline(im, lambda q: hound_shapes(q, 824, 478, 88), INK, 4, fill=INK)
    hound_face(p, 824, 478, 88, (255, 214, 90), INK, 4)
    hazard_band(im, 30, H - 84, W - 30, H - 32, period=46, rad=8)
    save(im, "T_SignSpecimen", wear=0.5)


def poster_limbs():
    W, H = 768, 1024
    im, p = poster_base(W, H, (190, 232, 222), (170, 222, 210), center=(W / 2, 560))
    ink_text(p, W / 2, 104, "KEEP ALL LIMBS", fit(p, "KEEP ALL LIMBS", "black", 100, W - 100, stroke_width=6), WHITE, ow=6)
    ink_text(p, W / 2, 208, "INSIDE THE GALLERY", fit(p, "INSIDE THE GALLERY", "black", 74, W - 100, stroke_width=5), RED, ow=5)
    # the gallery rail the arm reaches over
    for x in (150, 618):
        p.rounded_rectangle([x - 14, 520, x + 14, 800], radius=6, fill=STEEL, outline=INK, width=5)
    for y in (560, 680):
        p.rounded_rectangle([40, y - 15, W - 40, y + 15], radius=12, fill=STEEL, outline=INK, width=5)
    # the arm: a skin layer (upper arm, forearm, thumbs-up), a sleeve layer with a bite out of it
    SLEEVE = (84, 120, 196)
    sx0, sy0, sx1, sy1 = -40, 470, 400, 420   # the sleeve, shoulder to cuff
    arm, a = layer(im, SKIN)
    for grow_, col in ((6, INK), (0, SKIN)):
        capsule(a, sx0, sy0, sx1 + 40, sy1 - 4, 70 + 2 * grow_, col)
        capsule(a, sx1, sy1, 560, 390, 80 + 2 * grow_, col)
        a.rounded_rectangle([540 - grow_, 336 - grow_, 650 + grow_, 444 + grow_], radius=40 + grow_, fill=col)
        a.rounded_rectangle([578 - grow_, 248 - grow_, 622 + grow_, 360 + grow_], radius=22 + grow_, fill=col)
    for k in range(3):
        a.arc([600, 356 + k * 26, 660, 386 + k * 26], 270, 90, fill=INK, width=4)
    a.line([(586, 300), (606, 300)], fill=(230, 180, 150), width=4)
    sleeve, s_ = layer(im, SLEEVE)
    for grow_, col in ((6, INK), (0, SLEEVE)):
        capsule(s_, sx0, sy0, sx1, sy1, 128 + 2 * grow_, col)
        s_.rounded_rectangle([sx1 - 18 - grow_, sy1 - 70 - grow_, sx1 + 24 + grow_, sy1 + 70 + grow_], radius=16 + grow_, fill=col)
    s_.rounded_rectangle([sx1 - 18, sy1 - 70, sx1 + 24, sy1 + 70], radius=16, fill=darken(SLEEVE, 0.15))
    for k in range(3):   # fabric folds
        s_.arc([120 + k * 80, 430, 190 + k * 80, 520], 200, 300, fill=darken(SLEEVE, 0.3), width=4)
    # the bite: a scalloped notch out of the sleeve's top edge (one scallop a tooth), a few shreds flying off
    bx, by, br = 292, 338, 50
    teeth = [math.pi * (0.12 + 0.76 * i / 6) for i in range(7)]
    bite = mask_of(im, lambda q: [q.ellipse([bx - br, by - br, bx + br, by + br], fill=255)] +
                   [q.ellipse([bx + (br + 2) * math.cos(t) - 12, by + (br + 2) * math.sin(t) - 12, bx + (br + 2) * math.cos(t) + 12,
                               by + (br + 2) * math.sin(t) + 12], fill=255) for t in teeth])
    sa = sleeve.getchannel("A")
    rim = ImageChops.multiply(ImageChops.subtract(grow(bite, 3.5), bite), sa)
    sleeve.putalpha(ImageChops.subtract(sa, bite))
    im.alpha_composite(arm)
    im.alpha_composite(sleeve)
    paint(im, rim, INK)
    for (x, y, a_) in ((252, 300, 20), (300, 276, -10), (346, 296, 35)):   # shreds of sleeve
        pts = [rot_pt(x + dx, y + dy, x, y, a_) for dx, dy in ((-11, -6), (9, -8), (12, 5), (-8, 8))]
        p.polygon(pts, fill=SLEEVE, outline=INK, width=3)
    for (x0, y0, x1, y1) in ((226, 318, 206, 300), (360, 316, 384, 298), (294, 262, 294, 240)):   # it happened fast
        p.line([(x0, y0), (x1, y1)], fill=INK, width=4)
    p.rounded_rectangle([50, 838, W - 50, 978], radius=26, fill=CREAM, outline=INK, width=6)
    ctext(p, W / 2, 884, "Lost limbs are not covered by", fit(p, "Lost limbs are not covered by", "black", 38, W - 150), INK)
    ctext(p, W / 2, 936, "your Happy Acres health plan.", fit(p, "your Happy Acres health plan.", "bold", 34, W - 160), (100, 100, 112))
    save(im, "T_PosterLimbs", wear=0.5)


def trial_log():
    W, H = 1600, 1200
    im, p = canvas(W, H, (196, 200, 208))
    p.rectangle([0, 0, W, H], outline=(150, 156, 166), width=6)
    p.rectangle([22, 22, W - 22, H - 92], fill=(160, 166, 176))
    bx0, by0, bx1, by1 = 34, 34, W - 34, H - 104
    # the board: white, a faint sheen, the ghosts of old trials
    w_, h_ = im.size
    sheen = smooth_noise(w_, h_, 400 * K, 3)
    base = np.clip(246 - 10 * (sheen - 0.5), 0, 255)
    board = Image.fromarray(np.dstack([base, base + 1, base + 3]).clip(0, 255).astype(np.uint8)).convert("RGBA")
    im.paste(board.crop((bx0 * K, by0 * K, bx1 * K, by1 * K)), (bx0 * K, by0 * K))
    ghost, gq = layer(im, (150, 154, 160))
    r = random.Random(12)
    olds = ["H-3 vs DUMMY (pig)  3:58", "H-4 ESCAPED??", "feed at 6", "1:58", "ARENA 2 CLOSED", "H-2 retired", "order more dummies",
            "smell test - pipe 4", "11  H-4 vs DUMMY  2:44", "hose down the pit", "TUES: hose down", "9  H-3  4:10"]
    for t in olds:
        rtext(ghost, r.uniform(160, W - 380), r.uniform(120, H - 200), t, F(r.choice([40, 48, 56]), "hand"), (150, 154, 160),
              angle=r.uniform(-4, 4), anchor="lm", stroke=1.0)
    for _ in range(6):
        x, y = r.uniform(100, W - 300), r.uniform(100, H - 250)
        hand_ellipse(gq, [x, y, x + r.uniform(80, 220), y + r.uniform(40, 90)], (150, 154, 160), 4, seed=r.randint(0, 99))
    ga = np.asarray(ghost.getchannel("A"), np.float32) * (0.05 + 0.15 * smooth_noise(w_, h_, 90 * K, 5))
    ghost.putalpha(Image.fromarray(ga.astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2 * K)))
    im.alpha_composite(ghost)
    smear, sq = layer(im, (200, 204, 212))
    for _ in range(9):   # eraser swipes
        x, y = r.uniform(80, W - 400), r.uniform(80, H - 260)
        sq.rounded_rectangle([x, y, x + r.uniform(200, 420), y + r.uniform(40, 80)], radius=30, fill=(200, 204, 212, 255))
    smear.putalpha(smear.getchannel("A").filter(ImageFilter.GaussianBlur(14 * K)).point(lambda v: int(v * 0.25)))
    im.alpha_composite(smear)
    # the tray along the bottom, with markers
    p.rectangle([40, H - 92, W - 40, H - 30], fill=(176, 182, 190), outline=(130, 136, 146), width=4)
    p.rectangle([40, H - 92, W - 40, H - 80], fill=(150, 156, 166))
    for k, col in enumerate((M_RED, M_BLUE, M_BLACK, M_GREEN)):
        x = 240 + k * 230 + (40 if k == 3 else 0)
        p.rounded_rectangle([x, H - 76, x + 150, H - 46], radius=12, fill=(236, 236, 232), outline=INK, width=3)
        p.rounded_rectangle([x + 112, H - 78, x + 168, H - 44], radius=10, fill=col, outline=INK, width=3)
    # the log
    hf = F(80, "hand")
    rtext(im, 104, 124, "TRIAL LOG - ARENA 1", hf, M_BLACK, angle=0.8, anchor="lm", stroke=1.6, under=1, ucol=M_RED, uw=5)
    cols = {"#": 104, "TRIAL": 196, "TIME": 960, "NOTES": 1172}
    for k, x in cols.items():
        rtext(im, x, 242, k, F(40, "hand"), M_BLUE, angle=r.uniform(-1, 1), anchor="lm", stroke=1.0)
    hand_line(p, [(90, 272), (1500, 266)], M_BLUE, 4, seed=3)
    hand_line(p, [(170, 214), (172, 680)], M_BLUE, 3, seed=4)
    hand_line(p, [(934, 214), (936, 680)], M_BLUE, 3, seed=5)
    rf = F(54, "hand")
    rows = [("12", "H-5 vs DUMMY (cow)", "2:10", ("too slow", M_RED)),
            ("13", "H-6 vs DUMMY (office worker)", "1:05", None),
            ("14", "H-7 vs DUMMY (sewer worker)", "0:41", ("!!!", M_RED)),
            ("15", "H-7 vs DUMMY (sewer worker)", None, None)]
    for i, (num, trial, t, note) in enumerate(rows):
        y = 330 + i * 92
        a = r.uniform(-1.2, 1.2)
        rtext(im, 104, y, num, rf, M_BLACK, angle=a, anchor="lm", stroke=1.3)
        rtext(im, 196, y, trial, rf, M_BLACK, angle=a * 0.5, anchor="lm", stroke=1.3)
        if t:
            rtext(im, 960, y, t, rf, M_BLACK, angle=a, anchor="lm", stroke=1.3)
        if note:
            rtext(im, 1172 if note[0] != "!!!" else 1090, y, note[0], rf, note[1], angle=-2, anchor="lm", stroke=1.3)
        if i < 3:
            hand_line(p, [(96, y + 46), (1480, y + 44)], (150, 160, 200), 2, seed=10 + i)
    hand_ellipse(p, [940, 330 + 2 * 92 - 40, 1076, 330 + 2 * 92 + 40], M_RED, 5, seed=8)          # 0:41, circled
    rtext(im, 960, 330 + 3 * 92, "TONIGHT 3:40", rf, M_GREEN, angle=-1.5, anchor="lm", stroke=1.4, under=2, uw=4)
    sx, sy = 1352, 330 + 3 * 92 - 4                                                              # a smiley
    p.ellipse([sx - 34, sy - 34, sx + 34, sy + 34], outline=M_GREEN, width=5)
    p.ellipse([sx - 15, sy - 14, sx - 7, sy - 2], fill=M_GREEN)
    p.ellipse([sx + 7, sy - 14, sx + 15, sy - 2], fill=M_GREEN)
    p.arc([sx - 20, sy - 10, sx + 20, sy + 22], 20, 160, fill=M_GREEN, width=5)
    # the notes
    nf = F(54, "hand")
    t1 = "H-7 tracks SCENT through 2 floors of pipe!"
    rtext(im, 104, 760, t1, nf, M_BLUE, angle=1.4, anchor="lm", stroke=1.3, marks=[(11, 16, M_BLUE, "u")])
    rtext(im, 104, 870, "-> DEPLOY: SEWER SWEEP (spring)", F(60, "hand"), M_RED, angle=-0.8, anchor="lm", stroke=1.5)
    t3 = "target: the UNBROADCAST"
    rtext(im, 104, 980, t3, F(64, "hand"), M_BLACK, angle=1.0, anchor="lm", stroke=1.6, marks=[(12, len(t3), M_GREEN, "box")], uw=5)
    # the beast, doodled
    hx, hy, hs = 1250, 905, 118
    union_outline(im, lambda q: hound_shapes(q, hx, hy, hs), M_BLACK, 5)
    hound_face(p, hx, hy, hs, (252, 252, 250), M_RED, 5, teeth=M_BLACK)
    rtext(im, 1300, 690, "H-7", F(58, "hand"), M_RED, angle=-6, anchor="mm", stroke=1.4)
    hand_line(p, [(1330, 718), (1352, 760), (1346, 790)], M_RED, 4, seed=14)
    p.polygon([(1334, 778), (1360, 780), (1344, 802)], fill=M_RED)
    rtext(im, 1222, 1056, "good boy", F(44, "hand"), M_BLUE, angle=-3, anchor="mm", stroke=1.1)
    save(im, "T_TrialLog")


def sign_dummies():
    W, H = 1200, 400
    im, p = card(W, H, CREAM, rad=22, bw=12)
    target(p, 140, H / 2, 92, ow=6)
    target(p, W - 140, H / 2, 92, ow=6)
    ctext(p, W / 2, 164, "DUMMY STORAGE", fit(p, "DUMMY STORAGE", "black", 116, W - 540), INK)
    ctext(p, W / 2, 286, "SIGN THEM OUT", fit(p, "SIGN THEM OUT", "black", 70, W - 600), RED)
    save(im, "T_SignDummies", wear=0.55)


# ======================================================================================================== level 2
def badge_reader(p, cx, cy, s):
    """A wall badge reader with a card held up to it, and the little 'beep' waves."""
    p.rounded_rectangle([cx - 0.55 * s, cy - 0.95 * s, cx + 0.55 * s, cy + 0.95 * s], radius=0.18 * s, fill=(64, 68, 78), outline=INK, width=5)
    p.rounded_rectangle([cx - 0.36 * s, cy - 0.72 * s, cx + 0.36 * s, cy - 0.3 * s], radius=0.06 * s, fill=(110, 220, 140), outline=INK, width=3)
    p.ellipse([cx - 0.11 * s, cy + 0.6 * s, cx + 0.11 * s, cy + 0.82 * s], fill=RED, outline=INK, width=3)
    for k in range(3):
        rr = (0.25 + 0.18 * k) * s
        p.arc([cx - rr, cy + 0.1 * s - rr, cx + rr, cy + 0.1 * s + rr], 215, 325, fill=(150, 156, 170), width=4)
    # the card, tilted
    card_ = [(cx - 0.95 * s, cy + 0.05 * s), (cx - 0.15 * s, cy - 0.25 * s), (cx + 0.12 * s, cy + 0.5 * s), (cx - 0.68 * s, cy + 0.8 * s)]
    p.polygon(card_, fill=CREAM, outline=INK, width=4)
    p.polygon([(cx - 0.78 * s, cy + 0.12 * s), (cx - 0.5 * s, cy + 0.01 * s), (cx - 0.39 * s, cy + 0.3 * s), (cx - 0.67 * s, cy + 0.41 * s)],
              fill=PINK, outline=INK, width=2)
    for k in range(2):
        y = 0.3 + k * 0.14
        p.line([(cx - 0.6 * s + 0.36 * s * 0.0 + k * 0.05 * s, cy + (y + 0.2) * s), (cx - 0.2 * s + k * 0.05 * s, cy + (y + 0.05) * s)],
               fill=INK, width=3)


def sign_si():
    W, H = 1024, 512
    im, p = card(W, H, NAVY, rad=26, bw=12)
    p.rounded_rectangle([28, 28, W - 28, H - 28], radius=16, outline=SUN, width=5)
    tx = 420
    ctext(p, tx, 118, "SIGNAL & IMAGING", fit(p, "SIGNAL & IMAGING", "black", 84, 680), CREAM)
    p.rounded_rectangle([70, 196, 770, 280], radius=14, fill=RED, outline=INK, width=4)
    ctext(p, tx, 238, "AUTHORIZED STAFF ONLY", fit(p, "AUTHORIZED STAFF ONLY", "black", 50, 640), WHITE)
    ctext(p, tx, 362, "BADGE REQUIRED", fit(p, "BADGE REQUIRED", "black", 66, 640), SUN)
    badge_reader(p, 892, 262, 150)
    save(im, "T_SignSI", wear=0.45)


def door_plate(name, big, small=None):
    W, H = 768, 256
    FACE = (66, 74, 90)
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([6, 6, W - 6, H - 6], radius=24, fill=FACE)
    lay, q = layer(im, (255, 255, 255))
    q.rectangle([0, 0, W, H / 2], fill=(255, 255, 255, 18))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(20 * K)))
    p.rounded_rectangle([22, 22, W - 22, H - 22], radius=14, outline=(160, 168, 182), width=3)
    for x in (52, W - 52):
        p.ellipse([x - 12, H / 2 - 12, x + 12, H / 2 + 12], fill=(196, 200, 206), outline=INK, width=3)
        p.line([x - 7, H / 2, x + 7, H / 2], fill=INK, width=3)
    if small:
        ctext(p, W / 2, 104, big, fit(p, big, "sign", 92, W - 200), CREAM)
        ctext(p, W / 2, 180, small, fit(p, small, "sign", 44, W - 220), (196, 204, 216))
    else:
        ctext(p, W / 2, H / 2, big, fit(p, big, "sign", 104, W - 200), CREAM)
    save(im, name, wear=0.35)


def sign_directory2():
    W, H = 1024, 512
    im, p = card(W, H, NAVY, rad=22, bw=12)
    ltext(p, 60, 62, "LEVEL 2", F(40, "sign"), SUN)
    rtext_r(p, W - 60, 62, "ADMINISTRATION", F(40, "sign"), (180, 190, 214))
    p.line([(40, 100), (W - 40, 100)], fill=SUN, width=4)
    rows = [("left", "FACILITIES \u00b7 PERSONNEL"), ("right", "SIGNAL & IMAGING"), ("down", "FREIGHT LIFT")]
    tf = min((fit(p, t, "sign", 70, W - 330) for _, t in rows), key=lambda f: f.size)
    for i, (way, text) in enumerate(rows):
        cy = 170 + i * 120
        if i:
            p.line([(40, cy - 60), (W - 40, cy - 60)], fill=(90, 104, 150), width=3)
        if way == "left":
            fat_arrow(p, 200, cy, 60, cy, w=40, col=SUN)
            ltext(p, 236, cy, text, tf, CREAM)
        elif way == "right":
            fat_arrow(p, W - 200, cy, W - 60, cy, w=40, col=SUN)
            rtext_r(p, W - 236, cy, text, tf, CREAM)
        else:
            fat_arrow(p, 130, cy - 48, 130, cy + 48, w=40, col=SUN)
            ltext(p, 236, cy, text, tf, CREAM)
    save(im, "T_SignDirectory2", wear=0.4)


def poster_promotion():
    W, H = 768, 1024
    im, p = poster_base(W, H, SUN, (255, 226, 140), center=(W / 2, 560))
    ink_text(p, W / 2, 100, "PROMOTION:", fit(p, "PROMOTION:", "black", 112, W - 100, stroke_width=6), RED, ow=6)
    ctext(p, W / 2, 200, "ITS OWN REWARD", fit(p, "ITS OWN REWARD", "black", 76, W - 110), INK)
    COVER = (76, 116, 196)
    hx, hy, hr = 330, 470, 104
    # body, the raised arm with the keys, the other arm
    p.rounded_rectangle([190 - 7, 590 - 7, 470 + 7, 860 + 7], radius=70, fill=INK)
    p.rounded_rectangle([190, 590, 470, 860], radius=64, fill=COVER)
    p.polygon([(290, 590), (370, 590), (330, 650)], fill=(236, 236, 240), outline=INK, width=4)
    p.rounded_rectangle([352, 690, 432, 740], radius=10, fill=WHITE, outline=INK, width=4)
    ctext(p, 392, 716, "HEAD", F(20, "black"), RED)
    for grow_, col in ((7, INK), (0, COVER)):
        capsule(p, 440, 640, 590, 418, 66 + 2 * grow_, col)
        capsule(p, 214, 640, 176, 800, 60 + 2 * grow_, col)
    p.ellipse([176 - 41, 820 - 41, 176 + 41, 820 + 41], fill=INK)
    p.ellipse([176 - 36, 820 - 36, 176 + 36, 820 + 36], fill=SKIN)
    # the key ring, held up: the fist pinches the ring, the keys dangle
    rx, ry, rr_ = 648, 452, 36
    p.ellipse([rx - rr_, ry - rr_, rx + rr_, ry + rr_], outline=INK, width=13)
    p.ellipse([rx - rr_, ry - rr_, rx + rr_, ry + rr_], outline=(206, 210, 218), width=7)
    for ang, col, L in ((-0.45, GOLD, 86), (-0.15, (206, 210, 218), 100), (0.15, GOLD, 94), (0.45, (226, 150, 90), 80)):
        key_shape(p, rx + rr_ * math.sin(ang), ry + rr_ * math.cos(ang), L, ang * 0.6, col)
    fx, fy = 604, 394
    p.ellipse([fx - 51, fy - 51, fx + 51, fy + 51], fill=INK)
    p.ellipse([fx - 46, fy - 46, fx + 46, fy + 46], fill=SKIN)
    for k in range(3):
        p.arc([fx + 10, fy - 30 + k * 20, fx + 54, fy - 4 + k * 20], 270, 90, fill=INK, width=4)
    for (x, y, r_) in ((700, 330, 24), (520, 300, 16), (716, 560, 18), (580, 262, 12)):
        sparkle(p, x, y, r_, WHITE)
    # the head: cap, beaming
    p.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=SKIN, outline=INK, width=7)
    p.chord([hx - hr * 0.98, hy - hr * 1.18, hx + hr * 0.98, hy + hr * 0.5], 180, 360, fill=COVER, outline=INK, width=7)
    p.rounded_rectangle([hx - hr * 1.0, hy - hr * 0.42, hx + hr * 1.42, hy - hr * 0.2], radius=12, fill=darken(COVER, 0.2), outline=INK, width=6)
    for sg in (-1, 1):
        p.arc([hx + sg * 40 - 24, hy - 4, hx + sg * 40 + 24, hy + 34], 200, 340, fill=INK, width=8)
        p.ellipse([hx + sg * 68 - 20, hy + 30, hx + sg * 68 + 20, hy + 52], fill=(255, 160, 160))
    p.chord([hx - 56, hy + 6, hx + 56, hy + 92], 0, 180, fill=WHITE, outline=INK, width=6)
    p.chord([hx - 34, hy + 50, hx + 34, hy + 92], 0, 180, fill=(240, 110, 130))
    p.line([(hx - 54, hy + 49), (hx + 54, hy + 49)], fill=INK, width=5)
    p.rounded_rectangle([50, 880, W - 50, 980], radius=24, fill=CREAM, outline=INK, width=6)
    ctext(p, W / 2, 916, "Promotions are permanent. Mostly.", fit(p, "Promotions are permanent. Mostly.", "black", 36, W - 160), INK)
    ctext(p, W / 2, 956, "- Happy Acres Management", F(24, "bold"), (110, 110, 120))
    save(im, "T_PosterPromotion", wear=0.5)


def poster_transfer():
    W, H = 768, 1024
    im, p = poster_base(W, H, (255, 214, 226), (255, 198, 214), center=(560, 560))
    ink_text(p, W / 2, 104, "LINE 3 IS HIRING!", fit(p, "LINE 3 IS HIRING!", "black", 92, W - 100, stroke_width=6), RED, ow=6)
    ctext(p, W / 2, 194, "Happy work. Happy meat. Happy you.", fit(p, "Happy work. Happy meat. Happy you.", "bold", 34, W - 140), INK)
    # the grinder: a smiling hopper on a box
    gx = 560
    p.rounded_rectangle([gx - 110, 520, gx + 110, 800], radius=24, fill=(250, 250, 246), outline=INK, width=7)
    p.polygon([(gx - 170, 330), (gx + 170, 330), (gx + 96, 524), (gx - 96, 524)], fill=(214, 220, 230), outline=INK, width=7)
    p.rectangle([gx - 172, 316, gx + 172, 344], fill=(190, 196, 206), outline=INK, width=6)
    for sg in (-1, 1):
        p.ellipse([gx + sg * 46 - 22, 384, gx + sg * 46 + 22, 430], fill=WHITE, outline=INK, width=5)
        p.ellipse([gx + sg * 46 - 9, 400, gx + sg * 46 + 9, 420], fill=INK)
        p.ellipse([gx + sg * 82 - 18, 440, gx + sg * 82 + 18, 456], fill=(255, 160, 170))
    p.chord([gx - 56, 420, gx + 56, 486], 0, 180, fill=(200, 60, 80), outline=INK, width=5)
    p.rounded_rectangle([gx - 74, 600, gx + 74, 660], radius=10, fill=YEL, outline=INK, width=5)
    ctext(p, gx, 630, "LINE 3", F(34, "black"), INK)
    for x in (gx - 80, gx + 50):
        p.rounded_rectangle([x, 800, x + 30, 850], radius=6, fill=(150, 156, 166), outline=INK, width=5)
    heart(p, gx - 40, 270, 46, PINK, 4)
    heart(p, gx + 70, 240, 34, PINK, 4)
    # the conveyor up to the hopper, and a cheerful transferee riding it
    bx0, by0, bx1, by1 = 30, 640, 428, 350
    L = math.hypot(bx1 - bx0, by1 - by0)
    ux, uy = (bx1 - bx0) / L, (by1 - by0) / L
    nx, ny = uy, -ux                     # the belt's upward normal
    th = 28
    for t in (0.16, 0.7):                 # legs down to the floor
        cx, cy = bx0 + (bx1 - bx0) * t, by0 + (by1 - by0) * t
        p.rectangle([cx - 10, cy, cx + 10, 860], fill=(150, 156, 166), outline=INK, width=5)
    p.polygon([(bx0 - nx * th, by0 - ny * th), (bx1 - nx * th, by1 - ny * th), (bx1 + nx * th, by1 + ny * th), (bx0 + nx * th, by0 + ny * th)],
              fill=(80, 84, 96), outline=INK, width=6)
    for k in range(8):
        t = (k + 0.5) / 8
        cx, cy = bx0 + (bx1 - bx0) * t, by0 + (by1 - by0) * t
        p.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=(170, 176, 188), outline=INK, width=4)
    sx_, sy_ = bx0 + nx * th, by0 + ny * th

    def surface(x):                       # the belt's top at x
        return sy_ + (x - sx_) * uy / ux
    COVER = (76, 116, 196)
    wx = 190
    feet = [(wx - 13, surface(wx - 13)), (wx + 13, surface(wx + 13))]
    hip = min(f[1] for f in feet) - 34
    for grow_, col in ((4, INK), (0, COVER)):
        for sg, (fx_, fy_) in zip((-1, 1), feet):
            capsule(p, wx + sg * 9, hip, fx_, fy_ - 6, 18 + 2 * grow_, col)
    for (fx_, fy_) in feet:
        p.ellipse([fx_ - 12, fy_ - 12, fx_ + 14, fy_ + 1], fill=INK)
    p.rounded_rectangle([wx - 30, hip - 100, wx + 30, hip + 8], radius=20, fill=COVER, outline=INK, width=5)
    hy_ = hip - 136
    p.ellipse([wx - 34, hy_ - 34, wx + 34, hy_ + 34], fill=SKIN, outline=INK, width=5)
    p.chord([wx - 36, hy_ - 44, wx + 36, hy_ + 10], 180, 360, fill=YEL, outline=INK, width=5)
    for sg in (-1, 1):
        p.arc([wx + sg * 13 - 8, hy_ - 10, wx + sg * 13 + 8, hy_ + 2], 200, 340, fill=INK, width=4)
    p.arc([wx - 14, hy_ - 2, wx + 14, hy_ + 20], 20, 160, fill=INK, width=4)
    for grow_, col in ((4, INK), (0, COVER)):
        capsule(p, wx + 22, hip - 84, wx + 62, hip - 150, 20 + 2 * grow_, col)       # waving
        capsule(p, wx - 22, hip - 84, wx - 44, hip - 36, 20 + 2 * grow_, col)
    p.ellipse([wx + 50, hip - 174, wx + 78, hip - 146], fill=SKIN, outline=INK, width=4)
    p.rounded_rectangle([wx - 76, hip - 36, wx - 24, hip + 2], radius=6, fill=(170, 110, 60), outline=INK, width=4)   # a suitcase
    p.arc([wx - 60, hip - 48, wx - 40, hip - 28], 180, 360, fill=INK, width=4)
    p.rounded_rectangle([50, 880, W - 50, 980], radius=24, fill=CREAM, outline=INK, width=6)
    mtext(p, W / 2, 918, [("Ask about a ", F(38, "black"), INK), ("TRANSFER", F(42, "black"), RED), (" today.", F(38, "black"), INK)])
    ctext(p, W / 2, 958, "- Happy Acres Personnel", F(24, "bold"), (110, 110, 120))
    save(im, "T_PosterTransfer", wear=0.5)


# ----------------------------------------------------------------------------------------------------- the badges
# (model sheet, name on the badge, department), in the order they get a place: the board and the top of the tray
# take the first 8 that have a sheet, the next few lie underneath in the tray. Names as the tray's clue text in
# build_floors.py spells them (PLIMPTON, B. / HATCH, G.). Plant security is Officer Kemp (the navy guards are
# the bank's); Wes, Dr. Voss and Brick are tonight's new people upstairs and down.
STAFF = [
    ("Hatch", "HATCH, G.", "FACILITIES"),
    ("Plimpton", "PLIMPTON, B.", "FLOOR SUPERVISOR"),
    ("ExecA", "GRELL", "EXECUTIVE"),
    ("ExecB", "VONN", "EXECUTIVE"),
    ("LabTechA", "FELD", "FLAVOR LAB"),
    ("LabTechB", "DOREEN", "FLAVOR LAB"),
    ("OilWorker", "GREASE, S.", "REFINERY"),
    ("SecGuard", "KEMP", "SECURITY"),
    ("SignalTech", "WES", "SIGNAL & IMAGING"),
    ("ArenaDoc", "VOSS", "CONTAINMENT"),
    ("Handler", "BRICK", "CONTAINMENT"),
    ("WorkerA", "TUCKER, M.", "LINE 3"),
    ("WorkerB", "PERKINS, D.", "LINE 3"),
]
PANEL_W, PANEL_H = 360, 540     # a model sheet is 8 x 3 panels of 360 x 540
PHOTO_W, PHOTO_H = 228, 300     # the crop: head and shoulders


def portrait(sheet, alien=False):
    """Head-and-shoulders crop from a model sheet (panel 0 the human, panel 5 the true form), graded like an ID
    photo. None if the sheet (or the true form) isn't there."""
    path = os.path.join(SHEETS, sheet + ".png")
    if not os.path.exists(path):
        return None
    im = Image.open(path).convert("RGB")
    x0 = (5 if alien else 0) * PANEL_W
    pan = np.asarray(im.crop((x0, 0, x0 + PANEL_W, PANEL_H)), np.float32)
    bg = np.concatenate([pan[:, :8], pan[:, -8:]], axis=1).mean(axis=1)   # the backdrop, row by row (clear above the arms)
    fg = np.abs(pan - bg[:, None, :]).sum(axis=2) > 40
    rows = np.nonzero(fg[:, 20:PANEL_W - 20].any(axis=1))[0]
    if not len(rows):
        return None    # no true form (Gus)
    top = int(rows.min())
    ys, xs = np.nonzero(fg[top + 12:top + 150, 20:PANEL_W - 20])
    cx = (xs.mean() + 20) if len(xs) else PANEL_W / 2
    cx = min(max(cx, PHOTO_W / 2), PANEL_W - PHOTO_W / 2)
    y0 = max(0, top - 24)
    crop = im.crop((round(x0 + cx - PHOTO_W / 2), y0, round(x0 + cx + PHOTO_W / 2), y0 + PHOTO_H))
    a = np.asarray(crop, np.float32) / 255.0
    a = 0.05 + 0.9 * a                                    # a little flat, like a badge camera
    a *= np.array([1.03, 1.0, 0.95])
    yy, xx = np.mgrid[0:PHOTO_H, 0:PHOTO_W]
    v = 1 - 0.18 * (((xx - PHOTO_W / 2) / PHOTO_W) ** 2 + ((yy - PHOTO_H / 2) / PHOTO_H) ** 2) * 2.2
    return Image.fromarray((np.clip(a * v[..., None], 0, 1) * 255).astype(np.uint8))


BW, BH = 300, 440


def barcode(q, x, y, w, h, seed):
    r = random.Random(seed)
    xx = x
    while xx < x + w - 3:
        bw_ = r.choice([1.0, 1.0, 1.5, 2.5])
        if r.random() < 0.6:
            q.rectangle([xx, y, xx + bw_, y + h], fill=INK)
        xx += bw_ + r.choice([1.0, 1.0, 1.5])


def badge(name, dept, photo, reject=False):
    """A Happy Acres staff ID (K-scaled RGBA, BW x BH)."""
    seed = zlib.crc32(name.encode())
    sub, q = canvas(BW, BH)
    q.rounded_rectangle([0, 0, BW, BH], radius=18, fill=INK)
    q.rounded_rectangle([3, 3, BW - 3, BH - 3], radius=16, fill=(251, 250, 246))
    q.rounded_rectangle([3, 3, BW - 3, 108], radius=16, fill=PINK)
    q.rectangle([3, 60, BW - 3, 108], fill=PINK)
    q.rectangle([3, 104, BW - 3, 109], fill=INK)
    ImageDraw.Draw(sub).rounded_rectangle([(BW / 2 - 32) * K, 12 * K, (BW / 2 + 32) * K, 24 * K], radius=6 * K, fill=(0, 0, 0, 0),
                                          outline=INK, width=2 * K)
    cow_face(q, 46, 70, 22)
    ltext(q, 84, 58, "HAPPY ACRES", fit(q, "HAPPY ACRES", "black", 30, BW - 100, stroke_width=2), WHITE, stroke_width=2, stroke_fill=INK)
    ltext(q, 86, 88, "MEAT CO.  \u00b7  STAFF ID", fit(q, "MEAT CO.  \u00b7  STAFF ID", "black", 17, BW - 104), INK)
    px0, py0, pw, ph = 70, 122, 160, 210
    sub.paste(photo.resize((round(pw * K), round(ph * K)), Image.LANCZOS), (round(px0 * K), round(py0 * K)))
    q.rectangle([px0, py0, px0 + pw, py0 + ph], outline=INK, width=2.5)
    ctext(q, BW / 2, 356, name, fit(q, name, "black", 34, BW - 40), INK)
    ctext(q, BW / 2, 386, dept, fit(q, dept, "black", 20, BW - 50), TEAL)
    barcode(q, 44, 402, BW - 88, 22, seed)
    ltext(q, 16, 414, "%04d" % (seed % 10000), F(11, "bold"), (120, 120, 130))
    if reject:
        rubber_stamp(sub, px0 + pw / 2 + 4, py0 + ph * 0.72, 224, 76, [("REJECT", "black", 58, 39)], angle=random.Random(seed).uniform(9, 18),
                     seed=seed % 997, opacity=0.92, grunge=0.4)
    return sub


def staff(alien):
    out = []
    for sheet, name, dept in STAFF:
        ph = portrait(sheet, alien)
        if ph is None:
            print(f"    (no {'true form' if alien else 'sheet'} for {sheet}: badge left out)")
            continue
        out.append((sheet, name, dept, ph))
    return out


def badge_board():
    W, H = 1600, 1200
    people = staff(False)[:8]
    im = cork(W, H, seed=17)
    p = Pen(im)
    FR = 36
    for (x0, y0, x1, y1) in ((0, 0, W, FR), (0, H - FR, W, H), (0, 0, FR, H), (W - FR, 0, W, H)):   # the frame
        p.rectangle([x0, y0, x1, y1], fill=(150, 104, 62))
    r = random.Random(4)
    for _ in range(60):
        y = r.uniform(0, FR)
        p.line([(0, y), (W, y + r.uniform(-2, 2))], fill=(132, 90, 52), width=1.5)
        p.line([(0, H - y), (W, H - y + r.uniform(-2, 2))], fill=(132, 90, 52), width=1.5)
        p.line([(y, 0), (y + r.uniform(-2, 2), H)], fill=(132, 90, 52), width=1.5)
        p.line([(W - y, 0), (W - y + r.uniform(-2, 2), H)], fill=(132, 90, 52), width=1.5)
    p.rectangle([FR - 4, FR - 4, W - FR + 4, H - FR + 4], outline=(96, 64, 36), width=5)
    # the banner
    bw_, bh_ = 760, 124
    ban = paper(bw_, bh_, col=(252, 250, 240), seed=6)
    bq = Pen(ban)
    bq.rectangle([0, 0, bw_, bh_], outline=(210, 206, 196), width=2)
    letters = "NEW STARTERS"
    f = F(84, "black")
    cols = [PINK, TEAL, (240, 150, 40), (90, 150, 220), RED, (90, 170, 90)]
    widths = [bq.tlen(ch, f) for ch in letters]
    x = bw_ / 2 - sum(widths) / 2
    for i, (ch, w) in enumerate(zip(letters, widths)):
        if ch != " ":
            bq.text((x, 94), ch, f, fill=cols[i % len(cols)], anchor="ls", stroke_width=4, stroke_fill=INK)
        x += w
    place(im, ban, W / 2, 112, -1.0, shadow=(5, 7, 5, 0.4))
    for x in (W / 2 - bw_ / 2 + 26, W / 2 + bw_ / 2 - 26):
        pin(p, x, 112 + (W / 2 - x) * math.tan(math.radians(-1.0)) * -1 - 44, RED)
    # the badges, pinned through their clip slots
    pcols = [RED, (60, 120, 220), (250, 200, 40), (60, 170, 90), PINK, (240, 130, 40), (150, 90, 200), (40, 170, 190)]
    gap = (W - 2 * FR - 4 * BW) / 5
    for i, (sheet, name, dept, ph) in enumerate(people):
        row, col = divmod(i, 4)
        cx = FR + gap + BW / 2 + col * (BW + gap) + r.uniform(-10, 10)
        cy = 220 + BH / 2 + row * (BH + 46) + r.uniform(-8, 8)
        ang = r.uniform(-4, 4)
        place(im, badge(name, dept, ph), cx, cy, ang, shadow=(6, 9, 5, 0.42))
        px, py = rot_pt(cx, cy - BH / 2 + 18, cx, cy, ang)
        pin(p, px, py, pcols[i % len(pcols)])
    save(im, "T_BadgeBoard")


def reject_badges():
    W, H = 1600, 1200
    people = staff(True)
    top, under = people[:8], people[8:]
    im, p = canvas(W, H, (40, 42, 48))
    p.rounded_rectangle([4, 4, W - 4, H - 4], radius=42, fill=(64, 68, 78))
    p.rounded_rectangle([18, 18, W - 18, H - 18], radius=34, fill=(84, 89, 100))       # the rim
    p.rounded_rectangle([62, 58, W - 62, H - 118], radius=22, fill=(50, 53, 60))      # inner wall
    p.rounded_rectangle([74, 72, W - 74, H - 128], radius=16, fill=(104, 109, 120))   # the floor
    lay, q = layer(im)
    q.rounded_rectangle([74, 72, W - 74, 150], radius=16, fill=(30, 32, 38, 90))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(16 * K)))
    r = random.Random(23)
    spots = [(330, 640, -32), (1280, 640, 28), (800, 360, 80)]
    for (sheet, name, dept, ph), (x, y, a) in zip(under, spots):     # a few more underneath
        place(im, badge(name, dept, ph, reject=True), x, y, a + r.uniform(-6, 6), shadow=(4, 6, 4, 0.4))
    gx = (W - 148) / 4
    for i, (sheet, name, dept, ph) in enumerate(top):
        row, col = divmod(i, 4)
        cx = 74 + gx * (col + 0.5) + r.uniform(-22, 22)
        cy = 72 + (H - 200) / 4 * (2 * row + 1) + r.uniform(-14, 14)
        place(im, badge(name, dept, ph, reject=True), cx, cy, r.uniform(-9, 9), shadow=(6, 9, 6, 0.45))
    # the label on the front lip
    lab = paper(340, 64, col=(250, 248, 236), seed=8)
    lq = Pen(lab)
    lq.rectangle([0, 0, 340, 64], outline=(190, 186, 176), width=2)
    ctext(lq, 170, 34, "REJECTS", F(52, "marker"), M_BLACK, stroke_width=1.4, stroke_fill=M_BLACK)
    p.rounded_rectangle([W / 2 - 186, H - 106, W / 2 + 186, H - 24], radius=10, fill=(150, 156, 168), outline=INK, width=4)
    place(im, lab, W / 2, H - 65, 0.6)
    save(im, "T_RejectBadges")


def sign_reject():
    W, H = 768, 384
    im = paper(W, H, col=(250, 249, 240), seed=21, fiber=0.06)
    p = Pen(im)
    for y in range(70, H, 46):   # faint ruled lines (a page off a pad)
        p.line([(0, y), (W, y)], fill=(196, 214, 236), width=2)
    p.line([(72, 0), (72, H)], fill=(240, 170, 170), width=2)
    rtext(im, 400, 88, "DEFECTIVE", F(96, "marker"), M_BLACK, angle=2.0, stroke=2.2, under=1, uw=5)
    rtext(im, 410, 196, "- SHOWS STAFF AS-IS -", F(58, "marker"), M_BLACK, angle=0.5, stroke=1.6)
    rtext(im, 300, 300, "DESTROY", F(88, "marker"), M_RED, angle=-1.5, stroke=2.2, under=2, ucol=M_RED, uw=5)
    rubber_stamp(im, 620, 302, 196, 112, [("R&D", "black", 58, 50), ("SIGNAL & IMAGING", "black", 16, 91)], angle=-14, seed=5, grunge=0.55)
    for (x, y, a) in ((40, 26, 38), (W - 40, 26, -38), (40, H - 26, -38), (W - 40, H - 26, 38)):
        tape(im, x, y, 130, 40, a, seed=int(x + y))
    save(im, "T_SignReject")


# -------------------------------------------------------------------------------------------------------- screens
def crt(img, curve=0.085, scan=0.3, bloom=0.5, vign=0.55, glass=(8, 12, 12)):
    """A CRT: bulging glass (the picture bends away at the corners), scanlines, glow, a vignette, a faint reflection."""
    a = np.asarray(img).astype(np.float32) / 255.0
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1) * 2 - 1, yy / (H - 1) * 2 - 1
    sx = nx * (1 + curve * ny * ny)
    sy = ny * (1 + curve * nx * nx * 1.4)
    px, py = (sx + 1) / 2 * (W - 1), (sy + 1) / 2 * (H - 1)
    a = np.stack([ndimage.map_coordinates(a[..., c], [py, px], order=1, mode="nearest") for c in range(3)], -1)
    inside = np.clip((1 - np.maximum(np.abs(sx), np.abs(sy))) * min(W, H) / 5, 0, 1)
    glow = ndimage.gaussian_filter(a ** 2, sigma=(7, 7, 0))
    a = a + bloom * glow
    a *= (1 - scan * (0.5 - 0.5 * np.cos(2 * np.pi * yy / 3)))[..., None]
    a *= (1 - vign * ((nx * nx + ny * ny) / 2) ** 1.4)[..., None]
    a += np.random.default_rng(1).normal(0, 0.012, a.shape[:2])[..., None]
    a = a * inside[..., None] + (np.asarray(glass, np.float32) / 255.0) * (1 - inside[..., None])
    a += 0.07 * np.exp(-(((nx + 0.45) / 0.5) ** 2 + ((ny + 0.62) / 0.28) ** 2))[..., None]   # a reflection on the glass
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def cctv(im, tint=(0.8, 1.0, 0.86), seed=1):
    """A night CCTV picture: grey, tinted, noisy, a bit soft (K-scaled RGBA in and out)."""
    g = np.asarray(im.convert("L"), np.float32) / 255.0
    g = np.clip(0.08 + g * 0.95, 0, 1)
    g += np.random.default_rng(seed).normal(0, 0.06, g.shape)
    rgb = np.clip(g[..., None] * np.asarray(tint)[None, None, :], 0, 1)
    return Image.fromarray((rgb * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.1 * K)).convert("RGBA")


def osd(p, W, H, cam, stamp, extra=None):
    """The CCTV overlay: camera name, REC, time."""
    f = F(34, "mono")
    ltext(p, 70, 64, cam, f, (240, 240, 236), stroke_width=2, stroke_fill=(20, 20, 20))
    p.ellipse([W - 196, 50, W - 172, 74], fill=(255, 60, 50))
    ltext(p, W - 160, 64, "REC", f, (240, 240, 236), stroke_width=2, stroke_fill=(20, 20, 20))
    rtext_r(p, W - 70, H - 64, stamp, f, (240, 240, 236), stroke_width=2, stroke_fill=(20, 20, 20))
    if extra:
        ltext(p, 70, H - 64, extra, F(28, "mono"), (240, 240, 236), stroke_width=2, stroke_fill=(20, 20, 20))


def screen_uplink():
    W, H = 1024, 640
    G, DIM, AMBER = (96, 255, 140), (44, 140, 80), (255, 196, 80)
    im, p = canvas(W, H, (6, 18, 10))
    mf, big = F(26, "mono"), F(64, "mono")
    ltext(p, 70, 64, "HAPPY ACRES // SIGNAL & IMAGING", mf, DIM)
    rtext_r(p, W - 70, 64, "RACK 2", mf, DIM)
    p.line([(70, 88), (W - 70, 88)], fill=DIM, width=2)
    x = 70
    for (t, c) in (("UPLINK ", G), ("\u25cf", (255, 70, 60)), (" LIVE", G)):
        p.text((x, 176), t, big, fill=c, anchor="ls")
        x += p.tlen(t, big)
    for k in range(5):   # signal bars
        bx = W - 240 + k * 36
        p.rectangle([bx, 176 - 18 - k * 16, bx + 24, 176], fill=G if k < 4 else (24, 70, 40))
    lf = F(29, "mono")
    ltext(p, 70, 250, "SOURCE: HERD UNIT 221 (BOVINE RELAY)", lf, G)
    ltext(p, 70, 310, "-> RELAY TOWER -> CHANNEL 6 -> ALL HOMES  98.7%", fit(p, "-> RELAY TOWER -> CHANNEL 6 -> ALL HOMES  98.7%", "mono", 29, W - 140), G)
    p.rectangle([70, 340, W - 70, 372], outline=G, width=3)
    p.rectangle([76, 346, 76 + (W - 152) * 0.987, 366], fill=G)
    ltext(p, 70, 430, "UNBROADCAST: 1.3%  (SEWERS?)", lf, AMBER)
    pts = [(70 + i * (W - 140) / 300, 520 + 34 * math.sin(i * 0.21) * math.sin(i * 0.031) + 9 * math.sin(i * 1.7)) for i in range(301)]
    p.line(pts, fill=G, width=3, joint="curve")
    ltext(p, 70, 594, "> _", lf, G)
    save(im, "T_ScreenUplink", post=crt)


def cow_cctv(p, cx, cy, s, tag=None):
    """A cow seen from the front over a pen rail: a body, the plant's cow face, a yellow ear tag."""
    p.ellipse([cx - 1.2 * s, cy + 0.3 * s, cx + 1.2 * s, cy + 2.4 * s], fill=(236, 232, 224), outline=INK, width=4)
    p.ellipse([cx - 0.9 * s, cy + 0.9 * s, cx - 0.2 * s, cy + 1.5 * s], fill=INK)
    p.ellipse([cx + 0.4 * s, cy + 1.3 * s, cx + 0.95 * s, cy + 1.8 * s], fill=INK)
    cow_face(p, cx, cy, s)
    if tag:
        p.rounded_rectangle([cx + 1.02 * s, cy - 0.5 * s, cx + 1.72 * s, cy - 0.06 * s], radius=5, fill=(250, 220, 60), outline=INK, width=3)
        ctext(p, cx + 1.37 * s, cy - 0.28 * s, tag, F(0.3 * s, "black"), INK)


def screen_herd():
    W, H = 1024, 640
    im, p = canvas(W, H, (84, 84, 88))
    p.rectangle([0, 0, W, 300], fill=(96, 96, 100))
    for x in range(-40, W + 40, 150):
        p.line([(x, 0), (x + 30, 300)], fill=(80, 80, 84), width=4)
    p.rectangle([0, 300, W, H], fill=(128, 124, 116))
    p.rounded_rectangle([380, 22, 640, 46], radius=8, fill=(230, 230, 220))       # a strip light
    for (cx, cy, s, tag) in ((140, 236, 60, "218"), (388, 226, 56, "219"), (636, 236, 60, "221"), (884, 230, 58, "224")):
        if tag == "221":   # the relay: a cable down from the ceiling into a little dish on its head
            p.line([(cx + 20, 0), (cx + 44, 90), (cx + 10, cy - 1.25 * s)], fill=INK, width=7, joint="curve")
            p.polygon([(cx - 26, cy - 1.18 * s), (cx + 34, cy - 1.42 * s), (cx + 22, cy - 0.98 * s)], fill=(210, 210, 214), outline=INK, width=3)
            p.ellipse([cx + 2, cy - 1.3 * s, cx + 14, cy - 1.12 * s], fill=(255, 80, 70))
        cow_cctv(p, cx, cy, s, tag)
    for y in (350, 420):    # the pen rails in front
        p.rectangle([0, y - 13, W, y + 13], fill=(170, 172, 176), outline=INK, width=4)
    for x in (16, 264, 512, 760, 1008):
        p.rectangle([x - 13, 300, x + 13, 500], fill=(160, 162, 166), outline=INK, width=4)
    p.rectangle([0, 480, W, 522], fill=(110, 106, 100), outline=INK, width=4)    # the feed trough
    p.rectangle([0, 522, W, H], fill=(112, 108, 100))
    r = random.Random(6)
    for _ in range(140):   # straw
        x, y = r.uniform(0, W), r.uniform(528, H)
        a = r.uniform(-0.8, 0.8)
        p.line([(x, y), (x + 26 * math.cos(a), y + 10 * math.sin(a))], fill=(150, 144, 120), width=3)
    im = cctv(im, seed=3)
    osd(Pen(im), W, H, "CAM 03  PENS", "03:12:44")
    save(im, "T_ScreenHerd", post=crt)


def chet_silhouette(p, cx, cy, s, col):
    """Chet Sterling's outline (make_street_art.chet): helmet hair, square head, broad suit."""
    p.rounded_rectangle([cx - 2.15 * s, cy + 1.2 * s, cx + 2.15 * s, cy + 4.4 * s], radius=0.8 * s, fill=col)
    p.rounded_rectangle([cx - 0.42 * s, cy + 0.5 * s, cx + 0.42 * s, cy + 1.25 * s], radius=0.1 * s, fill=col)
    for b in ([cx - 1.2 * s, cy - 0.35 * s, cx - 0.75 * s, cy + 0.3 * s], [cx + 0.75 * s, cy - 0.35 * s, cx + 1.2 * s, cy + 0.3 * s]):
        p.ellipse(b, fill=col)
    p.rounded_rectangle([cx - s, cy - 1.05 * s, cx + s, cy + 0.4 * s], radius=0.75 * s, fill=col)
    p.rounded_rectangle([cx - 0.98 * s, cy - 0.3 * s, cx + 0.98 * s, cy + 1.05 * s], radius=0.34 * s, fill=col)
    for b in ([cx - 1.12 * s, cy - 1.78 * s, cx + 1.18 * s, cy - 0.5 * s], [cx - 1.06 * s, cy - 1.0 * s, cx - 0.76 * s, cy - 0.3 * s],
              [cx + 0.78 * s, cy - 1.0 * s, cx + 1.08 * s, cy - 0.3 * s], [cx - 0.75 * s, cy - 2.05 * s, cx + 0.65 * s, cy - 1.05 * s]):
        p.ellipse(b, fill=col)


def screen_ch6():
    W, H = 1024, 640
    im, p = canvas(W, H, (40, 70, 160))
    g = Image.linear_gradient("L").resize(im.size)
    im.paste(ImageOps.colorize(g, (86, 140, 230), (24, 40, 110)).convert("RGBA"))
    p = Pen(im)
    for k, (x, w, h) in enumerate(((0, 120, 180), (110, 90, 250), (190, 140, 150), (320, 100, 300), (410, 130, 210), (530, 90, 270),
                                   (610, 150, 190), (750, 100, 320), (840, 190, 230))):
        p.rectangle([x, 470 - h, x + w, 470], fill=(60, 96, 190))
        for r_ in range(int(h // 40)):
            for c in range(int(w // 34)):
                if (r_ * 7 + c * 3 + k) % 4:
                    p.rectangle([x + 12 + c * 34, 490 - h + r_ * 40, x + 26 + c * 34, 506 - h + r_ * 40], fill=(120, 160, 236))
    lay, q = layer(im)
    logo6(q, 800, 250, 110, badge=(255, 214, 110))
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * 0.35)))
    im.alpha_composite(lay)
    chet_silhouette(p, 400, 250, 62, (16, 20, 44))
    p.polygon([(80, 440), (W - 80, 440), (W - 20, 560), (20, 560)], fill=(30, 40, 90), outline=INK, width=4)   # the desk
    p.rectangle([20, 556, W - 20, 576], fill=(20, 26, 60))
    # the bug, LIVE, the lower third and the ticker
    logo6(p, 106, 92, 34)
    ltext(p, 156, 92, "CHANNEL 6", F(40, "black"), CREAM, stroke_width=3, stroke_fill=INK)
    p.rounded_rectangle([W - 206, 62, W - 64, 120], radius=10, fill=RED, outline=INK, width=3)
    ctext(p, W - 135, 91, "LIVE", F(40, "black"), WHITE)
    p.rectangle([0, 470, 600, 532], fill=NAVY)
    p.rectangle([0, 470, 16, 532], fill=SUN)
    ltext(p, 40, 501, "CHANNEL 6 LIVE", F(40, "black"), CREAM)
    p.rectangle([0, 562, W, 626], fill=RED)
    p.rectangle([0, 562, 190, 626], fill=SUN)
    ctext(p, 95, 594, "NEWS", F(38, "black"), INK)
    ltext(p, 214, 594, "STRANGE LIGHTS OVER TOWN: EXPERTS SAY RELAX", fit(p, "STRANGE LIGHTS OVER TOWN: EXPERTS SAY RELAX", "black", 34, W - 240), WHITE)
    save(im, "T_ScreenCh6", post=lambda img: crt(img, bloom=0.35))


def screen_arena():
    W, H = 1024, 640
    im, p = canvas(W, H, (30, 30, 32))
    cx, cy = 512, 380
    p.ellipse([cx - 520, cy - 300, cx + 520, cy + 330], fill=(126, 126, 124))       # the rim
    p.ellipse([cx - 470, cy - 262, cx + 470, cy + 290], fill=(66, 66, 70))          # the far wall
    p.ellipse([cx - 455, cy - 150, cx + 455, cy + 286], fill=(150, 140, 120))       # the sand
    sand = smooth_noise(im.width, im.height, 14 * K, 4)
    sm = mask_of(im, lambda q: q.ellipse([cx - 455, cy - 150, cx + 455, cy + 286], fill=255))
    paint(im, ImageChops.multiply(sm, Image.fromarray((np.clip(sand - 0.45, 0, 1) * 300).astype(np.uint8))), (110, 100, 84))
    p.rectangle([cx - 70, cy - 252, cx + 70, cy - 150], fill=(26, 26, 28), outline=INK, width=4)   # the gate
    for k in range(6):
        x = cx - 60 + k * 24
        p.line([(x, cy - 248), (x, cy - 152)], fill=(150, 150, 156), width=6)
    for (x0, ang) in ((cx - 300, 0.3), (cx + 230, -0.25)):   # claw marks on the wall
        for k in range(3):
            p.line([(x0 + k * 18, cy - 230), (x0 + k * 18 + 70 * ang, cy - 170)], fill=(170, 170, 174), width=5)
    for k in range(9):   # tracks
        tx, ty = cx - 300 + k * 60, cy + 150 - 50 * math.sin(k * 0.6)
        p.ellipse([tx - 12, ty - 8, tx + 12, ty + 8], fill=(118, 110, 94))
    dx, dy = cx + 90, cy + 70                                                         # a dummy, lying there
    p.rounded_rectangle([dx - 70, dy - 26, dx + 70, dy + 26], radius=24, fill=(220, 200, 120), outline=INK, width=4)
    target(p, dx + 98, dy - 8, 34, a=(230, 220, 160), b=(40, 40, 40), ow=3)
    for (ax, ay, bx, by) in ((dx - 60, dy - 20, dx - 120, dy - 70), (dx - 60, dy + 20, dx - 130, dy + 40), (dx + 40, dy + 20, dx + 60, dy + 80)):
        capsule(p, ax, ay, bx, by, 22, (210, 190, 110))
    r = random.Random(8)
    for _ in range(14):   # stuffing
        x, y = dx + r.uniform(-200, 150), dy + r.uniform(-60, 120)
        rr = r.uniform(6, 16)
        p.ellipse([x - rr, y - rr * 0.8, x + rr, y + rr * 0.8], fill=(244, 244, 240))
    lay, q = layer(im, (255, 255, 255))
    q.ellipse([cx - 300, cy - 120, cx + 320, cy + 260], fill=(255, 255, 255, 40))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(60 * K)))
    im = cctv(im, seed=7)
    osd(Pen(im), W, H, "CAM B2  ARENA 1", "03:12:51", "TRIAL 15: STANDBY")
    save(im, "T_ScreenArena", post=crt)


def screen_static():
    W, H = 1024, 640
    im, p = canvas(W, H, (0, 0, 0))
    bars = [(192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0), (0, 0, 192)]
    mid = [(0, 0, 192), (16, 16, 16), (192, 0, 192), (16, 16, 16), (0, 192, 192), (16, 16, 16), (192, 192, 192)]
    bw_ = W / 7
    for i in range(7):
        p.rectangle([i * bw_, 0, (i + 1) * bw_, 420], fill=bars[i])
        p.rectangle([i * bw_, 420, (i + 1) * bw_, 470], fill=mid[i])
    for (x0, x1, c) in ((0, 1.25, (0, 33, 76)), (1.25, 2.5, (255, 255, 255)), (2.5, 3.75, (50, 0, 106)), (3.75, 5, (16, 16, 16)),
                        (5, 5.33, (6, 6, 6)), (5.33, 5.67, (16, 16, 16)), (5.67, 6, (28, 28, 28)), (6, 7, (16, 16, 16))):
        p.rectangle([x0 * bw_, 470, x1 * bw_, H], fill=c)
    a = np.asarray(im.convert("RGB"), np.float32)
    h, w = a.shape[:2]
    yy = np.arange(h)[:, None] / K
    rng = np.random.default_rng(3)
    snow = rng.random((h // 2, w // 2)).repeat(2, 0).repeat(2, 1)[:h, :w] * 255
    band = 0.35 + 0.45 * np.exp(-((yy - 250) / 70) ** 2) + 0.25 * (np.sin(yy / 9.0) > 0.8)
    a = a * (1 - band[..., None]) + snow[..., None] * band[..., None]
    tear = (yy[:, 0] > 300) & (yy[:, 0] < 336)
    a[tear] = np.roll(a[tear], 60 * K, axis=1)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    save(im, "T_ScreenStatic", post=lambda img: crt(img, bloom=0.3))


# ------------------------------------------------------------------------------------------------- documents etc.
def typed(p, x, y, text, f, col, paper_col, seed):
    """Typewriter text: each letter a touch high or low, some struck harder than others."""
    r = random.Random(seed)
    for ch in text:
        if ch != " ":
            c = mix(col, paper_col, r.uniform(0.0, 0.32))
            p.text((x, y + r.uniform(-0.7, 0.7)), ch, f, fill=c, anchor="ls")
        x += p.tlen(ch, f)
    return x


def coffee_ring(im, cx, cy, r, seed=1):
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    rr = random.Random(seed)
    for k in range(3):
        o = rr.uniform(-3, 3)
        d.ellipse([(cx - r + o) * K, (cy - r * 0.97) * K, (cx + r + o) * K, (cy + r * 0.97) * K], outline=150 - k * 40, width=round(rr.uniform(3, 7) * K))
    d.ellipse([(cx - r * 0.9) * K, (cy - r * 0.88) * K, (cx + r * 0.9) * K, (cy + r * 0.88) * K], fill=26)
    a = np.asarray(m.filter(ImageFilter.GaussianBlur(1.6 * K)), np.float32) * (0.6 + 0.6 * smooth_noise(m.width, m.height, 20 * K, seed))
    paint(im, Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), (140, 92, 48), 0.75)


def personnel_file():
    W, H = 768, 1024
    MANILA = (214, 182, 122)
    im = paper(W, H, col=MANILA, seed=31, fiber=0.08)
    p = Pen(im)
    p.line([(0, 40), (W, 34)], fill=darken(MANILA, 0.12), width=3)   # the fold of the folder
    PAPER = (249, 247, 240)
    PW, PH = 664, 900
    page = paper(PW, PH, col=PAPER, seed=32, fiber=0.04)
    q = Pen(page)
    TYPE = (34, 34, 40)
    ctext(q, PW / 2, 70, "HAPPY ACRES MEAT CO.", F(28, "type"), TYPE)
    ctext(q, PW / 2, 106, "- Personnel Dept. -", F(20, "type"), (90, 90, 96))
    q.line([(44, 134), (PW - 44, 134)], fill=TYPE, width=2)
    tf = F(34, "type")
    typed(q, PW / 2 - q.tlen("PERSONNEL FILE - CUSTODIAL", tf) / 2, 186, "PERSONNEL FILE - CUSTODIAL", tf, TYPE, PAPER, 1)
    q.line([(44, 210), (PW - 44, 210)], fill=TYPE, width=2)
    fields = [("Position:", "HEAD OF CUSTODIAL"), ("", "(promoted tonight)"), ("Previous holder:", "GUS - TRANSFERRED (LINE 3)"),
              ("Before him:", "RAY - TRANSFERRED (LINE 3)"), ("Before him:", "DOT - TRANSFERRED (LINE 3)"), ("Status:", "TEMPORARY"),
              ("Transfer date:", "FRIDAY")]
    lf = F(21, "type")
    y = 290
    for i, (lab, val) in enumerate(fields):
        x = typed(q, 48, y, lab, lf, TYPE, PAPER, 10 + i)
        vx = max(x + 12, 48 + q.tlen("Previous holder: ", lf)) if lab else 48 + q.tlen("Previous holder: ", lf)
        typed(q, vx, y, val, lf, TYPE, PAPER, 30 + i)
        if lab:
            q.line([(vx - 4, y + 9), (PW - 44, y + 9)], fill=(120, 120, 126), width=1.5)
        y += 64 if i != 0 else 44
    typed(q, 48, 790, "Signed:", lf, TYPE, PAPER, 77)
    q.line([(170, 799), (420, 799)], fill=(120, 120, 126), width=1.5)
    rtext(page, 290, 776, "G. Hatch", F(44, "hand"), (30, 50, 140), angle=4, stroke=0.6)
    coffee_ring(page, 520, 210, 78, seed=3)
    rubber_stamp(page, 500, 720, 250, 110, [("APPROVED", "black", 46, 46), ("- G.H. -", "black", 26, 84)], angle=-11, seed=12, grunge=0.6)
    place(im, page, W / 2 + 6, H / 2 + 26, -1.3, shadow=(5, 8, 6, 0.4))
    # a paper clip over the top edge
    cx_, cy_ = 150, 92
    for (w, col) in ((9, INK), (5, (190, 196, 206))):
        p.rounded_rectangle([cx_ - 22, cy_ - 60, cx_ + 22, cy_ + 64], radius=22, outline=col, width=w)
        p.rounded_rectangle([cx_ - 12, cy_ - 44, cx_ + 12, cy_ + 40], radius=12, outline=col, width=w)
    save(im, "T_PersonnelFile")


def gus_graffiti():
    W, H = 1280, 640
    w, h = W * K, H * K
    n = fbm(w, h, 120 * K, 51, 3)
    peel = smooth_noise(w, h, 2 * K, 52)
    shade = 1 + 0.05 * (n - 0.5) + 0.04 * (peel - 0.5)
    rgb = np.clip(np.asarray(STALL, np.float32)[None, None, :] * shade[..., None], 0, 255).astype(np.uint8)
    im = Image.fromarray(rgb, "RGB").convert("RGBA")
    p = Pen(im)
    r = random.Random(5)
    sc, sq = layer(im, (214, 228, 234))
    for _ in range(70):   # scratched paint
        x, y = r.uniform(0, W), r.uniform(0, H)
        L, ang = r.uniform(10, 90), r.uniform(-0.9, 0.9)
        sq.line([(x, y), (x + L * math.cos(ang), y + L * math.sin(ang))], fill=(214, 228, 234, 255), width=r.uniform(1, 2.4))
    sc.putalpha(sc.getchannel("A").point(lambda v: int(v * 0.4)))
    im.alpha_composite(sc)
    old, oq = layer(im, (60, 70, 90))   # older, scrubbed-off writing
    for (t, x, y, a, s) in (("CALL 555-0199", 160, 560, -4, 40), ("LINE 3 SMELLS", 980, 600, 3, 36), ("T + K 4EVER", 1130, 210, 8, 34)):
        rtext(old, x, y, t, F(s, "marker"), (60, 70, 90), angle=a, stroke=1.0)
    old.putalpha(old.getchannel("A").filter(ImageFilter.GaussianBlur(1.6 * K)).point(lambda v: int(v * 0.22)))
    im.alpha_composite(old)
    p.rectangle([W - 26, 0, W, H], fill=(186, 192, 200), outline=INK, width=3)   # the partition's edge strip
    for y in (80, H - 80):
        p.ellipse([W - 20, y - 7, W - 6, y + 7], fill=(150, 156, 166), outline=INK, width=2)
    ink, iq = layer(im, M_BLACK)
    rtext(ink, 400, 118, "GUS WAS HERE", F(100, "marker"), M_BLACK, angle=4, stroke=1.8, under=1, uw=5)
    rtext(ink, 560, 288, "2nd FLOOR THREW OUT A CAMERA", F(56, "marker"), M_BLACK, angle=-2, stroke=1.4)
    rtext(ink, 500, 368, "THAT SEES 'EM AS-IS", F(56, "marker"), M_BLACK, angle=-2, stroke=1.4, marks=[(14, 19, M_BLACK, "u")])
    rtext(ink, 800, 524, "DON'T TRUST HATCH", F(80, "marker"), M_BLACK, angle=3, stroke=1.8, under=2, uw=5)
    x0 = 900
    for g in range(4):   # nights on the job
        gx = x0 + g * 74
        for k in range(4):
            iq.line([(gx + k * 13, 64 + r.uniform(-3, 3)), (gx + k * 13 + r.uniform(-3, 3), 132)], fill=M_BLACK + (255,), width=5)
        iq.line([(gx - 8, 122), (gx + 50, 74)], fill=M_BLACK + (255,), width=5)
    for k in range(2):
        iq.line([(x0 + 296 + k * 13, 64), (x0 + 296 + k * 13, 132)], fill=M_BLACK + (255,), width=5)
    ex, ey = 1012, 396      # a little eye
    pts = [(ex - 70 + 140 * i / 30, ey - 36 * math.sin(math.pi * i / 30)) for i in range(31)]
    pts += [(ex - 70 + 140 * i / 30, ey + 30 * math.sin(math.pi * i / 30)) for i in range(30, -1, -1)]
    iq.line(pts, fill=M_BLACK + (255,), width=5, joint="curve")
    iq.ellipse([ex - 22, ey - 22, ex + 22, ey + 22], outline=M_BLACK + (255,), width=5)
    iq.ellipse([ex - 9, ey - 9, ex + 9, ey + 9], fill=M_BLACK + (255,))
    for k in range(5):
        a = math.pi * (0.2 + 0.6 * k / 4)
        iq.line([(ex - 60 * math.cos(a), ey - 32 * math.sin(a)), (ex - 80 * math.cos(a), ey - 50 * math.sin(a))], fill=M_BLACK + (255,), width=4)
    ink.putalpha(ink.getchannel("A").filter(ImageFilter.GaussianBlur(0.5 * K)).point(lambda v: int(v * 0.94)))
    im.alpha_composite(ink)
    save(im, "T_GusGraffiti")


JOBS = {
    "lift": lambda: (sign_freight(), lift_directory(), floor_marks()),
    "subb": lambda: (sign_containment(), sign_decon(), sign_arena(), sign_specimen(), poster_limbs(), sign_dummies()),
    "triallog": trial_log,
    "level2": lambda: (sign_si(), door_plate("T_SignPersonnel2", "PERSONNEL"), door_plate("T_SignHatch", "G. HATCH", "FACILITIES MANAGER"),
                       door_plate("T_SignCustodial2", "CUSTODIAL"), sign_directory2(), poster_promotion(), poster_transfer()),
    "badges": lambda: (badge_board(), reject_badges()),
    "reject": sign_reject,
    "crt": lambda: (screen_uplink(), screen_herd(), screen_ch6(), screen_arena(), screen_static()),
    "papers": lambda: (personnel_file(), gus_graffiti()),
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for job in sys.argv[1:] or JOBS:
        JOBS[job]()
    print("floor art done")
