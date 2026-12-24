"""Draws night three's Main Street art (signs, neon, posters, tomorrow's paper, graffiti, lit windows, brick) as PNGs
in Art/textures (PIL). Same look as the plant's and the bank's (Tools/make_posters.py, Tools/make_bank_art.py).
Then `Tools/assets.ps1 textures` imports them.

Everything is drawn at K x the saved size and scaled down, so curves and outlines come out smooth. Coordinates in
the drawing code are in saved-image pixels; Pen scales them.

M_Image (the card material image() uses) is opaque, so T_Graffiti1/2 are painted on the same brick as T_Brick.
The same graffiti is also saved with a transparent background as T_DecalGraffiti1/2, which import_textures turns
into M_Decal instances (deferred decals) for spraying onto any wall.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

import make_posters as mp

OUT = mp.OUT
INK, CREAM, PINK, MINT, SUN, TEAL, RED = mp.INK, mp.CREAM, mp.PINK, mp.MINT, mp.SUN, mp.TEAL, mp.RED
NAVY = (38, 54, 116)
NIGHT = (24, 26, 44)
SKIN = (250, 214, 180)
SUIT = (52, 92, 196)
WHITE = (255, 255, 255)
NEON_PINK = (255, 84, 170)
NEON_CYAN = (80, 226, 255)
NEON_RED = (255, 70, 70)
NEON_YELLOW = (255, 214, 90)
NEON_GREEN = (110, 255, 140)
K = 2   # supersampling

# ------------------------------------------------------------------------------------------------ drawing helpers
FONTS = "C:/Windows/Fonts/"
FACES = {
    "black": ["seguibl.ttf", "ariblk.ttf", "arialbd.ttf"],
    "bold": ["segoeuib.ttf", "arialbd.ttf"],
    "geo": ["GOTHICB.TTF", "segoeuib.ttf", "arialbd.ttf"],          # Century Gothic Bold: retro neon caps
    "script": ["segoescb.ttf", "segoeprb.ttf", "segoeuib.ttf"],
    "spray": ["Inkfree.ttf", "segoeprb.ttf", "comicbd.ttf"],
    "serif": ["georgiab.ttf", "timesbd.ttf"],
    "serifi": ["georgiaz.ttf", "timesbi.ttf", "georgiab.ttf"],
    "serifr": ["georgia.ttf", "times.ttf"],
    "news": ["impact.ttf", "ariblk.ttf"],
    "road": ["bahnschrift.ttf", "arialbd.ttf"],
    "stencil": ["ariblk.ttf", "seguibl.ttf", "arialbd.ttf"],
}
_fonts = {}


def F(size, face="black"):
    """A font of `size` saved-image pixels (rendered at K x)."""
    key = (size, face)
    if key not in _fonts:
        for f in FACES[face]:
            try:
                fo = ImageFont.truetype(FONTS + f, round(size * K))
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
        self.d = ImageDraw.Draw(im, "RGBA") if im.mode == "RGBA" else ImageDraw.Draw(im)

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
                lay = Image.new("RGBA", self.im.size, (0, 0, 0, 0))   # PIL replaces RGBA pixels; blend instead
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
    im = Image.new("RGBA", (W * K, H * K), bg if len(bg) == 4 else bg + (255,))
    return im, Pen(im)


def save(im, name, alpha=False):
    out = im.resize((im.width // K, im.height // K), Image.LANCZOS)
    if not alpha:
        out = out.convert("RGB")
    out.save(os.path.join(OUT, name + ".png"))
    print(f"  {name}.png {out.width}x{out.height}")


def ctext(p, cx, cy, text, f, fill, **kw):
    """Text whose ink is centred on (cx, cy)."""
    x0, y0, x1, y1 = p.bbox(text, f, **kw)
    p.text((cx - (x0 + x1) / 2, cy - (y0 + y1) / 2), text, f, fill=fill, anchor="ls", **kw)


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


def layer(im):
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    return lay, Pen(lay)


def mask_of(im, draw):
    m = Image.new("L", im.size, 0)
    draw(Pen(m))
    return m


def grow(m, r):
    """Dilate (r > 0) or erode (r < 0) a mask by about r saved-image pixels."""
    b = m.filter(ImageFilter.GaussianBlur(abs(r) * K))
    return b.point(lambda v: 255 if v > 30 else 0) if r > 0 else b.point(lambda v: 255 if v > 225 else 0)


def lighten(c, t):
    return tuple(round(a + (255 - a) * t) for a in c)


def darken(c, t):
    return tuple(round(a * (1 - t)) for a in c)


def neon(im, m, color, glow=26, core=0.7, tube=None):
    """Light a mask up as neon: wide halo, tight glow, coloured tube, hot pale core.
    tube=t turns a filled mask into its outline (a t px glass tube)."""
    if tube:
        m = Image.fromarray(np.minimum(np.asarray(grow(m, tube / 2)), 255 - np.asarray(grow(m, -tube / 2))))
    m = m.filter(ImageFilter.GaussianBlur(0.6 * K))
    for r, amt in ((glow * 2.2, 0.55), (glow * 0.6, 1.0)):
        a = m.filter(ImageFilter.GaussianBlur(r * K)).point(lambda v, amt=amt: min(255, int(v * 2.2 * amt)))
        g = Image.new("RGBA", im.size, color + (0,))
        g.putalpha(a)
        im.alpha_composite(g)
    solid = Image.new("RGBA", im.size, color + (0,))
    solid.putalpha(m)
    im.alpha_composite(solid)
    c = m.filter(ImageFilter.GaussianBlur(2.2 * K)).point(lambda v: 0 if v < 200 else min(255, (v - 200) * 5))
    hot = Image.new("RGBA", im.size, lighten(color, core) + (0,))
    hot.putalpha(c.filter(ImageFilter.GaussianBlur(0.8 * K)))
    im.alpha_composite(hot)


def bulbs(im, p, pts, r=11, color=(255, 236, 170)):
    """Marquee bulbs with a warm halo."""
    m = mask_of(im, lambda q: [q.ellipse([x - r, y - r, x + r, y + r], fill=255) for x, y in pts])
    a = m.filter(ImageFilter.GaussianBlur(r * 1.3 * K))
    g = Image.new("RGBA", im.size, (255, 200, 90, 0))
    g.putalpha(a)
    im.alpha_composite(g)
    for x, y in pts:
        p.ellipse([x - r, y - r, x + r, y + r], fill=color, outline=(120, 90, 40), width=2)
        p.ellipse([x - r * 0.45, y - r * 0.55, x + r * 0.05, y - r * 0.05], fill=WHITE)


def panel(p, box, fill, rim=(170, 180, 196), rad=40, rw=12):
    """A sign box: ink outline, metal rim, painted face."""
    x0, y0, x1, y1 = box
    p.rounded_rectangle(box, radius=rad, fill=INK)
    p.rounded_rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], radius=rad - 4, fill=rim)
    p.rounded_rectangle([x0 + 6 + rw, y0 + 6 + rw, x1 - 6 - rw, y1 - 6 - rw], radius=max(4, rad - rw), fill=INK)
    p.rounded_rectangle([x0 + 10 + rw, y0 + 10 + rw, x1 - 10 - rw, y1 - 10 - rw], radius=max(4, rad - rw - 4), fill=fill)


def vgrad(W, H, top, bottom):
    g = Image.linear_gradient("L").resize((W * K, H * K))
    return ImageOps.colorize(g, top, bottom).convert("RGBA")


def rgrad(W, H, centre, edge):
    g = Image.radial_gradient("L").resize((W * K, H * K))
    return ImageOps.colorize(g, centre, edge).convert("RGBA")


def paste(im, sub, x, y, m=None):
    im.paste(sub, (round(x * K), round(y * K)), m)


def sub_canvas(w, h, bg):
    return canvas(w, h, bg)


def rr_mask(w, h, r):
    m = Image.new("L", (round(w * K), round(h * K)), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], radius=r * K, fill=255)
    return m


def eye(p, cx, cy, w, h, iris=TEAL, look=(0.0, 0.0), ow=None):
    """An almond eye (two arcs) with iris, pupil and shine."""
    ow = ow or max(3, h / 12)
    pts = []
    for i in range(41):
        t = i / 40
        x = cx - w / 2 + w * t
        pts.append((x, cy - h / 2 * math.sin(math.pi * t) ** 0.8))
    for i in range(40, -1, -1):
        t = i / 40
        x = cx - w / 2 + w * t
        pts.append((x, cy + h / 2 * math.sin(math.pi * t) ** 0.8))
    p.polygon(pts, fill=WHITE, outline=INK, width=ow)
    ir = h * 0.42
    ix, iy = cx + look[0] * w * 0.15, cy + look[1] * h * 0.1
    p.ellipse([ix - ir, iy - ir, ix + ir, iy + ir], fill=iris, outline=INK, width=ow * 0.7)
    p.ellipse([ix - ir * 0.48, iy - ir * 0.48, ix + ir * 0.48, iy + ir * 0.48], fill=INK)
    p.ellipse([ix - ir * 0.62, iy - ir * 0.66, ix - ir * 0.12, iy - ir * 0.16], fill=WHITE)
    p.line(pts[:41], fill=INK, width=ow * 1.4, joint="curve")   # heavier lid line


def logo6(p, cx, cy, L, badge=SUN, ink=INK, iris=(70, 150, 230), tv=True):
    """Channel 6's logo: a TV-set badge with a fat 6 whose bowl is an eye."""
    if tv:
        for s in (-1, 1):   # rabbit ears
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
    # stem: an arc of a bigger circle that leaves the bowl's left side and curls right
    sx, sy, sr = bx + 0.55 * rb, by, 1.55 * rb
    p.arc([sx - sr - t / 2, sy - sr - t / 2, sx + sr + t / 2, sy + sr + t / 2], 180, 282, fill=ink, width=t)
    a = math.radians(282)
    ex, ey = sx + sr * math.cos(a), sy + sr * math.sin(a)
    p.ellipse([ex - t / 2, ey - t / 2, ex + t / 2, ey + t / 2], fill=ink)
    p.ellipse([bx - rb - t / 2, by - rb - t / 2, bx + rb + t / 2, by + rb + t / 2], fill=ink)
    p.ellipse([bx - rb + t / 2, by - rb + t / 2, bx + rb - t / 2, by + rb - t / 2], fill=WHITE)
    # the eye in the bowl
    ir = 0.17 * L
    p.ellipse([bx - ir, by - ir, bx + ir, by + ir], fill=iris, outline=ink, width=L * 0.025)
    p.ellipse([bx - ir * 0.5, by - ir * 0.5, bx + ir * 0.5, by + ir * 0.5], fill=ink)
    p.ellipse([bx - ir * 0.7, by - ir * 0.75, bx - ir * 0.15, by - ir * 0.2], fill=WHITE)


