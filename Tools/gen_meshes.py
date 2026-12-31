"""Generates every Night Shift mesh into Art/meshes/*.glb with Tools/sdf.py.

  python gen_meshes.py            all meshes (in parallel)
  python gen_meshes.py SM_CowHead SM_Poop   just those

Unreal coords: X forward, Y right, Z up, cm. Pivots are the model origin and are relied on by the C++ (see each
builder's docstring). Then import with Tools/assets.ps1 meshes.
"""
import os
import sys
from multiprocessing import Pool

import numpy as np

from sdf import (Model, capsule, cut, cyl, ellipsoid, fbm, hexcol, inter, noise, rbox, shell, sphere, stripes, torus,
                 xform, _len)

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "meshes")

# palette
COW_W = "#fbf7ee"
COW_K = "#2b2626"
PINK = "#ffb1c1"
BLUSH = hexcol("#ff7f9a")
HOOF = "#4b3a35"
CREAM = "#f4e6c6"
MINT = "#9fd8c6"
TEAL = "#3f9c97"
TEAL_D = "#2f7473"
STEEL = "#a9b4bd"
STEEL_D = "#6c7882"
YEL = hexcol("#ffc935")
INK = hexcol("#2a2a30")
MEAT = "#ff8fa6"
LIME = "#8bea3c"
WOOD = "#c58a56"
WOOD_D = "#8f5d36"
NAVY = "#2e3c6e"
RED = "#e0413f"
SKIN = "#f6c6a0"


def hazard(base_hex=None, period=22.0, mix=(1, 0, 1), zband=None, mask=None):
    """Paint yellow/black diagonal stripes, optionally only inside a z band or a custom mask(p)."""
    def paint(p, c):
        s = stripes(p, period, mix)
        col = np.where(s[:, None], INK, YEL)
        m = np.ones(len(p), bool)
        if zband is not None:
            m &= (p[:, 2] > zband[0]) & (p[:, 2] < zband[1])
        if mask is not None:
            m &= mask(p)
        return np.where(m[:, None], col, c)
    return paint


def spots(seed, scale=34.0, thr=0.6):
    """Big soft-edged black patches (a soft step reads smoother than a hard per-vertex edge)."""
    k = hexcol(COW_K)

    def paint(p, c):
        n = fbm(p, scale, seed)
        w = np.clip((n - (thr - 0.025)) / 0.05, 0, 1)[:, None]
        return c * (1 - w) + k * w
    return paint


def blush(points, r=7.0, amt=0.75):
    pts = [np.asarray(q, float) for q in points]

    def paint(p, c):
        for q in pts:
            d = _len(p - q)
            w = np.clip(1 - d / r, 0, 1) ** 1.5 * amt
            c = c * (1 - w[:, None]) + BLUSH * w[:, None]
        return c
    return paint


def chain(*fs):
    def paint(p, c):
        for f in fs:
            c = f(p, c)
        return c
    return paint


def radial_rep(fn_at_angle0, count, axis_center=(0, 0)):
    """Repeat a primitive placed on the +X side around the Z axis (count copies)."""
    cx, cy = axis_center
    step = 2 * np.pi / count

    def f(p):
        x = p[:, 0] - cx
        y = p[:, 1] - cy
        a = np.arctan2(y, x)
        a = a - step * np.round(a / step)
        r = np.sqrt(x * x + y * y)
        q = np.stack([r * np.cos(a), r * np.sin(a), p[:, 2]], -1)
        return fn_at_angle0(q)
    return f


# ======================================================================= cow
def cow_body():
    """Pivot: floor under body centre. Faces +X. Sockets: legs (+-55,+-28,65), neck (80,0,115), tail (-88,0,118)."""
    m = Model("SM_CowBody")
    m.set_spots(lambda p: fbm(p, 30.0, 1.0))
    m.add(ellipsoid((0, 0, 99), (84, 45, 37)), COW_W, spots=True)
    m.add(sphere((-48, 0, 103), 39), COW_W, k=22, spots=True)        # rump
    m.add(sphere((46, 0, 104), 40), COW_W, k=22, spots=True)         # shoulders
    m.add(ellipsoid((74, 0, 112), (22, 26, 24)), COW_W, k=14, spots=True)   # neck base
    m.add(ellipsoid((0, 0, 82), (70, 42, 30)), COW_W, k=16, spots=True)     # round belly
    for sx in (-55, 55):                                           # thigh/shoulder bulges over the leg sockets
        for sy in (-28, 28):
            m.add(sphere((sx, sy, 80), 19), COW_W, k=16, spots=True)
    m.add(ellipsoid((-40, 0, 63), (17, 19, 11)), PINK, k=7)        # udder
    for ty in (-7, 7):
        for tx in (-46, -34):
            m.add(capsule((tx, ty, 58), (tx, ty, 51), 2.6, 2.1), PINK, k=2)
    return m.build(voxel=1.5, target_tris=14000)


def cow_head():
    """Pivot: neck joint. Extends +X ~72. Big glossy eyes, pink snout, ears, horns, blush."""
    m = Model("SM_CowHead")
    hc = np.array([32.0, 0, 10])
    patch = lambda p, c: np.where((_len(p - np.array([40, -22, 22])) < 15)[:, None], hexcol(COW_K), c)
    m.add(capsule((0, 0, -2), (18, 0, 4), 17), COW_W, k=8)        # neck
    m.add(ellipsoid(hc, (31, 33, 29)), COW_W, k=10, paint=chain(patch, blush([(50, 21, 1), (50, -21, 1)], 8, 0.8)))
    m.add(ellipsoid((55, 0, -6), (19, 25, 15)), PINK, k=6)        # snout
    for s in (-1, 1):
        m.sub(sphere((72, 8 * s, -3), 3.6), k=1.2, col="#c76b80")   # nostrils
        # ears: flat ovals sticking sideways and drooping a little
        m.add(xform(ellipsoid((30, 37 * s, 20), (8, 16, 5)), rot_deg_x=-22 * s, about=(30, 30 * s, 20)), COW_W, k=4,
              paint=(lambda p, c, s=s: np.where((p[:, 0] > 32.5)[:, None], hexcol(PINK), c)) if s > 0 else
              (lambda p, c: np.where((p[:, 0] > 32.5)[:, None], hexcol(PINK), hexcol(COW_K)[None, :] + 0 * c)))
        m.add(capsule((25, 14 * s, 33), (22, 21 * s, 46), 4.2, 2.6), CREAM, k=3)   # horns
        # eyes sit on the head surface, glossy, with both highlights on the same side
        d = np.array([0.74, 0.47 * s, 0.45])
        d /= np.linalg.norm(d)
        t = 1.0 / np.linalg.norm(d / np.array([31, 33, 29]))
        er = 9.0
        ec = hc + d * (t - er + 4.5)
        m.add(sphere(ec, er), "#1e1a1d", mat=1, k=1.2)
        hl = ec + er * np.array([0.72, -0.30, 0.62]) / np.linalg.norm([0.72, -0.30, 0.62])
        m.add(sphere(hl, 3.0), "#ffffff", mat=2, k=0.3)
        hl2 = ec + er * np.array([0.9, 0.25, -0.35]) / np.linalg.norm([0.9, 0.25, -0.35])
        m.add(sphere(hl2, 1.4), "#ffffff", mat=2, k=0.2)
    m.add(sphere((34, 0, 39), 7), COW_K, k=5)                      # tuft
    m.add(sphere((40, 3, 38), 5.5), COW_K, k=4)
    m.add(capsule((62, -6, -14), (62, 6, -14), 1.2), "#b85c72", k=0.8)   # little smile
    return m.build(voxel=0.8, target_tris=11000)


def cow_leg():
    """Pivot: hip at the top. Floor at z=-65 (hoof bottom)."""
    m = Model("SM_CowLeg")
    m.add(capsule((0, 0, 4), (0, 0, -50), 16, 14.5), COW_W)
    m.add(cyl((0, 0, -58), 15.5, 7, round_=4), HOOF, k=3)
    return m.build(voxel=0.8, target_tris=3000)


def cow_tail():
    """Pivot: tail base. Hangs to z~-55 with a dark tuft."""
    m = Model("SM_CowTail")
    m.add(capsule((0, 0, 0), (-7, 0, -24), 3.4, 2.8), COW_W)
    m.add(capsule((-7, 0, -24), (-8, 0, -45), 2.8, 2.4), COW_W, k=2)
    m.add(ellipsoid((-8.5, 0, -51), (5.5, 5.5, 8.5)), COW_K, k=3)
    return m.build(voxel=0.6, target_tris=1500)


# ======================================================================= mess
def poop():
    """Pivot: bottom centre. Soft-serve swirl, base radius ~22, height ~31."""
    m = Model("SM_Poop")
    col = "#7a4a2b"
    m.add(cyl((0, 0, 4), 15, 4, round_=3), col, mat=1)
    m.add(torus((0, 0, 7.5), 14, 8), col, mat=1, k=3)
    m.add(torus((0, 0, 16), 10.5, 6.5), col, mat=1, k=3)
    m.add(torus((0, 0, 23.5), 6.8, 5), col, mat=1, k=3)
    m.add(capsule((0, 0, 25), (3, 0, 32), 4.2, 1.2), col, mat=1, k=3)
    m.add(ellipsoid((0, 0, 14), (10, 10, 12)), col, mat=1, k=4)
    return m.build(voxel=0.6, target_tris=2500)


def poop_splat():
    """Pivot: bottom centre. Flat puddle ~70x50, ~2 cm thick."""
    m = Model("SM_PoopSplat")
    col = "#6b3f24"
    m.add(lambda p: ellipsoid((0, 0, 0.6), (30, 21, 2.2))(p) - 4 * (noise(p, 9, 2) - 0.5), col, mat=1)
    for (x, y, r) in ((-24, 14, 8), (26, -10, 7), (12, 19, 6), (-15, -17, 6), (31, 12, 4)):
        m.add(ellipsoid((x, y, 0.5), (r, r, 1.9)), col, mat=1, k=5)
    m.sub(lambda p: -p[:, 2] - 0.0, k=0.3)   # flat bottom at z=0
    return m.build(voxel=0.5, target_tris=2000)


# ======================================================================= claw
def claw_trolley():
    """Pivot: bottom centre. ~140x140x70 carriage with wheels on top (rides the gantry)."""
    m = Model("SM_ClawTrolley")
    m.add(rbox((0, 0, 32), (70, 70, 30), 12), YEL)
    m.add(rbox((0, 0, 22), (71.2, 71.2, 8), 11), YEL, mat=3, k=1)
    m.add(rbox((0, 0, 64), (60, 60, 6), 5), "#3b3f46", k=3)
    for sx in (-48, 48):
        for sy in (-62, 62):
            m.add(cyl((sx, sy, 76), 13, 6, round_=3, axis=1), "#30343a", mat=1, k=2)
            m.add(cyl((sx, sy * 1.08, 76), 5, 3, round_=1, axis=1), STEEL, mat=1, k=1)
    m.add(cyl((0, 0, 0), 14, 6, round_=3), "#30343a", k=4)          # cable spool hole rim
    m.sub(cyl((0, 0, 0), 6, 12), k=1, col="#111111")
    for sx in (-1, 1):                                                  # bolts
        for sy in (-1, 1):
            m.add(sphere((sx * 58, sy * 58, 62.5), 4), STEEL, mat=1, k=1)
    return m.build(voxel=1.6, target_tris=6000)


def claw_hub():
    """Pivot: TOP centre. Motor housing ~90 dia, 70 tall, red glow light on top edge, cable stub upward.
    Prong hinges sit at radius 35, z=-70."""
    m = Model("SM_ClawHub")
    m.add(cyl((0, 0, -36), 45, 34, round_=14), YEL)
    m.add(cyl((0, 0, -46), 46.2, 6, round_=3), YEL, mat=3, k=1)
    m.add(cyl((0, 0, -2), 30, 6, round_=4), "#3b3f46", k=4)
    m.add(capsule((0, 0, 0), (0, 0, 22), 4.5), "#26292e", k=2)
    m.add(sphere((26, 0, -3), 7.5), "#ff3b30", mat=2, k=1)
    for a in range(3):
        ang = np.radians(a * 120)
        m.add(sphere((35 * np.cos(ang), 35 * np.sin(ang), -70), 10), "#3b3f46", mat=1, k=6)
    m.add(cyl((0, 0, -70), 22, 6, round_=5), "#3b3f46", mat=1, k=5)
    return m.build(voxel=1.0, target_tris=5000)


