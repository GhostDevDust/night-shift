"""Draws the hand-drawn level maps (Dec 27): a page torn out of the janitor's notebook with the level sketched on it in
ballpoint, wobbly lines that overshoot the corners, scribbled labels, a coffee ring. Reads the real walls from
Data/maps/<Level>.layout.json (Tools/dump_layout.py, run by Tools/maps.ps1) and writes:

    Art/maps/<Level>.png       the corner card (480 px wide)
    Art/maps/<Level>_big.png   held up big with M (1400 px wide)
    Data/maps/<Level>.json     the world rectangle the page covers (x0, y0 = the image's top-left; Y runs down the page,
                               the way it does on the ground: facing +X, +Y is to your right)
    Art/maps/x.png, you.png, tick.png   the red X, the yellow circle, the pencil tick for which way you face

    python Tools/make_maps.py [Lvl_Plant Lvl_Bank ...]
"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "Data", "maps")
ART = os.path.join(ROOT, "Art", "maps")
os.makedirs(ART, exist_ok=True)

FONTS = ["C:/Windows/Fonts/IndieFlower.ttf", "C:/Windows/Fonts/Inkfree.ttf", "C:/Windows/Fonts/segoepr.ttf"]
FONT = next((f for f in FONTS if os.path.exists(f)), None)
INK = (32, 42, 96)           # ballpoint
PENCIL = (92, 92, 100)
RED = (196, 34, 40)
PAPER = (246, 239, 219)
SS = 2                       # supersampling (drawn at 2x the big page, then scaled down)
BIG_W, SMALL_W = 1400, 480

# --------------------------------------------------------------------------------------------- the levels
# x0..x1, y0..y1: the world the page covers (cm). Labels: (text, x, y, size, ink, angle). Things in `skip` folders
# aren't drawn; `blocks` folders are drawn as hatched solid blocks (buildings).
LEVELS = {
    "Lvl_Plant": {
        "rect": (-3000, 4750, -2050, 2650),
        "title": "HAPPY ACRES  (nights)", "title_at": (-1450, -1350),
        "skip": ["Lamps", "Signs", "Dressing/Seams", "Pipes", "Plant/Pipes", "Refinery/Signs", "Refinery/Lamps", "FlavorLab/Labels",
                 "FlavorLab/Lights", "Dressing/Signs", "Floor", "Refinery/Steam"],
        "blocks": [],
        "legend_at": (-1450, 1500),
        # the machines (built at runtime, so not in the layout): the pens, the grinder, the mixer, the filling line
        "sketch": [("pens", 300, 2400, -1610, -350, 3, 14), ("box", 3080, 3420, -920, -580, 9), ("circle", 3300, 250, 170),
                   ("box", 1500, 4380, 750, 810, 0),
                   # the refinery's nine steps, the lab's machines
                   ("m", -500, 960, 200, "1"), ("m", -980, 960, 120, ""), ("m", -1330, 930, 160, "2"), ("m", -1980, 930, 220, "3"),
                   ("m", -2350, 640, 200, "4"), ("m", -2050, 230, 260, "5"), ("m", -1760, 560, 180, ""), ("m", -1850, -300, 160, "6"),
                   ("m", -2150, -320, 160, ""), ("m", -1400, -310, 200, "7"), ("m", -760, -330, 180, "8"), ("m", -460, -420, 110, ""),
                   ("m", -560, -100, 200, "9"),
                   ("m", 3700, 1980, 240, ""), ("m", 3400, 1720, 140, ""), ("m", 2780, 2210, 170, ""), ("m", 3050, 1870, 220, ""),
                   ("m", 4150, 2250, 220, "")],
        "labels": [
            ("my closet", 800, 1990, 28, INK, -4), ("restroom", 1850, 2000, 24, INK, 3),
            ("COWS", 1350, -1180, 40, INK, -2), ("(the claw goes over)", 1350, -1450, 18, PENCIL, 0),
            ("GRINDER", 3250, -1150, 28, RED, 6), ("mixer + vats", 3300, 520, 22, INK, -3),
            ("filling line  -->", 2350, 1000, 22, PENCIL, 0), ("the boss walks here", 1900, 130, 20, PENCIL, -2), ("aisle", 1350, -200, 18, PENCIL, 0),
            ("seed oil", -1450, 150, 30, INK, -5), ("refinery", -1450, 380, 30, INK, -5),
            ("FLAVOR LAB", 3350, 2300, 26, INK, 2), ("#9 ??", 4150, 2420, 22, RED, -8),
            ("shipping", 4620, 300, 20, PENCIL, -90),
            ("freight lift", 1200, 2010, 20, INK, 0), ("(B down, 2 up)", 1200, 2120, 16, PENCIL, 0),
        ],
    },
    # the plant's other floors (Dec 30): same layout dump, drawn from what's on that floor (floor_z)
    "Lvl_Plant_B": {
        "layout": "Lvl_Plant", "floor_z": -1500,
        "rect": (300, 3500, -1600, 1950),
        "title": "SUB-LEVEL B  (containment)", "title_at": (2500, 800),
        "skip": ["Lamps", "Signs", "Floors/Signs", "Floors/Lights", "Floors/B/Lights", "Floors/Clues", "Floors/Mess", "Lighting"],
        "blocks": [],
        "sketch": [("circle", 1080, -520, 75)],
        "labels": [
            ("lift", 1200, 1640, 26, INK, -3), ("decon", 1200, 640, 20, PENCIL, 0),
            ("GALLERY", 1600, 190, 30, INK, -2), ("(window over the pit)", 1600, 60, 16, PENCIL, 0),
            ("ARENA 1", 1500, -900, 46, RED, -4), ("the pit: 4 m down", 1500, -1150, 18, PENCIL, 0),
            ("stairs", 560, -560, 18, PENCIL, -90), ("drain", 1080, -380, 16, PENCIL, 0),
            ("H-7 !!", 3080, -740, 30, RED, 6), ("gate", 2650, -1050, 16, PENCIL, 0),
            ("trial log", 2300, 300, 16, PENCIL, 0),
        ],
    },
    "Lvl_Plant_2": {
        "layout": "Lvl_Plant", "floor_z": 1080,
        "rect": (0, 2600, 1150, 3550),
        "title": "LEVEL 2  (admin)", "title_at": (1300, 1250),
        "skip": ["Lamps", "Signs", "Floors/Signs", "Floors/Lights", "Floors/2/Lights", "Floors/2/SignalImaging/Lights",
                 "Floors/Clues", "Floors/Mess", "Lighting"],
        "blocks": [],
        "labels": [
            ("lift", 1200, 1640, 24, INK, -3), ("HATCH", 560, 1600, 30, RED, -3), ("Personnel", 1900, 1600, 24, INK, 2),
            ("corridor", 700, 2390, 18, PENCIL, 0), ("custodial", 290, 2730, 18, INK, -4), ("(my keys)", 290, 2820, 14, PENCIL, -4),
            ("IMAGING", 820, 2760, 24, INK, 2), ("camera?!", 950, 2520, 16, RED, -6),
            ("SIGNAL", 1800, 3150, 28, INK, -2), ("STAFF ONLY", 2100, 2680, 18, RED, 0), ("duct", 720, 3170, 14, PENCIL, 0),
        ],
    },
    "Lvl_Bank": {
        "rect": (-250, 5050, -350, 2700),
        "title": "UNITY SAVINGS & LOAN",
        "skip": ["Lighting"],
        "blocks": [],
        "labels": [
            ("closet", 350, 300, 26, INK, -3), ("(start)", 350, 480, 20, PENCIL, -3),
            ("LOBBY", 1900, 300, 44, INK, -2), ("public - mop away", 1900, 560, 20, PENCIL, -2),
            ("STAFF ONLY!", 1900, 1220, 26, RED, 0), ("guards", 2350, 1400, 20, RED, 0),
            ("security", 1020, 1800, 24, INK, 4), ("VAULT", 1675, 1950, 30, INK, -3), ("supply", 2175, 1750, 22, INK, 0),
            ("the CHAIRMAN", 2830, 1850, 26, RED, -4), ("ducts", 520, 1440, 18, PENCIL, 0),
            ("counting rm", 3600, 1950, 24, INK, 3), ("break rm", 4400, 1950, 24, INK, -3),
            ("loading dock", 4000, 400, 28, INK, -2), ("drain!", 4500, 760, 22, PENCIL, 0),
        ],
    },
    "Lvl_Street": {
        "rect": (-1600, 10100, -1700, 5500),
        "title": "MAIN ST.  3 AM", "title_at": (1400, 4000),
        "skip": ["Facades", "Lighting", "Signs", "Sewer", "Shell"],
        "blocks": ["Buildings"],
        "labels": [
            ("MAIN STREET", 2600, 0, 40, INK, 0), ("Elm", 4900, 1900, 30, INK, -90),
            ("Channel 6", 1900, 1500, 26, INK, -3), ("diner", 6700, 1500, 24, INK, 3), ("alley", 7350, 2600, 22, PENCIL, -90),
            ("CLOSED SET", 7700, 4100, 30, RED, -3), ("newsstand", 6300, 820, 18, PENCIL, 0),
            ("pawn: TVs", 6300, -780, 20, INK, 2), ("manhole", 300, -880, 18, PENCIL, 0), ("bus stop", 1250, -880, 18, PENCIL, 0),
        ],
    },
}


# --------------------------------------------------------------------------------------------- pen
class Page:
    def __init__(self, name, cfg, rng):
        self.name, self.cfg, self.rng = name, cfg, rng
        x0, x1, y0, y1 = cfg["rect"]
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.W = BIG_W * SS
        self.H = int(round(self.W * (y1 - y0) / (x1 - x0)))
        self.k = self.W / (x1 - x0)          # px per cm
        self.img = Image.new("RGBA", (self.W, self.H), PAPER + (255,))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def px(self, x, y):
        return ((x - self.x0) * self.k, (y - self.y0) * self.k)

    def wobble_line(self, a, b, width=3.0, col=INK, over=True, alpha=230, wob=1.0):
        """A hand-drawn stroke from a to b (pixels): bends a little, overshoots the ends."""
        r = self.rng
        ax, ay = a
        bx, by = b
        L = math.hypot(bx - ax, by - ay)
        if L < 1:
            return
        ux, uy = (bx - ax) / L, (by - ay) / L
        nx, ny = -uy, ux
        if over:
            e0, e1 = r.uniform(-2, 9) * SS, r.uniform(-2, 9) * SS
            ax, ay = ax - ux * e0, ay - uy * e0
            bx, by = bx + ux * e1, by + uy * e1
            L += e0 + e1
        n = max(3, int(L / (14 * SS)))
        amp = min(2.4 * SS, 0.006 * L + 0.6 * SS) * wob
        p1, p2, f2 = r.uniform(0, 6.28), r.uniform(0, 6.28), r.uniform(2.0, 4.0)
        tilt = r.uniform(-1, 1) * min(3 * SS, 0.01 * L) * wob
        pts = []
        for i in range(n + 1):
            t = i / n
            off = amp * (0.7 * math.sin(math.pi * t + p1) * math.sin(math.pi * t) + 0.35 * math.sin(2 * math.pi * f2 * t + p2)) + tilt * (t - 0.5)
            pts.append((ax + (bx - ax) * t + nx * off, ay + (by - ay) * t + ny * off))
        w = max(1, int(round(width * SS * r.uniform(0.85, 1.12))))
        self.d.line(pts, fill=col + (alpha,), width=w, joint="curve")
        # ballpoint skips: now and then a second, fainter pass beside the first
        if r.random() < 0.35:
            sh = r.uniform(0.6, 1.4) * SS
            self.d.line([(x + nx * sh, y + ny * sh) for (x, y) in pts], fill=col + (int(alpha * 0.35),), width=max(1, w - SS), joint="curve")

    def wline(self, x0, y0, x1, y1, **kw):
        self.wobble_line(self.px(x0, y0), self.px(x1, y1), **kw)

    def rect(self, x0, y0, x1, y1, width=2.0, col=INK, alpha=200, hatch=0, hatch_col=None):
        a, b = self.px(x0, y0), self.px(x1, y1)
        if hatch:
            self.hatch(a[0], a[1], b[0], b[1], hatch * SS, hatch_col or col)
        for (p, q) in (((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])), ((a[0], b[1]), (a[0], a[1]))):
            self.wobble_line(p, q, width=width, col=col, alpha=alpha, wob=0.7)

    def hatch(self, x0, y0, x1, y1, step, col, alpha=70):
        """Quick diagonal pencil hatching inside a box (pixels)."""
        r = self.rng
        k = x0 + y0
        while k < x1 + y1:
            sx, ex = max(x0, k - y1), min(x1, k - y0)
            if ex - sx > 2:
                j = r.uniform(-0.25, 0.25) * step
                self.d.line([(sx + j, k - sx), (ex + j, k - ex)], fill=col + (alpha,), width=max(1, SS))
            k += step * r.uniform(0.85, 1.15)

    def dashed(self, x0, y0, x1, y1, col=PENCIL, width=1.6, dash=10, gap=7):
        a, b = self.px(x0, y0), self.px(x1, y1)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1:
            return
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        t = 0.0
        while t < L:
            e = min(L, t + dash * SS)
            self.wobble_line((a[0] + ux * t, a[1] + uy * t), (a[0] + ux * e, a[1] + uy * e), width=width, col=col, over=False, alpha=190, wob=0.3)
            t = e + gap * SS

    def text(self, s, x, y, size, col=INK, angle=0.0, alpha=235, world=True):
        if not FONT:
            return
        f = ImageFont.truetype(FONT, int(size * SS * 1.25))
        box = self.d.textbbox((0, 0), s, font=f)
        tw, th = box[2] - box[0] + 8 * SS, box[3] - box[1] + 12 * SS
        tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((4 * SS - box[0], 6 * SS - box[1]), s, font=f, fill=col + (alpha,))
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
        cx, cy = self.px(x, y) if world else (x, y)
        self.img.alpha_composite(tile, (int(cx - tile.width / 2), int(cy - tile.height / 2)))


# --------------------------------------------------------------------------------------------- the drawing
def classify(cfg, solids):
    """Walls (tall and thin), things (counters, machines, cars) and blocks (buildings), de-duplicated. Only what's on
    the page's floor (floor_z: the plant's other floors are stacked over and under it)."""
    walls, things, blocks, seen = [], [], [], set()
    fz = cfg.get("floor_z", 0)
    # (walls are built in two heights with the same footprint: keep the tallest piece of each)
    for s in sorted(solids, key=lambda s: -(s["z1"] - min(max(s["z0"], fz - 50), fz + 230))):
        f = s["folder"]
        if any(f == k or f.startswith(k + "/") for k in cfg["skip"]):
            continue
        dx, dy, dz = s["x1"] - s["x0"], s["y1"] - s["y0"], s["z1"] - s["z0"]
        if s["z1"] < fz - 100 or s["z0"] > fz + 230 or dz < 25:
            continue
        if s.get("machine"):
            # (some actors' bounds run back to the world origin: a component left at 0,0. Those are drawn by hand: "sketch")
            if not (s["x0"] <= 1 and s["y0"] <= 1 and s["x1"] >= -1 and s["y1"] >= -1):
                things.append(s)
            continue
        key = tuple(int(round(v / 5.0)) for v in (s["x0"], s["x1"], s["y0"], s["y1"]))
        if key in seen:
            continue
        seen.add(key)
        if any(f == k or f.startswith(k + "/") for k in cfg["blocks"]):
            if dx * dy > 40000:
                blocks.append(s)
            continue
        if dz >= 170 and min(dx, dy) <= 60 and max(dx, dy) >= 40:
            walls.append(s)
        elif dx * dy >= 2200 and s["z1"] > fz + 45 and max(dx, dy) < 3000:
            things.append(s)
    return walls, things, blocks


def merge_walls(walls):
    """Wall pieces along the same line that touch become one stroke (the builders cut walls round doors and in two
    heights: one pen line per run)."""
    runs = {}
    for w in walls:
        dx, dy = w["x1"] - w["x0"], w["y1"] - w["y0"]
        if dx >= dy:
            key = ("h", int(round((w["y0"] + w["y1"]) / 2 / 10.0)))
            runs.setdefault(key, []).append((w["x0"], w["x1"]))
        else:
            key = ("v", int(round((w["x0"] + w["x1"]) / 2 / 10.0)))
            runs.setdefault(key, []).append((w["y0"], w["y1"]))
    out = []
    for (axis, c), spans in runs.items():
        spans.sort()
        cur = list(spans[0])
        for a, b in spans[1:]:
            if a <= cur[1] + 6:
                cur[1] = max(cur[1], b)
            else:
                out.append((axis, c * 10.0, cur[0], cur[1]))
                cur = [a, b]
        out.append((axis, c * 10.0, cur[0], cur[1]))
    return out


def paper(page):
    """Notebook paper: faint blue rules, a red margin, a few smudges, a coffee ring."""
    r = page.rng
    W, H, d = page.W, page.H, page.d
    step = 34 * SS
    for y in range(int(step * 2.6), H, step):
        d.line([(0, y), (W, y + r.uniform(-1, 1) * SS)], fill=(120, 160, 220, 70), width=SS)
    d.line([(58 * SS, 0), (58 * SS, H)], fill=(220, 90, 90, 90), width=SS)
    noise = (np.random.default_rng(r.randrange(1 << 30)).standard_normal((H // 4 + 1, W // 4 + 1)) * 6).clip(-14, 14)
    n = Image.fromarray((noise + 128).astype(np.uint8), "L").resize((W, H), Image.BILINEAR)
    grain = Image.merge("RGBA", (n, n, n, Image.new("L", (W, H), 22)))
    page.img = Image.blend(page.img, Image.alpha_composite(page.img, grain), 0.5)
    page.d = ImageDraw.Draw(page.img, "RGBA")
    # the coffee ring
    cx, cy, rad = W * r.uniform(0.78, 0.9), H * r.uniform(0.12, 0.3), min(W, H) * 0.09
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    for i in range(10):
        rr = rad * (1 + 0.012 * i)
        rd.ellipse([cx - rr, cy - rr * 0.97, cx + rr, cy + rr * 0.97], outline=(150, 100, 50, 26 - i * 2), width=int(3 * SS))
    rd.ellipse([cx - rad * 0.97, cy - rad * 0.94, cx + rad * 0.97, cy + rad * 0.94], fill=(170, 120, 60, 10))
    page.img.alpha_composite(ring.filter(ImageFilter.GaussianBlur(1.5 * SS)))
    page.d = ImageDraw.Draw(page.img, "RGBA")


def torn_edges(img, rng):
    """Cut the page out: a ragged top edge (torn off the pad), the other edges a little uneven, a soft brown age."""
    W, H = img.size
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    pts = []
    x = 0
    while x <= W:
        pts.append((x, rng.uniform(3, 15) * SS))
        x += rng.uniform(5, 13) * SS
    pts.append((W, rng.uniform(2, 6) * SS))
    pts += [(W - rng.uniform(0, 3) * SS, H - rng.uniform(0, 4) * SS), (rng.uniform(0, 3) * SS, H - rng.uniform(0, 3) * SS)]
    md.polygon(pts, fill=255)
    a = np.array(img).astype(np.float32)
    # age: darker toward the edges
    yy, xx = np.mgrid[0:H, 0:W]
    edge = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy)) / (0.06 * min(W, H))
    age = np.clip(1 - edge, 0, 1) ** 2 * 0.18
    a[..., 0] *= 1 - age * 0.6
    a[..., 1] *= 1 - age * 0.85
    a[..., 2] *= 1 - age * 1.2
    a[..., 3] = np.array(mask)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def draw_level(name):
    cfg = LEVELS[name]
    lay = json.load(open(os.path.join(DATA, cfg.get("layout", name) + ".layout.json")))
    rng = random.Random(hash(name) & 0xFFFF)
    page = Page(name, cfg, rng)
    paper(page)
    walls, things, blocks = classify(cfg, lay["solids"])
    # buildings: hatched blocks
    for b in blocks:
        page.rect(b["x0"], b["y0"], b["x1"], b["y1"], width=1.6, col=PENCIL, alpha=170, hatch=11)
    # furniture, machines, cars: light boxes
    for t in things:
        big = (t["x1"] - t["x0"]) * (t["y1"] - t["y0"]) > 60000
        page.rect(t["x0"], t["y0"], t["x1"], t["y1"], width=1.3 if not big else 1.7, col=PENCIL if not big else INK, alpha=150 if not big else 170,
                  hatch=9 if big else 0, hatch_col=PENCIL)
    # walls: one pen line down the middle of each run
    for (axis, c, a, b) in merge_walls(walls):
        if b - a < 30:
            continue
        if axis == "h":
            page.wline(a, c, b, c, width=3.4)
        else:
            page.wline(c, a, c, b, width=3.4)
    # the markers
    for m in lay["marks"]:
        x, y, k = m["x"], m["y"], m["kind"]
        if abs(m.get("z", 0) - cfg.get("floor_z", 0)) > 300:
            continue
        if k == "locker":
            yaw = math.radians(m["yaw"])
            fx, fy = math.cos(yaw), math.sin(yaw)
            hw = 48
            page.rect(x - hw, y - hw, x + hw, y + hw, width=1.6, col=INK, alpha=210)
            for i in (-1, 0, 1):
                ox, oy = -fy * i * 26, fx * i * 26
                page.wline(x + ox - fx * 30, y + oy - fy * 30, x + ox + fx * 30, y + oy + fy * 30, width=1.0, over=False, alpha=170)
        elif k == "grate":
            s = 55
            page.rect(x - s, y - s, x + s, y + s, width=1.5, col=INK, alpha=220)
            for i in (-1, 0, 1):
                page.wline(x - s, y + i * 25, x + s, y + i * 25, width=1.0, over=False, alpha=180)
                page.wline(x + i * 25, y - s, x + i * 25, y + s, width=1.0, over=False, alpha=180)
        elif k == "zone" and m.get("duct"):
            x0, x1, y0, y1 = x - m["ex"], x + m["ex"], y - m["ey"], y + m["ey"]
            for (a, b, c, d2) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
                page.dashed(a, b, c, d2)
        elif k == "door":
            # a little quarter-circle: the door's swing
            w = m.get("w", 110) * 0.8
            yaw = math.radians(m["yaw"])
            cx, cy = page.px(x - math.sin(yaw) * w / 2, y + math.cos(yaw) * w / 2)
            rr = w * page.k
            a0 = math.degrees(yaw) - 90
            page.d.arc([cx - rr, cy - rr, cx + rr, cy + rr], a0 - 90, a0, fill=PENCIL + (150,), width=SS)
        elif k == "curtain":
            page.text("~ ~", x, y, 20, PENCIL, 0)
    for sk in cfg.get("sketch", []):
        if sk[0] == "box":
            page.rect(sk[1], sk[3], sk[2], sk[4], width=2.0, col=INK, alpha=200, hatch=sk[5], hatch_col=PENCIL)
        elif sk[0] == "circle":
            x, y, r = sk[1], sk[2], sk[3]
            pts = []
            ph = rng.uniform(0, 6.28)
            for i in range(41):
                t = ph + i / 38 * 2 * math.pi
                rr = r * (1 + 0.04 * math.sin(3 * t))
                pts.append(page.px(x + rr * math.cos(t), y + rr * math.sin(t)))
            page.d.line(pts, fill=INK + (210,), width=2 * SS, joint="curve")
        elif sk[0] == "m":
            _, x, y, size, num = sk
            h = size / 2
            page.rect(x - h, y - h, x + h, y + h, width=1.7, col=INK, alpha=190, hatch=8, hatch_col=PENCIL)
            if num:
                page.text(num, x + h + 60, y - h - 40, 22, RED, 0)
        elif sk[0] == "pens":
            _, x0, x1, y0, y1, rows, cols = sk
            page.rect(x0, y0, x1, y1, width=2.2, col=INK, alpha=210)
            for r_ in range(1, rows):
                yy = y1 - (y1 - y0) * r_ / rows
                page.wline(x0, yy, x1, yy, width=1.4, alpha=170)
            for c_ in range(1, cols):
                xx = x0 + (x1 - x0) * c_ / cols
                for r_ in range(rows):
                    ya = y1 - (y1 - y0) * r_ / rows
                    page.wline(xx, ya, xx, ya - (y1 - y0) / rows * 0.55, width=1.0, over=False, alpha=140)
    for (s, x, y, size, col, ang) in cfg["labels"]:
        page.text(s, x, y, size, col, ang)
    if cfg.get("title_at"):
        page.text(cfg["title"], cfg["title_at"][0], cfg["title_at"][1], 40, INK, -3.0)
    else:
        page.text(cfg["title"], page.W * 0.5, 44 * SS, 34, INK, 0.0, world=False)
    # the legend, in pencil
    if any(m["kind"] == "locker" for m in lay["marks"]):
        if cfg.get("legend_at"):
            page.text("[|||] = locker: hide!", cfg["legend_at"][0], cfg["legend_at"][1], 20, PENCIL, -2)
        else:
            page.text("[|||] = locker: hide!", page.W - 150 * SS, page.H - 26 * SS, 18, PENCIL, 0, world=False)
    img = torn_edges(page.img, rng)
    big = img.resize((BIG_W, int(round(BIG_W * page.H / page.W))), Image.LANCZOS)
    small = img.resize((SMALL_W, int(round(SMALL_W * page.H / page.W))), Image.LANCZOS)
    big.save(os.path.join(ART, name + "_big.png"))
    small.save(os.path.join(ART, name + ".png"))
    x0, x1, y0, y1 = cfg["rect"]
    json.dump({"x0": x0, "x1": x1, "y0": y0, "y1": y1, "image": name + ".png"}, open(os.path.join(DATA, name + ".json"), "w"), indent=1)
    print("map", name, big.size, small.size, "walls", len(walls), "things", len(things), "blocks", len(blocks))


def sprites():
    rng = random.Random(27)
    S = 96 * 2
    # the red X: two quick marker strokes
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for (a, b) in (((40, 34), (154, 160)), ((156, 38), (36, 156))):
        for k in range(3):
            j = [(p + rng.uniform(-5, 5)) for p in (a[0], a[1], b[0], b[1])]
            d.line([(j[0], j[1]), ((j[0] + j[2]) / 2 + rng.uniform(-6, 6), (j[1] + j[3]) / 2 + rng.uniform(-6, 6)), (j[2], j[3])],
                   fill=RED + (235 if k == 0 else 120,), width=22 - k * 6, joint="curve")
    img.filter(ImageFilter.GaussianBlur(0.6)).resize((96, 96), Image.LANCZOS).save(os.path.join(ART, "x.png"))
    # the yellow circle: a highlighter ring gone round twice, a pale fill
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([52, 52, 140, 140], fill=(255, 214, 40, 120))
    for k in range(2):
        pts = []
        start = rng.uniform(0, 6.28)
        for i in range(60):
            t = start + i / 55 * 2 * math.pi
            r = 46 + 3 * math.sin(3 * t + k) + k * 3
            pts.append((96 + r * math.cos(t), 96 + r * math.sin(t)))
        d.line(pts, fill=(250, 196, 20, 245 if k == 0 else 160), width=14 - k * 4, joint="curve")
    d.ellipse([80, 80, 112, 112], fill=(60, 45, 10, 220))
    img.resize((96, 96), Image.LANCZOS).save(os.path.join(ART, "you.png"))
    # the tick: a pencil wedge pointing +X out of the circle
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(150, 96), (188, 96), (150, 80)], fill=(40, 34, 20, 230))
    d.polygon([(150, 96), (188, 96), (150, 112)], fill=(40, 34, 20, 230))
    d.line([(138, 96), (186, 96)], fill=(40, 34, 20, 255), width=8)
    img.resize((96, 96), Image.LANCZOS).save(os.path.join(ART, "tick.png"))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in LEVELS] or list(LEVELS)
    sprites()
    for n in names:
        if os.path.exists(os.path.join(DATA, LEVELS[n].get("layout", n) + ".layout.json")):
            draw_level(n)
        else:
            print("no layout for", n, "(run Tools/maps.ps1)")