def chet(p, cx, cy, s, suit=True):
    """Chet Sterling: perfect hair, square jaw, googly eyes, all the teeth. s ~ half the head's width."""
    ow = max(2, s * 0.05)
    if suit:
        p.rounded_rectangle([cx - 2.15 * s, cy + 1.2 * s, cx + 2.15 * s, cy + 4.4 * s], radius=0.8 * s, fill=SUIT, outline=INK, width=ow)
        p.polygon([(cx - 0.62 * s, cy + 1.2 * s), (cx + 0.62 * s, cy + 1.2 * s), (cx, cy + 2.4 * s)], fill=WHITE, outline=INK, width=ow * 0.8)
        for sg in (-1, 1):   # lapels
            p.polygon([(cx + sg * 0.62 * s, cy + 1.2 * s), (cx + sg * 0.95 * s, cy + 1.35 * s), (cx + sg * 0.5 * s, cy + 2.2 * s), (cx, cy + 2.6 * s)],
                      fill=darken(SUIT, 0.25), outline=INK, width=ow * 0.8)
        p.polygon([(cx - 0.14 * s, cy + 1.42 * s), (cx + 0.14 * s, cy + 1.42 * s), (cx + 0.24 * s, cy + 2.35 * s), (cx, cy + 2.6 * s), (cx - 0.24 * s, cy + 2.35 * s)],
                  fill=RED, outline=INK, width=ow * 0.8)
        p.polygon([(cx - 0.22 * s, cy + 1.2 * s), (cx + 0.22 * s, cy + 1.2 * s), (cx + 0.14 * s, cy + 1.45 * s), (cx - 0.14 * s, cy + 1.45 * s)],
                  fill=darken(RED, 0.15), outline=INK, width=ow * 0.8)
        p.ellipse([cx + 1.15 * s, cy + 1.85 * s, cx + 1.45 * s, cy + 2.0 * s], fill=WHITE, outline=INK, width=ow * 0.5)   # pocket square
    # neck, ears, head (outline pass, then fill pass, so the union gets one outline)
    shapes = [("rr", [cx - 0.42 * s, cy + 0.5 * s, cx + 0.42 * s, cy + 1.25 * s], 0.1 * s),
              ("el", [cx - 1.2 * s, cy - 0.35 * s, cx - 0.75 * s, cy + 0.3 * s], 0),
              ("el", [cx + 0.75 * s, cy - 0.35 * s, cx + 1.2 * s, cy + 0.3 * s], 0),
              ("rr", [cx - s, cy - 1.05 * s, cx + s, cy + 0.4 * s], 0.75 * s),
              ("rr", [cx - 0.98 * s, cy - 0.3 * s, cx + 0.98 * s, cy + 1.05 * s], 0.34 * s)]
    for grow_, col in ((ow, INK), (0, SKIN)):
        for kind, (x0, y0, x1, y1), r in shapes:
            b = [x0 - grow_, y0 - grow_, x1 + grow_, y1 + grow_]
            (p.rounded_rectangle(b, radius=r + grow_, fill=col) if kind == "rr" else p.ellipse(b, fill=col))
    p.arc([cx - 0.12 * s, cy + 0.88 * s, cx + 0.12 * s, cy + 1.02 * s], 200, 340, fill=darken(SKIN, 0.3), width=ow * 0.7)   # chin cleft
    # hair: a big glossy helmet with a front wave
    HAIR = (92, 62, 44)
    hair = [("el", [cx - 1.12 * s, cy - 1.78 * s, cx + 1.18 * s, cy - 0.5 * s]),
            ("el", [cx - 1.06 * s, cy - 1.0 * s, cx - 0.76 * s, cy - 0.3 * s]),
            ("el", [cx + 0.78 * s, cy - 1.0 * s, cx + 1.08 * s, cy - 0.3 * s]),
            ("el", [cx - 0.75 * s, cy - 2.05 * s, cx + 0.65 * s, cy - 1.05 * s])]
    for grow_, col in ((ow, INK), (0, HAIR)):
        for kind, (x0, y0, x1, y1) in hair:
            p.ellipse([x0 - grow_, y0 - grow_, x1 + grow_, y1 + grow_], fill=col)
    p.chord([cx - 0.84 * s, cy - 0.9 * s, cx + 0.88 * s, cy + 0.02 * s], 180, 360, fill=SKIN)   # hairline
    p.arc([cx - 0.84 * s, cy - 0.9 * s, cx + 0.88 * s, cy + 0.02 * s], 180, 360, fill=INK, width=ow)
    p.arc([cx - 0.55 * s, cy - 1.95 * s, cx + 0.55 * s, cy - 1.15 * s], 200, 300, fill=(200, 170, 140), width=ow * 1.4)   # shine
    p.arc([cx - 0.95 * s, cy - 1.6 * s, cx + 0.5 * s, cy - 0.6 * s], 190, 240, fill=(170, 130, 100), width=ow)
    # eyebrows, googly eyes (pupils not quite agreeing), nose
    for sg, (px, py) in ((-1, (0.35, 0.3)), (1, (-0.25, -0.35))):
        ex, ey, er = cx + sg * 0.4 * s, cy - 0.1 * s, 0.3 * s
        p.ellipse([ex - er, ey - er, ex + er, ey + er], fill=WHITE, outline=INK, width=ow)
        pr = er * 0.42
        qx, qy = ex + px * er, ey + py * er
        p.ellipse([qx - pr, qy - pr, qx + pr, qy + pr], fill=INK)
        p.ellipse([qx - pr * 0.6, qy - pr * 0.6, qx - pr * 0.1, qy - pr * 0.1], fill=WHITE)
        p.arc([ex - 0.32 * s, ey - 0.62 * s, ex + 0.32 * s, ey - 0.22 * s], 200, 340, fill=(70, 46, 34), width=ow * 2.2)
    p.arc([cx - 0.12 * s, cy - 0.02 * s, cx + 0.14 * s, cy + 0.28 * s], 300, 120, fill=darken(SKIN, 0.35), width=ow * 0.9)
    for sg in (-1, 1):
        p.ellipse([cx + sg * 0.72 * s - 0.14 * s, cy + 0.2 * s, cx + sg * 0.72 * s + 0.14 * s, cy + 0.36 * s], fill=(250, 170, 160))
    # the grin: a wide half-moon of teeth
    mb = [cx - 0.62 * s, cy + 0.05 * s, cx + 0.62 * s, cy + 0.88 * s]
    p.chord(mb, 0, 180, fill=WHITE, outline=INK, width=ow)
    for i in range(1, 7):
        x = cx - 0.62 * s + i * 1.24 * s / 7
        p.line([(x, cy + 0.47 * s), (x, cy + 0.47 * s + 0.36 * s * math.sin(math.pi * i / 7) - 0.04 * s)], fill=(170, 170, 185), width=ow * 0.5)
    p.line([(cx - 0.6 * s, cy + 0.6 * s), (cx + 0.6 * s, cy + 0.6 * s)], fill=(170, 170, 185), width=ow * 0.5)
    p.line([(cx - 0.62 * s, cy + 0.47 * s), (cx + 0.62 * s, cy + 0.47 * s)], fill=INK, width=ow)
    for sg in (-1, 1):   # smile dimples
        p.arc([cx + sg * 0.66 * s - 0.1 * s, cy + 0.35 * s, cx + sg * 0.66 * s + 0.1 * s, cy + 0.6 * s], *((120, 240) if sg < 0 else (300, 60)),
              fill=INK, width=ow * 0.7)


def sparkle(p, x, y, r, fill=WHITE):
    p.polygon([(x, y - r), (x + r * 0.22, y - r * 0.22), (x + r, y), (x + r * 0.22, y + r * 0.22), (x, y + r),
               (x - r * 0.22, y + r * 0.22), (x - r, y), (x - r * 0.22, y - r * 0.22)], fill=fill)