def claw_prong():
    """Pivot: hinge at the top. Hangs to z~-120 and curls toward +X at the tip (rubber tip)."""
    m = Model("SM_ClawProng")
    m.add(sphere((0, 0, 0), 13), "#3b3f46", mat=1)
    m.add(capsule((0, 0, 0), (-6, 0, -48), 11, 10), STEEL, mat=1, k=4)
    m.add(capsule((-6, 0, -48), (4, 0, -92), 10, 9), STEEL, mat=1, k=4)
    m.add(capsule((4, 0, -92), (24, 0, -113), 9, 8), STEEL, mat=1, k=4)
    m.add(sphere((-6, 0, -48), 12), "#3b3f46", mat=1, k=3)
    m.add(ellipsoid((27, 0, -116), (13, 12, 12)), "#d6423c", k=3)
    return m.build(voxel=0.9, target_tris=3000)


# ======================================================================= grinder
def _frustum_box(z0, z1, h0, h1, r):
    """Square frustum (rounded) from half-width h0 at z0 to h1 at z1."""
    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        h = h0 + (h1 - h0) * t
        q = np.abs(p[:, :2]) - (h - r)[:, None]
        d2 = _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
        dz = np.maximum(z0 - p[:, 2], p[:, 2] - z1)
        return np.maximum(d2 * 0.9, dz)
    return f


def grinder_body():
    """Pivot: floor centre. ~520x520x620. Open funnel hopper (mouth ~440) down to the rollers at z~430 (+-60,0),
    hazard band, bolts, chute on +Y at z~150."""
    m = Model("SM_GrinderBody")
    m.add(rbox((0, 0, 175), (215, 215, 175), 30), TEAL)
    m.add(rbox((0, 0, 22), (235, 235, 22), 12), TEAL_D, k=8)                      # plinth
    m.add(rbox((0, 0, 330), (222, 222, 26), 14), YEL, mat=3, k=6)                                   # hazard collar
    m.add(_frustum_box(340, 620, 175, 228, 26), MINT, k=10)                         # hopper outside
    m.sub(_frustum_box(360, 660, 140, 212, 18), k=4, col="#39424a")                # hopper inside
    m.sub(rbox((0, 0, 400), (128, 165, 60), 16), k=6, col="#2c3238")              # roller pit
    # rim lip
    m.add(shell(_frustum_box(600, 624, 222, 230, 24), 5), CREAM, k=5)
    # chute on +Y
    m.add(capsule((0, 190, 185), (0, 285, 135), 46, 40), STEEL_D, mat=1, k=14)
    m.sub(capsule((0, 230, 175), (0, 320, 128), 30, 28), k=3, col="#4a2a33")
    # bolts along the plinth
    for i in np.linspace(-190, 190, 6):
        for s in (-1, 1):
            m.add(sphere((i, s * 236, 30), 7), STEEL, mat=1, k=1.5)
            m.add(sphere((s * 236, i, 30), 7), STEEL, mat=1, k=1.5)
    # warning panel on the front (+X): yellow with a black bar
    m.add(rbox((216, 0, 190), (6, 70, 45), 6), "#fff4d6", k=3,
          paint=lambda p, c: np.where((np.abs(p[:, 2] - 190) < 12)[:, None], INK, c))
    m.add(sphere((218, 95, 240), 9), "#ff3b30", mat=2, k=1)
    m.add(sphere((218, -95, 240), 9), "#ffb300", mat=2, k=1)
    return m.build(voxel=3.0, target_tris=30000)


def grinder_roller():
    """Pivot: centre; axis along Y (length ~300), radius ~55 including teeth. Spin about Y."""
    m = Model("SM_GrinderRoller")

    def teeth(p):
        a = np.arctan2(p[:, 2], p[:, 0])
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        bump = 9 * np.clip(np.cos(a * 10 + np.round(p[:, 1] / 30) * 0.9), 0, 1) ** 2
        d = r - (44 + bump)
        return np.maximum(d * 0.8, np.abs(p[:, 1]) - 140)
    m.add(teeth, STEEL, mat=1)
    m.add(cyl((0, 0, 0), 30, 152, round_=4, axis=1), STEEL_D, mat=1, k=3)
    return m.build(voxel=1.6, target_tris=8000)


# ======================================================================= chemicals
def vat():
    """Pivot: CENTRE (z=0 mid-height). Radius ~120, height ~240. Pours toward +X from a lip on the top +X edge.
    Trunnion axles along +-Y at z=0 (out to |y|=150)."""
    m = Model("SM_Vat")
    m.add(cyl((0, 0, 0), 120, 120, round_=40), CREAM)
    m.add(cyl((0, 0, 22), 121.4, 15, round_=3), YEL, mat=3, k=1)
    for z in (-72, 72):
        m.add(torus((0, 0, z), 119, 5.5), STEEL, mat=1, k=2)
    m.add(capsule((95, 0, 104), (148, 0, 118), 22, 15), CREAM, k=14)                 # pour lip
    m.sub(capsule((105, 0, 118), (160, 0, 128), 12, 9), k=2, col="#64c22a")
    m.add(cyl((0, 0, 118), 60, 8, round_=6), TEAL_D, k=6)                            # lid hatch
    m.add(capsule((-20, 0, 128), (20, 0, 128), 5), STEEL, mat=1, k=3)
    for s in (-1, 1):
        m.add(cyl((0, s * 135, 0), 17, 17, round_=4, axis=1), STEEL_D, mat=1, k=6)  # trunnions
        m.add(cyl((0, s * 118, 0), 34, 8, round_=6, axis=1), TEAL_D, k=6)
    return m.build(voxel=2.2, target_tris=16000)


def vat_stand():
    """Pivot: floor centre. Two A-frames at y=+-160 with the trunnion bearings at z=300."""
    m = Model("SM_VatStand")
    for s in (-1, 1):
        y = 160 * s
        m.add(capsule((-115, y, 0), (0, y, 300), 12), TEAL_D)
        m.add(capsule((115, y, 0), (0, y, 300), 12), TEAL_D, k=8)
        m.add(capsule((-70, y, 110), (70, y, 110), 9), TEAL_D, k=8)
        m.add(cyl((0, y, 300), 26, 16, round_=6, axis=1), YEL, k=6)
        m.add(cyl((0, y * 1.06, 300), 10, 10, round_=3, axis=1), STEEL, mat=1, k=2)
        for x in (-115, 115):
            m.add(rbox((x, y, 5), (22, 22, 5), 3), STEEL_D, k=4)
    for x in (-112, 112):
        m.add(capsule((x, -160, 14), (x, 160, 14), 8), TEAL_D, k=6)
    return m.build(voxel=2.2, target_tris=8000)


def goo_stream():
    """Pivot: top. Glowing lime capsule from z=0 down to z=-100, radius ~14, wobbly. Scaled in Z by C++."""
    m = Model("SM_GooStream")

    def f(p):
        r = 13 + 2.5 * np.sin(p[:, 2] * 0.18) + 1.5 * np.sin(p[:, 2] * 0.43 + 1)
        q = p.copy()
        q[:, 0] = q[:, 0] - 2 * np.sin(p[:, 2] * 0.08)
        return capsule((0, 0, -2), (0, 0, -98), 1)(q) - (r - 1)
    m.add(f, LIME, mat=2)
    return m.build(voxel=0.9, target_tris=2500)


def mixer_tank():
    """Pivot: floor centre. Open-top tank, radius ~230, height ~320, thick rim, stripes, rivets, ladder on -X."""
    m = Model("SM_MixerTank")
    m.add(cyl((0, 0, 160), 230, 160, round_=24), TEAL)
    m.add(cut(cyl((0, 0, 246), 231.6, 15, round_=3), cyl((0, 0, 246), 216, 40)), YEL, mat=3, k=1)
    m.sub(cyl((0, 0, 230), 212, 140, round_=14), k=4, col="#2e5c58")
    m.add(torus((0, 0, 318), 222, 14), CREAM, k=6)

    def rivets(z):
        return radial_rep(lambda q: sphere((231, 0, z), 5.5)(q), 28)
    m.add(rivets(40), STEEL, mat=1, k=1.5)
    m.add(rivets(200), STEEL, mat=1, k=1.5)
    m.add(cyl((0, 0, 8), 240, 8, round_=6), TEAL_D, k=6)
    # ladder on -X
    for y in (-24, 24):
        m.add(capsule((-245, y, 0), (-245, y, 345), 4), YEL, k=3)
    def rungs(p):
        q = p.copy()
        q[:, 2] = (q[:, 2] - 20) - 30 * np.clip(np.round((q[:, 2] - 20) / 30), 0, 10)
        return capsule((-245, -24, 0), (-245, 24, 0), 3)(q)
    m.add(rungs, YEL, k=2)
    m.add(capsule((-245, -24, 330), (-232, -24, 318), 4), YEL, k=3)
    m.add(capsule((-245, 24, 330), (-232, 24, 318), 4), YEL, k=3)
    return m.build(voxel=2.6, target_tris=26000)


def mixer_paddle():
    """Pivot: top. Shaft from z=0 down to -280, two big blades near the bottom. Spin about Z."""
    m = Model("SM_MixerPaddle")
    m.add(capsule((0, 0, 0), (0, 0, -280), 9), STEEL, mat=1)
    m.add(cyl((0, 0, -8), 20, 10, round_=5), YEL, k=4)
    for s in (-1, 1):
        m.add(xform(rbox((s * 80, 0, -240), (65, 6, 28), 6), rot_deg_x=25 * s, about=(s * 80, 0, -240)), STEEL_D,
              mat=1, k=8)
        m.add(xform(rbox((s * 60, 0, -140), (45, 5, 20), 5), rot_deg_x=-25 * s, about=(s * 60, 0, -140)), STEEL_D,
              mat=1, k=8)
    return m.build(voxel=1.6, target_tris=5000)


def goo_surface():
    """Pivot: centre. Disc radius ~215, ~10 thick, gentle bumps, glossy lime."""
    m = Model("SM_GooSurface")
    m.add(lambda p: cyl((0, 0, 0), 215, 5, round_=4)(p) - 5 * (noise(p, 40, 7) - 0.5) * (p[:, 2] > 0), LIME, mat=1)
    m.add(radial_rep(lambda q: sphere((120, 0, 4), 9)(q), 7), "#a9f55f", mat=1, k=6)
    m.add(radial_rep(lambda q: sphere((60, 30, 4), 6)(q), 5), "#a9f55f", mat=1, k=4)
    return m.build(voxel=2.0, target_tris=5000)


# ======================================================================= line
def can():
    """Pivot: bottom. Radius 12, height 26: big pink label with a cream stripe, white lids."""
    m = Model("SM_Can")
    lab = lambda p, c: np.where((np.abs(p[:, 2] - 13) < 2.2)[:, None], hexcol("#fff1c9"),
                                np.where((np.abs(p[:, 2] - 13) < 10)[:, None], hexcol("#ff6f94"), hexcol("#eef2f5")))
    m.add(cyl((0, 0, 13), 11.5, 12.5, round_=1.5), "#eef2f5", paint=lab)
    for z in (1.2, 24.8):
        m.add(torus((0, 0, z), 11.3, 1.3), "#f4f7fa", k=0.6)
    return m.build(voxel=1.4, ao_scale=0.25)   # no decimation: it smears the label bands


def conveyor_seg():
    """Pivot: floor centre. 200 long along X, 90 wide, belt top at z=90. Tiles end to end along X."""
    m = Model("SM_ConveyorSeg")
    m.add(rbox((0, 0, 85), (100, 37, 5), 3), "#6b7480")
    for s in (-1, 1):
        m.add(rbox((0, s * 42, 92), (100, 6, 10), 5), "#ffc935", k=3)
        for x in (-75, 75):
            m.add(capsule((x, s * 36, 0), (x, s * 38, 80), 5.5), TEAL_D, k=4)
            m.add(cyl((x, s * 36, 2), 10, 2, round_=1.5), STEEL_D, k=2)
    for x in (-95, -45, 5, 55):
        m.add(cyl((x, 0, 78), 6, 36, round_=2, axis=1), STEEL, mat=1, k=1)
    m.add(capsule((-75, 0, 35), (75, 0, 35), 4), TEAL_D, k=3)
    m.add(capsule((-75, -36, 35), (-75, 36, 35), 4), TEAL_D, k=3)
    m.add(capsule((75, -36, 35), (75, 36, 35), 4), TEAL_D, k=3)
    return m.build(voxel=1.4, target_tris=5000)


def meat_blob():
    """Pivot: centre. Pink paste chunk ~20 cm."""
    m = Model("SM_MeatBlob")
    m.add(sphere((0, 0, 0), 8), MEAT, mat=1)
    m.add(sphere((5, 3, 2), 6), MEAT, mat=1, k=4)
    m.add(sphere((-4, -2, 3), 5.5), MEAT, mat=1, k=4)
    m.add(sphere((1, -5, -2), 5), MEAT, mat=1, k=4)
    return m.build(voxel=0.4, target_tris=1000, ao_scale=0.25)


