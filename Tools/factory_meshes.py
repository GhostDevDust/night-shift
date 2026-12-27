"""The plant's new wings (Dec 26): the seed oil refinery off the west wall and the Natural Flavors lab off the north wall.
Machines and their moving parts, built with Tools/sdf.py. gen_meshes.py merges FACTORY_BUILDERS into BUILDERS, so
`python gen_meshes.py SM_Flaker ...` makes them. Moving parts are separate meshes whose pivots NSMachine turns them
about (Data/machines/*.json, written by Tools/make_machines.py); each docstring says where the parts go.

Unreal coords: X forward, Y right, Z up, cm. Material slots: 0 matte, 1 gloss, 2 glow.
Like street_meshes.py this imports only sdf (gen_meshes imports this module).
"""
import numpy as np

from sdf import Mesh, Model, capsule, cut, cyl, ellipsoid, fbm, hexcol, inter, noise, rbox, shell, sphere, torus, xform, _len

# palette (the plant's, plus the oil room's and the lab's)
TEAL = "#3f9c97"
TEAL_D = "#2f7473"
MINT = "#9fd8c6"
CREAM = "#f4e6c6"
YEL = "#ffc935"
STEEL = "#a9b4bd"
STEEL_D = "#6c7882"
INK = "#2a2a30"
NAVY = "#2e3c6e"
RED = "#e0413f"
ORANGE = "#ff9f43"
MUSTARD = "#e0b43c"
SILVER = "#cfd6dc"
OIL_CRUDE = "#3b2614"
OIL_GOLD = "#f2c14e"
COPPER = "#d98a52"
COPPER_D = "#a8613a"
WHITE = "#f4f4ee"
LABBLUE = "#8cc4dc"
CARD = "#c9995c"
DARK = "#262a2e"
# the eight seeds in the bins, west to east as you read the labels (make_factory_art.py draws them in this order)
SEED_COLS = ["#2b2321", "#f2c230", "#f5f1e6", "#e3c98f", "#5b5f66", "#f7f3e4", "#7a4a2a", "#c9a874"]


# ----------------------------------------------------------------- helpers
def at(f, c):
    c = np.asarray(c, float)
    return lambda p: f(p - c)


def frustum(z0, z1, r0, r1):
    """A round cone frustum along Z about the origin: radius r0 at z0 to r1 at z1."""
    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        dr = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2) - (r0 + (r1 - r0) * t)
        return np.maximum(dr * 0.9, np.maximum(z0 - p[:, 2], p[:, 2] - z1))
    return f


def frustum_box(z0, z1, h0, h1, r):
    """A square frustum (rounded) about the origin: half-width h0 at z0 to h1 at z1."""
    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        h = h0 + (h1 - h0) * t
        q = np.abs(p[:, :2]) - (h - r)[:, None]
        d2 = _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
        dz = np.maximum(z0 - p[:, 2], p[:, 2] - z1)
        return np.maximum(d2 * 0.9, dz)
    return f


def below(f, z):
    """f, only under the plane z."""
    return lambda p: np.maximum(f(p), p[:, 2] - z)


def above(f, z):
    return lambda p: np.maximum(f(p), z - p[:, 2])


def around_z(fn, count, phase=0.0):
    """Repeat a primitive built on the +X side round the Z axis."""
    step = 2 * np.pi / count

    def f(p):
        a = np.arctan2(p[:, 1], p[:, 0]) - phase
        a = a - step * np.round(a / step)
        r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2)
        return fn(np.stack([r * np.cos(a), r * np.sin(a), p[:, 2]], -1))
    return f


def around_y(fn, count, phase=0.0):
    """Repeat a primitive built on the +X side round the Y axis (in the XZ plane)."""
    step = 2 * np.pi / count

    def f(p):
        a = np.arctan2(p[:, 2], p[:, 0]) - phase
        a = a - step * np.round(a / step)
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        return fn(np.stack([r * np.cos(a), p[:, 1], r * np.sin(a)], -1))
    return f


def around_x(fn, count, phase=0.0):
    """Repeat a primitive built on the +Y side round the X axis (in the YZ plane)."""
    step = 2 * np.pi / count

    def f(p):
        a = np.arctan2(p[:, 2], p[:, 1]) - phase
        a = a - step * np.round(a / step)
        r = np.sqrt(p[:, 1] ** 2 + p[:, 2] ** 2)
        return fn(np.stack([p[:, 0], r * np.cos(a), r * np.sin(a)], -1))
    return f