# --------------------------------------------------------------------------------------------------- the signs
def sign_channel6():
    W, H = 2048, 512
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([8, 8, W - 8, H - 8], radius=44, fill=NAVY)
    p.rounded_rectangle([26, 26, W - 26, H - 26], radius=32, outline=SUN, width=6)
    logo6(p, 255, 285, 180)
    f = fit(p, "CHANNEL", "black", 230, 1050)
    x0, _, x1, _ = p.bbox("CHANNEL", f)
    f6 = F(f.size // K + 20, "black")
    w6 = p.bbox("6", f6)[2] - p.bbox("6", f6)[0]
    total = (x1 - x0) + 40 + w6
    left = 510 + (W - 70 - 510 - total) / 2
    ctext(p, left + (x1 - x0) / 2, 175, "CHANNEL", f, CREAM, stroke_width=6, stroke_fill=INK)
    ctext(p, left + (x1 - x0) + 40 + w6 / 2, 168, "6", f6, SUN, stroke_width=6, stroke_fill=INK)
    # the news ticker band
    p.rounded_rectangle([500, 320, W - 66, 452], radius=26, fill=RED, outline=INK, width=6)
    a, b = "UNITY NEWS", "  \u00b7  We tell you what happened."
    fa, fb = F(70, "black"), F(62, "bold")
    wa, wb = p.tlen(a, fa), p.tlen(b, fb)
    x = 500 + (W - 66 - 500 - wa - wb) / 2
    p.text((x, 410), a, fa, fill=SUN, anchor="ls")
    p.text((x + wa, 408), b, fb, fill=CREAM, anchor="ls")
    save(im, "T_SignChannel6")


def sign_diner():
    W, H = 2048, 1024
    im, p = canvas(W, H, (0, 0, 0))
    panel(p, [0, 0, W, H], NIGHT, rad=90, rw=16)
    # MOONLITE in pink script
    f = fit(p, "Moonlite", "script", 330, 1280)
    neon(im, mask_of(im, lambda q: ctext(q, W / 2 - 40, 250, "Moonlite", f, 255)), NEON_PINK)
    # crescent moon (left), coffee cup (right), DINER between
    mx, my, R = 300, 560, 190
    moon = mask_of(im, lambda q: q.ellipse([mx - R, my - R, mx + R, my + R], fill=255))
    cut = mask_of(im, lambda q: q.ellipse([mx - R + 95, my - R - 50, mx + R + 75, my + R - 70], fill=255))
    moon = Image.fromarray(np.minimum(np.asarray(moon), 255 - np.asarray(cut)))
    neon(im, moon, NEON_YELLOW, tube=16)
    neon(im, mask_of(im, lambda q: q.arc([mx - 120, my - 10, mx - 40, my + 40], 20, 160, fill=255, width=12)), NEON_YELLOW)   # sleepy eye

    def cup(q):
        cx, cy = 1745, 600
        q.line([(cx - 150, cy - 90), (cx - 120, cy + 90), (cx + 120, cy + 90), (cx + 150, cy - 90), (cx - 150, cy - 90)], fill=255, width=16, joint="curve")
        q.arc([cx + 110, cy - 70, cx + 225, cy + 40], 270, 100, fill=255, width=16)
        q.line([(cx - 220, cy + 135), (cx + 220, cy + 135)], fill=255, width=16)
        for i in range(3):
            x0 = cx - 70 + i * 70
            pts = [(x0 + 18 * math.sin(t / 6), cy - 115 - t * 7) for t in range(0, 21)]
            q.line(pts, fill=255, width=13, joint="curve")
    neon(im, mask_of(im, cup), NEON_CYAN)
    for (sx, sy, r) in ((560, 430, 24), (150, 360, 18), (500, 720, 16)):
        neon(im, mask_of(im, lambda q: sparkle(q, sx, sy, r, 255)), NEON_YELLOW, glow=14)
    fd = F(250, "geo")
    neon(im, mask_of(im, lambda q: ctext(q, W / 2 + 10, 575, "D I N E R", fd, 255)), NEON_CYAN)
    # OPEN 24 HRS in a box
    neon(im, mask_of(im, lambda q: q.rounded_rectangle([640, 760, 1400, 940], radius=40, outline=255, width=13)), NEON_YELLOW, glow=18)
    neon(im, mask_of(im, lambda q: ctext(q, 1020, 852, "OPEN 24 HRS", F(112, "geo"), 255)), NEON_RED, glow=20)
    save(im, "T_SignDiner")


def sign_pawn():
    W, H = 2048, 512
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([6, 6, W - 6, H - 6], radius=40, fill=(60, 26, 34))
    p.rounded_rectangle([58, 58, W - 58, H - 58], radius=24, fill=(196, 44, 54), outline=INK, width=8)
    p.rounded_rectangle([76, 76, W - 76, H - 76], radius=16, outline=SUN, width=5)
    pts = [(x, 32) for x in range(50, W - 30, 64)] + [(x, H - 32) for x in range(50, W - 30, 64)]
    pts += [(32, y) for y in range(96, H - 60, 64)] + [(W - 32, y) for y in range(96, H - 60, 64)]
    bulbs(im, p, pts, r=12)
    # a cute TV (left)
    tx, ty = 235, 270
    p.line([(tx, ty - 95), (tx - 60, ty - 165)], fill=INK, width=8)
    p.line([(tx, ty - 95), (tx + 55, ty - 170)], fill=INK, width=8)
    p.rounded_rectangle([tx - 125, ty - 100, tx + 125, ty + 105], radius=34, fill=(150, 100, 60), outline=INK, width=8)
    p.rounded_rectangle([tx - 100, ty - 75, tx + 50, ty + 80], radius=28, fill=(150, 210, 240), outline=INK, width=6)
    for k in (0, 1):
        p.ellipse([tx + 70, ty - 50 + k * 60, tx + 102, ty - 18 + k * 60], fill=SUN, outline=INK, width=4)
    for sg in (-1, 1):
        p.ellipse([tx - 25 + sg * 35 - 11, ty - 30, tx - 25 + sg * 35 + 11, ty - 2], fill=INK)
    p.arc([tx - 70, ty - 20, tx + 20, ty + 45], 20, 160, fill=INK, width=7)
    p.line([(tx - 90, ty + 105), (tx - 110, ty + 135)], fill=INK, width=10)
    p.line([(tx + 90, ty + 105), (tx + 110, ty + 135)], fill=INK, width=10)
    # three gold pawnbroker balls (right)
    bx, by = W - 250, 118
    p.line([(bx - 110, by), (bx + 110, by)], fill=INK, width=12)
    p.line([(bx, by - 30), (bx, by)], fill=INK, width=12)
    for (x, y) in ((bx - 80, by + 135), (bx + 80, by + 135), (bx, by + 240)):
        p.line([(x, by), (x, y - 50)], fill=INK, width=6)
        p.ellipse([x - 55, y - 55, x + 55, y + 55], fill=(236, 186, 60), outline=INK, width=7)
        p.ellipse([x - 34, y - 38, x - 6, y - 12], fill=(255, 240, 180))
    ink_text(p, W / 2, 190, "HONEST ED'S", fit(p, "HONEST ED'S", "black", 150, 1250), SUN, ow=7)
    ink_text(p, W / 2, 352, "PAWN & TV", fit(p, "PAWN & TV", "black", 140, 1250), CREAM, ow=7)
    save(im, "T_SignPawn")


def sign_laundro():
    W, H = 2048, 512
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([10, 10, W - 10, H - 10], radius=60, fill=(104, 200, 226))
    paste(im, vgrad(W, H, (150, 226, 244), (80, 170, 214)), 0, 0, rr_mask(W, H, 60))
    p.rounded_rectangle([0, 0, W, H], radius=60, outline=INK, width=14)
    p.rounded_rectangle([28, 28, W - 28, H - 28], radius=44, outline=WHITE, width=6)
    random.seed(11)

    def bubble(x, y, r):
        p.ellipse([x - r, y - r, x + r, y + r], fill=(214, 244, 252), outline=(40, 120, 150), width=max(3, r / 12))
        p.arc([x - r * 0.7, y - r * 0.7, x + r * 0.7, y + r * 0.7], 200, 260, fill=WHITE, width=max(3, r / 6))
        p.ellipse([x + r * 0.25, y - r * 0.55, x + r * 0.45, y - r * 0.35], fill=WHITE)
    for _ in range(26):   # background bubbles along the edges
        x = random.choice([random.uniform(60, 420), random.uniform(1640, 1990)])
        bubble(x, random.uniform(70, 440), random.uniform(16, 40))
    # washing machine with a face (left)
    wx, wy = 250, 270
    p.rounded_rectangle([wx - 140, wy - 170, wx + 140, wy + 170], radius=30, fill=CREAM, outline=INK, width=8)
    p.line([(wx - 140, wy - 100), (wx + 140, wy - 100)], fill=INK, width=6)
    for i in range(3):
        p.ellipse([wx + 30 + i * 32, wy - 145, wx + 50 + i * 32, wy - 125], fill=(220, 90, 90) if i == 0 else TEAL)
    p.ellipse([wx - 105, wy - 70, wx + 105, wy + 140], fill=(150, 150, 160), outline=INK, width=8)
    p.ellipse([wx - 82, wy - 47, wx + 82, wy + 117], fill=(130, 210, 240), outline=INK, width=5)
    p.chord([wx - 82, wy - 47, wx + 82, wy + 117], 10, 170, fill=(90, 170, 220))
    for sg in (-1, 1):
        p.ellipse([wx + sg * 32 - 11, wy, wx + sg * 32 + 11, wy + 26], fill=INK)
    p.arc([wx - 32, wy + 18, wx + 32, wy + 66], 20, 160, fill=INK, width=6)
    bubble(wx + 135, wy - 180, 40)
    bubble(wx + 185, wy - 120, 24)
    # bubbles cluster (right)
    for (x, y, r) in ((1830, 210, 95), (1700, 330, 62), (1925, 360, 52), (1660, 160, 40), (1960, 130, 30)):
        bubble(x, y, r)
    ink_text(p, 1040, 215, "SUDS-O-MAT", fit(p, "SUDS-O-MAT", "black", 210, 1150, stroke_width=8), WHITE, ow=8)
    ctext(p, 1040, 390, "laundromat", F(110, "script"), NAVY)
    save(im, "T_SignLaundro")


def sign_hotel():
    W, H = 512, 2048
    im, p = canvas(W, H, (0, 0, 0))
    panel(p, [0, 0, W, H], (30, 22, 38), rad=60, rw=14)
    neon(im, mask_of(im, lambda q: q.rounded_rectangle([58, 58, W - 58, H - 58], radius=40, outline=255, width=10)), NEON_CYAN, glow=16)
    neon(im, mask_of(im, lambda q: ctext(q, W / 2, 175, "MERIDIAN", fit(q, "MERIDIAN", "geo", 70, 330), 255)), NEON_CYAN, glow=14)
    neon(im, mask_of(im, lambda q: q.line([(120, 245), (W - 120, 245)], fill=255, width=8)), NEON_CYAN, glow=12)
    fh = F(300, "geo")
    for i, ch in enumerate("HOTEL"):
        neon(im, mask_of(im, lambda q: ctext(q, W / 2, 430 + i * 300, ch, fh, 255)), NEON_RED, glow=30)
    neon(im, mask_of(im, lambda q: ctext(q, W / 2, 1915, "VACANCY", fit(q, "VACANCY", "geo", 70, 330), 255)), NEON_GREEN, glow=14)
    save(im, "T_SignHotel")


def sign_bar():
    W, H = 2048, 1024
    im, p = canvas(W, H, (0, 0, 0))
    panel(p, [0, 0, W, H], (22, 20, 34), rad=80, rw=16)
    gx, gy = 400, 430

    def glass(q):
        q.line([(gx - 250, gy - 220), (gx + 250, gy - 220), (gx, gy + 110), (gx - 250, gy - 220)], fill=255, width=16, joint="curve")
        q.line([(gx, gy + 110), (gx, gy + 340)], fill=255, width=16)
        q.line([(gx - 150, gy + 345), (gx + 150, gy + 345)], fill=255, width=16)
    neon(im, mask_of(im, glass), NEON_CYAN)
    neon(im, mask_of(im, lambda q: q.line([(gx - 190, gy - 150), (gx + 190, gy - 150)], fill=255, width=11)), NEON_CYAN, glow=14)
    neon(im, mask_of(im, lambda q: q.line([(gx + 40, gy - 320), (gx - 60, gy - 40)], fill=255, width=10)), NEON_YELLOW, glow=14)   # pick
    neon(im, mask_of(im, lambda q: q.ellipse([gx - 85, gy - 160, gx - 15, gy - 90], fill=255)), NEON_GREEN, glow=18, tube=12)    # olive
    for (sx, sy, r) in ((gx + 290, gy - 250, 26), (gx + 330, gy - 120, 16), (gx - 300, gy - 300, 18)):
        neon(im, mask_of(im, lambda q: sparkle(q, sx, sy, r, 255)), NEON_YELLOW, glow=12)
    tx = 1290
    neon(im, mask_of(im, lambda q: ctext(q, tx, 230, "THE", F(120, "geo"), 255)), NEON_YELLOW, glow=20)
    fl = fit(p, "LAST CALL", "geo", 260, 1240)
    neon(im, mask_of(im, lambda q: ctext(q, tx, 480, "LAST CALL", fl, 255)), NEON_PINK)
    neon(im, mask_of(im, lambda q: q.line([(tx - 560, 640), (tx + 560, 640)], fill=255, width=10)), NEON_PINK, glow=14)
    neon(im, mask_of(im, lambda q: ctext(q, tx, 790, "cocktails", F(150, "script"), 255)), NEON_CYAN, glow=20)
    save(im, "T_SignBar")


# ------------------------------------------------------------------------------------------------------ posters
def sunburst(im, p, W, H, cx, cy, a, b, n=28):
    p.rectangle([0, 0, W, H], fill=a)
    R = (W + H) * 2
    for i in range(n):
        t0 = 2 * math.pi * i / n
        t1 = t0 + math.pi / n
        p.polygon([(cx, cy), (cx + R * math.cos(t0), cy + R * math.sin(t0)), (cx + R * math.cos(t1), cy + R * math.sin(t1))], fill=b)


def poster_trust():
    W, H = 1024, 1536
    im, p = canvas(W, H, INK)
    bg, _ = canvas(W, H)
    sunburst(bg, Pen(bg), W, H, W / 2, 800, (150, 196, 255), (186, 216, 255))
    m = rr_mask(W - 44, H - 44, 60)
    im.paste(bg.crop((22 * K, 22 * K, (W - 22) * K, (H - 22) * K)), (22 * K, 22 * K), m)
    p = Pen(im)
    ink_text(p, W / 2, 145, "TRUST", F(210, "black"), WHITE, ow=9)
    ink_text(p, W / 2, 315, "THE NEWS.", fit(p, "THE NEWS.", "black", 140, 860, stroke_width=8), RED, ow=8)
    chet(p, W / 2, 815, 205)
    sparkle(p, W / 2 + 175, 925, 34)
    sparkle(p, W / 2 - 160, 470, 26)
    p.rounded_rectangle([70, 1250, W - 70, 1460], radius=40, fill=CREAM, outline=INK, width=9)
    logo6(p, 215, 1370, 68)
    ctext(p, 590, 1356, "CHANNEL 6", fit(p, "CHANNEL 6", "black", 120, 600), NAVY)
    save(im, "T_PosterTrust")


def poster_unity_city():
    W, H = 1024, 1536
    im, p = mp.rounded_card(W * K, H * K, (255, 226, 150), rad=60 * K, bw=22 * K)
    im = im.convert("RGBA")
    p = Pen(im)
    ctext(p, W / 2, 130, "A HAPPY CITY", fit(p, "A HAPPY CITY", "black", 140, 880), INK)
    # the sun
    sx, sy, R = W / 2, 560, 175
    for i in range(16):
        a = 2 * math.pi * i / 16
        da = math.pi / 22
        p.polygon([(sx + (R + 20) * math.cos(a - da), sy + (R + 20) * math.sin(a - da)), (sx + (R + 110) * math.cos(a), sy + (R + 110) * math.sin(a)),
                   (sx + (R + 20) * math.cos(a + da), sy + (R + 20) * math.sin(a + da))], fill=(255, 170, 60), outline=INK, width=6)
    p.ellipse([sx - R, sy - R, sx + R, sy + R], fill=SUN, outline=INK, width=10)
    for sg in (-1, 1):
        p.arc([sx + sg * 62 - 36, sy - 60, sx + sg * 62 + 36, sy - 10], 200, 340, fill=INK, width=10)   # happy closed eyes
        p.ellipse([sx + sg * 105 - 26, sy + 10, sx + sg * 105 + 26, sy + 40], fill=(255, 150, 140))
    p.arc([sx - 80, sy - 10, sx + 80, sy + 95], 20, 160, fill=INK, width=11)
    # a skyline of smiling buildings
    random.seed(3)
    cols = [MINT, PINK, (140, 170, 230), CREAM, (255, 160, 110), TEAL, (200, 160, 230)]
    x = 60
    specs = [(130, 300), (110, 420), (150, 250), (120, 380), (140, 300), (110, 450), (125, 280)]
    for i, (w, h) in enumerate(specs):
        y0 = 1010 - h
        p.rectangle([x, y0, x + w, 1010], fill=cols[i % len(cols)], outline=INK, width=7)
        if i % 2:
            p.polygon([(x - 6, y0), (x + w / 2, y0 - 50), (x + w + 6, y0)], fill=RED, outline=INK, width=6)
        ex = x + w / 2
        for sg in (-1, 1):
            p.rectangle([ex + sg * 26 - 13, y0 + 40, ex + sg * 26 + 13, y0 + 75], fill=(255, 240, 180), outline=INK, width=4)
        p.arc([ex - 26, y0 + 70, ex + 26, y0 + 112], 20, 160, fill=INK, width=6)
        for r in range(int((h - 150) // 60)):
            for c in (-1, 0, 1):
                wx, wy = ex + c * 32, y0 + 150 + r * 60
                if wy + 30 < 990:
                    p.rectangle([wx - 9, wy, wx + 9, wy + 30], fill=(60, 70, 110))
        x += w + 8
    p.rectangle([40, 1006, W - 40, 1026], fill=INK)
    ctext(p, W / 2, 1105, "is a", F(80, "bold"), INK)
    ctext(p, W / 2, 1240, "QUIET CITY.", fit(p, "QUIET CITY.", "black", 150, 880), (60, 120, 200))
    ctext(p, W / 2, 1375, "Curfew 10 PM. Thank you for your silence.", fit(p, "Curfew 10 PM. Thank you for your silence.", "bold", 44, 860), INK)
    ctext(p, W / 2, 1450, "- Unity City Council", F(34, "bold"), (120, 90, 60))
    save(im, "T_PosterUnityCity")


def halftone(img, cell=7):
    """Newsprint halftone: grey image -> ink dots on paper (img is a K-scaled L image)."""
    g = np.asarray(img).astype(np.float32) / 255.0
    h, w = g.shape
    c = cell * K
    out = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(out)
    for y in range(0, h, c):
        for x in range(0, w, c):
            dark = 1.0 - g[y:y + c, x:x + c].mean()
            r = c * 0.64 * math.sqrt(max(0.0, dark))
            ox = c / 2 if (y // c) % 2 else 0
            if r > 0.4:
                d.ellipse([x + ox + c / 2 - r, y + c / 2 - r, x + ox + c / 2 + r, y + c / 2 + r], fill=0)
    return out


def headline():
    W, H = 1024, 1536
    PAPER = (240, 234, 216)
    NEWS = (36, 34, 40)
    im, p = canvas(W, H, PAPER)
    L, R = 48, W - 48
    # ears + masthead
    p.rectangle([L, 40, L + 170, 120], outline=NEWS, width=3)
    ctext(p, L + 85, 66, "WEATHER", F(22, "bold"), NEWS)
    ctext(p, L + 85, 98, "Clear & calm", F(22, "serifr"), NEWS)
    p.rectangle([R - 170, 40, R, 120], outline=NEWS, width=3)
    ctext(p, R - 85, 66, "25\u00a2", F(30, "serif"), NEWS)
    ctext(p, R - 85, 100, "Final Edition", F(20, "serifr"), NEWS)
    ctext(p, W / 2, 100, "THE DAILY UNITY", fit(p, "THE DAILY UNITY", "serif", 96, 560), NEWS)
    ctext(p, W / 2, 162, "\u201cAll the news that's fit to print. And only that.\u201d", F(22, "serifi"), (90, 86, 90))
    p.line([(L, 190), (R, 190)], fill=NEWS, width=6)
    p.line([(L, 200), (R, 200)], fill=NEWS, width=2)
    p.text((L, 236), "FRIDAY, DECEMBER 25", F(28, "serif"), fill=NEWS, anchor="ls")
    p.text((R - p.tlen("MORNING EDITION", F(28, "serif")), 236), "MORNING EDITION", F(28, "serif"), fill=NEWS, anchor="ls")
    p.line([(L, 254), (R, 254)], fill=NEWS, width=2)
    # the headline
    ctext(p, W / 2, 390, "METEOR STRIKES", fit(p, "METEOR STRIKES", "news", 230, R - L), NEWS)
    ctext(p, W / 2, 625, "MAIN ST.", fit(p, "MAIN ST.", "news", 280, R - L), NEWS)
    ctext(p, W / 2, 775, "\u2018A miracle no one was hurt\u2019 \u2013 witnesses", fit(p, "\u2018A miracle no one was hurt\u2019 \u2013 witnesses", "serifi", 54, R - L), NEWS)
    # the "photo": a cartoon crater on Main St., in halftone
    PX0, PY0, PX1, PY1 = L, 820, R, 1230
    pw, ph = PX1 - PX0, PY1 - PY0
    ph_im, q = canvas(pw, ph, (200, 200, 200))
    q.rectangle([0, 0, pw, 200], fill=(150, 150, 150))   # night sky (flash-lit)
    for (x, w, h) in ((0, 150, 140), (140, 120, 190), (250, 150, 110), (620, 130, 200), (740, 190, 150)):   # buildings
        q.rectangle([x, 215 - h, x + w, 215], fill=(70, 70, 70), outline=(20, 20, 20), width=3)
        for r in range(int((h - 20) // 42)):
            for c in range(int((w - 10) // 40)):
                q.rectangle([x + 14 + c * 40, 230 - h + r * 42, x + 34 + c * 40, 254 - h + r * 42], fill=(235, 235, 235))
    q.rectangle([0, 215, pw, ph], fill=(205, 205, 205))   # the road
    for x in range(0, pw, 120):
        q.rectangle([x, 352, x + 70, 362], fill=(255, 255, 255))
    cx, cy = pw / 2 + 20, 290
    for (dx, dy, r) in ((-70, -120, 70), (10, -170, 85), (90, -120, 65), (-20, -250, 80), (70, -265, 60), (20, -340, 55)):   # smoke
        q.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=(245, 245, 245), outline=(90, 90, 90), width=4)
    q.ellipse([cx - 270, cy - 55, cx + 270, cy + 95], fill=(120, 120, 120), outline=(30, 30, 30), width=4)   # the crater
    q.ellipse([cx - 200, cy - 28, cx + 200, cy + 72], fill=(15, 15, 15))
    q.ellipse([cx - 70, cy - 30, cx + 70, cy + 40], fill=(110, 110, 110), outline=(10, 10, 10), width=5)   # the "meteor"
    q.line([(cx - 30, cy - 10), (cx + 5, cy + 10), (cx + 35, cy - 5)], fill=(30, 30, 30), width=5)
    for i in range(9):   # thrown-up chunks of road
        a = math.pi * (0.05 + 0.9 * i / 8)
        x, y = cx + 310 * math.cos(a) * (1 if i % 2 else 0.88), cy + 75 - 45 * math.sin(a)
        q.polygon([(x - 20, y), (x, y - 18), (x + 22, y + 4), (x + 2, y + 16)], fill=(60, 60, 60), outline=(20, 20, 20), width=2)
    q.line([(140, 360), (140, 150), (200, 112)], fill=(20, 20, 20), width=12, joint="curve")   # a bent lamp post
    q.ellipse([188, 100, 236, 128], fill=(255, 255, 255), outline=(20, 20, 20), width=3)
    for x in (700, 770):   # traffic cones
        q.polygon([(x - 24, 380), (x, 300), (x + 24, 380)], fill=(90, 90, 90), outline=(20, 20, 20), width=3)
        q.rectangle([x - 14, 330, x + 14, 344], fill=(240, 240, 240))
    q.rectangle([815, 270, 850, 390], fill=(25, 25, 25))   # the reporter, pointing at it
    q.ellipse([808, 222, 858, 272], fill=(220, 220, 220), outline=(20, 20, 20), width=3)
    q.line([(820, 300), (745, 272)], fill=(25, 25, 25), width=12)
    tone = halftone(ph_im.convert("L"), cell=6)
    photo = ImageOps.colorize(tone, NEWS, PAPER).convert("RGBA")
    paste(im, photo, PX0, PY0)
    p.rectangle([PX0, PY0, PX1, PY1], outline=NEWS, width=4)
    cap = "Main St., 3:12 a.m. Crews say it will reopen \u201cvery soon.\u201d"
    p.text((L, 1262), cap, fit(p, cap, "serifi", 23, R - L - 200), fill=NEWS, anchor="ls")
    p.text((R - p.tlen("CHANNEL 6 PHOTO", F(18, "bold")), 1262), "CHANNEL 6 PHOTO", F(18, "bold"), fill=(110, 106, 110), anchor="ls")
    p.line([(L, 1280), (R, 1280)], fill=NEWS, width=2)
    # three columns of stories
    colw = (R - L - 40) / 3
    heads = ["Chet Sterling: \u201cI saw it all\u201d", "Mayor: stay indoors, enjoy it", "Shops to stay closed"]
    random.seed(5)
    hf = min((fit(p, hd, "serif", 24, colw) for hd in heads), key=lambda f: f.size)
    for i, hd in enumerate(heads):
        x0 = L + i * (colw + 20)
        p.text((x0, 1312), hd, hf, fill=NEWS, anchor="ls")
        y = 1334
        while y < H - 40:
            w = colw if random.random() > 0.12 else colw * random.uniform(0.4, 0.8)
            p.rectangle([x0, y, x0 + w, y + 6], fill=(150, 146, 140))
            y += 14
        if i < 2:
            p.line([(x0 + colw + 10, 1295), (x0 + colw + 10, H - 40)], fill=(160, 156, 150), width=2)
    save(im, "T_Headline")


def stencil_mask(im, x, y, text, f, bridge=0.07):
    """Text as a mask with stencil bridges cut through the closed letters, left/baseline at (x, y)."""
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    d.text((x * K, y * K), text, font=f, fill=255, anchor="ls")
    size = f.size
    bw = max(3, size * bridge)
    both, top = set("ODQ0C GB8693o"), set("PRAaebdgpq")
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


def plywood(W, H, seed=2):
    im, p = canvas(W, H, (216, 180, 126))
    rng = random.Random(seed)
    for _ in range(140):
        y = rng.uniform(0, H)
        amp, ph, fr = rng.uniform(3, 14), rng.uniform(0, 6), rng.uniform(0.002, 0.008)
        col = rng.choice([(196, 158, 104), (226, 192, 140), (186, 146, 94)])
        p.line([(x, y + amp * math.sin(x * fr + ph)) for x in range(0, W + 20, 20)], fill=col, width=rng.uniform(2, 6))
    for _ in range(5):   # knots
        x, y = rng.uniform(100, W - 100), rng.uniform(100, H - 100)
        for r in (34, 24, 14):
            p.ellipse([x - r * 1.8, y - r, x + r * 1.8, y + r], outline=(170, 128, 80), width=3)
    return im, p


def set_sign():
    W, H = 2048, 1024
    im, p = plywood(W, H)
    p.rectangle([0, 0, W, H], outline=(150, 110, 66), width=14)
    for (x, y) in ((40, 40), (W - 40, 40), (40, H - 40), (W - 40, H - 40)):
        p.ellipse([x - 12, y - 12, x + 12, y + 12], fill=(140, 140, 150), outline=INK, width=3)
        p.line([(x - 8, y), (x + 8, y)], fill=INK, width=3)

    def line(text, size, cx, base_y, color, seed, maxw=1900):
        f = fit(p, text, "stencil", size, maxw)
        x0, _, x1, _ = p.bbox(text, f)
        m = stencil_mask(im, cx - (x0 + x1) / 2, base_y, text, f)
        spray_paint(im, m, color, opacity=0.9, over=6, seed=seed)
    line("CLOSED SET", 270, W / 2, 330, (205, 40, 40), 1)
    # the no-camera symbol and NO PHOTOGRAPHY
    cx, cy, r = 225, 560, 115
    cam = mask_of(im, lambda q: (q.rounded_rectangle([cx - 80, cy - 45, cx + 80, cy + 60], radius=16, fill=255),
                                 q.rectangle([cx - 30, cy - 70, cx + 30, cy - 40], fill=255),
                                 q.ellipse([cx - 34, cy - 22, cx + 34, cy + 46], fill=0),
                                 q.ellipse([cx - 20, cy - 8, cx + 20, cy + 32], fill=255)))
    spray_paint(im, cam, INK, opacity=0.9, over=5, seed=7)
    ring = mask_of(im, lambda q: (q.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=26),
                                  q.line([(cx - r * 0.7, cy - r * 0.7), (cx + r * 0.7, cy + r * 0.7)], fill=255, width=26)))
    spray_paint(im, ring, (205, 40, 40), opacity=0.9, over=5, seed=8)
    line("NO PHOTOGRAPHY", 160, 1170, 620, INK, 2, maxw=1420)
    p.line([(140, 730), (W - 140, 730)], fill=(150, 110, 66), width=6)
    line("Channel 6 Productions", 110, 1100, 880, INK, 3, maxw=1500)
    lg, _ = canvas(260, 260)
    logo6(Pen(lg), 130, 150, 80, badge=(255, 214, 110))
    paste(im, lg, 110, 700, lg)
    save(im, "T_SetSign")


# ---------------------------------------------------------------------------------------------- brick + graffiti
BRICK_W, BRICK_H = 128, 64   # one brick + mortar, in saved pixels: T_Brick is 8 x 16 bricks


def brick(W, H, seed=1, dark=False):
    """Seamless running-bond brick (every primitive is drawn again one tile over in each direction)."""
    rng = random.Random(seed)
    mortar = (92, 86, 84) if dark else (206, 192, 172)
    base = (112, 58, 48) if dark else (184, 86, 64)
    im, p = canvas(W, H, mortar)
    wrap = [(dx, dy) for dx in (-W, 0, W) for dy in (-H, 0, H)]
    rows, cols = H // BRICK_H, W // BRICK_W
    for r in range(rows):
        off = (BRICK_W / 2) if r % 2 else 0
        for c in range(cols):
            g = rng.randint(-14, 14)
            hue = rng.randint(-8, 8)
            col = (base[0] + g + hue, base[1] + g, base[2] + g - hue // 2)
            x0, y0 = c * BRICK_W + off + 5, r * BRICK_H + 5
            x1, y1 = x0 + BRICK_W - 10, y0 + BRICK_H - 10
            chips = [(rng.uniform(x0 + 8, x1 - 8), rng.uniform(y0 + 8, y1 - 8), rng.uniform(2, 5)) for _ in range(rng.randint(0, 4))]
            for dx, dy in wrap:
                b = [x0 + dx, y0 + dy, x1 + dx, y1 + dy]
                if b[2] < -10 or b[0] > W + 10 or b[3] < -10 or b[1] > H + 10:
                    continue
                p.rounded_rectangle(b, radius=9, fill=darken(col, 0.28))
                p.rounded_rectangle([b[0], b[1], b[2], b[3] - 6], radius=9, fill=col)
                p.rounded_rectangle([b[0] + 8, b[1] + 5, b[2] - 8, b[1] + 13], radius=4, fill=lighten(col, 0.18))
                for (cx, cy, cr) in chips:
                    p.ellipse([cx + dx - cr, cy + dy - cr, cx + dx + cr, cy + dy + cr], fill=darken(col, 0.18))
    if dark:   # soot: soft dark blotches, wrapped
        soot = Image.new("L", im.size, 0)
        sd = ImageDraw.Draw(soot)
        for _ in range(40):
            x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 140)
            for dx, dy in wrap:
                sd.ellipse([(x + dx - r) * K, (y + dy - r * 1.6) * K, (x + dx + r) * K, (y + dy + r * 1.6) * K], fill=rng.randint(40, 110))
        big = Image.new("L", (soot.width * 3, soot.height * 3))
        for i in range(3):
            for j in range(3):
                big.paste(soot, (i * soot.width, j * soot.height))
        big = big.filter(ImageFilter.GaussianBlur(30 * K)).crop((soot.width, soot.height, soot.width * 2, soot.height * 2))
        sl = Image.new("RGBA", im.size, (20, 16, 18, 0))
        sl.putalpha(big)
        im.alpha_composite(sl)
    return im


def underground_tag(q, x, y, r):
    """The Underground's mark: a manhole cover with an open eye."""
    q.ellipse([x - r, y - r, x + r, y + r], outline=255, width=r * 0.16)
    for k in (-1, 0, 1):
        q.line([(x - r * 0.62, y + k * r * 0.42), (x + r * 0.62, y + k * r * 0.42)], fill=255, width=r * 0.09)
    q.ellipse([x - r * 0.36, y - r * 0.2, x + r * 0.36, y + r * 0.2], fill=0)
    q.ellipse([x - r * 0.12, y - r * 0.12, x + r * 0.12, y + r * 0.12], fill=255)


def graffiti(name, paint):
    W, H = 2048, 1024
    wall = brick(W, H, seed=21)
    clear, _ = canvas(W, H)
    for base in (wall, clear):
        paint(base)
    save(wall, "T_" + name)
    save(clear, "T_Decal" + name, alpha=True)


def graffiti1(base):
    W = 2048
    ex, ey = 1024, 380
    outline = mask_of(base, lambda q: eye_mask(q, ex, ey, 1000, 520, 44))
    fill = mask_of(base, lambda q: eye_mask(q, ex, ey, 1000, 520, 0))
    spray_paint(base, fill, WHITE, opacity=0.92, over=10, seed=1)
    spray_paint(base, mask_of(base, lambda q: q.ellipse([ex - 175, ey - 175, ex + 175, ey + 175], fill=255)), (60, 220, 160), seed=2)
    spray_paint(base, mask_of(base, lambda q: q.ellipse([ex - 85, ey - 85, ex + 85, ey + 85], fill=255)), (20, 20, 26), seed=3)
    spray_paint(base, mask_of(base, lambda q: q.ellipse([ex - 70, ey - 70, ex - 20, ey - 20], fill=255)), WHITE, seed=4)
    spray_paint(base, outline, (20, 20, 26), seed=5, drips=7)
    lashes = mask_of(base, lambda q: [q.line([(ex + 420 * math.cos(a), ey - 230 * math.sin(a) - 20), (ex + 520 * math.cos(a), ey - 310 * math.sin(a) - 30)], fill=255, width=26)
                                      for a in [math.pi * (0.15 + 0.7 * i / 5) for i in range(6)]])
    spray_paint(base, lashes, (20, 20, 26), seed=6)
    f = F(250, "spray")
    m = mask_of(base, lambda q: ctext(q, W / 2 - 60, 850, "LOOK CLOSER", f, 255, stroke_width=12, stroke_fill=255))
    spray_paint(base, grow(m, 10), (20, 20, 26), seed=7)
    spray_paint(base, m, (255, 80, 160), seed=8, drips=12)
    spray_paint(base, mask_of(base, lambda q: underground_tag(q, 1820, 560, 85)), WHITE, opacity=0.85, seed=9)


def eye_mask(q, cx, cy, w, h, ow):
    """An almond eye shape; ow > 0 draws only its outline."""
    pts = [(cx - w / 2 + w * i / 60, cy - h / 2 * math.sin(math.pi * i / 60) ** 0.7) for i in range(61)]
    pts += [(cx - w / 2 + w * i / 60, cy + h / 2 * math.sin(math.pi * i / 60) ** 0.7) for i in range(60, -1, -1)]
    if ow:
        q.line(pts + pts[:2], fill=255, width=ow, joint="curve")
    else:
        q.polygon(pts, fill=255)


def graffiti2(base):
    W = 2048
    f1 = F(270, "spray")
    for (text, cy, seed) in (("WHO WRITES", 300, 1), ("THE NEWS?", 640, 3)):
        m = mask_of(base, lambda q: ctext(q, W / 2 - 40, cy, text, f1, 255, stroke_width=14, stroke_fill=255))
        spray_paint(base, grow(m, 12), (20, 20, 26), seed=seed)
        spray_paint(base, m, (255, 214, 60), seed=seed + 1, drips=14)
    swoosh = mask_of(base, lambda q: q.line([(330 + t * 13, 830 + 26 * math.sin(t / 9)) for t in range(0, 100)], fill=255, width=22, joint="curve"))
    spray_paint(base, swoosh, (90, 220, 255), seed=7, drips=4)
    spray_paint(base, mask_of(base, lambda q: underground_tag(q, 1720, 860, 95)), WHITE, opacity=0.85, seed=9)


# ------------------------------------------------------------------------------------------- street furniture
def street_sign(name, word):
    W, H = 1024, 256
    GREEN = (18, 112, 70)
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([4, 4, W - 4, H - 4], radius=30, fill=GREEN)
    p.rounded_rectangle([18, 18, W - 18, H - 18], radius=20, outline=WHITE, width=8)
    fw, fs = F(170, "road"), F(110, "road")
    ww, ws = p.tlen(word, fw), p.tlen("ST", fs)
    x = (W - ww - 34 - ws) / 2
    by = H / 2 + 62
    p.text((x, by), word, fw, fill=WHITE, anchor="ls")
    p.text((x + ww + 34, by), "ST", fs, fill=WHITE, anchor="ls")
    save(im, name)


def bus_stop():
    W, H = 512, 1024
    im, p = canvas(W, H, INK)
    p.rounded_rectangle([6, 6, W - 6, H - 6], radius=36, fill=CREAM)
    # top band: a cute bus
    p.rounded_rectangle([24, 24, W - 24, 300], radius=24, fill=RED)
    bx, by = W / 2, 165
    p.rounded_rectangle([bx - 175, by - 85, bx + 175, by + 70], radius=34, fill=SUN, outline=INK, width=7)
    for i in range(4):
        p.rounded_rectangle([bx - 150 + i * 72, by - 62, bx - 92 + i * 72, by - 10], radius=8, fill=(150, 210, 240), outline=INK, width=4)
    p.rounded_rectangle([bx + 138, by - 62, bx + 165, by + 40], radius=6, fill=(150, 210, 240), outline=INK, width=4)
    p.line([(bx - 175, by + 15), (bx + 175, by + 15)], fill=INK, width=5)
    for x in (bx - 105, bx + 95):
        p.ellipse([x - 34, by + 38, x + 34, by + 106], fill=INK)
        p.ellipse([x - 14, by + 58, x + 14, by + 86], fill=(190, 190, 200))
    p.ellipse([bx - 172, by + 22, bx - 142, by + 48], fill=(255, 250, 200), outline=INK, width=3)
    # BUS STOP
    ctext(p, W / 2, 400, "BUS", F(150, "black"), INK)
    ctext(p, W / 2, 560, "STOP", fit(p, "STOP", "black", 150, 430), INK)
    # route 6
    p.line([(40, 640), (W - 40, 640)], fill=INK, width=5)
    ctext(p, 175, 720, "ROUTE", F(66, "black"), NAVY)
    p.ellipse([320, 650, 460, 790], fill=NAVY, outline=INK, width=6)
    ctext(p, 390, 720, "6", F(100, "black"), WHITE)
    # night owl band
    p.rounded_rectangle([24, 815, W - 24, H - 24], radius=24, fill=NAVY)
    ox, oy = 110, 905
    for sg in (-1, 1):
        p.polygon([(ox + sg * 52, oy - 30), (ox + sg * 58, oy - 88), (ox + sg * 14, oy - 50)], fill=(150, 110, 80), outline=INK, width=4)
    p.ellipse([ox - 62, oy - 62, ox + 62, oy + 70], fill=(150, 110, 80), outline=INK, width=5)
    for sg in (-1, 1):
        p.ellipse([ox + sg * 27 - 26, oy - 34, ox + sg * 27 + 26, oy + 18], fill=SUN, outline=INK, width=4)
        p.ellipse([ox + sg * 27 - 10, oy - 18, ox + sg * 27 + 10, oy + 2], fill=INK)
    p.polygon([(ox - 10, oy + 16), (ox + 10, oy + 16), (ox, oy + 34)], fill=(255, 160, 60), outline=INK, width=3)
    ctext(p, 320, 885, "Night Owl", fit(p, "Night Owl", "black", 64, 290), SUN)
    ctext(p, 320, 950, "1 AM - 5 AM", F(40, "bold"), CREAM)
    save(im, "T_BusStop")


# ------------------------------------------------------------------------------------------------ lit windows
WIN_W, WIN_H = 512, 1024
FRAME = (58, 54, 66)


def window(name, interior, front=None, curtains=None):
    """A double-hung window: interior picture, then curtains/blinds, then the dark frame and muntins on top."""
    W, H = WIN_W, WIN_H
    im, p = canvas(W, H, FRAME)
    inside, q = canvas(W, H, (0, 0, 0))
    interior(inside, q)
    if curtains:
        curtains(inside, Pen(inside))
    if front:
        front(inside, Pen(inside))
    m = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(m)
    for (x0, y0, x1, y1) in ((40, 40, 472, 484), (40, 534, 472, 948)):
        md.rectangle([x0 * K, y0 * K, x1 * K, y1 * K], fill=255)
    im.paste(inside, (0, 0), m)
    # frame details
    p.rectangle([0, 0, W, H], outline=INK, width=8)
    p.rectangle([34, 34, W - 34, 954], outline=INK, width=5)
    for (y0, y1) in ((40, 484), (534, 948)):   # sash frames + centre muntin
        p.rectangle([40, y0, W - 40, y1], outline=(84, 78, 92), width=10)
        p.rectangle([W / 2 - 7, y0, W / 2 + 7, y1], fill=(84, 78, 92), outline=INK, width=2)
    p.rectangle([30, 484, W - 30, 534], fill=(84, 78, 92), outline=INK, width=4)
    p.rectangle([0, 952, W, H], fill=(120, 116, 124), outline=INK, width=6)   # stone sill
    p.rectangle([0, 952, W, 966], fill=(150, 146, 152))
    for (x0, y0) in ((60, 70), (60, 560)):   # glass glints
        p.line([(x0 + 20, y0 + 120), (x0 + 120, y0 + 20)], fill=(255, 255, 255, 90), width=10)
    save(im, name)


def warm(inside, q):
    inside.alpha_composite(rgrad(WIN_W, WIN_H, (255, 224, 150), (226, 126, 64)))
    q.rectangle([0, 760, WIN_W, WIN_H], fill=(190, 104, 60))   # far wall / sill shadow


def curtains_tied(inside, q, col=(226, 92, 110)):
    for sg, x in ((1, 40), (-1, 472)):
        pts = [(x, 30), (x + sg * 150, 30), (x + sg * 120, 300), (x + sg * 60, 460), (x + sg * 95, 948), (x, 948)]
        q.polygon(pts, fill=col, outline=INK, width=4)
        for k in (1, 2):
            q.line([(x + sg * 40 * k, 40), (x + sg * 30 * k, 450), (x + sg * 34 * k, 940)], fill=darken(col, 0.22), width=5)
        q.ellipse([x + sg * 60 - 18, 440, x + sg * 60 + 18, 480], fill=SUN, outline=INK, width=3)
    q.rectangle([30, 26, 482, 46], fill=(120, 80, 50))


def win_cat():
    def front(im, p):
        CAT = (34, 28, 40)
        cx, cy = 300, 870
        p.ellipse([cx - 80, cy - 100, cx + 80, cy + 80], fill=CAT)                    # body
        p.ellipse([cx - 60, cy - 200, cx + 60, cy - 85], fill=CAT)                   # head
        for sg in (-1, 1):
            p.polygon([(cx + sg * 55, cy - 160), (cx + sg * 58, cy - 240), (cx + sg * 18, cy - 190)], fill=CAT)
        p.line([(cx - 60, cy + 62), (cx - 130, cy + 66), (cx - 150, cy + 20)], fill=CAT, width=24, joint="curve")
        p.ellipse([cx - 164, cy + 2, cx - 136, cy + 30], fill=CAT)
    window("T_WindowLit1", warm, front=front, curtains=curtains_tied)


def win_tv():
    def interior(inside, q):
        inside.alpha_composite(rgrad(WIN_W, WIN_H, (190, 220, 255), (40, 60, 150)))
        for y in range(40, 960, 46):   # flicker bands
            q.rectangle([0, y, WIN_W, y + 14], fill=(170, 205, 255, 70))
        q.polygon([(180, 40), (472, 40), (472, 420), (300, 300)], fill=(225, 240, 255, 110))   # the TV's light on the ceiling

    def front(im, p):
        SIL = (24, 26, 50)
        p.rounded_rectangle([90, 760, 420, 952], radius=40, fill=SIL)          # armchair back
        p.rounded_rectangle([60, 800, 130, 952], radius=30, fill=SIL)
        p.rounded_rectangle([380, 800, 450, 952], radius=30, fill=SIL)
        p.ellipse([200, 660, 300, 780], fill=SIL)                              # a head watching
    window("T_WindowLit2", interior, front=front)


def win_person():
    def curtains(inside, q):
        sheer = Image.new("RGBA", inside.size, (255, 246, 226, 60))
        inside.alpha_composite(sheer)
        for x in range(60, 480, 54):
            q.line([(x, 40), (x + 6, 948)], fill=(255, 250, 236, 60), width=8)

    def interior(inside, q):
        warm(inside, q)
        sil, s = canvas(WIN_W, WIN_H)
        s.ellipse([180, 330, 300, 470], fill=(46, 26, 26, 255))                # head
        s.rectangle([222, 450, 258, 500], fill=(46, 26, 26, 255))              # neck
        s.rounded_rectangle([120, 485, 360, 1000], radius=80, fill=(46, 26, 26, 255))   # shoulders
        inside.alpha_composite(sil.filter(ImageFilter.GaussianBlur(3 * K)))
    window("T_WindowLit3", interior, curtains=curtains)


def win_blinds():
    def curtains(inside, q):
        for y in range(40, 660, 26):
            q.rectangle([40, y, 472, y + 20], fill=(236, 214, 160), outline=(170, 140, 90), width=2)
        q.rectangle([40, 650, 472, 672], fill=(200, 176, 120), outline=INK, width=3)
        q.line([(420, 672), (420, 820)], fill=(120, 100, 70), width=4)
        q.ellipse([412, 815, 428, 840], fill=(120, 100, 70))

    def front(im, p):
        PL = (40, 60, 40)
        p.polygon([(120, 948), (110, 870), (220, 870), (210, 948)], fill=(150, 80, 50), outline=INK, width=4)
        for (dx, dy, r) in ((-40, -60, 40), (20, -100, 48), (70, -50, 38), (0, -40, 36)):
            p.ellipse([165 + dx - r, 870 + dy - r, 165 + dx + r, 870 + dy + r], fill=PL)
    window("T_WindowLit4", warm, front=front, curtains=curtains)


# --------------------------------------------------------------------------------------------- shop windows
def tv_set(im, p, x, y, w, h, kind, rng, wood=(140, 92, 56), antenna=False, tag=True):
    """An old TV on the shelf; the screen shows Chet or the Channel 6 logo."""
    p.rounded_rectangle([x, y, x + w, y + h], radius=h * 0.14, fill=wood, outline=INK, width=6)
    sw, sh = w * 0.7, h * 0.76
    sx, sy = x + w * 0.06, y + h * 0.12
    scr, q = canvas(int(sw), int(sh), (120, 170, 235))
    scr.alpha_composite(rgrad(int(sw), int(sh), (190, 226, 255), (60, 110, 200)))
    if kind == "chet":
        chet(q, sw / 2, sh * 0.48, sh * 0.24)
    else:
        logo6(q, sw / 2, sh * 0.56, sh * 0.3, tv=False)
    for yy in range(0, int(sh), 4):
        q.line([(0, yy), (sw, yy)], fill=(0, 0, 40, 40), width=1)
    paste(im, scr, sx, sy, rr_mask(int(sw), int(sh), sh * 0.16))
    p.rounded_rectangle([sx, sy, sx + int(sw), sy + int(sh)], radius=sh * 0.16, outline=INK, width=5)
    kx = x + w * 0.88
    for k in range(2):
        r = h * 0.07
        p.ellipse([kx - r, y + h * (0.3 + k * 0.28) - r, kx + r, y + h * (0.3 + k * 0.28) + r], fill=(220, 200, 160), outline=INK, width=3)
    p.rectangle([x + w * 0.8, y + h * 0.72, x + w * 0.96, y + h * 0.78], fill=INK)
    if antenna and rng.random() < 0.6:
        p.line([(x + w / 2, y), (x + w / 2 - w * 0.3, y - h * 0.4)], fill=INK, width=5)
        p.line([(x + w / 2, y), (x + w / 2 + w * 0.25, y - h * 0.45)], fill=INK, width=5)
    price = rng.choice(["$40", "$25", "$15", "$60", "$30"])
    if not tag:
        return
    tx, ty = x + w * 0.62, y + h + 8
    p.line([(tx, y + h - 10), (tx + 10, ty)], fill=(220, 220, 220), width=2)
    p.rectangle([tx, ty, tx + 70, ty + 36], fill=CREAM, outline=INK, width=3)
    ctext(p, tx + 35, ty + 19, price, F(24, "black"), RED)


def shop_tvs():
    W, H = 2048, 1024
    im, p = canvas(W, H, (34, 28, 40))
    im.alpha_composite(vgrad(W, H, (52, 40, 56), (22, 18, 28)))
    rng = random.Random(6)
    woods = [(140, 92, 56), (110, 76, 50), (170, 170, 176), (96, 100, 110), (180, 120, 70)]
    shelves = (360, 700, 990)
    for sy in shelves:
        p.rectangle([0, sy, W, sy + 26], fill=(120, 80, 50), outline=INK, width=4)
    rows = [(360, 150, 220), (700, 190, 250), (990, 210, 300)]
    for r, (sy, hgt, wid) in enumerate(rows):
        sets = []
        while True:   # as many as fit, then spread out evenly
            w = wid * rng.uniform(0.85, 1.1)
            if sum(s[0] for s in sets) + w + 50 * (len(sets) + 2) > W - 60:
                break
            sets.append((w, hgt * rng.uniform(0.9, 1.05)))
        gap = (W - 60 - sum(s[0] for s in sets)) / (len(sets) + 1)
        x = 30 + gap
        for i, (w, h) in enumerate(sets):
            tv_set(im, p, x, sy - h, w, h, "chet" if (i + r) % 2 == 0 else "logo", rng, wood=rng.choice(woods), antenna=(r == 0), tag=(r < 2))
            x += w + gap
    # the glass: gold lettering, reflections, dark frame
    gold = (236, 196, 90)
    ctext(p, W / 2, 70, "TV  \u00b7  RADIO  \u00b7  REPAIRS", F(60, "black"), gold, stroke_width=4, stroke_fill=INK)
    refl, rq = canvas(W, H)
    for x in (300, 420, 1300, 1380):
        rq.polygon([(x, 0), (x + 90, 0), (x - 300, H), (x - 390, H)], fill=(255, 255, 255, 26))
    im.alpha_composite(refl)
    p.rectangle([0, 0, W, H], outline=(24, 22, 30), width=26)
    p.rectangle([0, 0, W, H], outline=INK, width=8)
    save(im, "T_ShopTVs")


def diner_window():
    W, H = 2048, 1024
    im, p = canvas(W, H, (255, 232, 180))
    im.alpha_composite(vgrad(W, H, (255, 238, 196), (250, 210, 150)))
    # back wall: menu board, clock at 3:00, coffee machine, teal wainscot
    p.rectangle([0, 420, W, 640], fill=(96, 180, 170))
    p.line([(0, 420), (W, 420)], fill=INK, width=6)
    p.rounded_rectangle([745, 50, 1300, 250], radius=20, fill=(46, 46, 56), outline=INK, width=6)
    for i, (t, pr) in enumerate((("PIE", "99\u00a2"), ("COFFEE", "25\u00a2"), ("EGGS", "$1"))):
        p.text((785, 106 + i * 56), t, F(42, "black"), fill=CREAM, anchor="ls")
        p.text((1260 - p.tlen(pr, F(42, "black")), 106 + i * 56), pr, F(42, "black"), fill=SUN, anchor="ls")
    ccx, ccy = 190, 230
    p.ellipse([ccx - 80, ccy - 80, ccx + 80, ccy + 80], fill=CREAM, outline=INK, width=8)
    p.line([(ccx, ccy), (ccx, ccy - 58)], fill=INK, width=8)
    p.line([(ccx, ccy), (ccx + 46, ccy)], fill=INK, width=8)
    p.rounded_rectangle([1780, 220, 1940, 420], radius=14, fill=(190, 196, 206), outline=INK, width=6)
    p.rectangle([1810, 260, 1910, 320], fill=(60, 60, 70))
    # pendant lamps
    for x in (420, 1620):
        p.line([(x, 0), (x, 70)], fill=INK, width=5)
        p.polygon([(x - 70, 130), (x - 30, 70), (x + 30, 70), (x + 70, 130)], fill=RED, outline=INK, width=5)
        p.ellipse([x - 40, 118, x + 40, 148], fill=(255, 250, 220))
    # the waitress behind the counter, with a coffee pot
    WS = (70, 40, 52)
    wx = 1100
    p.ellipse([wx - 60, 262, wx + 60, 330], fill=WS)                  # beehive
    p.ellipse([wx - 50, 300, wx + 50, 410], fill=WS)                  # head
    p.rounded_rectangle([wx - 95, 400, wx + 95, 720], radius=60, fill=WS)
    p.line([(wx + 80, 470), (wx + 170, 540)], fill=WS, width=34)
    p.polygon([(wx + 150, 520), (wx + 230, 520), (wx + 245, 610), (wx + 135, 610)], fill=WS)
    p.arc([wx + 120, 530, wx + 170, 590], 90, 270, fill=WS, width=12)
    # the counter, pie case, stools
    p.rectangle([0, 600, W, 640], fill=(220, 220, 228), outline=INK, width=5)
    p.rectangle([0, 640, W, 790], fill=(214, 70, 76), outline=INK, width=5)
    for x in range(40, W, 140):
        p.line([(x, 650), (x, 780)], fill=(180, 50, 60), width=6)
    p.chord([360, 480, 620, 720], 180, 360, fill=(220, 240, 250), outline=INK, width=5)
    for x in (440, 540):
        p.chord([x - 50, 560, x + 50, 620], 180, 360, fill=(230, 150, 80), outline=INK, width=3)
    for x in range(160, W, 240):
        p.rectangle([x - 8, 840, x + 8, 960], fill=(190, 196, 206), outline=INK, width=3)
        p.ellipse([x - 60, 810, x + 60, 860], fill=(220, 60, 70), outline=INK, width=5)
    # checker floor
    for i in range(0, W, 64):
        for j, y in enumerate(range(960, H, 32)):
            if (i // 64 + j) % 2 == 0:
                p.rectangle([i, y, i + 64, y + 32], fill=(40, 40, 50))
    # booths in front: red seat backs with a table between
    for bx in (60, 1460):
        for sx in (bx, bx + 420):
            p.rounded_rectangle([sx, 690, sx + 110, H + 40], radius=40, fill=(200, 50, 60), outline=INK, width=6)
            p.line([(sx + 55, 710), (sx + 55, H)], fill=(160, 36, 48), width=6)
        p.rectangle([bx + 110, 820, bx + 420, 850], fill=(240, 240, 240), outline=INK, width=5)
        p.rectangle([bx + 250, 850, bx + 280, H], fill=(190, 196, 206), outline=INK, width=3)
        p.rounded_rectangle([bx + 150, 760, bx + 180, 820], radius=8, fill=RED, outline=INK, width=3)    # ketchup
        p.rounded_rectangle([bx + 200, 780, bx + 250, 820], radius=6, fill=(220, 220, 228), outline=INK, width=3)   # napkins
        p.chord([bx + 300, 790, bx + 380, 850], 180, 360, fill=CREAM, outline=INK, width=3)   # a coffee cup
    # glass reflections and chrome mullions
    refl, rq = canvas(W, H)
    for x in (380, 470, 1200, 1290, 1900):
        rq.polygon([(x, 0), (x + 70, 0), (x - 320, H), (x - 390, H)], fill=(255, 255, 255, 34))
    im.alpha_composite(refl)
    for x in (W / 3, 2 * W / 3):
        p.rectangle([x - 14, 0, x + 14, H], fill=(170, 176, 190), outline=INK, width=5)
    p.rectangle([0, 0, W, H], outline=(170, 176, 190), width=22)
    p.rectangle([0, 0, W, H], outline=INK, width=8)
    save(im, "T_DinerWindow")


# ----------------------------------------------------------------------------------------------------------- run
JOBS = {
    "channel6": sign_channel6, "diner": sign_diner, "pawn": sign_pawn, "laundro": sign_laundro, "hotel": sign_hotel,
    "bar": sign_bar, "trust": poster_trust, "unitycity": poster_unity_city, "headline": headline, "setsign": set_sign,
    "streets": lambda: (street_sign("T_StreetMain", "MAIN"), street_sign("T_StreetElm", "ELM")), "busstop": bus_stop,
    "windows": lambda: (win_cat(), win_tv(), win_person(), win_blinds()), "shoptvs": shop_tvs, "dinerwindow": diner_window,
    "brick": lambda: (save(brick(1024, 1024, seed=1), "T_Brick"), save(brick(1024, 1024, seed=2, dark=True), "T_BrickDark")),
    "graffiti": lambda: (graffiti("Graffiti1", graffiti1), graffiti("Graffiti2", graffiti2)),
}

if __name__ == "__main__":
    import sys
    for name in sys.argv[1:] or JOBS:   # e.g. `python Tools/make_street_art.py diner windows` redoes just those
        JOBS[name]()
    print("street art done")