# ======================================================================= the filling line (NSCanLine)
# Line frame: X along the belt, belt top at z 90 (SM_ConveyorSeg), cans stand on it (r 11.5, 26 tall: tops at 116).
# A station is pivoted on the floor under the belt's centre line; its gantry posts stand at y = +-64 (the belt with its
# rails is 96 wide) and whatever it doses comes out of a tip over x = y = 0 (heights in NSPlant.h: ANSCanLine).
CAN_TIN = hexcol("#eef2f5")
CAN_LABEL = hexcol("#ff6f94")
CAN_STRIPE = hexcol("#fff1c9")


def _can_bands(zc):
    """Paint: the printed label, a pink band with a cream stripe round height zc."""
    def paint(p, c):
        dz = np.abs(p[:, 2] - zc)
        return np.where((dz < 2.2)[:, None], CAN_STRIPE, np.where((dz < 10)[:, None], CAN_LABEL, CAN_TIN))
    return paint


def _frustum(z0, z1, r0, r1):
    """A cone frustum along Z: radius r0 at z0 to r1 at z1."""
    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        dr = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2) - (r0 + (r1 - r0) * t)
        return np.maximum(dr * 0.9, np.maximum(z0 - p[:, 2], p[:, 2] - z1))
    return f


def lathe(name, pts, cols, ao, mat=1, n=48):
    """A surface of revolution about Z, built directly (no SDF, so colour edges stay crisp: SDF meshes get decimated
    and smear thin printed bands). pts: (r, z) along the profile, ordered so the outside is on the right of the
    direction of travel (outward normal = (dz, -dr)); cols[i] colours the band pts[i] -> pts[i+1]; ao[i] per point."""
    from sdf import Mesh
    P = np.asarray(pts, float)
    seg = P[1:] - P[:-1]
    sn = np.stack([seg[:, 1], -seg[:, 0]], -1)
    sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-9)
    pn = np.zeros_like(P)
    pn[:-1] += sn
    pn[1:] += sn
    pn /= np.maximum(np.linalg.norm(pn, axis=1, keepdims=True), 1e-9)
    th = np.linspace(0, 2 * np.pi, n + 1)
    ct, st = np.cos(th), np.sin(th)
    V, N, C, A, F = [], [], [], [], []
    for i in range(len(P) - 1):
        base = len(V)
        col = hexcol(cols[i]) if isinstance(cols[i], str) else np.asarray(cols[i], float)
        for j in (i, i + 1):
            for k in range(n + 1):
                V.append((P[j, 0] * ct[k], P[j, 0] * st[k], P[j, 1]))
                N.append((pn[j, 0] * ct[k], pn[j, 0] * st[k], pn[j, 1]))
                C.append(col)
                A.append(ao[j])
        for k in range(n):
            q0, q1, q2, q3 = base + k, base + k + 1, base + n + 1 + k, base + n + 2 + k
            F += [(q0, q2, q1), (q1, q2, q3)]
    V, N, C, A, F = np.array(V), np.array(N), np.array(C), np.array(A, float), np.array(F, np.int64)
    # the pipeline's front faces wind clockwise about the outward normal (as the SDF meshes do)
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (cr * (N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]])).sum(1) > 0
    F[flip] = F[flip][:, ::-1]
    return Mesh(name, V, F, N, C, A, np.full(len(V), mat))


def can_open():
    """Pivot: bottom. An empty printed can, open at the top: radius 11.5, 26 tall, inside radius 9.5 down to a
    floor at z 2.5 (the fill shows from above), a rolled rim. Built as a lathe for a crisp label."""
    T, Td, In, Ind, P, S = "#eef2f5", "#c9d1d8", "#b9c2ca", "#8f99a3", "#ff6f94", "#fff1c9"
    prof = [((0, 0.4), Td, 0.55), ((9.6, 0.4), Td, 0.6), ((10.6, 0.1), T, 0.75), ((11.3, 0.6), T, 0.9),
            ((11.6, 1.6), T, 1.0), ((11.5, 3.0), P, 1.0), ((11.5, 10.8), S, 1.0), ((11.5, 15.2), P, 1.0),
            ((11.5, 23.0), T, 1.0), ((11.5, 24.4), T, 1.0), ((11.8, 25.2), T, 1.0), ((11.6, 26.0), T, 1.0),
            ((11.0, 26.4), T, 1.0), ((10.3, 26.2), T, 0.95), ((9.8, 25.6), In, 0.9), ((9.5, 24.6), In, 0.85),
            ((9.5, 16.0), In, 0.7), ((9.5, 6.0), Ind, 0.55), ((9.3, 3.0), Ind, 0.5), ((8.6, 2.5), Ind, 0.5),
            ((0, 2.5), Ind, 0.5)]
    return lathe("SM_CanOpen", [q for q, _, _ in prof], [c for _, c, _ in prof], [a for _, _, a in prof], mat=1, n=40)


def can_lid():
    """Pivot: the can's top edge (place at can z 26). A lid crimped over the rim: z -1.4 to 1.3, radius 12."""
    T, Td = "#eef2f5", "#d3dae0"
    prof = [((11.6, -1.4), T, 0.8), ((12.0, -0.6), T, 0.9), ((11.9, 0.7), T, 1.0), ((11.2, 1.3), T, 1.0),
            ((10.4, 0.9), Td, 0.9), ((10.1, 0.3), Td, 0.85), ((7.6, 0.3), Td, 0.9), ((7.3, 0.7), T, 1.0),
            ((7.0, 0.3), Td, 0.9), ((0.0, 0.3), Td, 0.9)]
    prof = prof[::-1]
    return lathe("SM_CanLid", [q for q, _, _ in prof], [c for _, c, _ in prof][1:] + ["#d3dae0"],
                 [a for _, _, a in prof], mat=1, n=40)


def _tilted_can(c, yaw, pitch, roll):
    """A closed printed can (centre c) turned any which way: (sdf, paint) for a heap."""
    rz, ry, rx = np.radians([yaw, pitch, roll])
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    R = Rz @ Ry @ Rx
    c = np.asarray(c, float)
    f = xform(cyl(c, 11.5, 13, round_=1.5), yaw, pitch, roll, about=c)

    def paint(p, col):
        local_z = (p - c) @ R[:, 2]
        dz = np.abs(local_z)
        return np.where((dz < 2.2)[:, None], CAN_STRIPE, np.where((dz < 10)[:, None], CAN_LABEL, CAN_TIN))
    return f, paint


def can_hopper():
    """Pivot: floor, under the middle of the bin. Empty cans come out of a dark mouth in the +X face and slide down a
    chute to the start of the belt: the chute floor (where the cans' bottoms ride) runs from (40,0,205) inside the bin
    to (200,0,91), the belt's first edge when the hopper stands 200 before the line. ANSCanLine follows that line.
    The bin (x -95..55, y +-62, z 180..300) is heaped with cans; four legs."""
    m = Model("SM_CanHopper")
    m.add(rbox((-20, 0, 240), (75, 62, 60), 9), TEAL)
    m.sub(rbox((-20, 0, 305), (69, 56, 30), 6), k=3, col="#2f7473")                  # the well the heap sits in
    m.add(rbox((-20, 0, 297), (77, 64, 4), 3), YEL, mat=3, k=2)                       # yellow rim
    for s in (-1, 1):
        m.add(rbox((-20, s * 63, 225), (60, 2, 10), 2), YEL, mat=3, k=1)               # a stripe each side
    # the mouth: a slot along the chute through the +X wall, dark inside
    n = np.array([np.sin(np.radians(35.47)), 0, np.cos(np.radians(35.47))])
    c = np.array([40.0, 0, 205.0]) + n * 16
    m.sub(xform(rbox(c, (40, 16, 18), 4), 0, 35.47, 0, about=c), k=2, col="#23272c")
    m.add(xform(shell(rbox(c + np.array([12, 0, -8]), (8, 20, 22), 4), 2.5), 0, 35.47, 0, about=c), STEEL_D, mat=1, k=2)
    # the chute: a trough whose floor top lies on the line (40,0,205) -> (205,0,87.4)
    d = np.array([np.cos(np.radians(35.47)), 0, -np.sin(np.radians(35.47))])
    p0 = np.array([40.0, 0, 205.0])
    mid = p0 + d * 100.0
    fl = mid - n * 1.5
    m.add(xform(rbox(fl, (102, 18, 1.5), 1), 0, 35.47, 0, about=fl), STEEL, mat=1, k=1)
    for s in (-1, 1):
        w = mid + n * 5 + np.array([0, s * 19.5, 0])
        m.add(xform(rbox(w, (100, 1.5, 7), 1), 0, 35.47, 0, about=w), STEEL, mat=1, k=1)
    m.add(capsule((150, 0, 115), (150, 0, 0), 4), TEAL_D, k=3)                       # chute prop
    m.add(rbox((150, 0, 2), (12, 12, 2), 1), STEEL_D, k=2)
    # legs
    for x in (-88, 48):
        for y in (-55, 55):
            m.add(capsule((x, y, 185), (x, y, 0), 6), TEAL_D, k=4)
            m.add(rbox((x, y, 3), (13, 13, 3), 2), STEEL_D, k=3)
        m.add(capsule((x, -55, 60), (x, 55, 60), 4), TEAL_D, k=3)
    # the heap
    rng = np.random.default_rng(7)
    for i in range(18):
        cx, cy = rng.uniform(-82, 42), rng.uniform(-46, 46)
        f, paint = _tilted_can((cx, cy, rng.uniform(292, 306)), rng.uniform(0, 360), rng.uniform(40, 95), rng.uniform(-20, 20))
        m.add(f, CAN_TIN, mat=1, k=0.6, paint=paint)
    return m.build(voxel=1.1, target_tris=22000, ao_scale=0.6)


def can_stack():
    """Pivot: bottom centre (stand it on an SM_Pallet, z 14). 4 layers of 5 x 4 empty cans, open end down the way
    they come from the can maker, between cardboard tier sheets: 120 x 100 x ~110."""
    m = Model("SM_CanStack")
    L = 27.2

    def cans(p):
        q = p.copy()
        q[:, 0] = p[:, 0] - (np.clip(np.round((p[:, 0] + 48) / 24), 0, 4) * 24 - 48)
        q[:, 1] = p[:, 1] - (np.clip(np.round((p[:, 1] + 36) / 24), 0, 3) * 24 - 36)
        layer = np.clip(np.floor(p[:, 2] / L), 0, 3)
        q[:, 2] = p[:, 2] - (layer * L + 1.2 + 13)
        return cyl((0, 0, 0), 11.6, 13, round_=1.4)(q)

    def bands(p, c):
        z = np.mod(p[:, 2], L) - 1.2
        dz = np.abs(z - 13)
        return np.where((dz < 2.2)[:, None], CAN_STRIPE, np.where((dz < 10)[:, None], CAN_LABEL, CAN_TIN))
    m.add(cans, CAN_TIN, mat=1, paint=bands)
    m.add(rbox((0, 0, 2 * L), (48, 36, 2 * L - 3), 2), CAN_TIN, mat=1, k=0.5)        # fills the gaps inside
    for i in range(5):
        m.add(rbox((0, 0, i * L + 0.6), (61, 51, 0.6), 0.3), "#cfa66e", k=0.3)        # tier sheets
    return m.build(voxel=1.0, target_tris=16000, ao_scale=0.5)


def sack_stack():
    """Pivot: bottom centre (on an SM_Pallet). Two layers of three paper sacks of flavour powder: ~120 x 100 x 34."""
    m = Model("SM_SackStack")
    rng = np.random.default_rng(3)
    for layer in range(2):
        for i in range(3):
            if layer == 0:
                c, half = (-40 + i * 40, 0, 8.5), (19, 46, 8)
            else:
                c, half = (0, -33 + i * 33, 25), (56, 16, 8)
            c = np.asarray(c) + np.array([rng.uniform(-2, 2), rng.uniform(-2, 2), 0])
            axis = 1 if layer == 0 else 0

            def stripe(p, col, c=c, axis=axis):
                band = np.abs(p[:, axis] - c[axis]) < 7
                return np.where(band[:, None], hexcol("#3f9c97"), col)
            m.add(xform(rbox(c, half, 7), rng.uniform(-4, 4), 0, 0, about=c), "#efe6d2", k=1.5, paint=stripe)
    return m.build(voxel=0.9, target_tris=6000)


def _gantry(m, top, col):
    for s in (-1, 1):
        m.add(capsule((0, s * 64, 0), (0, s * 64, top), 5.5), col)
        m.add(rbox((0, s * 64, 3), (14, 12, 3), 2), STEEL_D, k=3)
    m.add(capsule((0, -64, top), (0, 64, top), 6.5), col, k=6)