def helix(r_out, pitch, thick, half_len):
    """A screw flight along X: a thin helical blade out to r_out, one turn every pitch cm, x within +-half_len."""
    def f(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        a = np.arctan2(z, y)
        r = np.sqrt(y * y + z * z)
        u = x - pitch * a / (2 * np.pi)
        dx = np.abs(np.mod(u + pitch / 2, pitch) - pitch / 2)
        lead = np.arctan2(pitch, 2 * np.pi * np.maximum(r, 1.0))
        d = np.maximum(dx * np.cos(lead) - thick / 2, r - r_out)
        return np.maximum(d, np.abs(x) - half_len)
    return f


def grime(amt=0.12, sc=9.0, seed=1.0):
    return lambda p, c: c * (1 - amt + amt * 2 * noise(p, sc, seed))[:, None]


def chain(*fs):
    def paint(p, c):
        for f in fs:
            c = f(p, c)
        return c
    return paint


def hazard_z(z0, z1, period=16.0):
    """Yellow and black diagonal stripes painted between heights z0 and z1."""
    y, k = hexcol(YEL), hexcol(INK)

    def paint(p, c):
        s = (np.mod((p[:, 0] + p[:, 1] + p[:, 2]) / period, 1.0) < 0.5)
        band = (p[:, 2] > z0) & (p[:, 2] < z1)
        return np.where(band[:, None], np.where(s[:, None], k, y), c)
    return paint


def seedy(col, amt=0.25, sc=1.6, seed=2.0):
    """Speckle a heap so it reads as lots of little seeds."""
    return lambda p, c: c * (1 - amt + amt * 2 * noise(p, sc, seed))[:, None]


def belt_between(m, p0, r0, p1, r1, col=INK, w=2.2):
    """A drive belt (two straight runs) round two pulleys in the XZ plane at the same y."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    d /= np.linalg.norm(d)
    perp = np.array([-d[2], 0, d[0]])
    m.add(capsule(p0 + perp * r0, p1 + perp * r1, w), col, k=0.6)
    m.add(capsule(p0 - perp * r0, p1 - perp * r1, w), col, k=0.6)


def lathe(name, prof, mat=1, n=36):
    """A surface of revolution about Z from [((r, z), colour, ao), ...] (outside on the right of travel)."""
    pts = [q for q, _, _ in prof]
    cols = [c for _, c, _ in prof]
    ao = [a for _, _, a in prof]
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
        col = hexcol(cols[i])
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
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (cr * (N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]])).sum(1) > 0
    F[flip] = F[flip][:, ::-1]
    return Mesh(name, V, F, N, C, A, np.full(len(V), mat))


def merge(name, *meshes):
    v, f, n, c, ao, mat, uv = [], [], [], [], [], [], []
    off = 0
    for m in meshes:
        v.append(m.v)
        f.append(m.f + off)
        n.append(m.n)
        c.append(m.c)
        ao.append(m.ao)
        mat.append(m.mat)
        uv.append(m.uv if m.uv is not None else np.zeros((len(m.v), 2)))
        off += len(m.v)
    return Mesh(name, np.concatenate(v), np.concatenate(f), np.concatenate(n), np.concatenate(c),
                np.concatenate(ao), np.concatenate(mat), np.concatenate(uv))


# ================================================================= the seed oil refinery
def seed_bins():
    """Pivot: floor centre of the row. Eight hopper bins in a row along X (pitch 80, x +280 .. -280), each heaped with
    its own seed and banded in its colour, over an open screw trough from x +330 to x -420 (toward -X, where the bucket
    elevator's boot takes it): trough floor z 128, the screw (SM_Auger) at (-45, 0, 145), r 14, seen through a long
    window in the trough's front (-Y) wall above z 152. Labels go on the bins' fronts (y -43) at z ~330."""
    m = Model("SM_SeedBins")
    for i, col in enumerate(SEED_COLS):
        x = 280 - 80 * i
        m.add(rbox((x, 0, 333), (37, 42, 45), 5), TEAL, paint=grime(0.08, 14, i))       # z 288..378
        m.sub(rbox((x, 0, 381), (32, 37, 27), 4), k=2, col="#24302f")                   # open top
        m.add(ellipsoid((x, 0, 362), (29, 33, 10)), col, k=3, paint=seedy(col, seed=i))  # the heap
        m.add(at(frustum_box(212, 292, 9, 36, 4), (x, 0, 0)), TEAL_D, k=3)
        m.add(cyl((x, 0, 196), 8, 22, round_=2), STEEL_D, mat=1, k=2)                  # outlet z 174..218
        m.add(rbox((x, 0, 297), (37.8, 42.8, 5), 2), col, k=1)                          # its colour band
    for x in (320, 160, 0, -160, -320):
        for y in (-41, 41):
            m.add(rbox((x, y, 144), (4.5, 4.5, 144), 1.5), STEEL_D, k=1)
    for y in (-41, 41):
        m.add(rbox((0, y, 285), (324, 4.5, 4), 1.5), STEEL_D, k=1)
    m.add(rbox((-45, 0, 148), (375, 22, 23), 4), MUSTARD, paint=grime(0.1, 10, 3))      # trough x -420..330
    m.sub(rbox((-45, 0, 168), (372, 16, 40), 3), k=1.5, col="#4a3c22")
    m.sub(rbox((-45, -22, 166), (362, 8, 14), 2), k=1.5, col="#4a3c22")                # the window, front wall
    for x in (300, 60, -180, -400):
        m.add(capsule((x, 0, 126), (x, 0, 4), 5), STEEL_D, k=3)
        m.add(rbox((x, 0, 2), (14, 18, 2), 1), STEEL_D, k=2)
    return m.build(voxel=2.0, target_tris=26000)


def auger():
    """Pivot: centre; a screw along X (x +-372), r 14, a flight every 28 cm, on a shaft. Spin about X."""
    m = Model("SM_Auger")
    m.add(helix(14, 28, 2.6, 372), STEEL, mat=1)
    m.add(cyl((0, 0, 0), 4, 378, round_=1, axis=0), STEEL_D, mat=1, k=1.5)
    return m.build(voxel=1.0, target_tris=16000, ao_scale=0.35)


def bucket_elevator():
    """Pivot: floor centre. The belt loop is in the XZ plane at y 0: pulleys at z 120 (boot) and z 690 (head), r 24;
    the buckets go up the +X run (x +24) and down the -X run. Four posts at (+-62, +-34), a back panel on +Y, the
    front (-Y) open. Boot z 0..190 (the seed trough comes in at its +X face, z 125..171, open front), head hood
    z 655..790 (open front) with a discharge spout out of its -X side at z ~720, down toward the flaker."""
    m = Model("SM_BucketElevator")
    m.add(rbox((0, 0, 95), (62, 36, 95), 6), TEAL_D)
    m.sub(rbox((0, -32, 112), (52, 20, 74), 4), k=2, col="#22302e")
    for x in (-62, 62):
        for y in (-34, 34):
            m.add(rbox((x, y, 425), (5, 5, 240), 2), MUSTARD, k=2)
    m.add(rbox((0, 33, 425), (62, 3, 240), 2), "#e7dcc0", k=2, paint=grime(0.1, 20, 5))
    for z in (300, 440, 580):
        m.add(rbox((0, 35, z), (62, 3, 3), 1), MUSTARD, k=1)
    m.add(rbox((0, 0, 700), (64, 38, 45), 8), TEAL_D)
    m.add(below(cyl((0, 0, 745), 64, 38, round_=8, axis=1), 800), TEAL_D, k=6)
    m.sub(rbox((0, -34, 694), (52, 14, 44), 4), k=2, col="#22302e")
    m.add(capsule((-58, 0, 728), (-118, 0, 702), 16, 14), STEEL_D, mat=1, k=6)
    m.sub(capsule((-84, 0, 724), (-126, 0, 699), 11, 10), k=1, col=INK)
    for x in (-24, 24):
        m.add(rbox((x, 0, 405), (1.4, 11, 285), 0.7), "#3a3a40", k=0.4)
    for z in (120, 690):
        m.add(cyl((0, 0, z), 21, 13, round_=3, axis=1), STEEL, mat=1, k=1)
        m.add(cyl((0, 0, z), 5, 40, round_=1, axis=1), STEEL_D, mat=1, k=1)
    # a ladder up the +X side
    for y in (-16, 16):
        m.add(capsule((72, y, 0), (72, y, 650), 2.5), YEL, k=1)
    m.add(lambda p: capsule((72, -16, 0), (72, 16, 0), 1.8)(np.stack([p[:, 0], p[:, 1],
          p[:, 2] - 30 * np.clip(np.round(p[:, 2] / 30), 1, 21)], -1)), YEL, k=1)
    return m.build(voxel=2.0, target_tris=22000)


def elev_bucket():
    """Pivot: where it bolts on the belt. It travels +X (its mouth faces +X), hangs off the belt toward -Z, axle on Y."""
    m = Model("SM_ElevBucket")
    m.add(rbox((0, 0, -12), (8.5, 12, 11), 3), ORANGE)
    m.sub(rbox((4.5, 0, -13), (7.5, 9.6, 8.6), 2.5), k=1, col="#7a4a1e")
    m.add(rbox((-8, 0, -1.5), (2, 12.5, 2), 0.8), STEEL_D, k=0.6)
    return m.build(voxel=0.6, target_tris=1500)


def flaker():
    """Pivot: floor centre; the front (-Y) is open. The rollers (SM_FlakeRoller) go at (+-47, 0, 175), axles on Y, the
    nip at x 0; their gears (SM_Gear) on the front ends at y -70. Seeds fall from the hopper (z 310..430) into the nip;
    flakes drop onto a tray that tips them out through the -X cheek (x -155, z ~72). Motor on +X: its pulley goes at
    (205, -88, 70), the roller's pulley at (47, -92, 175); the belt between them is part of this mesh."""
    m = Model("SM_Flaker")
    m.add(rbox((0, 0, 28), (152, 76, 28), 6), TEAL_D)
    for s in (-1, 1):
        m.add(rbox((s * 128, 0, 195), (22, 74, 140), 8), TEAL, paint=grime(0.08, 16, s + 3))
        m.add(cyl((s * 47, -2, 175), 14, 72, round_=3, axis=1), STEEL_D, mat=1, k=2)     # bearing blocks' axle line
    m.sub(rbox((-128, 0, 80), (30, 52, 16), 3), k=2, col="#22302e")                    # the tray's slot
    m.add(rbox((0, 64, 195), (108, 10, 140), 4), TEAL, k=4)
    m.add(rbox((0, -70, 52), (108, 4, 4), 1.5), YEL, k=1)
    m.add(at(frustum_box(310, 430, 32, 92, 6), (0, 0, 0)), MUSTARD, k=4, paint=grime(0.08, 12, 9))
    m.sub(at(frustum_box(326, 450, 24, 84, 4), (0, 0, 0)), k=2, col="#3a3022")
    m.add(ellipsoid((0, 0, 404), (70, 62, 14)), "#c9a24a", k=3, paint=seedy("#c9a24a"))
    m.add(xform(rbox((-75, 0, 84), (82, 50, 2.5), 1.2), rot_deg_y=-9.0, about=(-75, 0, 84)), STEEL, mat=1, k=1)
    m.add(cyl((205, -28, 70), 34, 42, round_=6, axis=1), NAVY)
    m.add(rbox((205, -28, 18), (40, 44, 18), 4), TEAL_D)
    for i in range(7):
        m.add(cyl((205, -28 + (i - 3) * 9, 70), 36, 1.6, round_=0.8, axis=1), "#26335c", k=0.8)
    belt_between(m, (205, -88, 70), 16, (47, -88, 175), 28)
    return m.build(voxel=2.2, target_tris=26000)


def flake_roller():
    """Pivot: centre; axle along Y (y -55..55), r 44, fluted; a hub, six bolts and a yellow wedge on the front (-Y) end
    so the turning shows; shaft stubs out to y +-72."""
    m = Model("SM_FlakeRoller")

    def flutes(p, c):
        a = np.arctan2(p[:, 2], p[:, 0])
        return c * (0.86 + 0.14 * (np.cos(a * 24) > 0.3))[:, None]

    def wedge(p, c):
        a = np.degrees(np.arctan2(p[:, 2], p[:, 0]))
        hit = (p[:, 1] < -53) & (np.abs(a - 90) < 16) & (np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2) > 18)
        return np.where(hit[:, None], hexcol(YEL), c)
    m.add(cyl((0, 0, 0), 44, 55, round_=4, axis=1), STEEL, mat=1, paint=chain(flutes, wedge))
    m.add(cyl((0, 0, 0), 8, 72, round_=2, axis=1), STEEL_D, mat=1, k=2)
    m.add(cyl((0, -55, 0), 16, 3, round_=1.5, axis=1), STEEL_D, mat=1, k=1)
    for k in range(6):
        a = k * np.pi / 3 + 0.5
        m.add(sphere((30 * np.cos(a), -55.5, 30 * np.sin(a)), 3.2), INK, k=1)
    return m.build(voxel=1.1, target_tris=9000)


def gear():
    """Pivot: centre; axle along Y, faces +-Y. Pitch radius 47 (tips ~52), 16 teeth, 12 thick, a hub and four holes
    so the turning reads. Two 94 apart mesh (offset one by half a tooth, 11.25 degrees)."""
    m = Model("SM_Gear")

    def teeth(p):
        a = np.arctan2(p[:, 2], p[:, 0])
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        tooth = np.clip(np.cos(a * 16) * 1.7, -1, 1)
        d = (r - (47 + 5.0 * tooth)) * 0.55
        return np.maximum(d, np.abs(p[:, 1]) - 6)
    m.add(teeth, MUSTARD)
    m.sub(around_y(lambda q: cyl((27, 0, 0), 8, 10, axis=1)(q), 4, np.pi / 4), k=1, col="#7a5a1e")
    m.add(cyl((0, 0, 0), 14, 8.5, round_=2, axis=1), STEEL_D, mat=1, k=1.5)
    m.add(cyl((0, 0, 0), 5, 11, round_=1, axis=1), INK, k=1)
    return m.build(voxel=0.9, target_tris=7000)


def pulley():
    """Pivot: centre; axle along Y. r 30 with a groove, five spokes and a hub (scale it for a small one)."""
    m = Model("SM_Pulley")
    m.add(cut(cyl((0, 0, 0), 30, 6, round_=1.5, axis=1), cyl((0, 0, 0), 23, 10, axis=1)), RED, k=1)
    m.sub(torus((0, 0, 0), 31.5, 3.0, axis=1), k=1, col="#7a1f1f")
    m.add(around_y(lambda q: capsule((7, 0, 0), (24, 0, 0), 3.2)(q), 5), YEL, k=1.5)
    m.add(cyl((0, 0, 0), 8, 7.5, round_=2, axis=1), STEEL_D, mat=1, k=1.5)
    return m.build(voxel=0.8, target_tris=5000)


INC_ANG, INC_LEN = 40.0, 535.0


def _inc(t, up=0.0):
    a = np.radians(INC_ANG)
    n = np.array([-np.sin(a), 0, np.cos(a)])
    return np.array([t * np.cos(a), 0, 78 + t * np.sin(a)]) + n * up


def incline_conveyor():
    """Pivot: floor under the tail (low) end. A belt rising 40 degrees toward +X: the belt's top runs from
    (0, 0, 78) to (410, 0, 422) (535 along it). Side rails, three legs, a drum at each end."""
    m = Model("SM_InclineConveyor")
    a = np.degrees(np.radians(INC_ANG))
    c = _inc(INC_LEN / 2, -4)
    m.add(xform(rbox(c, (INC_LEN / 2 + 8, 30, 4), 2), rot_deg_y=-a, about=c), "#4b5058")
    for s in (-1, 1):
        cr = _inc(INC_LEN / 2, 3) + np.array([0, s * 34, 0])
        m.add(xform(rbox(cr, (INC_LEN / 2 + 10, 3, 9), 2), rot_deg_y=-a, about=cr), YEL, k=2)
    for t in (50, 270, 480):
        top = _inc(t, -8)
        for s in (-1, 1):
            m.add(capsule((top[0], s * 28, top[2]), (top[0], s * 28, 4), 4.5), TEAL_D, k=3)
            m.add(rbox((top[0], s * 28, 2), (10, 9, 2), 1), STEEL_D, k=2)
    for t in (0, INC_LEN):
        d = _inc(t, -13)
        m.add(cyl(d, 13, 33, round_=3, axis=1), STEEL, mat=1, k=2)
    return m.build(voxel=1.8, target_tris=12000)


def cooker():
    """Pivot: floor centre. A stack cooker: three steam kettles (r 105) on four legs, z 90..372 with yellow flanges, a
    domed top with the drive (gearbox z 400..450; its output coupling, a part, at (0, 0, 462)), the inlet chute on +X
    at (72, 0, 410) and the outlet spout on -X at (-118, 0, 125). Vent stacks on top at (-38, 48, 455) and
    (36, -52, 450) (steam). A gauge boss on the front of the middle kettle at (0, -106, 228)."""
    m = Model("SM_Cooker")
    for (x, y) in ((80, 80), (-80, 80), (80, -80), (-80, -80)):
        m.add(capsule((x, y, 4), (x * 0.95, y * 0.95, 100), 7), TEAL_D, k=4)
        m.add(rbox((x, y, 2), (13, 13, 2), 1), STEEL_D, k=2)
    for i, z in enumerate((135, 229, 323)):
        m.add(cyl((0, 0, z), 105, 45, round_=6), TEAL_D if i != 1 else TEAL, k=3, paint=grime(0.08, 18, i))
    for z in (90, 182, 276, 370):
        m.add(cyl((0, 0, z), 109, 3.5, round_=1.5), YEL, k=1)
    m.add(above(ellipsoid((0, 0, 370), (105, 105, 34)), 368), TEAL_D, k=4)
    m.add(rbox((0, 0, 425), (36, 30, 26), 5), NAVY, k=4)
    m.add(cyl((46, 0, 425), 17, 22, round_=4, axis=0), NAVY, k=3)
    m.add(cyl((72, 0, 412), 18, 28, round_=3), MUSTARD, k=4)
    m.sub(cyl((72, 0, 432), 12, 20), k=1, col="#3a3022")
    m.add(capsule((-100, 0, 128), (-122, 0, 122), 14), STEEL_D, mat=1, k=4)
    m.sub(cyl((-124, 0, 122), 9, 6, axis=0), k=1, col=INK)
    for (x, y, h) in ((-38, 48, 455), (36, -52, 450)):
        m.add(cyl((x, y, (h + 380) / 2), 9, (h - 380) / 2, round_=2), STEEL, mat=1, k=4)
        m.add(cyl((x, y, h), 12, 3, round_=1.2), STEEL_D, mat=1, k=1)
    m.add(cyl((0, -106, 228), 20, 4, round_=1.5, axis=1), STEEL_D, k=2)
    return m.build(voxel=2.2, target_tris=24000)


def expeller():
    """Pivot: floor centre; the barrel runs along X at z 135, x -170..150: a cage of bars and rings you can see the
    screw (SM_PressScrew, at (-10, 0, 135)) turn through. Cooked flakes go in the feed hopper at x +118 (top z 330);
    oil drips from the cage into the tray on the bed (oil surface z 73); press cake comes out of the choke at
    x -205, z 128. The gearbox (x 170..260) takes the big pulley at (215, -64, 205); the motor's at (330, -64, 70)."""
    m = Model("SM_Expeller")
    m.add(rbox((40, 0, 37), (235, 58, 37), 6), TEAL_D, paint=grime(0.1, 14, 2))
    m.sub(rbox((-10, 0, 82), (172, 42, 10), 3), k=2, col="#2a1a0d")
    m.add(rbox((-10, 0, 71.5), (171, 41, 1.5), 1), OIL_CRUDE, mat=1, k=1)
    for x in (-160, 138):
        m.add(rbox((x, 0, 100), (10, 44, 27), 3), TEAL, k=3)
    for x in np.arange(-170, 151, 40):
        m.add(torus((x, 0, 135), 35, 4.5, axis=0), STEEL_D, mat=1, k=1.5)
    bars = around_x(lambda q: capsule((-170, 35, 0), (150, 35, 0), 2.4)(q), 12, 0.13)
    m.add(lambda p: bars(p - np.array([0, 0, 135.0])), STEEL, mat=1, k=1)
    m.add(cyl((118, 0, 205), 24, 40, round_=3), MUSTARD, k=4)
    m.add(at(frustum(245, 330, 24, 58), (118, 0, 0)), MUSTARD, k=5)
    m.sub(at(frustum(262, 345, 16, 52), (118, 0, 0)), k=2, col="#3a2a18")
    m.add(ellipsoid((118, 0, 318), (46, 46, 10)), "#b98a3e", k=3, paint=seedy("#b98a3e", seed=4))
    m.add(capsule((-168, 0, 135), (-198, 0, 128), 30, 16), STEEL_D, mat=1, k=4)
    m.sub(cyl((-204, 0, 128), 10, 8, axis=0), k=1, col="#2a1a0d")
    m.add(rbox((215, 0, 170), (45, 52, 96), 8), NAVY, k=6)
    m.add(cyl((215, -56, 205), 12, 6, axis=1), STEEL_D, k=2)
    m.add(cyl((330, -18, 70), 30, 38, round_=6, axis=1), NAVY)
    m.add(rbox((330, -18, 20), (36, 40, 20), 4), TEAL_D)
    belt_between(m, (330, -66, 70), 12, (215, -66, 205), 29)
    return m.build(voxel=2.0, target_tris=30000)


def press_screw():
    """Pivot: centre; along X (x +-160), flights to r 29 every 30 cm; the shaft thickens toward -X (the squeeze).
    Spin about X."""
    m = Model("SM_PressScrew")
    m.add(helix(29, 30, 4.5, 160), STEEL, mat=1)
    m.add(capsule((162, 0, 0), (-162, 0, 0), 9, 19), STEEL_D, mat=1, k=2)
    return m.build(voxel=1.1, target_tris=14000, ao_scale=0.4)


def cake_cart():
    """Pivot: floor centre. A low steel tub on casters (x +-55, y +-42, z 18..80) heaped with broken press cake."""
    m = Model("SM_CakeCart")
    m.add(rbox((0, 0, 50), (55, 42, 30), 6), TEAL)
    m.sub(rbox((0, 0, 72), (49, 36, 26), 4), k=2, col="#3a2a18")
    rng = np.random.default_rng(5)
    for _ in range(18):
        c = (rng.uniform(-40, 40), rng.uniform(-28, 28), rng.uniform(58, 76))
        m.add(xform(rbox(c, (rng.uniform(6, 11), rng.uniform(5, 9), 2.5), 1.0), rng.uniform(0, 180), rng.uniform(-25, 25),
                    rng.uniform(-25, 25), about=c), "#8a6a3a", k=1.5)
    for x in (-42, 42):
        for y in (-32, 32):
            m.add(cyl((x, y, 10), 9, 4, round_=1.5, axis=1), INK, k=1)
    return m.build(voxel=1.3, target_tris=9000)


def extractor():
    """Pivot: floor centre. The solvent extractor: a sealed drum (r 170, z 50..430) on a skirt, a dome with the
    carousel's drive on top (gearbox z 465..525; its coupling, a part, at (0, 0, 530)), a manway on the front (-Y),
    a sight glass slot at (-70, -172, 160..300) (the glass is a part), a red solvent band, an inlet chute on top at
    (110, 60, 470), and a ladder up the +X side."""
    m = Model("SM_Extractor")
    m.add(cyl((0, 0, 25), 176, 25, round_=4), TEAL_D)
    m.add(cyl((0, 0, 240), 170, 190, round_=14), "#d7dde2", paint=grime(0.06, 30, 1))
    m.add(above(ellipsoid((0, 0, 428), (170, 170, 52)), 424), "#d7dde2", k=6)
    for z in (110, 250, 395):
        m.add(torus((0, 0, z), 171, 5), STEEL_D, mat=1, k=1.5)
    m.add(cyl((0, 0, 330), 171.5, 22, round_=2), RED, k=1)
    m.add(torus((60, -172, 210), 32, 6, axis=1), STEEL_D, mat=1, k=2)
    m.add(cyl((60, -170, 210), 28, 4, round_=2, axis=1), STEEL, mat=1, k=2)
    m.add(rbox((-70, -171, 230), (14, 4, 76), 3), STEEL_D, k=2)
    m.sub(rbox((-70, -175, 230), (8, 4, 68), 2), k=1, col=DARK)
    m.add(rbox((0, 0, 495), (46, 40, 30), 6), NAVY, k=6)
    m.add(cyl((52, 0, 495), 18, 30, round_=4, axis=0), NAVY, k=4)
    m.add(cyl((110, 60, 468), 22, 40, round_=3), MUSTARD, k=5)
    for y in (-22, 22):
        m.add(capsule((178, y, 0), (178, y, 470), 2.6), YEL, k=1)
    m.add(lambda p: capsule((178, -22, 0), (178, 22, 0), 2)(np.stack([p[:, 0], p[:, 1],
          p[:, 2] - 30 * np.clip(np.round(p[:, 2] / 30), 1, 15)], -1)), YEL, k=1)
    return m.build(voxel=3.0, target_tris=28000)


def hexane_tank():
    """Pivot: floor centre. A horizontal solvent tank along X (x -180..180, r 70, axis at z 115) on two saddles, white
    with a red band; a valve wheel and a gauge boss on top."""
    m = Model("SM_HexaneTank")
    m.add(capsule((-110, 0, 115), (110, 0, 115), 70), "#f1f1ec", paint=grime(0.05, 30, 8))
    m.add(cyl((0, 0, 115), 71, 20, round_=2, axis=0), RED, k=1)
    for x in (-95, 95):
        m.add(cut(rbox((x, 0, 34), (12, 56, 34), 3), cyl((x, 0, 115), 66, 20, axis=0)), TEAL_D, k=2)
    m.add(cyl((40, 0, 190), 6, 10, round_=2), STEEL, mat=1, k=2)
    m.add(torus((40, 0, 201), 9, 1.8), RED, k=1)
    m.add(cyl((-40, 0, 190), 8, 8, round_=2), STEEL_D, mat=1, k=2)
    return m.build(voxel=2.4, target_tris=12000)


def process_tank():
    """Pivot: floor centre. A stainless process tank: r 75, z 70..300, a dished top with a manhole and a drive (its
    coupling, a part, at (0, 0, 356)), a cone bottom to the outlet (z 40), three legs. The front (-Y) has a slot for a
    sight glass part at (0, -76, 120..260)."""
    m = Model("SM_ProcessTank")
    m.add(cyl((0, 0, 185), 75, 115, round_=10), "#c9d2d8", paint=grime(0.06, 22, 2))
    for z in (110, 262):
        m.add(torus((0, 0, z), 76, 3.5), STEEL_D, mat=1, k=1)
    m.add(above(ellipsoid((0, 0, 298), (75, 75, 26)), 296), "#c9d2d8", k=4)
    m.add(below(frustum(40, 76, 10, 70), 76), "#c9d2d8", k=4)
    m.add(rbox((0, 0, 336), (24, 22, 18), 4), NAVY, k=4)
    m.add(cyl((38, 30, 318), 14, 6, round_=2), STEEL, mat=1, k=3)
    for k in range(3):
        a = k * 2 * np.pi / 3 + np.pi / 2
        m.add(capsule((70 * np.cos(a), 70 * np.sin(a), 120), (82 * np.cos(a), 82 * np.sin(a), 4), 6), TEAL_D, k=4)
    m.add(rbox((0, -74, 190), (10, 5, 74), 3), STEEL_D, k=2)
    m.sub(rbox((0, -78, 190), (5.5, 4, 67), 2), k=1, col=DARK)
    return m.build(voxel=2.0, target_tris=16000)


def separator():
    """Pivot: floor centre. A disc-stack separator: a navy frame (z 0..92), the bowl casing (z 92..168), and on top the
    bowl that spins (SM_SepBowl at (0, 0, 168)). Oil out at +X (z 142), soapstock out at -X (z 118)."""
    m = Model("SM_Separator")
    m.add(rbox((0, 0, 46), (58, 58, 46), 8), NAVY)
    m.add(at(frustum(92, 168, 50, 64), (0, 0, 0)), STEEL, mat=1, k=4)
    m.add(torus((0, 0, 166), 64, 3.5), STEEL_D, mat=1, k=1)
    m.add(capsule((55, 0, 142), (92, 0, 136), 7), STEEL, mat=1, k=3)
    m.add(capsule((-55, 0, 118), (-92, 0, 104), 8), STEEL_D, mat=1, k=3)
    m.sub(cyl((-93, 0, 103), 5, 5, axis=0), k=1, col="#4a3010")
    m.add(rbox((60, 0, 30), (8, 30, 20), 3), "#26335c", k=2)
    return m.build(voxel=1.6, target_tris=12000)


def sep_bowl():
    """Pivot: its base (sits on the casing). A dome r 54, 48 tall with six yellow ribs and an inlet stub. Spin about Z."""
    m = Model("SM_SepBowl")
    m.add(above(ellipsoid((0, 0, 0), (54, 54, 48)), 0), STEEL, mat=1)
    m.add(around_z(lambda q: capsule((52, 0, 2), (14, 0, 46), 3.5)(q), 6), YEL, k=2)
    m.add(cyl((0, 0, 52), 9, 10, round_=2), STEEL_D, mat=1, k=3)
    return m.build(voxel=0.9, target_tris=8000)


def filter_press():
    """Pivot: floor centre; along X. The fixed head at x 175 and the tail post at x -185 carry two side bars (y +-50,
    z 190); the plates (SM_FilterPlate) hang between them at x -135..135, centre z 140; the ram housing sits beyond the
    head (x 190..300, z 140), its rod is a part. Under the plates: an open bin (z 0..58) with grey spent clay in it."""
    m = Model("SM_FilterPress")
    m.add(rbox((178, 0, 128), (14, 58, 92), 5), NAVY, k=4)
    m.add(rbox((-188, 0, 128), (12, 54, 92), 5), NAVY, k=4)
    for x in (178, -188):
        for y in (-44, 44):
            m.add(rbox((x, y, 18), (16, 10, 18), 3), TEAL_D, k=3)
    for y in (-50, 50):
        m.add(capsule((-188, y, 196), (178, y, 196), 5), STEEL, mat=1, k=2)
    m.add(cyl((245, 0, 140), 22, 58, round_=5, axis=0), YEL, k=3)
    m.add(rbox((300, 0, 90), (12, 26, 50), 3), STEEL_D, k=3)
    m.add(rbox((-5, 0, 30), (150, 56, 30), 5), TEAL)
    m.sub(rbox((-5, 0, 52), (143, 49, 26), 4), k=2, col="#555b60")
    rng = np.random.default_rng(9)
    for _ in range(16):
        c = (rng.uniform(-130, 120), rng.uniform(-38, 38), rng.uniform(30, 44))
        m.add(xform(rbox(c, (rng.uniform(8, 16), rng.uniform(8, 16), 3), 1.5), rng.uniform(0, 90), rng.uniform(-20, 20),
                    0, about=c), "#8d9296", k=2)
    return m.build(voxel=2.0, target_tris=18000)


def filter_plate():
    """Pivot: centre. A filter plate 8 thick (x) by 90 x 90 (y, z) with a raised rim and the feed eye; cream plastic,
    with lugs on top that ride the side bars (y +-50, z +56)."""
    m = Model("SM_FilterPlate")
    m.add(rbox((0, 0, 0), (4, 45, 45), 3), "#ece4cf")
    m.sub(rbox((0, 0, 0), (6, 38, 38), 3), k=1.5, col="#d6cdb4")
    m.add(rbox((0, 0, 0), (2.5, 38, 38), 2), "#d6cdb4", k=1)
    m.add(torus((0, 0, 0), 9, 2.5, axis=0), "#ece4cf", k=1)
    for y in (-50, 50):
        m.add(rbox((0, y, 52), (4, 7, 9), 2), "#ece4cf", k=2)
    return m.build(voxel=0.9, target_tris=4000)


def deodorizer():
    """Pivot: floor centre. A tall insulated column (r 85, z 60..760) on a skirt, six bands, a dome and the vapour line
    up and over +X; steam lines (red) in on -X at z 160 and 380; a ladder with a cage on +X. The front (-Y) has a slot
    for the sight glass part at (0, -86, 90..200) and a gauge boss at (0, -86, 250)."""
    m = Model("SM_Deodorizer")
    m.add(cyl((0, 0, 30), 90, 30, round_=4), TEAL_D)
    m.add(cyl((0, 0, 410), 85, 350, round_=12), SILVER, paint=grime(0.05, 40, 3))
    for z in (130, 250, 370, 490, 610, 730):
        m.add(torus((0, 0, z), 86, 3.5), "#8f9aa4", mat=1, k=1)
    m.add(above(ellipsoid((0, 0, 758), (85, 85, 40)), 756), SILVER, k=4)
    m.add(capsule((0, 0, 790), (0, 0, 860), 13), STEEL, mat=1, k=4)
    m.add(capsule((0, 0, 860), (140, 0, 860), 13), STEEL, mat=1, k=4)
    m.add(sphere((0, 0, 860), 16), STEEL_D, mat=1, k=2)
    for z in (160, 380):
        m.add(capsule((-84, 0, z), (-140, 0, z), 7), RED, k=3)
        m.add(torus((-118, 0, z + 14), 8, 1.8), RED, k=1)
    for y in (-20, 20):
        m.add(capsule((96, y, 40), (96, y, 740), 2.6), YEL, k=1)
    m.add(lambda p: capsule((96, -20, 0), (96, 20, 0), 2)(np.stack([p[:, 0], p[:, 1],
          p[:, 2] - 30 * np.clip(np.round(p[:, 2] / 30), 2, 24)], -1)), YEL, k=1)
    m.add(lambda p: np.maximum(torus((96, 0, 0), 30, 1.6)(np.stack([p[:, 0], p[:, 1],
          p[:, 2] - 70 * np.clip(np.round(p[:, 2] / 70), 4, 10)], -1)), 96 - p[:, 0]), YEL, k=1)
    m.add(rbox((0, -86, 145), (10, 5, 58), 3), STEEL_D, k=2)
    m.sub(rbox((0, -90, 145), (5.5, 4, 52), 2), k=1, col=DARK)
    m.add(cyl((0, -86, 250), 21, 4, round_=1.5, axis=1), STEEL_D, k=2)
    return m.build(voxel=2.4, target_tris=26000)


def vacuum_pump():
    """Pivot: floor centre; along X. A base (z 0..40), a finned cylinder (x 25..135, axis z 95), the crankcase
    (x -110..-20) and an open slide between them (x -20..25) where the piston rod (a part) shows. The flywheel
    (SM_Flywheel) goes on the crank at (-65, -52, 95), axle on Y."""
    m = Model("SM_VacuumPump")
    m.add(rbox((5, 0, 20), (140, 52, 20), 5), TEAL_D)
    m.add(cyl((80, 0, 95), 32, 55, round_=6, axis=0), NAVY, k=3)
    for x in range(35, 131, 12):
        m.add(cyl((x, 0, 95), 38, 2, round_=1, axis=0), "#26335c", k=1)
    m.add(rbox((-65, 0, 88), (45, 40, 50), 8), TEAL, k=4)
    for y in (-14, 14):
        m.add(rbox((2, y, 82), (24, 3, 3), 1), STEEL_D, mat=1, k=1)
    m.add(cyl((-65, -45, 95), 12, 6, round_=2, axis=1), STEEL_D, mat=1, k=2)
    m.add(capsule((80, 0, 128), (80, 0, 170), 8), STEEL, mat=1, k=3)
    m.add(capsule((80, 0, 170), (80, 60, 170), 8), STEEL, mat=1, k=3)
    return m.build(voxel=1.5, target_tris=14000)


def flywheel():
    """Pivot: centre; axle on Y. A red rim (r 56), six yellow spokes, a hub, and a crank pin on the front (-Y) face at
    r 20, straight up at rest (so the rod knows where it is)."""
    m = Model("SM_Flywheel")
    m.add(torus((0, 0, 0), 52, 7, axis=1), RED)
    m.add(around_y(lambda q: capsule((10, 0, 0), (48, 0, 0), 3.4)(q), 6, np.pi / 6), YEL, k=2)
    m.add(cyl((0, 0, 0), 12, 8, round_=2, axis=1), STEEL_D, mat=1, k=2)
    m.add(cyl((0, -9, 20), 4, 5, round_=1, axis=1), STEEL, mat=1, k=1)
    return m.build(voxel=0.9, target_tris=7000)


def _gantry(m, top, col):
    for s in (-1, 1):
        m.add(capsule((0, s * 64, 0), (0, s * 64, top), 5.5), col)
        m.add(rbox((0, s * 64, 3), (14, 12, 3), 2), STEEL_D, k=3)
    m.add(capsule((0, -64, top), (0, 64, top), 6.5), col, k=6)


def oil_filler():
    """Pivot: floor centre under the belt (belt top z 90). A gantry with a golden tank on top (z 300..375, a sight
    window on -Y) and the nozzle housing (z 200..262); the nozzle (a part) slides down out of it toward the bottles."""
    m = Model("SM_OilFiller")
    _gantry(m, 296, TEAL_D)
    m.add(rbox((0, 0, 296), (30, 66, 5), 2), TEAL_D, k=3)
    m.add(cyl((0, 0, 338), 40, 36, round_=8), CREAM, k=4)
    m.add(rbox((0, -38, 338), (12, 4, 24), 3), OIL_GOLD, mat=2, k=1)
    m.add(rbox((0, 0, 232), (22, 22, 30), 6), STEEL, mat=1, k=4)
    m.add(capsule((0, 0, 262), (0, 0, 300), 7), STEEL_D, mat=1, k=3)
    m.add(rbox((0, 64, 210), (10, 6, 12), 3), "#ff3b30", mat=2, k=2)
    return m.build(voxel=1.1, target_tris=10000)


def capper():
    """Pivot: floor centre under the belt. A gantry, a hopper heaped with red caps (z 290..350), the capping head's
    housing (z 205..260); the head (SM_SeamerHead) twists down out of it onto the bottles."""
    m = Model("SM_Capper")
    _gantry(m, 300, NAVY)
    m.add(rbox((0, 0, 232), (26, 30, 28), 7), NAVY, k=5)
    m.sub(cyl((0, 0, 204), 15, 8), k=1, col="#1e2230")
    m.add(at(frustum(285, 350, 14, 42), (-30, 0, 0)), YEL, k=4)
    m.sub(at(frustum(300, 365, 8, 36), (-30, 0, 0)), k=2, col="#7a1f1f")
    rng = np.random.default_rng(4)
    for _ in range(22):
        c = (-30 + rng.uniform(-26, 26), rng.uniform(-26, 26), rng.uniform(336, 346))
        m.add(cyl(c, 3.4, 2.2, round_=0.8), RED, k=1)
    m.add(capsule((-30, 0, 285), (0, 0, 262), 5), STEEL, mat=1, k=3)
    return m.build(voxel=0.9, target_tris=12000)


def labeler():
    """Pivot: floor centre beside the belt (on its +Y side). A box (z 0..175) whose label roll (a part, axle on Z)
    sits on top at (0, 0, 180); a pad reaches the bottles at y -40."""
    m = Model("SM_Labeler")
    m.add(rbox((0, 0, 88), (28, 24, 88), 6), TEAL)
    m.add(rbox((0, -30, 125), (18, 10, 12), 4), STEEL, mat=1, k=3)
    m.add(rbox((0, -40, 125), (14, 3, 10), 2), INK, k=1)
    m.add(cyl((0, 0, 178), 4, 6, round_=1), STEEL_D, mat=1, k=2)
    m.add(rbox((0, 25, 150), (14, 2, 14), 2), "#ff3b30", mat=2, k=1)
    return m.build(voxel=1.1, target_tris=6000)


def label_roll():
    """Pivot: its base; a roll of yellow labels on a core (r 16, 12 tall), a red stripe so the turning shows."""
    m = Model("SM_LabelRoll")

    def stripe(p, c):
        a = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
        return np.where((np.abs(a) < 14)[:, None], hexcol(RED), c)
    m.add(cut(cyl((0, 0, 6), 16, 6, round_=1.5), cyl((0, 0, 6), 6, 10)), YEL, paint=stripe)
    m.add(cut(cyl((0, 0, 6), 6.5, 6.5, round_=0.5), cyl((0, 0, 6), 4, 10)), "#c9a56a", k=0.5)
    return m.build(voxel=0.5, target_tris=4000)


def oil_bottle():
    """Pivot: bottom. A clear oil bottle, empty: r 6.5, shoulders at 19..26, neck r 2.5 to z 31."""
    T, Td = "#e3eee8", "#c5d3cc"
    prof = [((0, 0.3), Td, .6), ((5.6, 0.3), Td, .7), ((6.5, 1.3), T, .9), ((6.5, 19), T, 1), ((5.8, 22.5), T, 1),
            ((2.7, 26), T, 1), ((2.5, 29.8), T, 1), ((2.9, 30.4), T, 1), ((2.6, 31), Td, 1), ((2.0, 30.6), Td, .8),
            ((0, 30.6), Td, .8)]
    return lathe("SM_OilBottle", prof, mat=1, n=28)


def oil_fill():
    """Pivot: bottom. The oil in a filled bottle: the bottle's shape a hair bigger, golden, up to z 21."""
    G = OIL_GOLD
    prof = [((0, 0.2), G, .7), ((5.7, 0.2), G, .8), ((6.62, 1.2), G, 1), ((6.62, 19), G, 1), ((6.1, 21.2), G, 1),
            ((0, 21.2), G, 1)]
    return lathe("SM_OilFill", prof, mat=1, n=28)


def bottle_cap():
    """Pivot: bottom of the bottle. A red screw cap on the neck, z 28.6..33."""
    R, Rd = "#e0413f", "#b32f2d"
    prof = [((0, 28.6), Rd, .7), ((3.1, 28.6), Rd, .8), ((3.2, 29.2), R, 1), ((3.2, 32.4), R, 1), ((2.8, 33.0), R, 1),
            ((0, 33.0), R, 1)]
    return lathe("SM_BottleCap", prof, mat=0, n=20)


def bottle_label():
    """Pivot: bottom of the bottle. The label: a yellow band (z 6..17) round the body with a red stripe in it."""
    Y, R = "#ffc935", "#e0413f"
    prof = [((6.8, 6), Y, 1), ((6.8, 10.3), R, 1), ((6.8, 12.4), Y, 1), ((6.8, 17), Y, 1)]
    return lathe("SM_BottleLabel", prof, mat=0, n=28)


def oil_case():
    """Pivot: bottom centre. An open cardboard case (x +-30, y +-23, z 0..26) the finished bottles drop into."""
    m = Model("SM_OilCase")
    m.add(rbox((0, 0, 13), (30, 23, 13), 1.2), CARD)
    m.sub(rbox((0, 0, 18), (28.5, 21.5, 14), 0.8), k=0.6, col="#9c7340")
    m.add(rbox((0, -23, 13), (30.2, 0.8, 4), 0.5), YEL, k=0.3)
    return m.build(voxel=0.7, target_tris=3000)


def case_stack():
    """Pivot: floor centre. A pallet stacked three high with closed cases of Heart Smart oil (cardboard with a yellow
    band; the label card goes on the front): 120 x 100 x ~105."""
    m = Model("SM_CaseStack")
    m.add(rbox((0, 0, 7), (60, 50, 7), 1.5), "#c58a56")
    m.sub(rbox((0, 0, 5), (62, 40, 3.5), 1), k=1, col="#6a4a2a")

    def band(p, c):
        lz = np.mod(p[:, 2] - 14, 30)
        return np.where((np.abs(lz - 15) < 4)[:, None], hexcol(YEL), c)
    for layer in range(3):
        for i in range(4):
            for j in range(2):
                c = (-45 + i * 30, -25 + j * 50, 14 + layer * 30 + 15)
                m.add(rbox(c, (14.6, 24.6, 14.6), 1.2), CARD, k=0.5, paint=band)
    return m.build(voxel=1.0, target_tris=40000, ao_scale=0.4)


def gauge():
    """Pivot: the dial's centre on its face; faces -Y. r 18: a white face, ticks, a red zone, a steel bezel. The
    needle (SM_GaugeNeedle) goes at (0, -3.2, 0), turning about Y (0 = straight up)."""
    m = Model("SM_Gauge")

    def face(p, c):
        a = np.degrees(np.arctan2(p[:, 0], p[:, 2]))
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        tick = (r > 12.5) & (r < 15.5) & (np.abs(np.mod(a + 5, 22.5) - 5) < 2.2) & (np.abs(a) < 136)
        red = (r > 12.5) & (r < 15.5) & (a > 70) & (a < 136)
        c = np.where(tick[:, None], hexcol(INK), c)
        return np.where(red[:, None], hexcol(RED), c)
    m.add(cyl((0, 1.5, 0), 17, 1.5, round_=0.6, axis=1), "#fbfaf4", paint=face)
    m.add(torus((0, 0, 0), 17.5, 2.2, axis=1), STEEL, mat=1, k=0.6)
    m.add(cyl((0, 4, 0), 18, 3, round_=1, axis=1), STEEL_D, mat=1, k=0.8)
    return m.build(voxel=0.4, target_tris=14000)


def gauge_needle():
    """Pivot: the spindle. A thin red needle pointing up (+Z) 13 long, with a black cap."""
    m = Model("SM_GaugeNeedle")
    m.add(capsule((0, 0, -3), (0, 0, 13), 1.1, 0.4), RED)
    m.add(cyl((0, -0.6, 0), 2.2, 1, round_=0.4, axis=1), INK, k=0.4)
    return m.build(voxel=0.25, target_tris=1200)


# ================================================================= the Natural Flavors lab
def spray_dryer():
    """Pivot: floor centre. The tower: r 140, z 280..600, coning down to the outlet (z 135, r 20), the rotary valve
    (z 100..135, its star a part at (0, -24, 118)) and a spout down to z 88 (the sack under it). The atomizer housing on
    top (z 600..650) and its motor (the spinning cap is a part at (0, 0, 652)); four legs from the shoulder to the floor
    at (+-125, +-125); a porthole on the front (-Y) at z 450 (glows: it's bright in there); the hot-air duct (orange)
    leaves the top toward +X; the exhaust leaves the cone on -X at z 330 toward the cyclone."""
    m = Model("SM_SprayDryer")
    m.add(cyl((0, 0, 440), 140, 160, round_=12), WHITE, paint=grime(0.05, 40, 6))
    m.add(at(frustum(135, 282, 20, 140), (0, 0, 0)), WHITE, k=6)
    for z in (300, 440, 585):
        m.add(torus((0, 0, z), 141, 3.5), LABBLUE, mat=1, k=1)
    m.add(cyl((0, 0, 622), 42, 24, round_=6), STEEL, mat=1, k=4)
    m.add(cyl((0, 0, 604), 141, 5, round_=2), LABBLUE, k=2)
    m.add(rbox((0, 0, 118), (22, 22, 17), 4), NAVY, k=3)
    m.add(cyl((0, 0, 96), 9, 10, round_=2), STEEL, mat=1, k=2)
    m.add(torus((0, -141, 450), 30, 5, axis=1), STEEL, mat=1, k=1.5)
    m.add(cyl((0, -138, 450), 27, 3, round_=1, axis=1), "#fff4d6", mat=2, k=1)
    for (x, y) in ((125, 125), (-125, 125), (125, -125), (-125, -125)):
        m.add(capsule((x * 0.85, y * 0.85, 290), (x, y, 4), 6), LABBLUE, k=4)
        m.add(rbox((x, y, 2), (13, 13, 2), 1), STEEL_D, k=2)
    m.add(lambda p: torus((0, 0, 200), 150, 3.2)(p), LABBLUE, k=1)
    m.add(capsule((60, 0, 640), (60, 0, 700), 20), ORANGE, k=4)
    m.add(capsule((60, 0, 700), (200, 0, 700), 20), ORANGE, k=4)
    m.add(sphere((60, 0, 700), 24), "#d9822f", k=2)
    m.add(capsule((-100, 0, 330), (-190, 0, 380), 16), WHITE, k=6)
    return m.build(voxel=2.4, target_tris=26000)


def cyclone():
    """Pivot: floor centre. A cyclone: cylinder r 50 (z 380..470), cone to r 10 at z 230, its outlet pipe up out of the
    top (z 470..560), the inlet on +X at z 450, a drop leg to a little valve at z 200, three legs."""
    m = Model("SM_Cyclone")
    m.add(cyl((0, 0, 425), 50, 45, round_=6), WHITE)
    m.add(at(frustum(230, 382, 10, 50), (0, 0, 0)), WHITE, k=4)
    m.add(cyl((0, 0, 515), 18, 45, round_=3), STEEL, mat=1, k=4)
    m.add(capsule((40, 0, 450), (90, 0, 450), 15), WHITE, k=5)
    m.add(cyl((0, 0, 215), 8, 16, round_=2), STEEL, mat=1, k=2)
    m.add(rbox((0, 0, 198), (12, 12, 8), 3), NAVY, k=2)
    for k in range(3):
        a = k * 2 * np.pi / 3 + 0.3
        m.add(capsule((46 * np.cos(a), 46 * np.sin(a), 385), (70 * np.cos(a), 70 * np.sin(a), 4), 4.5), LABBLUE, k=3)
    return m.build(voxel=1.6, target_tris=12000)


def sack_scale():
    """Pivot: floor centre. A platform scale (z 0..16) with a post at the back (+Y) holding its dial boss at
    (0, 38, 118), facing -Y (the dial is SM_Gauge on the boss's face at (0, 31, 118))."""
    m = Model("SM_SackScale")
    m.add(rbox((0, 0, 8), (38, 34, 8), 3), STEEL_D)
    m.add(rbox((0, 0, 16.5), (35, 31, 1.2), 0.6), STEEL, mat=1, k=0.6)
    m.add(capsule((0, 38, 10), (0, 38, 110), 4), LABBLUE, k=3)
    m.add(cyl((0, 35, 118), 21, 4, round_=1.5, axis=1), LABBLUE, k=2)
    return m.build(voxel=0.9, target_tris=5000)


def powder_sack():
    """Pivot: bottom centre. An open paper sack (40 x 30, 56 tall) of flavour powder, a teal band, powder heaped in it."""
    m = Model("SM_PowderSack")
    m.add(rbox((0, 0, 28), (20, 15, 28), 6), "#efe6d2", paint=lambda p, c: np.where(
        (np.abs(p[:, 2] - 26) < 6)[:, None], hexcol(TEAL), c))
    m.sub(rbox((0, 0, 58), (17, 12, 8), 4), k=2, col="#e9dfc6")
    m.add(ellipsoid((0, 0, 52), (15, 10, 5)), "#f6efe0", k=2)
    return m.build(voxel=0.8, target_tris=9000)


def still():
    """Pivot: floor centre under the pot. A copper pot still: a brick firebox (z 0..80; the fire mouth on -Y glows),
    the pot (z 80..235), the helmet and swan neck over to the condenser tub at x 190 (water, and the coil in it), the
    spout at (238, 0, 62) where the distillate drips into a flask (SM_Flask at (238, 0, 0))."""
    m = Model("SM_Still")

    def bricks(p, c):
        row = np.floor(p[:, 2] / 10)
        off = np.mod(row, 2) * 10
        mortar = (np.mod(p[:, 2], 10) < 1.2) | (np.mod(p[:, 0] + p[:, 1] + off, 20) < 1.2)
        return np.where(mortar[:, None], hexcol("#d8cbb8"), c)
    m.add(rbox((0, 0, 40), (70, 70, 40), 4), "#b5523b", paint=bricks)
    m.sub(rbox((0, -66, 34), (28, 10, 20), 6), k=2, col="#ff9a2e")
    m.add(rbox((0, -60, 30), (20, 3, 12), 3), "#ffcf4a", mat=2, k=1)
    m.add(ellipsoid((0, 0, 160), (78, 78, 74)), COPPER, mat=1, k=6, paint=grime(0.1, 20, 7))
    m.add(cyl((0, 0, 238), 30, 14, round_=6), COPPER, mat=1, k=8)
    m.add(ellipsoid((0, 0, 268), (34, 34, 26)), COPPER, mat=1, k=6)
    for z in (110, 200):
        m.add(torus((0, 0, z), 74 if z == 110 else 68, 2.2), COPPER_D, mat=1, k=1)
    pts = [(10, 0, 290), (70, 0, 310), (130, 0, 300), (185, 0, 255)]
    for a, b in zip(pts, pts[1:]):
        m.add(capsule(a, b, 7.5, 6.5), COPPER, mat=1, k=4)
    m.add(cyl((200, 0, 115), 46, 75, round_=6), "#8fa7ad", k=3)
    m.sub(cyl((200, 0, 190), 40, 14), k=2, col="#7cc6d6")
    m.add(cyl((200, 0, 177), 40, 1, round_=0.5), "#7cc6d6", mat=1, k=0.5)
    m.add(capsule((185, 0, 255), (200, 0, 215), 6), COPPER, mat=1, k=3)
    m.add(capsule((238, 0, 66), (246, 0, 92), 3.5), COPPER, mat=1, k=2)
    m.add(capsule((200, 0, 92), (246, 0, 92), 3.5), COPPER, mat=1, k=2)
    return m.build(voxel=1.8, target_tris=22000)


def flask():
    """Pivot: bottom. An Erlenmeyer flask (r 10, 26 tall) with a dark amber liquid in its lower half."""
    G, L = "#dfeeee", "#7a4a1e"
    prof = [((0, 0.3), L, .7), ((9.5, 0.3), L, .8), ((10, 1.2), L, 1), ((7.6, 8), L, 1), ((7.2, 9), G, 1),
            ((3, 20), G, 1), ((3, 25.5), G, 1), ((3.6, 26.2), G, 1), ((2.4, 26.4), G, .8), ((0, 26.4), G, .8)]
    return lathe("SM_Flask", prof, mat=1, n=28)


def beaker():
    """Pivot: bottom. A lab beaker (r 6, 14 tall) half full of something pink (the flavour of the week)."""
    G, L = "#e6f2f2", "#ff7fa4"
    prof = [((0, 0.3), L, .7), ((5.8, 0.3), L, .8), ((6, 1), L, 1), ((6, 7), L, 1), ((6, 7.6), G, 1), ((6, 14), G, 1),
            ((6.6, 14.4), G, 1), ((5.6, 14.4), G, .9), ((5.6, 8), "#ff9dbb", .8), ((0, 8), "#ff9dbb", .8)]
    return lathe("SM_Beaker", prof, mat=1, n=24)


def rotovap():
    """Pivot: floor centre (it stands on a bench: add the bench top's height). A rotary evaporator: a base (z 0..12),
    the water bath (a dish r 20 of warm water, centre (-18, 0, 10)), a post up the back (+X), the motor arm leaning
    down to the bath (the flask, SM_RotoFlask, spins at (-10, 0, 34) about the arm's axis (pitch -30)), and the
    condenser coil column standing on the arm (z 50..110)."""
    m = Model("SM_Rotovap")
    m.add(rbox((0, 0, 6), (34, 22, 6), 2), WHITE)
    m.add(cyl((-18, 0, 14), 21, 8, round_=3), LABBLUE, k=2)
    m.sub(cyl((-18, 0, 22), 18, 6), k=1, col="#6fc7d9")
    m.add(capsule((22, 0, 10), (22, 0, 90), 3), STEEL, mat=1, k=2)
    m.add(xform(rbox((10, 0, 52), (16, 8, 8), 3), rot_deg_y=-30, about=(10, 0, 52)), NAVY, k=3)
    m.add(capsule((0, 0, 46), (10, 0, 52), 2.5), "#e6f2f2", mat=1, k=1)
    m.add(capsule((14, 0, 60), (14, 0, 110), 6), "#e6f2f2", mat=1, k=2)
    m.add(lambda p: torus((14, 0, 0), 6.5, 1.1)(np.stack([p[:, 0], p[:, 1],
          p[:, 2] - 6 * np.clip(np.round(p[:, 2] / 6), 11, 18)], -1)), "#9fd8e6", mat=1, k=0.6)
    m.add(sphere((30, 0, 40), 8), "#e6f2f2", mat=1, k=1)
    m.add(capsule((14, 0, 70), (30, 0, 46), 1.6), "#e6f2f2", mat=1, k=0.6)
    return m.build(voxel=0.7, target_tris=12000)


def roto_flask():
    """Pivot: where the flask meets the arm; the flask hangs down its axis (-Z, as built; the machine tilts it). A round
    flask (r 11) with pale pink liquid, a neck 10 long, a red stripe on the bulb so the spin shows."""
    m = Model("SM_RotoFlask")

    def stripe(p, c):
        a = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
        return np.where((np.abs(a) < 12)[:, None] & (p[:, 2] > -18)[:, None], hexcol(RED), c)
    m.add(capsule((0, 0, 0), (0, 0, -10), 2.6), "#e6f2f2", mat=1)
    m.add(sphere((0, 0, -21), 11), "#e6f2f2", mat=1, k=2, paint=stripe)
    m.add(below(sphere((0, 0, -21), 10.4), -22), "#ffb3c8", mat=1, k=0.5)
    return m.build(voxel=0.4, target_tris=5000)


def bench_centrifuge():
    """Pivot: bottom centre (on a bench). A benchtop centrifuge: a white body (r 22, z 0..26), its lid propped open at
    the back, a little screen on the front; the rotor (SM_CentRotor) spins in the well at (0, 0, 20)."""
    m = Model("SM_BenchCentrifuge")
    m.add(cyl((0, 0, 13), 22, 13, round_=4), WHITE)
    m.sub(cyl((0, 0, 24), 17, 10), k=1.5, col="#3a4550")
    m.add(xform(cyl((0, 21, 40), 21, 2, round_=1), rot_deg_x=-75, about=(0, 21, 26)), LABBLUE, k=1)
    m.add(rbox((0, -21, 16), (8, 2, 4), 1), "#2f8a5f", mat=2, k=0.5)
    return m.build(voxel=0.5, target_tris=6000)


def cent_rotor():
    """Pivot: centre. A six-tube rotor (r 15) with coloured tubes, spin about Z."""
    m = Model("SM_CentRotor")
    m.add(cyl((0, 0, 0), 15, 2.5, round_=1), STEEL, mat=1)
    for k, col in enumerate(("#ff7fa4", "#ffc935", "#8bea3c", "#ff7fa4", "#c08bff", "#ff9f43")):
        a = k * np.pi / 3
        m.add(capsule((11 * np.cos(a), 11 * np.sin(a), 1), (12 * np.cos(a), 12 * np.sin(a), 6), 2.2), col, k=0.6)
    m.add(cyl((0, 0, 3.5), 3, 2, round_=0.8), STEEL_D, mat=1, k=0.6)
    return m.build(voxel=0.3, target_tris=5000)


def lab_bench():
    """Pivot: floor centre. A lab bench 300 x 90, top at z 92 (black epoxy), white cabinets with pulls, a shelf riser at
    the back (+Y) with reagent bottles on it."""
    m = Model("SM_LabBench")
    m.add(rbox((0, 0, 46), (148, 43, 42), 3), WHITE)
    m.add(rbox((0, -2, 2), (146, 40, 3), 1), DARK, k=1)
    for x in (-110, -37, 37, 110):
        m.add(rbox((x, -43.5, 50), (34, 1, 34), 1), "#eaeae2", k=0.6)
        m.add(capsule((x - 10, -45, 72), (x + 10, -45, 72), 1.4), STEEL, mat=1, k=0.5)
    m.add(rbox((0, 0, 90), (150, 45, 2.5), 1), "#22262a", mat=1, k=1)
    m.add(rbox((0, 40, 120), (150, 3, 28), 1.5), WHITE, k=1)
    m.add(rbox((0, 32, 136), (150, 11, 1.5), 0.8), WHITE, k=0.8)
    rng = np.random.default_rng(12)
    for i, col in enumerate(("#ff7fa4", "#ffc935", "#8bea3c", "#7fb8d6", "#c08bff", "#ff9f43", "#f4f4ee", "#e0413f",
                             "#ffc935", "#8bea3c", "#ff7fa4", "#7fb8d6")):
        x = -138 + i * 25 + rng.uniform(-3, 3)
        h = rng.uniform(9, 15)
        m.add(cyl((x, 32, 138 + h / 2), 4, h / 2, round_=1.2), col, mat=1, k=0.6)
        m.add(cyl((x, 32, 138 + h + 1.2), 2, 1.6, round_=0.5), INK, k=0.4)
    return m.build(voxel=1.0, target_tris=16000)


def flavor_shelf():
    """Pivot: floor centre; the front is -Y. A steel shelving unit 200 wide, 55 deep, 210 tall (shelves at z 12, 70,
    128, 186) loaded with white flavour jugs with coloured caps. Labels go on the shelf lips (y -28)."""
    m = Model("SM_FlavorShelf")
    for x in (-98, 98):
        for y in (-25, 25):
            m.add(rbox((x, y, 105), (2.5, 2.5, 105), 0.8), STEEL_D, mat=1, k=0.6)
    for z in (12, 70, 128, 186):
        m.add(rbox((0, 0, z), (100, 27, 1.6), 0.6), STEEL, mat=1, k=0.6)
        m.add(rbox((0, -27, z + 2), (100, 1.2, 4), 0.5), STEEL_D, k=0.5)
    caps = ("#e0413f", "#ffc935", "#8bea3c", "#c08bff", "#ff9f43", "#7fb8d6", "#ff7fa4", "#2e3c6e")
    rng = np.random.default_rng(21)
    for s, z in enumerate((14, 72, 130)):
        x = -88.0
        i = 0
        while x < 80:
            w = rng.uniform(9, 12)
            h = rng.uniform(28, 38)
            col = caps[(s * 3 + i) % len(caps)]
            m.add(rbox((x + w, rng.uniform(-6, 4), z + h / 2), (w, 9, h / 2), 3.5), "#f6f4ec", k=1)
            m.add(cyl((x + w * 1.3, -2, z + h + 2.5), 3.4, 2.8, round_=1), col, k=0.8)
            m.add(capsule((x + w * 0.2, -2, z + h - 2), (x + w * 0.2, -2, z + h * 0.6), 1.6), "#f6f4ec", k=1)
            x += 2 * w + rng.uniform(3, 7)
            i += 1
    for i in range(4):
        m.add(cyl((-70 + i * 46, 0, 188 + 17), 19, 17, round_=4), "#3a7bd5", k=1)
        m.add(cyl((-70 + i * 46 + 8, 0, 188 + 35), 3.5, 2, round_=1), "#f6f4ec", k=0.6)
    return m.build(voxel=1.0, target_tris=26000)


def plastic_drum():
    """Pivot: bottom centre. A blue 55-gallon plastic drum (r 29, 88 tall) with ribs and two bungs on top."""
    m = Model("SM_PlasticDrum")
    m.add(cyl((0, 0, 44), 29, 44, round_=5), "#3a7bd5")
    for z in (30, 58):
        m.add(torus((0, 0, z), 29.5, 1.8), "#3470c4", k=1)
    m.sub(cyl((0, 0, 92), 25, 6), k=1.5, col="#3470c4")
    for x in (-15, 15):
        m.add(cyl((x, 4, 86.5), 4, 1.5, round_=0.6), "#f4f4ee", k=0.6)
    return m.build(voxel=0.9, target_tris=6000)


def flavor9():
    """Pivot: floor centre; faces -Y. The Natural Flavor #9 extractor: a riveted steel cabinet (x +-110, y +-82,
    z 0..285) with a big dark porthole on the front (centre (0, -83, 165), r 46), four hose sockets on top at x -66,
    -22, 22, 66 (the hoses are parts, z 290 up to the pump's manifold), a spout on the front at (70, -96, 72) that
    drips into a beaker, warning lamps. Hidden from the Polaroid: the lens sees what's really in there instead
    (SM_AlienGland)."""
    m = Model("SM_Flavor9")
    m.add(rbox((0, 0, 142), (110, 82, 142), 10), "#b9c3c9", paint=grime(0.04, 40, 9))
    m.add(rbox((0, 0, 8), (114, 86, 8), 4), TEAL_D, k=3)
    m.add(rbox((0, 0, 280), (104, 76, 8), 6), STEEL_D, k=3)
    m.add(cyl((0, -82, 165), 50, 5, round_=2, axis=1), STEEL_D, mat=1, k=2)
    m.sub(cyl((0, -88, 165), 44, 8, axis=1), k=1, col="#1b1424")
    m.add(cyl((0, -80, 165), 44, 1.2, round_=0.5, axis=1), "#2a1b3a", mat=1, k=0.6)
    m.add(around_y(lambda q: sphere((49, 0, 0), 3)(q), 12), STEEL, mat=1, k=1)
    for x in (-66, -22, 22, 66):
        m.add(cyl((x, 0, 292), 9, 6, round_=2), STEEL, mat=1, k=2)
    m.add(capsule((70, -84, 76), (70, -98, 72), 4), STEEL, mat=1, k=2)
    for x, col in ((-90, "#ff3b30"), (-70, "#ffc935")):
        m.add(sphere((x, -83, 262), 6), col, mat=2, k=1)
    for x in np.linspace(-100, 100, 9):
        m.add(sphere((x, -83, 268), 2.4), STEEL_D, k=0.6)
    return m.build(voxel=1.6, target_tris=20000)


def alien_gland():
    """Pivot: floor centre; faces -Y. What Natural Flavor #9 really is (only the Polaroid sees it): a big soft
    lilac creature filling the cabinet (x +-105, y +-78, z 0..280), a dozen eyes, glowing freckles, curled feelers,
    and four suckers on its back where the hoses go in (x -66, -22, 22, 66, z ~280). Its middle eye looks out of the
    porthole (0, -83, 165)."""
    m = Model("SM_AlienGland")
    body = "#c28fe0"
    m.add(ellipsoid((0, 0, 135), (102, 74, 132)), body, paint=lambda p, c: c * (0.88 + 0.24 * fbm(p, 30, 3))[:, None])
    m.add(ellipsoid((0, -20, 60), (98, 58, 58)), "#d9a8ef", k=20)
    rng = np.random.default_rng(99)
    eyes = [(0, -70, 165, 22)] + [(rng.uniform(-80, 80), -60, rng.uniform(60, 250), rng.uniform(6, 12)) for _ in range(10)]
    for (x, y, z, r) in eyes:
        nx = np.array([x, y - 10, z - 135.0])
        nx /= np.linalg.norm(nx)
        c = np.array([x, y, z]) + nx * r * 0.2
        m.add(sphere(c, r), "#fbfaf4", mat=1, k=r * 0.4)
        m.add(sphere(c + nx * r * 0.78, r * 0.45), "#1b1424", mat=1, k=r * 0.1)
        m.add(sphere(c + nx * r * 0.9 + np.array([r * 0.15, -r * 0.1, r * 0.18]), r * 0.13), "#ffffff", mat=2, k=0.3)
    for _ in range(26):
        a = rng.uniform(0, 2 * np.pi)
        z = rng.uniform(30, 250)
        p = np.array([100 * np.cos(a) * np.sqrt(max(0, 1 - ((z - 135) / 132) ** 2)),
                      72 * np.sin(a) * np.sqrt(max(0, 1 - ((z - 135) / 132) ** 2)), z])
        m.add(sphere(p, rng.uniform(3, 6)), "#8bea3c", mat=2, k=2)
    for x in (-66, -22, 22, 66):
        m.add(cyl((x, 0, 262), 14, 10, round_=5), "#9a62c4", k=8)
        m.add(cyl((x, 0, 272), 9, 6, round_=3), "#5a2d7a", k=2)
    for s in (-1, 1):
        m.add(capsule((s * 90, -50, 40), (s * 112, -86, 30), 9, 5), body, k=10)
        m.add(capsule((s * 112, -86, 30), (s * 104, -96, 52), 5, 3), body, k=6)
    m.add(ellipsoid((0, -74, 105), (30, 10, 9)), "#5a2d7a", k=6)
    return m.build(voxel=2.0, target_tris=24000)


def lab_hood():
    """Pivot: floor centre; the front is -Y. A fume hood on a cabinet base: work surface at z 92, sash opening
    z 95..175, the hood and its duct up to z 300; the inside is lit (glow strip)."""
    m = Model("SM_LabHood")
    m.add(rbox((0, 0, 46), (75, 40, 44), 3), WHITE)
    m.add(rbox((0, 0, 92), (77, 42, 2.5), 1), "#22262a", mat=1, k=1)
    m.add(rbox((0, 8, 140), (75, 34, 50), 3), WHITE, k=2)
    m.sub(rbox((0, -8, 138), (68, 34, 42), 3), k=1.5, col="#dfe7e9")
    m.add(rbox((0, 30, 178), (66, 3, 2), 1), "#fffbe8", mat=2, k=0.5)
    m.add(rbox((0, -30, 186), (70, 8, 6), 2), WHITE, k=1)
    m.add(at(frustum_box(192, 230, 66, 30, 3), (0, 6, 0)), WHITE, k=2)
    m.add(cyl((0, 6, 265), 16, 36, round_=3), STEEL, mat=1, k=3)
    return m.build(voxel=1.2, target_tris=10000)


FACTORY_BUILDERS = {
    # the refinery
    "SM_SeedBins": seed_bins, "SM_Auger": auger, "SM_BucketElevator": bucket_elevator, "SM_ElevBucket": elev_bucket,
    "SM_Flaker": flaker, "SM_FlakeRoller": flake_roller, "SM_Gear": gear, "SM_Pulley": pulley,
    "SM_InclineConveyor": incline_conveyor, "SM_Cooker": cooker, "SM_Expeller": expeller, "SM_PressScrew": press_screw,
    "SM_CakeCart": cake_cart, "SM_Extractor": extractor, "SM_HexaneTank": hexane_tank, "SM_ProcessTank": process_tank,
    "SM_Separator": separator, "SM_SepBowl": sep_bowl, "SM_FilterPress": filter_press, "SM_FilterPlate": filter_plate,
    "SM_Deodorizer": deodorizer, "SM_VacuumPump": vacuum_pump, "SM_Flywheel": flywheel, "SM_OilFiller": oil_filler,
    "SM_Capper": capper, "SM_Labeler": labeler, "SM_LabelRoll": label_roll, "SM_OilBottle": oil_bottle,
    "SM_OilFill": oil_fill, "SM_BottleCap": bottle_cap, "SM_BottleLabel": bottle_label, "SM_OilCase": oil_case,
    "SM_CaseStack": case_stack, "SM_Gauge": gauge, "SM_GaugeNeedle": gauge_needle,
    # the lab
    "SM_SprayDryer": spray_dryer, "SM_Cyclone": cyclone, "SM_SackScale": sack_scale, "SM_PowderSack": powder_sack,
    "SM_Still": still, "SM_Flask": flask, "SM_Beaker": beaker, "SM_Rotovap": rotovap, "SM_RotoFlask": roto_flask,
    "SM_BenchCentrifuge": bench_centrifuge, "SM_CentRotor": cent_rotor, "SM_LabBench": lab_bench,
    "SM_FlavorShelf": flavor_shelf, "SM_PlasticDrum": plastic_drum, "SM_Flavor9": flavor9, "SM_AlienGland": alien_gland,
    "SM_LabHood": lab_hood,
}