def _filler(name, body, glass, tip_r):
    m = Model(name)
    _gantry(m, 300, TEAL_D)
    m.add(rbox((0, 0, 252), (30, 30, 38), 10), body, k=6)                            # body z 214..290
    m.add(rbox((0, -29, 252), (17, 3, 22), 3), glass, mat=2, k=1)                     # sight glass, walkway side
    m.add(rbox((0, -29.5, 252), (19, 1.5, 24), 2), STEEL_D, mat=1, k=0.5)
    m.add(cyl((0, 0, 312), 10, 24, round_=2), STEEL, mat=1, k=3)                      # inlet up to z 336 (the pipe)
    m.add(cyl((0, 0, 334), 14, 2.5, round_=1), STEEL_D, mat=1, k=1)                   # flange
    m.add(torus((0, 0, 318), 12, 2), RED, k=1)                                        # valve wheel
    m.add(capsule((0, 0, 216), (0, 0, 158), 11, tip_r), STEEL, mat=1, k=4)           # nozzle down to the tip, z 150
    m.add(torus((0, 0, 156), tip_r + 0.5, 1.6), STEEL_D, mat=1, k=1)
    m.sub(cyl((0, 0, 152), tip_r - 2, 6), k=1, col="#2a2a30")
    m.add(rbox((0, 64, 205), (10, 6, 12), 3), "#ff3b30", mat=2, k=2)                   # a run lamp on the far post
    return m.build(voxel=1.0, target_tris=9000)


def chem_filler():
    """Pivot: floor centre under the belt. Gantry over the line, a cream filler body with a glowing green sight glass,
    inlet pipe flange on top at z 336, nozzle tip at (0,0,150)."""
    return _filler("SM_ChemFiller", "#fff4d6", LIME, 5)


def meat_filler():
    """Pivot: floor centre under the belt. Like the chemical filler but pink, a pink sight glass and a wider tip."""
    return _filler("SM_MeatFiller", "#ffb1c1", "#ff5d86", 8)


def powder_doser():
    """Pivot: floor centre under the belt. A funnel hopper of cream powder (z 300..420) on a gantry, a rotary valve
    with its motor, and a drop tube down to the tip at (0,0,152)."""
    m = Model("SM_PowderDoser")
    _gantry(m, 296, TEAL_D)
    m.add(rbox((0, 0, 296), (34, 66, 4), 2), TEAL_D, k=3)
    m.add(_frustum(300, 420, 20, 60), "#f2c94c", k=4)
    m.sub(_frustum(318, 440, 13, 54), k=2, col="#efe6d2")
    m.add(cyl((0, 0, 405), 53, 4), "#efe6d2", k=3)                                    # powder, heaped
    m.add(ellipsoid((8, -6, 409), (30, 26, 9)), "#f6efe0", k=6)
    m.add(torus((0, 0, 420), 59, 3), "#fff4d6", k=2)
    m.add(rbox((0, 0, 282), (22, 20, 14), 5), STEEL_D, mat=1, k=3)                     # rotary valve
    m.add(cyl((0, 33, 282), 12, 13, round_=3, axis=1), NAVY, k=3)                      # its motor
    m.add(capsule((0, 0, 268), (0, 0, 160), 7, 6), STEEL, mat=1, k=3)
    m.add(torus((0, 0, 158), 6.5, 1.5), STEEL_D, mat=1, k=1)
    m.sub(cyl((0, 0, 154), 4.5, 6), k=1, col="#2a2a30")
    for a in (0, 120, 240):                                                           # struts under the funnel
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
        m.add(capsule((ca * 40, sa * 40, 300), (ca * 56, sa * 56, 380), 3), STEEL_D, mat=1, k=2)
    return m.build(voxel=1.0, target_tris=10000)


def seamer():
    """Pivot: floor centre under the belt. The lidder: gantry, a navy housing (z 226..310) the press head comes out
    of (SM_SeamerHead), a motor on top and a magazine of lids up-line at x -40 (above the cans, z 140..226)."""
    m = Model("SM_Seamer")
    _gantry(m, 318, NAVY)
    m.add(rbox((0, 0, 268), (34, 40, 42), 10), NAVY, k=6)
    m.add(rbox((0, 0, 232), (35, 41, 6), 3), YEL, mat=3, k=2, paint=hazard(period=14))
    m.add(cyl((0, 0, 324), 18, 14, round_=4), STEEL_D, mat=1, k=4)
    m.sub(cyl((0, 0, 226), 15, 10), k=1, col="#1e2230")
    # lid magazine: a stack of lids in a three-rod cage
    m.add(cyl((-44, 0, 186), 11.8, 38), "#dfe5ea", mat=1,
          paint=lambda p, c: c * (0.86 + 0.14 * (np.mod(p[:, 2], 2.4) < 1.6))[:, None])
    for a in (60, 180, 300):
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
        m.add(capsule((-44 + ca * 14, sa * 14, 140), (-44 + ca * 14, sa * 14, 236), 1.6), STEEL_D, mat=1, k=1)
    m.add(rbox((-30, 0, 238), (20, 14, 6), 3), NAVY, k=3)
    return m.build(voxel=0.9, target_tris=9000)


def seamer_head():
    """Pivot: bottom of the chuck. A round press chuck (r 13, 14 tall) on a rod up to z 80."""
    m = Model("SM_SeamerHead")
    m.add(cyl((0, 0, 7), 13, 7, round_=2), STEEL, mat=1)
    m.add(torus((0, 0, 2), 10, 1.5), STEEL_D, mat=1, k=1)
    m.add(capsule((0, 0, 12), (0, 0, 80), 5), STEEL_D, mat=1, k=2)
    return m.build(voxel=0.6, target_tris=2000)


def meat_pump():
    """Pivot: floor centre. Under the grinder's chute: an open inlet funnel (top r 30 at z 112, centre (0,-22)), the
    pump body with a pink window toward the aisle (+Y), its motor on +X, and the outlet riser stub at (-28,-5) up to
    z 128 where the meat pipe starts."""
    m = Model("SM_MeatPump")
    m.add(rbox((0, 0, 5), (62, 52, 5), 3), TEAL_D)
    m.add(cyl((0, -5, 50), 34, 18, round_=6, axis=1), CREAM, k=6)
    m.add(cyl((48, -5, 50), 22, 26, round_=5, axis=0), TEAL, k=4)
    for x in (34, 44, 54, 64):
        m.add(cyl((x, -5, 50), 24, 1.5, round_=0.8, axis=0), TEAL_D, k=1)
    m.add(cyl((0, 13, 50), 14, 2.5, round_=1, axis=1), "#ff5d86", mat=2, k=1)
    m.add(torus((0, 14, 50), 14, 2, axis=1), STEEL_D, mat=1, k=1)
    m.add(_frustum(66, 112, 12, 30), STEEL, mat=1, k=3)
    m.sub(_frustum(74, 120, 6, 26), k=1, col="#c94f6d")
    m.add(capsule((-28, -5, 60), (-28, -5, 128), 11), STEEL, mat=1, k=4)
    m.add(cyl((-28, -5, 126), 14, 2.5, round_=1), STEEL_D, mat=1, k=1)
    return m.build(voxel=1.0, target_tris=7000)


# ======================================================================= pens
def pen_rail():
    """Pivot: floor centre. Run along X, length 240, height ~110: posts at both ends and 3 round yellow rails."""
    m = Model("SM_PenRail")
    yel = "#ffc935"
    for x in (-114, 114):
        m.add(capsule((x, 0, 0), (x, 0, 108), 7), yel)
        m.add(capsule((x, 0, 2), (x, 0, 22), 7.8), yel, mat=3, k=1)
        m.add(sphere((x, 0, 112), 9), "#e9a91f", k=3)
        m.add(cyl((x, 0, 2), 12, 2, round_=1.5), STEEL_D, k=2)
    for z in (36, 70, 104):
        m.add(capsule((-114, 0, z), (114, 0, z), 5.5), yel, k=4)
    return m.build(voxel=1.0, target_tris=3500)


def trough():
    """Pivot: floor centre. Feed trough along X, length 240, ~50 wide, 45 tall, with hay."""
    m = Model("SM_Trough")
    grn = "#4f9e7a"
    m.add(rbox((0, 0, 26), (120, 25, 19), 6), grn)
    m.sub(rbox((0, 0, 40), (113, 18, 16), 4), k=2, col="#2f5c48")
    m.add(lambda p: ellipsoid((0, 0, 36), (112, 18, 7))(p) - 5 * (fbm(p, 7, 3) - 0.5), "#e4d36a", k=2,
          paint=lambda p, c: c * (0.85 + 0.3 * noise(p, 3, 9))[:, None])
    for x in (-105, 105):
        for y in (-18, 18):
            m.add(capsule((x, y, 0), (x, y, 10), 4.5), "#2f5c48", k=3)
    return m.build(voxel=1.0, target_tris=4000)


# ======================================================================= lights and pipes
def lamp():
    """Pivot: TOP (hanging). Stem, deep-green dome shade (~70 dia) cream inside, glowing bulb."""
    m = Model("SM_Lamp")
    m.add(capsule((0, 0, 0), (0, 0, -22), 2.4), "#2a2d30")
    m.add(cyl((0, 0, -22), 6, 4, round_=2), "#2f5d4c", k=2)
    green = hexcol("#2f6e55")
    cream = hexcol("#fff4d8")
    dome = cut(shell(sphere((0, 0, -58), 35), 2.2), lambda p: p[:, 2] + 58)   # carve away the lower half
    m.add(dome, "#2f6e55", mat=1, k=4,
          paint=lambda p, c: np.where((_len(p - np.array([0, 0, -58])) < 35)[:, None], cream, green))
    m.add(torus((0, 0, -58), 35, 2.6), "#24584a", mat=1, k=1)
    m.add(sphere((0, 0, -56), 11), "#fff1c4", mat=2, k=3)
    return m.build(voxel=0.7, target_tris=3000)


def pipe_elbow():
    """Pivot: start of the bend. Pipe (r 22) leaves the pivot along +X and bends up: the arc centre is (0,0,60),
    it ends at (60,0,60) heading +Z. Flanges at both ends."""
    m = Model("SM_PipeElbow")
    arc = inter(torus((0, 0, 60), 60, 22, axis=1), rbox((45, 0, 15), (45, 40, 45)))
    m.add(arc, "#7fa8a0", mat=1)
    m.add(cyl((2, 0, 0), 27, 3, round_=1.5, axis=0), "#5e7f79", mat=1, k=1.5)
    m.add(cyl((60, 0, 58), 27, 3, round_=1.5), "#5e7f79", mat=1, k=1.5)
    return m.build(voxel=1.0, target_tris=3000)


def pipe_straight():
    """Pivot: centre. Length 200 along X, radius 22, flanges at both ends."""
    m = Model("SM_PipeStraight")
    m.add(cyl((0, 0, 0), 22, 100, round_=1, axis=0), "#7fa8a0", mat=1)
    for x in (-97, 97):
        m.add(cyl((x, 0, 0), 27, 3, round_=1.5, axis=0), "#5e7f79", mat=1, k=1.5)
    return m.build(voxel=1.2, target_tris=2000)


# ======================================================================= closet
def shelf():
    """Pivot: floor centre. Metal shelf 120 wide along Y, 45 deep (back at -X), 200 tall, 4 shelves, a few bottles."""
    m = Model("SM_Shelf")
    for x in (-20, 20):
        for y in (-58, 58):
            m.add(capsule((x, y, 0), (x, y, 200), 2.8), "#6f8f8a", mat=1)
    for z in (22, 74, 126, 178):
        m.add(rbox((0, 0, z), (22.5, 60, 1.8), 1.2), "#9fc9bd", k=2)
    bottles = [(-30, 30, "#4fb3ff"), (-10, 33, "#ff6f91"), (25, 31, "#ffd23f"), (-40, 82, "#7ee07e"),
               (30, 84, "#c08bff"), (0, 132, "#ff9f43")]
    for y, z, c in bottles:
        m.add(capsule((2, y, z - 6), (2, y, z + 8), 6, 5), c, mat=1, k=2)
        m.add(cyl((2, y, z + 14), 2.4, 3, round_=1), "#f4f4f4", k=1.5)
    m.add(rbox((0, 30, 140), (14, 22, 12), 2), "#c9a26a", k=1)         # a cardboard box
    return m.build(voxel=0.9, target_tris=6000)


def bucket():
    """Pivot: floor. Yellow mop bucket on wheels with a wringer, ~55x40x60."""
    m = Model("SM_Bucket")
    m.add(rbox((0, 0, 30), (27, 20, 23), 7), "#ffd23f", mat=1)
    m.sub(rbox((0, 0, 48), (23, 16, 20), 5), k=2, col="#e0b21f")
    m.add(rbox((0, 0, 40), (23, 16, 1), 1), "#8fb8c9", mat=1, k=1)          # murky water
    m.add(rbox((15, 0, 58), (9, 19, 8), 3), "#5f7f8c", k=2)                  # wringer
    m.add(capsule((15, -12, 66), (-10, -12, 78), 2.4), "#3a4a52", k=2)       # wringer lever
    for x in (-21, 21):
        for y in (-15, 15):
            m.add(sphere((x, y, 4.5), 4.5), "#2a2a2a", k=2)
    return m.build(voxel=0.6, target_tris=4000)


def mop():
    """Pivot: the grip point. Handle along Z from z=-30 to +120; string head from z=-30 down to ~-55."""
    m = Model("SM_Mop")
    m.add(capsule((0, 0, -30), (0, 0, 120), 1.9), WOOD)
    m.add(cyl((0, 0, -31), 4.2, 3.2, round_=1.5), "#4c7fa8", mat=1, k=1)
    strands = radial_rep(lambda q: capsule((3, 0, -32), (10, 0, -54), 1.9, 2.2)(q), 14)
    m.add(strands, "#ece7da", k=1.5, paint=lambda p, c: c * (0.85 + 0.25 * noise(p, 2, 4))[:, None])
    inner = radial_rep(lambda q: capsule((1, 0, -32), (5, 0, -55), 1.8, 2)(q), 9)
    m.add(xform(inner, rot_deg_z=20), "#d9d2c3", k=1.5)
    return m.build(voxel=0.45, target_tris=4000)


def laptop():
    """Pivot: bottom centre. Base 34 (X) x 24 (Y); the screen is hinged at -X, rises and leans back; faces +X."""
    m = Model("SM_Laptop")
    m.add(rbox((0, 0, 1.2), (17, 12, 1.2), 0.8), "#c9ced6", mat=1)
    m.add(rbox((2, 0, 2.3), (9, 10, 0.25), 0.2), "#3a3f47", k=0.3)         # keyboard
    m.add(rbox((12.5, 0, 2.3), (3, 4, 0.2), 0.2), "#aeb4bd", k=0.3)       # trackpad
    lid = rbox((-16.2, 0, 13.2), (0.8, 12, 11), 0.8)
    m.add(xform(lid, rot_deg_y=-14, about=(-16.5, 0, 2.4)), "#c9ced6", mat=1, k=0.6)
    scr = rbox((-15.2, 0, 13.6), (0.3, 10.6, 9.4), 0.4)
    m.add(xform(scr, rot_deg_y=-14, about=(-16.5, 0, 2.4)), "#1f6f78", mat=2, k=0.2)
    m.add(xform(sphere((-16.1, 6, 23.8), 1.2), rot_deg_y=-14, about=(-16.5, 0, 2.4)), "#7ee07e", mat=0, k=0.3)  # sticker
    return m.build(voxel=0.25, target_tris=3000)


def desk():
    """Pivot: floor centre. Wood desk 130 along Y, 65 deep, 76 tall, drawer unit on +Y."""
    m = Model("SM_Desk")
    m.add(rbox((0, 0, 73), (32.5, 65, 3), 1.6), WOOD,
          paint=lambda p, c: c * (0.9 + 0.2 * noise(p * np.array([1, 0.15, 1]), 3, 1))[:, None])
    for y in (-60, 60):
        for x in (-27, 27):
            m.add(rbox((x, y, 36), (2.5, 2.5, 36), 1.2), WOOD_D, k=1)
    m.add(rbox((0, 42, 46), (29, 19, 25), 2), WOOD, k=1)
    for z in (36, 56):
        m.add(rbox((29.5, 42, z), (0.8, 16, 7.5), 0.6), "#d9a06a", k=0.4)
        m.add(capsule((30.6, 37, z), (30.6, 47, z), 0.9), STEEL, mat=1, k=0.3)
    return m.build(voxel=0.8, target_tris=4000)


def crate():
    """Pivot: floor. Wooden 60 cm crate with plank grooves and an X brace on the sides."""
    m = Model("SM_Crate")
    plank = lambda p, c: c * np.where(((p[:, 2] % 15) < 1.4)[:, None], 0.6, 1.0) * \
        (0.9 + 0.2 * noise(p * np.array([1, 0.2, 1]), 4, 2))[:, None]
    m.add(rbox((0, 0, 30), (30, 30, 30), 3), "#c99560", paint=plank)
    for sx in (-1, 1):                                    # corner posts and rim boards
        for sy in (-1, 1):
            m.add(rbox((sx * 28, sy * 28, 30), (3.5, 3.5, 30.5), 1.5), WOOD_D, k=1)
    for z in (3, 57):
        m.add(cut(rbox((0, 0, z), (31, 31, 3.2), 1.5), rbox((0, 0, z), (27, 27, 10))), WOOD_D, k=1)
    return m.build(voxel=0.8, target_tris=3500)


def barrel():
    """Pivot: floor. Chemical drum, radius 30, height 90, hazard band."""
    m = Model("SM_Barrel")
    m.add(cyl((0, 0, 45), 30, 45, round_=4), "#3f7fbf")
    m.add(cyl((0, 0, 46), 30.9, 8, round_=1.5), "#ffc935", mat=3, k=1)
    for z in (25, 66):
        m.add(torus((0, 0, z), 30, 2.2), "#2f5f8f", k=1)
    m.add(torus((0, 0, 88.5), 27, 2.4), "#2f5f8f", k=1)
    m.add(cyl((12, 0, 90), 4.5, 1.5, round_=0.8), STEEL, mat=1, k=0.6)
    return m.build(voxel=0.8, target_tris=3000)


def chair():
    """Pivot: floor. Folding chair facing +X."""
    m = Model("SM_Chair")
    c = "#ff8a5b"
    m.add(rbox((0, 0, 46), (21, 21, 3), 2.5), c)
    m.add(xform(rbox((-21, 0, 72), (3, 20, 14), 3), rot_deg_y=-8, about=(-20, 0, 46)), c, k=2)
    for x, y in ((18, 18), (18, -18), (-18, 18), (-18, -18)):
        m.add(capsule((x, y, 0), (x * 0.9, y, 46), 1.6), STEEL_D, mat=1, k=1)
    for y in (-18, 18):
        m.add(capsule((-18, y, 46), (-24, y, 86), 1.6), STEEL_D, mat=1, k=1)
    return m.build(voxel=0.6, target_tris=3000)


def corkboard():
    """Pivot: centre. 100 wide along Y, 70 tall, 4 thick, faces +X: pinned pastel papers."""
    m = Model("SM_Corkboard")
    cork = hexcol("#c98f55")
    m.add(rbox((0, 0, 0), (2, 50, 35), 1.5), WOOD_D,
          paint=lambda p, c: np.where(((np.abs(p[:, 1]) < 46) & (np.abs(p[:, 2]) < 31) & (p[:, 0] > 1))[:, None],
                                      cork * (0.85 + 0.3 * noise(p, 1.5, 3))[:, None], c))
    papers = [(-28, 12, 8, "#fff4b8"), (-5, 16, -5, "#bde4ff"), (22, 10, 6, "#ffd1dc"), (-26, -15, -4, "#d6f5c9"),
              (8, -14, 9, "#ffffff"), (32, -16, -10, "#e8d5ff")]
    for y, z, rot, col in papers:
        m.add(xform(rbox((2.4, y, z), (0.3, 9, 11), 0.2), rot_deg_x=rot, about=(2.4, y, z)), col, k=0.2)
        m.add(sphere((3.2, y, z + 9), 1.3), "#e0413f", mat=1, k=0.2)
    return m.build(voxel=0.35, target_tris=3000)


def radio():
    """Pivot: bottom. Retro radio ~15 deep (X) x 30 wide (Y) x 20 tall, speaker on the +X face, antenna."""
    m = Model("SM_Radio")
    m.add(rbox((0, 0, 10), (7.5, 15, 10), 3.5), "#5cbfb0",
          paint=lambda p, c: np.where((p[:, 2] < 4.5)[:, None], hexcol(CREAM), c))
    m.add(cyl((7.4, -5, 11), 5.5, 0.6, round_=0.4, axis=0), "#3a3a3a", k=0.4,
          paint=lambda p, c: c * np.where(((p[:, 2] * 1.3) % 1.6 < 0.6)[:, None], 0.5, 1.0))
    m.add(sphere((7.2, 8, 13), 2.2), CREAM, mat=1, k=0.6)
    m.add(sphere((7.2, 8, 7), 1.8), CREAM, mat=1, k=0.6)
    m.add(capsule((-3, 11, 19), (-8, 18, 40), 0.7), STEEL, mat=1, k=0.5)
    m.add(sphere((-8, 18, 40), 1.2), STEEL, mat=1, k=0.3)
    return m.build(voxel=0.3, target_tris=3000)


# ======================================================================= viewmodel
def glove():
    """Pivot: centre of the grip hole (a vertical bar of radius ~2.5). Right hand, yellow rubber glove fist,
    knuckles toward +X, cuff extending -X ~18 cm."""
    m = Model("SM_Glove")
    y = "#ffd23f"
    m.add(ellipsoid((-5.5, 0.5, 0), (5.5, 6.5, 6.5)), y, mat=1)                    # palm
    for i, z in enumerate((4.6, 1.6, -1.4, -4.3)):
        r = 4.6 - 0.25 * i
        m.add(inter(torus((0, 0, z), r, 1.75), lambda p: -(p[:, 1] + 3.0)), y, mat=1, k=1.2)   # curled fingers
    m.add(capsule((-3, -5.5, 5.5), (2.5, -3.5, 7.5), 2.0, 1.8), y, mat=1, k=1.5)   # thumb over the top
    m.add(capsule((-8, 0.5, 0), (-24, 0.5, 0), 5.8, 7.2), y, mat=1, k=3)           # wrist and flared cuff
    m.add(torus((-24, 0.5, 0), 6.8, 1.3, axis=0), "#f2b90f", mat=1, k=0.8)
    m.sub(cyl((0, 0, 0), 2.5, 20), k=0.4)
    return m.build(voxel=0.25, target_tris=4000)


# ======================================================================= characters
def _figure(m, alien=False):
    body_col = "#7bd66f" if alien else NAVY
    if not alien:
        m.add(ellipsoid((0, 0, 80), (28, 34, 40)), NAVY)
        m.add(xform(ellipsoid((22, 0, 100), (7, 11, 12)), rot_deg_y=-25, about=(22, 0, 100)), "#f8f6f0", k=2)   # shirt
    # red tie (both forms)
    m.add(rbox((27.5, 0, 92), (2.2, 4.6, 14), 2), RED, k=1.5,
          paint=lambda p, c: c * np.where((((p[:, 2] + p[:, 1]) % 6) < 1.2)[:, None], 0.8, 1.0))
    m.add(sphere((27, 0, 108), 4.2), RED, k=1.5)


def supervisor():
    """Pivot: feet. Faces +X, ~175 tall, chunky cute: navy suit, red tie, white hard hat, round glasses, blush."""
    m = Model("SM_Supervisor")
    _figure(m)
    for s in (-1, 1):
        m.add(capsule((0, 13 * s, 44), (0, 13 * s, 10), 10), "#253158", k=6)          # legs
        m.add(ellipsoid((6, 13 * s, 5), (14, 9, 6)), "#1c1c22", mat=1, k=3)           # shoes
        m.add(capsule((0, 33 * s, 104), (6, 40 * s, 66), 8.5, 8), NAVY, k=8)          # arms
        m.add(sphere((8, 41 * s, 60), 7.5), SKIN, k=2)                                 # hands
    m.add(capsule((0, 0, 108), (0, 0, 118), 10), SKIN, k=6)                            # neck
    hc = (2, 0, 142)
    m.add(sphere(hc, 30), SKIN, k=6, paint=blush([(26, 17, 134), (26, -17, 134)], 7, 0.75))
    m.add(sphere((30, 0, 138), 5), "#f1b38c", k=3)                                     # nose
    for s in (-1, 1):
        m.add(sphere((29.3, 10.5 * s, 146), 3.6), "#1e1a1d", mat=1, k=0.6)             # eyes
        m.add(sphere((31.8, 10.5 * s - 1.0, 147.6), 1.1), "#ffffff", mat=2, k=0.2)
        m.add(torus((31.5, 10.5 * s, 146), 6.5, 1.1, axis=0), "#2a2a30", mat=1, k=0.5)  # glasses
        m.add(sphere((0, 30 * s, 142), 6), SKIN, k=3)                                   # ears
    m.add(capsule((32.5, -4, 146), (32.5, 4, 146), 0.9), "#2a2a30", mat=1, k=0.4)       # glasses bridge
    m.add(inter(torus((29.5, 0, 133), 6, 1.3, axis=0), lambda p: p[:, 2] - 131.5), "#9c3b4a", k=0.5)  # smile
    # hard hat
    hat = cut(sphere((2, 0, 150), 32), lambda p: p[:, 2] - 155)   # keep the dome above z=155
    m.add(hat, "#f7f7f2", mat=1, k=1.5)
    m.add(ellipsoid((8, 0, 156), (40, 35, 3)), "#f7f7f2", mat=1, k=2)
    m.add(inter(sphere((2, 0, 150), 33.5), rbox((2, 0, 175), (36, 3.5, 20))), "#e8e8e0", mat=1, k=1)   # ridge
    # clipboard in the left (-Y) hand
    m.add(xform(rbox((14, -44, 66), (1.2, 11, 15), 1), rot_deg_z=-20, about=(14, -44, 66)), "#c58a56", k=1)
    m.add(xform(rbox((15.4, -44, 64), (0.4, 9.5, 12), 0.3), rot_deg_z=-20, about=(14, -44, 66)), "#ffffff", k=0.3)
    return m.build(voxel=0.9, target_tris=12000)


def alien_form():
    """Pivot: feet. Same silhouette as SM_Supervisor: slimy green-purple alien, bulbous head with three glossy eyes,
    tentacles for legs, still wearing the red tie."""
    m = Model("SM_AlienForm")
    green = hexcol("#7bd66f")
    purple = hexcol("#8a5bd6")

    def grad(p, c):
        t = np.clip((p[:, 2] - 20) / 150, 0, 1)[:, None]
        base = purple * (1 - t) + green * t
        n = noise(p, 9, 5)[:, None]
        return base * (0.85 + 0.3 * n)
    m.add(ellipsoid((0, 0, 80), (28, 34, 40)), "#7bd66f", mat=1, paint=grad)
    _figure(m, alien=True)
    for i in range(6):                                                    # tentacles
        a = np.radians(i * 60 + 30)
        dx, dy = np.cos(a), np.sin(a)
        m.add(capsule((dx * 12, dy * 12, 48), (dx * 26, dy * 26, 14), 9, 6), "#8a5bd6", mat=1, k=7, paint=grad)
        m.add(capsule((dx * 26, dy * 26, 14), (dx * 40, dy * 40, 4), 6, 3.5), "#8a5bd6", mat=1, k=4, paint=grad)
    for s in (-1, 1):
        m.add(capsule((0, 33 * s, 104), (8, 44 * s, 62), 7.5, 4.5), "#7bd66f", mat=1, k=8, paint=grad)   # arms
    m.add(ellipsoid((2, 0, 148), (31, 33, 38)), "#7bd66f", mat=1, k=10, paint=grad)                       # head
    for (y, z, r) in ((-12, 146, 7.5), (12, 146, 7.5), (0, 164, 8.5)):
        cx = 2 + np.sqrt(max(31 ** 2 * (1 - (y / 33) ** 2 - ((z - 148) / 38) ** 2), 0)) - r * 0.45
        m.add(sphere((cx, y, z), r), "#141018", mat=1, k=1.5)
        m.add(sphere((cx + r * 0.75, y - r * 0.35, z + r * 0.45), r * 0.3), "#ffffff", mat=2, k=0.3)
    m.add(inter(torus((30.5, 0, 128), 7, 1.5, axis=0), lambda p: p[:, 2] - 126.5), "#3b1d3f", k=0.5)    # grin
    m.add(capsule((-8, 6, 182), (-14, 14, 196), 2.2, 1.2), "#7bd66f", mat=1, k=3, paint=grad)           # antenna
    m.add(sphere((-14, 14, 197), 3.2), "#ff5fd2", mat=2, k=1)
    return m.build(voxel=0.9, target_tris=12000)


# ======================================================================= lived-in details (wall-mounted: pivot = wall
# contact point, item sticks out toward +X, width along Y, Z up; floor items: pivot bottom centre)
GREY = "#b8bec4"
GREY_D = "#80888f"
RED_X = "#e2433e"
GRIMEY = lambda amt=0.12, sc=6.0, seed=1.0: (lambda p, c: c * (1 - amt + amt * 2 * noise(p, sc, seed))[:, None])


def extinguisher():
    """Wall: pivot = wall contact at the bottle's vertical centre (~60 tall). Red bottle, bracket, hose, gauge."""
    m = Model("SM_Extinguisher")
    m.add(rbox((1.5, 0, -6), (1.5, 7, 3), 0.8), GREY_D, mat=1)                      # wall bracket
    m.add(rbox((1.5, 0, 14), (1.5, 4, 2), 0.6), GREY_D, mat=1)
    m.add(cyl((10, 0, -2), 8, 24, round_=3.5), RED_X, mat=1, paint=GRIMEY(0.06, 4))
    m.add(cyl((10, 0, -1), 8.25, 4.5, round_=1), "#f4f1ea", k=0.6)                  # label band
    m.add(cyl((10, 0, 24), 3.2, 3, round_=1), "#2a2a30", mat=1, k=1)                # valve
    m.add(capsule((10, 0, 27), (17, 2, 29), 1.2), "#2a2a30", mat=1, k=0.6)          # handle
    m.add(cyl((14, 4.5, 25), 2.4, 0.8, round_=0.4, axis=0), "#f4f1ea", mat=1, k=0.4)  # gauge
    m.add(capsule((7, -4, 25), (4, -9, 10), 1.1), "#2a2a30", k=0.8)                 # hose
    m.add(capsule((4, -9, 10), (6, -9, -14), 1.1), "#2a2a30", k=0.8)
    m.add(cyl((6, -9, -16), 1.8, 2.5, round_=0.6), "#2a2a30", k=0.6)
    return m.build(voxel=0.35, target_tris=3000)


def elec_box():
    """Wall: pivot = wall contact centre. Breaker panel 45 wide (Y) x 60 tall x 14 deep, door seam, latch, warning label,
    conduit stubs top and bottom."""
    m = Model("SM_ElecBox")
    seam = lambda p, c: c * np.where(((np.abs(p[:, 1]) > 19.5) & (np.abs(p[:, 1]) < 20.5) & (p[:, 0] > 12))[:, None], 0.55, 1.0)
    m.add(rbox((7, 0, 0), (7, 22.5, 30), 1.5), GREY, paint=lambda p, c: seam(p, GRIMEY(0.08, 5)(p, c)))
    m.add(rbox((14.2, 0, 0), (0.5, 20, 27.5), 0.4), "#c7cdd2", k=0.4)              # door
    m.add(rbox((14.8, 14, 0), (1.2, 1.4, 4), 0.6), "#2a2a30", mat=1, k=0.4)        # latch
    m.add(rbox((14.9, -6, 18), (0.3, 8, 4), 0.2), "#ffc935", k=0.2)                # warning label
    m.add(capsule((15.2, -11, 18), (15.2, -6, 21), 0.5), "#2a2a30", k=0.1)
    m.add(capsule((15.2, -6, 21), (15.2, -1, 15), 0.5), "#2a2a30", k=0.1)
    for z, sgn in ((30, 1), (-30, -1)):
        for y in (-10, 0, 10):
            m.add(cyl((6, y, z + sgn * 5), 2.3, 5, round_=0.6), GREY_D, mat=1, k=1)
    return m.build(voxel=0.4, target_tris=3000)


def junction_box():
    """Wall: pivot = wall contact centre. 15x15x8 grey box with a screwed lid."""
    m = Model("SM_JunctionBox")
    m.add(rbox((4, 0, 0), (4, 7.5, 7.5), 1.2), GREY, paint=GRIMEY(0.08, 3))
    for y in (-5.5, 5.5):
        for z in (-5.5, 5.5):
            m.add(sphere((8, y, z), 0.8), GREY_D, mat=1, k=0.3)
    return m.build(voxel=0.25, target_tris=1200)


def conduit():
    """Pivot: centre. Thin grey pipe 100 long along Y, radius 2.2 (scale it)."""
    m = Model("SM_Conduit")
    m.add(cyl((0, 0, 0), 2.2, 50, axis=1), GREY, mat=1)
    return m.build(voxel=0.4, target_tris=600, ao=False)


def conduit_clamp():
    """Wall: pivot = wall contact centre. Tiny one-hole strap over a 2.2 conduit running along Y, centred at x=2.2."""
    m = Model("SM_ConduitClamp")
    m.add(cut(cyl((2.2, 0, 0), 3.1, 1.2, axis=1), cyl((2.2, 0, 0), 2.3, 3, axis=1)), GREY_D, mat=1)
    m.add(rbox((0.4, 0, 3.6), (0.4, 1.2, 2.4), 0.2), GREY_D, mat=1, k=0.5)
    m.add(sphere((0.9, 0, 4.6), 0.6), "#5c636a", mat=1, k=0.2)
    return m.build(voxel=0.15, target_tris=800, ao=False)


def _grille(m, x0, depth):
    m.add(rbox((x0 + depth / 2, 0, 0), (depth / 2, 30, 20), 1.2), "#d7dbe0",
          paint=lambda p, c: c * np.where(((np.abs(p[:, 1]) < 27) & (np.abs(p[:, 2]) < 17) & ((p[:, 2] % 4) < 1.6))[:, None], 0.35, 1.0))
    for z in np.arange(-15, 16, 4):                                                    # slats
        m.add(xform(rbox((x0 + depth + 0.4, 0, z), (0.35, 26.5, 1.0), 0.3), rot_deg_y=-25, about=(x0 + depth, 0, z)), "#e8ecef", k=0.3)
    for y in (-27.5, 27.5):
        for z in (-17.5, 17.5):
            m.add(sphere((x0 + depth + 0.3, y, z), 0.9), GREY_D, mat=1, k=0.2)


def vent():
    """Wall: pivot = wall contact centre. 60 wide (Y) x 40 tall slatted grille, 4 corner screws."""
    m = Model("SM_Vent")
    _grille(m, 0, 2.0)
    return m.build(voxel=0.3, target_tris=3000)


def vent_cover():
    """Loose: pivot = centre of its back face (x=0). Same grille as SM_Vent."""
    m = Model("SM_VentCover")
    _grille(m, 0, 2.0)
    return m.build(voxel=0.3, target_tris=3000)


def clock():
    """Wall: pivot = wall contact centre. Round wall clock dia 35, cream face, hands at ~3:12."""
    m = Model("SM_Clock")
    face = lambda p, c: c * np.where(((np.abs(np.degrees(np.arctan2(p[:, 2], p[:, 1]))) % 30 < 2.5) &
                                       (np.hypot(p[:, 1], p[:, 2]) > 13) & (p[:, 0] > 3.5))[:, None], 0.25, 1.0)
    m.add(cyl((2.5, 0, 0), 17.5, 2.5, round_=1.5, axis=0), "#2a2a30", mat=1)
    m.add(cyl((3.6, 0, 0), 15.5, 1.6, round_=0.6, axis=0), "#fff6e0", k=0.5, paint=face)
    m.add(capsule((5.3, 0, 0), (5.3, 7.5, -1.2), 0.8), "#2a2a30", k=0.2)          # hour (~3)
    m.add(capsule((5.6, 0, 0), (5.6, 6.0, 10.5), 0.55), "#2a2a30", k=0.2)          # minute (~12 min)
    m.add(sphere((5.8, 0, 0), 1.2), "#e0413f", mat=1, k=0.2)
    return m.build(voxel=0.25, target_tris=2500)


def first_aid():
    """Wall: pivot = wall contact centre. White box 35 wide x 25 tall x 10 deep with a red cross."""
    m = Model("SM_FirstAid")
    cross = lambda p, c: np.where(((p[:, 0] > 9.5) & (((np.abs(p[:, 1]) < 2.2) & (np.abs(p[:, 2]) < 7)) |
                                                       ((np.abs(p[:, 1]) < 7) & (np.abs(p[:, 2]) < 2.2))))[:, None], hexcol(RED_X), c)
    m.add(rbox((5, 0, 0), (5, 17.5, 12.5), 2), "#f7f5ef", paint=cross)
    m.add(rbox((5, 0, 13.3), (3.5, 6, 1), 0.8), GREY_D, mat=1, k=0.8)              # handle
    return m.build(voxel=0.3, target_tris=2000)


def outlet():
    """Wall: pivot = wall contact centre. Cream outlet plate 8 wide x 12 tall, two sockets."""
    m = Model("SM_Outlet")
    m.add(rbox((0.4, 0, 0), (0.4, 4, 6), 0.4), "#f4efe2")
    for z in (2.5, -2.5):
        m.sub(rbox((0.9, 0, z), (0.4, 1.6, 1.4), 0.5), k=0.2, col="#4a4440")
    return m.build(voxel=0.12, target_tris=800, ao=False)


def light_switch():
    """Wall: pivot = wall contact centre. Cream switch plate 8 x 12 with a toggle."""
    m = Model("SM_LightSwitch")
    m.add(rbox((0.4, 0, 0), (0.4, 4, 6), 0.4), "#f4efe2")
    m.add(xform(rbox((1.3, 0, 0), (1, 0.8, 1.6), 0.4), rot_deg_y=-20, about=(0.8, 0, 0)), "#f4efe2", k=0.3)
    return m.build(voxel=0.12, target_tris=800, ao=False)


def hose_reel():
    """Wall: pivot = wall contact centre. ~50 dia reel with coiled green hose, hub facing +X."""
    m = Model("SM_HoseReel")
    m.add(rbox((1.5, 0, 0), (1.5, 8, 14), 1), GREY_D, mat=1)
    m.add(cyl((10, 0, 0), 25, 1.2, round_=0.6, axis=0), "#d64545", mat=1, k=1)   # back plate
    for i, r in enumerate((10, 13, 16, 19, 21.5)):
        m.add(torus((13 + (i % 2) * 2.5, 0, 0), r, 1.6, axis=0), "#3fa34d", k=0.6)
    m.add(cyl((16, 0, 0), 7, 4, round_=1, axis=0), "#d64545", mat=1, k=1)
    m.add(capsule((16, 0, -21), (14, 3, -32), 1.6), "#3fa34d", k=0.8)               # hanging end
    m.add(cyl((14, 3, -34), 2.2, 2.5, round_=0.6), "#f2c94c", mat=1, k=0.5)
    return m.build(voxel=0.3, target_tris=3500)


def wall_fan():
    """Wall: pivot = wall contact centre. Caged industrial fan ~60 dia on a bracket arm, blowing toward +X."""
    m = Model("SM_WallFan")
    m.add(rbox((2, 0, 0), (2, 6, 9), 1), GREY_D, mat=1)
    m.add(capsule((3, 0, 0), (18, 0, 0), 2.5), GREY_D, mat=1, k=2)
    m.add(cyl((22, 0, 0), 8, 6, round_=3, axis=0), "#3f9c97", mat=1, k=2)         # motor
    for i in range(3):
        a = np.radians(i * 120 + 15)
        m.add(xform(ellipsoid((30, np.cos(a) * 13, np.sin(a) * 13), (1, 11, 6)), rot_deg_x=i * 120 + 15 + 30,
                    about=(30, np.cos(a) * 13, np.sin(a) * 13)), "#3f9c97", mat=1, k=1)
    m.add(torus((27, 0, 0), 30, 1.0, axis=0), GREY, mat=1, k=0.5)                    # cage rings
    m.add(torus((35, 0, 0), 30, 1.0, axis=0), GREY, mat=1, k=0.5)
    for i in range(12):
        a = np.radians(i * 30)
        m.add(capsule((27, np.cos(a) * 30, np.sin(a) * 30), (38, np.cos(a) * 20, np.sin(a) * 20), 0.5), GREY, mat=1, k=0.3)
        m.add(capsule((38, np.cos(a) * 20, np.sin(a) * 20), (39, 0, 0), 0.5), GREY, mat=1, k=0.3)
    return m.build(voxel=0.4, target_tris=4000)


def pipe_bracket():
    """Wall: pivot = wall contact centre. U clamp + standoff for a radius-22 pipe running along Y, pipe centre at x=26."""
    m = Model("SM_PipeBracket")
    m.add(rbox((1, 0, 0), (1, 4, 6), 0.5), GREY_D, mat=1)
    m.add(rbox((3, 0, 0), (2, 2.5, 2.5), 0.5), GREY_D, mat=1, k=0.5)
    m.add(cut(cyl((26, 0, 0), 24.5, 2.2, axis=1), cyl((26, 0, 0), 22.2, 5, axis=1)), GREY_D, mat=1, k=0.6)
    return m.build(voxel=0.35, target_tris=1500, ao=False)


def baseboard():
    """Wall: pivot = bottom wall-contact centre. Dark rubber cove base strip 200 long (Y), 12 tall, 2.5 deep."""
    m = Model("SM_Baseboard")
    m.add(rbox((1.25, 0, 6), (1.25, 100, 6), 0.6), "#3b3f45", paint=GRIMEY(0.1, 8, 4))
    m.add(cyl((1.5, 0, 1.2), 1.3, 100, axis=1), "#3b3f45", k=1)                      # cove toe
    return m.build(voxel=0.4, target_tris=800, ao=False)


def floor_drain():
    """Floor: pivot centre. Round grate dia 30, ~1 thick, slotted."""
    m = Model("SM_FloorDrain")
    slots = lambda p, c: c * np.where(((np.hypot(p[:, 0], p[:, 1]) < 12.5) & ((p[:, 0] % 3) < 1.3) & (p[:, 2] > 0.6))[:, None], 0.2, 1.0)
    m.add(cyl((0, 0, 0.5), 15, 0.5, round_=0.4), "#8d959c", mat=1, paint=slots)
    m.add(torus((0, 0, 0.9), 14, 0.6), "#6c7882", mat=1, k=0.3)
    return m.build(voxel=0.25, target_tris=1500, ao=False)


def wet_floor_sign():
    """Floor: pivot bottom centre. Yellow A-frame janitor sign ~60 tall; faces +X and -X; black slip figure."""
    m = Model("SM_WetFloorSign")
    fig = lambda p, c: np.where(((np.hypot(p[:, 1], p[:, 2] - 40) < 4) | (np.abs(p[:, 1] + (p[:, 2] - 30) * 0.4) < 1.6) &
                                 (p[:, 2] > 18) & (p[:, 2] < 38))[:, None], INK, c)
    for s in (-1, 1):
        m.add(xform(rbox((s * 6, 0, 30), (0.8, 15, 30), 2), rot_deg_y=-s * 11, about=(0, 0, 60)), "#ffd23f", paint=fig, k=1.5)
    m.add(cyl((0, 0, 60), 2, 15, round_=1, axis=1), "#ffd23f", k=2)
    m.add(rbox((0, 0, 62), (2, 5, 2), 1), "#2a2a30", k=1)                              # handle
    return m.build(voxel=0.35, target_tris=2500)


def trash_bin():
    """Floor: pivot bottom centre. Grey-green bin with a swing lid, ~70 tall."""
    m = Model("SM_TrashBin")
    m.add(cyl((0, 0, 32), 22, 32, round_=4), "#5f8f6f", paint=GRIMEY(0.1, 5, 2))
    for z in (12, 52):
        m.add(torus((0, 0, z), 22, 1.2), "#4d7a5c", k=1)
    m.add(ellipsoid((0, 0, 66), (23.5, 23.5, 6)), "#4d7a5c", mat=1, k=1.5)
    m.add(rbox((0, 0, 68), (7, 3, 3), 1.2), "#f4f1ea", k=0.5)                          # swing flap
    return m.build(voxel=0.5, target_tris=2500)


def pallet():
    """Floor: pivot bottom centre. Wood pallet 120 (X) x 100 (Y) x 14."""
    m = Model("SM_Pallet")
    w = lambda p, c: c * (0.85 + 0.3 * noise(p * np.array([0.2, 1, 1]), 3, 7))[:, None]
    for y in (-44, -22, 0, 22, 44):
        m.add(rbox((0, y, 13), (60, 5, 1), 0.4), "#c99560", paint=w, k=0.3)
    for y in (-45, 0, 45):
        for x in (-52, 0, 52):
            m.add(rbox((x, y, 7.5), (6, 4.5, 4.5), 0.6), "#a87a4b", paint=w, k=0.3)
        m.add(rbox((0, y, 1.2), (60, 5, 1.2), 0.4), "#a87a4b", paint=w, k=0.3)
    return m.build(voxel=0.5, target_tris=3000)


def eye_wash():
    """Wall: pivot = wall contact centre (bowl height). Green bowl on a pipe, two nozzles, push flag."""
    m = Model("SM_EyeWash")
    m.add(capsule((3, 0, -60), (3, 0, 20), 1.8), GREY_D, mat=1)
    m.add(capsule((3, 0, 0), (14, 0, 0), 1.8), GREY_D, mat=1, k=1)
    bowl = cut(ellipsoid((18, 0, 2), (12, 12, 6)), ellipsoid((18, 0, 5), (10.5, 10.5, 6)))
    m.add(bowl, "#3fa34d", mat=1, k=1)
    for y in (-3.5, 3.5):
        m.add(cyl((18, y, 2.5), 1.4, 2.5, round_=0.5), "#ffc935", mat=1, k=0.5)
    m.add(capsule((14, 0, -2), (22, 9, -6), 0.8), GREY_D, mat=1, k=0.5)
    m.add(rbox((22, 12, -6), (0.6, 4, 2.5), 0.5), "#3fa34d", k=0.5)
    return m.build(voxel=0.3, target_tris=2500)


def bulletin():
    """Wall: pivot = wall contact centre. Cork board 120 wide (Y) x 80 tall, faces +X, pinned papers."""
    m = Model("SM_Bulletin")
    cork = hexcol("#c98f55")
    m.add(rbox((1.5, 0, 0), (1.5, 60, 40), 1.2), WOOD_D,
          paint=lambda p, c: np.where(((np.abs(p[:, 1]) < 56) & (np.abs(p[:, 2]) < 36) & (p[:, 0] > 2))[:, None],
                                      cork * (0.82 + 0.3 * noise(p, 1.5, 9))[:, None], c))
    rng = np.random.default_rng(3)
    cols = ["#fffef6", "#fff4b8", "#bde4ff", "#ffd1dc", "#ffffff", "#d6f5c9", "#ffffff", "#e8d5ff"]
    for i, col in enumerate(cols):
        y = -42 + i * 12 + rng.uniform(-3, 3)
        z = rng.uniform(-18, 18)
        h = rng.uniform(8, 13)
        m.add(xform(rbox((3.3, y, z), (0.3, 6.5, h), 0.2), rot_deg_x=rng.uniform(-8, 8), about=(3.3, y, z)), col, k=0.2,
              paint=lambda p, c: c * np.where(((p[:, 2] * 2.2) % 3 < 0.5)[:, None], 0.75, 1.0))
        m.add(sphere((4.1, y, z + h - 1.5), 1.1), RED_X if i % 2 else "#3a7bd5", mat=1, k=0.2)
    return m.build(voxel=0.4, target_tris=3500)


# ======================================================================= crafting props
def screwdriver():
    """Pivot: middle. ~22 long along X, tip at +X: yellow/black handle, steel shaft."""
    m = Model("SM_Screwdriver")
    grip = lambda p, c: np.where(((p[:, 0] % 2.4) < 0.9)[:, None] & (p[:, 0] < -2)[:, None], INK, c)
    m.add(capsule((-11, 0, 0), (-1, 0, 0), 1.9, 1.6), "#ffc935", mat=1, paint=grip)
    m.add(capsule((-1, 0, 0), (10, 0, 0), 0.55), STEEL, mat=1, k=0.5)
    m.add(rbox((10.8, 0, 0), (0.8, 0.9, 0.2), 0.1), STEEL, mat=1, k=0.3)
    return m.build(voxel=0.12, target_tris=1500)


def _flashlight(m):
    ribs = lambda p, c: c * np.where((((p[:, 0] % 1.6) < 0.5) & (p[:, 0] < -2))[:, None], 0.55, 1.0)
    m.add(capsule((-11, 0, 0), (6, 0, 0), 2.1), "#2a2a30", mat=1, paint=ribs)
    m.add(cyl((8.5, 0, 0), 3.2, 3.2, round_=1, axis=0), "#ffc935", mat=1, k=1.2)
    m.add(cyl((11.8, 0, 0), 2.6, 0.3, round_=0.2, axis=0), "#fff6c8", mat=2, k=0.3)
    m.add(rbox((-1, 0, 2.1), (1.2, 0.8, 0.4), 0.3), "#e0413f", mat=1, k=0.3)          # button


def flashlight():
    """Pivot: middle. ~24 long along X, lens at +X."""
    m = Model("SM_Flashlight")
    _flashlight(m)
    return m.build(voxel=0.15, target_tris=1500)


def tape_light():
    """Pivot: middle. SM_Flashlight wrapped in two bands of duct tape (sticks a light anywhere)."""
    m = Model("SM_TapeLight")
    _flashlight(m)
    for x in (-8, -2):
        m.add(cyl((x, 0, 0), 2.6, 1.7, round_=0.3, axis=0), "#a9b0b8", k=0.3,
              paint=lambda p, c: c * (0.92 + 0.16 * noise(p, 0.6, 11))[:, None])
    m.add(rbox((-5, 0, -2.6), (5, 2.5, 0.3), 0.2), "#a9b0b8", k=0.3)                  # a flap of tape hanging off
    return m.build(voxel=0.15, target_tris=1800)


def duct_tape():
    """Pivot: centre. Silver-grey roll dia 12, height 5."""
    m = Model("SM_DuctTape")
    m.add(cut(cyl((0, 0, 0), 6, 2.5, round_=0.8), cyl((0, 0, 0), 3.4, 5)), "#a9b0b8", mat=1,
          paint=lambda p, c: c * (0.92 + 0.12 * noise(p, 0.8, 2))[:, None])
    m.add(cut(cyl((0, 0, 0), 3.4, 2.4, round_=0.3), cyl((0, 0, 0), 2.9, 5)), "#c8a878", k=0.3)   # cardboard core
    return m.build(voxel=0.12, target_tris=1500)


def polaroid_busted():
    """Pivot: centre. Cream Polaroid ~14 (X) x 12 (Y) x 10, cracked, with tape bits; lens at +X."""
    m = Model("SM_PolaroidBusted")
    crack = lambda p, c: np.where(((np.abs(p[:, 1] + 3 - 0.8 * np.sin(p[:, 2] * 1.6) - 0.35 * p[:, 2]) < 0.28)
                                   & (p[:, 2] > -1))[:, None], INK, c)
    m.add(rbox((0, 0, 0), (7, 6, 5), 1.8), "#f3ebdd", paint=crack)
    m.add(rbox((0.2, 0, -2.6), (7.1, 6.1, 1.2), 0.6), "#2b2b35", k=0.4)
    m.add(cyl((7.2, 1.5, 0.5), 2.8, 1.4, round_=0.5, axis=0), "#2b2b35", mat=1, k=0.6)
    m.add(cyl((8.4, 1.5, 0.5), 1.8, 0.4, round_=0.2, axis=0), "#5aa7d6", mat=1, k=0.2)
    for i, c in enumerate(("#ff5a5a", "#ffc43d", "#4cc9f0")):
        m.add(rbox((7.05, -4.2 + i * 1.3, 3), (0.2, 0.55, 1.2), 0.1), c, k=0.1)
    m.add(xform(rbox((3, -3.5, 5.1), (4, 1.1, 0.25), 0.1), rot_deg_z=25, about=(3, -3.5, 5.1)), "#a9b0b8", k=0.2)  # tape
    return m.build(voxel=0.1, target_tris=2500)


def memo():
    """Pivot: centre. A folded paper note ~15 (X) x 10 (Y), lying flat."""
    m = Model("SM_Memo")
    lines = lambda p, c: c * np.where((((p[:, 0] % 1.6) < 0.35) & (np.abs(p[:, 1]) < 3.6) & (p[:, 2] > 0.3))[:, None], 0.6, 1.0)
    m.add(xform(rbox((-3.7, 0, 0.6), (3.7, 5, 0.12), 0.1), rot_deg_y=8, about=(0, 0, 0.2)), "#fffef6", paint=lines)
    m.add(xform(rbox((3.7, 0, 0.6), (3.7, 5, 0.12), 0.1), rot_deg_y=-8, about=(0, 0, 0.2)), "#fffef6", paint=lines)
    return m.build(voxel=0.1, target_tris=1200, ao=False)


def polaroid_held():
    """Pivot: centre. The taped-up Polaroid in the janitor's hands (view model): X forward (lens), Y right, Z up,
    about 14 x 22 x 15. The back faces the player: viewfinder, the red shutter button on top, the duct-tape wrap and
    the crack it holds shut; the front has the lens, the rainbow stripe and the flash window."""
    m = Model("SM_PolaroidHeld")
    cream, ink = hexcol("#F3EBDD"), hexcol("#2B2B35")
    rain = [hexcol("#FF5A5A"), hexcol("#FFC43D"), hexcol("#4CC9F0")]

    def body_paint(p, c):
        out = np.where((p[:, 2] < -1.8)[:, None], ink, cream)
        front = (p[:, 0] > 6.2) & (np.abs(p[:, 2] - 3.8) < 2.4) & (p[:, 1] > -9.5) & (p[:, 1] < -3.5)
        k = np.clip(((p[:, 1] + 9.5) / 2.0).astype(int), 0, 2)
        return np.where(front[:, None], np.array(rain)[k], out)
    m.add(rbox((0, 0, 0), (7, 11, 7.5), 2.6), cream, paint=body_paint)
    m.add(cyl((8.0, 2.5, 1.0), 4.8, 1.6, round_=0.8, axis=0), "#2B2B35", k=0.8)                  # lens barrel
    m.add(cyl((9.5, 2.5, 1.0), 3.3, 0.5, round_=0.3, axis=0), "#5AA7D6", mat=1, k=0.4)         # glass
    m.add(rbox((7.3, -7.6, 5.4), (0.5, 2.4, 1.3), 0.4), "#FFFFFF", mat=2, k=0.4)                # flash window
    m.add(rbox((6.9, 0, -6.0), (0.6, 8.5, 0.5), 0.3), "#111116", k=0.3)                         # film slot
    m.add(rbox((-7.2, 6.0, 4.6), (0.9, 2.5, 1.7), 0.7), "#2B2B35", k=0.6)                      # viewfinder
    m.sub(rbox((-8.2, 6.0, 4.6), (0.8, 1.6, 0.9), 0.3), k=0.3, col="#5AA7D6")
    m.add(cyl((2.5, 7.4, 7.7), 1.7, 0.9, round_=0.5), "#E0413F", mat=1, k=0.5)                 # shutter button
    # the duct tape round the cracked side, a little crooked
    tape = inter(xform(rbox((0, -3.2, 0), (7.6, 2.6, 8.1), 2.7), 0, 0, 12, about=(0, -3.2, 0)),
                 xform(rbox((0, -3.2, 0), (20, 2.3, 20)), 0, 0, 12, about=(0, -3.2, 0)))
    m.add(tape, "#A9B0B8", k=0.3, paint=lambda p, c: c * (0.9 + 0.1 * noise(p, 2.0, 5))[:, None])
    # the crack, peeking out from under the tape on the back
    for a, b in (((-7.1, -9.5, 2.5), (-7.1, -7.4, 0.6)), ((-7.1, -7.4, 0.6), (-7.1, -8.6, -1.2)),
                 ((-7.1, -8.6, -1.2), (-7.1, -6.0, -2.6))):
        m.sub(capsule(a, b, 0.32), k=0.15, col="#5a4f45")
    return m.build(voxel=0.22, target_tris=6000, ao_scale=0.15)


def toilet():
    """Floor: pivot bottom centre of the bowl's footprint, ~72 (X) x 42 (Y) x 80. Faces +X (you sit facing +X); the
    tank backs onto the wall at about x = -34. Porcelain, a black seat, a chrome flush lever on the tank's left."""
    m = Model("SM_Toilet")
    POR = "#f3f2ec"
    m.add(rbox((-27, 0, 60), (9, 20, 18), 3), POR, mat=1)                              # tank
    m.add(rbox((-27, 0, 79), (10.5, 21.5, 2), 1.5), POR, mat=1, k=1)                     # tank lid
    m.add(rbox((-8, 0, 12), (14, 11, 12), 6), POR, mat=1, k=4)                           # pedestal
    m.add(ellipsoid((4, 0, 32), (24, 18, 12)), POR, mat=1, k=4)                          # bowl
    m.sub(ellipsoid((6, 0, 40), (18, 13, 10)), k=2, col="#dcdcd4")                       # the inside
    m.add(rbox((6, 0, 31), (14, 9, 1), 1), "#a9c7d6", k=1)                               # water
    m.add(torus((6, 0, 45), 16, 2.2), "#2a2a30", mat=1, k=0.5)                            # seat
    m.add(capsule((-30, -18, 72), (-30, -24, 72), 1.2), "#c8ccd4", mat=1, k=0.5)        # flush lever
    return m.build(voxel=0.45, target_tris=5000)


def sink():
    """Floor: pivot bottom centre of the pedestal, ~50 (Y) x 42 (X) x 86. Basin faces +X; its back is at x = -21
    (against the wall). A chrome tap and two knobs."""
    m = Model("SM_Sink")
    POR = "#f3f2ec"
    m.add(cyl((0, 0, 36), 9, 36, round_=4), POR, mat=1)                                  # pedestal
    m.add(rbox((0, 0, 80), (20, 25, 7), 6), POR, mat=1, k=4)                             # basin
    m.sub(ellipsoid((4, 0, 88), (14, 19, 9)), k=2, col="#dcdcd4")
    m.add(capsule((-15, 0, 87), (-15, 0, 95), 1.6), "#c8ccd4", mat=1, k=0.5)            # tap
    m.add(capsule((-15, 0, 95), (-6, 0, 94), 1.4), "#c8ccd4", mat=1, k=0.5)
    for y in (-9, 9):
        m.add(sphere((-16, y, 89), 2.2), "#c8ccd4", mat=1, k=0.5)
    return m.build(voxel=0.45, target_tris=3500)


BUILDERS = {
    "SM_CowBody": cow_body, "SM_CowHead": cow_head, "SM_CowLeg": cow_leg, "SM_CowTail": cow_tail,
    "SM_Poop": poop, "SM_PoopSplat": poop_splat,
    "SM_ClawTrolley": claw_trolley, "SM_ClawHub": claw_hub, "SM_ClawProng": claw_prong,
    "SM_GrinderBody": grinder_body, "SM_GrinderRoller": grinder_roller,
    "SM_Vat": vat, "SM_VatStand": vat_stand, "SM_GooStream": goo_stream, "SM_MixerTank": mixer_tank,
    "SM_MixerPaddle": mixer_paddle, "SM_GooSurface": goo_surface,
    "SM_Can": can, "SM_ConveyorSeg": conveyor_seg, "SM_MeatBlob": meat_blob,
    "SM_CanOpen": can_open, "SM_CanLid": can_lid, "SM_CanHopper": can_hopper, "SM_CanStack": can_stack,
    "SM_SackStack": sack_stack, "SM_ChemFiller": chem_filler, "SM_MeatFiller": meat_filler,
    "SM_PowderDoser": powder_doser, "SM_Seamer": seamer, "SM_SeamerHead": seamer_head, "SM_MeatPump": meat_pump,
    "SM_PenRail": pen_rail, "SM_Trough": trough,
    "SM_Lamp": lamp, "SM_PipeElbow": pipe_elbow, "SM_PipeStraight": pipe_straight,
    "SM_Shelf": shelf, "SM_Bucket": bucket, "SM_Mop": mop, "SM_Laptop": laptop, "SM_Desk": desk,
    "SM_Crate": crate, "SM_Barrel": barrel, "SM_Chair": chair, "SM_Corkboard": corkboard, "SM_Radio": radio,
    "SM_Glove": glove, "SM_Supervisor": supervisor, "SM_AlienForm": alien_form,
    "SM_Extinguisher": extinguisher, "SM_ElecBox": elec_box, "SM_JunctionBox": junction_box, "SM_Conduit": conduit,
    "SM_ConduitClamp": conduit_clamp, "SM_Vent": vent, "SM_VentCover": vent_cover, "SM_Clock": clock,
    "SM_FirstAid": first_aid, "SM_Outlet": outlet, "SM_LightSwitch": light_switch, "SM_HoseReel": hose_reel,
    "SM_WallFan": wall_fan, "SM_PipeBracket": pipe_bracket, "SM_Baseboard": baseboard, "SM_FloorDrain": floor_drain,
    "SM_WetFloorSign": wet_floor_sign, "SM_TrashBin": trash_bin, "SM_Pallet": pallet, "SM_EyeWash": eye_wash,
    "SM_Bulletin": bulletin,
    "SM_Screwdriver": screwdriver, "SM_Flashlight": flashlight, "SM_TapeLight": tape_light, "SM_DuctTape": duct_tape,
    "SM_PolaroidBusted": polaroid_busted, "SM_PolaroidHeld": polaroid_held, "SM_Memo": memo, "SM_Toilet": toilet, "SM_Sink": sink,
}
# night three street props live in street_meshes.py (it imports only sdf, so no circular import; module level so the
# Pool workers, which re-import this file on Windows, see them too)
from street_meshes import STREET_BUILDERS  # noqa: E402
BUILDERS.update(STREET_BUILDERS)
# the refinery and the flavour lab (Dec 26)
from factory_meshes import FACTORY_BUILDERS  # noqa: E402
BUILDERS.update(FACTORY_BUILDERS)
# the new floors (Dec 30): the bioweapon arena in the basement (the Hound, its pen, the messes) and the offices and tech
# area upstairs
from floor_meshes import FLOOR_BUILDERS  # noqa: E402
BUILDERS.update(FLOOR_BUILDERS)
NEW_DETAIL = ["SM_Extinguisher", "SM_ElecBox", "SM_JunctionBox", "SM_Conduit", "SM_ConduitClamp", "SM_Vent",
              "SM_VentCover", "SM_Clock", "SM_FirstAid", "SM_Outlet", "SM_LightSwitch", "SM_HoseReel", "SM_WallFan",
              "SM_PipeBracket", "SM_Baseboard", "SM_FloorDrain", "SM_WetFloorSign", "SM_TrashBin", "SM_Pallet",
              "SM_EyeWash", "SM_Bulletin", "SM_Screwdriver", "SM_Flashlight", "SM_TapeLight", "SM_DuctTape",
              "SM_PolaroidBusted", "SM_Memo"]


def _run(name):
    mesh = BUILDERS[name]()
    tris = mesh.write_glb(os.path.join(OUT, name + ".glb"))
    return "%s %d tris" % (name, tris)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or list(BUILDERS)
    with Pool(min(10, len(names))) as pool:
        for line in pool.imap_unordered(_run, names):
            print(line, flush=True)
