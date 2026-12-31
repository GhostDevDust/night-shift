"""The meat plant's two new floors (Dec 30): the bioweapon arena in the basement (the specimen H-7, "the Hound", its
pen and the props round it, and the messes it leaves) and the offices, badge studio and tech area upstairs. Built with
Tools/sdf.py; gen_meshes.py merges FLOOR_BUILDERS into BUILDERS, so `python gen_meshes.py SM_PenGate ...` makes them,
and Tools/preview_floor.py renders a look at each into Saved/floor-previews.

Unreal coords: X forward, Y right, Z up, cm. Material slots: 0 matte, 1 gloss, 2 glow, 3 hazard stripes. Unless a
docstring says otherwise the pivot is the bottom centre on the floor and the front faces +X. The crash-test target
marks are the material's crisp patches (Model.set_spots: UV0.x thresholded at 0.6), so they stay sharp in game. Each
face gets the material slot most of its corners have (fix_slots), not sdf.Mesh's rounded mean, so small glowing
parts (LEDs, veins) really glow and hazard stripes don't leave a glowing seam.

Messes come in pairs (a pile the game shrinks and a flat splat under it). The flat ones are built 10x thicker in the
SDF so the voxels can be coarse, then squashed to their real 0.4-0.8 cm and their (unseen) bottoms dropped: they stay
undecimated, so the painted colour keeps its detail.

Like factory_meshes.py this imports only sdf (gen_meshes imports this module).
"""
import numpy as np

from sdf import Mesh, Model, capsule, cut, cyl, ellipsoid, fbm, hexcol, inter, noise, rbox, sphere, torus, xform, _len

# palette (the plant's, plus the arena's and the offices')
CREAM = "#f4e6c6"
YEL = "#ffc935"
STEEL = "#a9b4bd"
STEEL_D = "#6c7882"
INK = "#2a2a30"
NAVY = "#2e3c6e"
RED = "#e0413f"
ORANGE = "#ff9f43"
TEAL = "#3f9c97"
TEAL_D = "#2f7473"
WHITE = "#f4f4ee"
CHROME = "#c8ccd4"
DARK = "#262a2e"
GOO_P = "#8f4fc8"          # alien goo: purple swirled with acid green
GOO_G = "#7ed957"
DUMMY_Y = "#f2c230"        # crash-test dummy yellow
STUFF_W = "#f7f4ec"        # dummy stuffing
STUFF_C = "#ebe1c6"
CHAR = "#2a2420"           # scorch
HIDE = "#6d5a7a"           # the Hound
HIDE_D = "#4b3d5a"
BELLY = "#c9b8c9"
BONE = "#d9cfb8"
ACID = "#7ed957"
EYE_Y = "#ffd23a"
TAG_Y = "#ffd23f"          # the cows' ear tags (NSPlant.cpp) are this yellow
BRASS = "#d9a83c"


# ----------------------------------------------------------------- SDF helpers (as in factory_meshes)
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


def grime(amt=0.12, sc=9.0, seed=1.0):
    return lambda p, c: c * (1 - amt + amt * 2 * noise(p, sc, seed))[:, None]


def chain(*fs):
    def paint(p, c):
        for f in fs:
            c = f(p, c)
        return c
    return paint


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def smin(a, b, k):
    """The Model's smooth union of two distances."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    """Smooth intersection (rounds the crease where two shapes are cut by each other)."""
    return -smin(-a, -b, k)


def taper_box(z0, z1, h0, h1, r):
    """A rounded box standing on z0 whose half sizes (x, y) go from h0 at z0 to h1 at z1 (bins, tubs)."""
    h0, h1 = np.asarray(h0, float), np.asarray(h1, float)

    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)[:, None]
        q = np.abs(p[:, :2]) - (h0 + (h1 - h0) * t - r)
        d2 = _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
        return np.maximum(d2 * 0.97, np.maximum(z0 - p[:, 2], p[:, 2] - z1))
    return f


def union(fs, k=0.0):
    """One primitive from several (smooth if k > 0): cheaper than many Model parts when they share a colour."""
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smin(d, g(p), k) if k > 0 else np.minimum(d, g(p))
        return d
    return f


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def rot(z=0.0, y=0.0, x=0.0):
    """Rotation matrix like sdf.xform's (yaw about Z, then pitch about Y, then roll about X, degrees): world = R @
    local. Positive pitch tips +X down."""
    rz, ry, rx = np.radians([z, y, x])
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    return Rz @ Ry @ Rx


def basis(x_axis, up=(0, 0, 1)):
    """Rotation whose local +X is x_axis and local +Z is as close to up as it can be."""
    ex = unit(x_axis)
    ey = np.cross(unit(up), ex)
    if np.linalg.norm(ey) < 1e-6:
        ey = np.cross((0, 1, 0), ex)
    ey = unit(ey)
    return np.stack([ex, ey, np.cross(ex, ey)], 1)


class Frame:
    """Adds parts to a Model through a rigid placement (world = R @ local + t), so a sub-assembly (a dummy, the
    controls on a sloped desk, a torn scrap lying on a heap) can be modelled in its own coordinates."""

    def __init__(self, m, R=None, t=(0, 0, 0)):
        self.m = m
        self.R = np.eye(3) if R is None else np.asarray(R, float)
        self.t = np.asarray(t, float)

    def loc(self, p):
        return (p - self.t) @ self.R

    def fn(self, f):
        return lambda p: f(self.loc(p))

    def add(self, f, col, mat=0, k=4.0, paint=None, spots=False):
        pt = None if paint is None else (lambda p, c: paint(self.loc(p), c))
        self.m.add(self.fn(f), col, mat=mat, k=k, paint=pt, spots=spots)
        return self

    def sub(self, f, k=1.0, col=None, mat=None):
        self.m.sub(self.fn(f), k=k, col=col, mat=mat)
        return self

    def world(self, q):
        return self.R @ np.asarray(q, float) + self.t

    def child(self, R=None, t=(0, 0, 0)):
        R = np.eye(3) if R is None else np.asarray(R, float)
        return Frame(self.m, self.R @ R, self.R @ np.asarray(t, float) + self.t)


def worm(pts, radii):
    """A tapered tube along a polyline (horns, tails, claws): round cones between the points."""
    pts = [np.asarray(q, float) for q in pts]
    return union([capsule(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)])


def along(pts):
    """p -> 0..1, how far along the polyline (by length) the nearest point is (to paint horn tips and the like)."""
    P = np.asarray(pts, float)
    seg = P[1:] - P[:-1]
    ln = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0], np.cumsum(ln)])

    def f(p):
        best = np.full(len(p), 1e9)
        t = np.zeros(len(p))
        for i in range(len(seg)):
            h = np.clip(((p - P[i]) @ seg[i]) / (ln[i] ** 2), 0, 1)
            d = _len(p - P[i] - h[:, None] * seg[i])
            better = d < best
            best = np.where(better, d, best)
            t = np.where(better, (cum[i] + h * ln[i]) / cum[-1], t)
        return t
    return f


def bez(ctrl, n=16):
    """n points along the Bezier curve with these control points."""
    P = np.asarray(ctrl, float)
    out = []
    for t in np.linspace(0, 1, n):
        Q = P.copy()
        while len(Q) > 1:
            Q = Q[:-1] * (1 - t) + Q[1:] * t
        out.append(Q[0])
    return np.array(out)


def bar(a, b, w, t, side=(0, 1, 0), r=0.3):
    """A flat bar w wide and t thick from a to b, its width along side (keep side the same along a bent bar)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ex = unit(b - a)
    s = np.asarray(side, float)
    ey = unit(s - (s @ ex) * ex)
    R = np.stack([ex, ey, np.cross(ex, ey)], 1)
    c = (a + b) / 2
    box = rbox((0, 0, 0), (np.linalg.norm(b - a) / 2 + t / 2, w / 2, t / 2), r)
    return lambda p: box((p - c) @ R)


def hit(f, origin, direction, t_max=300.0, steps=300):
    """Where a ray from origin (inside f) first leaves the surface: for sticking veins and eyes on a curved body."""
    o = np.asarray(origin, float)
    d = unit(direction)
    ts = np.linspace(0, t_max, steps)
    v = f(o + ts[:, None] * d)
    i = int(np.argmax(v > 0))
    lo, hi = ts[max(i - 1, 0)], ts[i]
    for _ in range(40):
        mid = (lo + hi) / 2
        if f((o + mid * d)[None])[0] > 0:
            hi = mid
        else:
            lo = mid
    return o + lo * d


def target_field(marks):
    """The crash-test target (a disc in quarters, two of them black, inside a black ring) as the material's crisp patch
    field: UV0.x > 0.6 is black. marks: [(centre, facing normal, up, radius)]. Pair it with spots=True on the parts."""
    prep = []
    for c, n, up, R in marks:
        n = unit(n)
        u = unit(np.asarray(up, float) - (np.asarray(up, float) @ n) * n)
        prep.append((np.asarray(c, float), n, u, np.cross(n, u), float(R)))

    def f(p):
        out = np.zeros(len(p))
        for c, n, u, v, R in prep:
            d = p - c
            depth = d @ n
            a, b = d @ v, d @ u
            r = np.hypot(a, b)
            rin = R * 0.84
            quad = np.sign(a * b) * np.minimum(np.abs(a), np.abs(b))
            sd = np.maximum(np.minimum(quad, rin - r), np.minimum(r - rin, R - r))
            val = 0.6 + np.clip(sd * 0.3, -0.6, 0.39)
            near = (r < R + 3) & (np.abs(depth) < R * 0.8)
            out = np.where(near, np.maximum(out, val), out)
        return out
    return f


# 2D outlines for the flat messes (p is (N,3); only x, y are used)
def circ2(c, r):
    return lambda p: np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) - r


def seg2(a, b, r0, r1=None):
    """A tapered 2D stroke from a (radius r0) to b (radius r1)."""
    r1 = r0 if r1 is None else r1
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    L2 = ba @ ba

    def f(p):
        pa = p[:, :2] - a
        h = np.clip((pa @ ba) / L2, 0, 1)
        q = pa - h[:, None] * ba
        return np.hypot(q[:, 0], q[:, 1]) - (r0 + (r1 - r0) * h)
    return f


def xy0(p):
    return p * np.array([1.0, 1.0, 0.0])


def slab(f2, h, rr):
    """Extrude a 2D outline (f2 < 0 inside) from the floor up to height h, the top edge rounded by rr; the bottom is
    cut flat at z 0."""
    def f(p):
        qx = f2(p) + rr
        qz = np.abs(p[:, 2]) - h + rr
        d = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - rr
        return np.maximum(d, -p[:, 2])
    return f


# ----------------------------------------------------------------- mesh helpers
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


def moved(mesh, R=None, t=(0, 0, 0), scale=1.0, name=None):
    """A copy of a built mesh, rotated, scaled and moved (world = R @ (scale * v) + t)."""
    R = np.eye(3) if R is None else np.asarray(R, float)
    return Mesh(name or mesh.name, (mesh.v * scale) @ R.T + np.asarray(t, float), mesh.f.copy(), mesh.n @ R.T,
                mesh.c.copy(), mesh.ao.copy(), mesh.mat.copy(), mesh.uv.copy())


def ground(mesh, centre=True):
    """Shift so the lowest point is on z 0 and (centre) the footprint is centred on the pivot."""
    lo, hi = mesh.v.min(0), mesh.v.max(0)
    off = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    if not centre:
        off[:2] = 0
    mesh.v = mesh.v + off
    return mesh


def floor_clip(mesh, axis=2, lo=0.0):
    """Nothing below z 0 (or behind x 0 for wall pieces): decimation can nudge a vertex a few mm through."""
    mesh.v[:, axis] = np.maximum(mesh.v[:, axis], lo)
    return mesh


def fix_slots(mesh):
    """sdf.Mesh.write_glb gives each face the rounded mean of its corners' material slots, which goes wrong wherever
    slots that aren't neighbours meet: the seam between gloss (1) and hazard stripes (3) rounds to glow, and a small
    glowing part on matte (an LED, a vein) rounds to gloss and stops glowing. Give every mixed face the slot most of
    its corners have (glow if all three differ), duplicating the corners where the rounding would get it wrong (the
    shape doesn't change). Every floor mesh goes through this (see FLOOR_BUILDERS)."""
    M = mesh.mat[mesh.f].astype(int)
    mixed = np.where(M.min(1) != M.max(1))[0]
    if len(mixed) == 0:
        return mesh
    Mm = M[mixed]
    counts = np.stack([(Mm == s).sum(1) for s in range(4)], 1)
    want = np.where((counts.max(1) == 1) & (Mm == 2).any(1), 2, counts.argmax(1))
    wrong = want != np.round(Mm.mean(1)).astype(int)
    bad, want = mixed[wrong], want[wrong]
    if len(bad) == 0:
        return mesh
    corners = mesh.f[bad].reshape(-1)
    n0 = len(mesh.v)
    mesh.v = np.concatenate([mesh.v, mesh.v[corners]])
    mesh.n = np.concatenate([mesh.n, mesh.n[corners]])
    mesh.c = np.concatenate([mesh.c, mesh.c[corners]])
    mesh.ao = np.concatenate([mesh.ao, mesh.ao[corners]])
    mesh.uv = np.concatenate([mesh.uv, mesh.uv[corners]])
    mesh.mat = np.concatenate([mesh.mat, np.repeat(want, 3)])
    f = mesh.f.copy()
    f[bad] = (n0 + np.arange(len(corners))).reshape(-1, 3)
    mesh.f = f
    return mesh


def keep_faces(mesh, keep):
    f = mesh.f[keep]
    used = np.unique(f)
    remap = np.full(len(mesh.v), -1)
    remap[used] = np.arange(len(used))
    return Mesh(mesh.name, mesh.v[used], remap[f], mesh.n[used], mesh.c[used], mesh.ao[used], mesh.mat[used],
                mesh.uv[used])


def flat(m, thick, H=6.0, voxel=1.5, ao_scale=0.25):
    """Build a flat mess modelled H thick (an SDF of slabs from z 0 to H), drop its bottom (it lies on the floor) and
    squash it to thick cm. Not decimated: its painted colour needs the even vertex spacing."""
    mesh = m.build(voxel=voxel, pad=voxel * 2.5, ao_scale=ao_scale)
    fz = mesh.v[mesh.f][:, :, 2].max(1)
    fnz = mesh.n[mesh.f][:, :, 2].mean(1)
    mesh = keep_faces(mesh, ~((fz < H * 0.06) & (fnz < -0.5)))
    s = thick / H
    mesh.v[:, 2] = np.clip(mesh.v[:, 2], 0, None) * s
    n = mesh.n.copy()
    n[:, 2] /= s
    mesh.n = n / np.maximum(_len(n)[:, None], 1e-9)
    return mesh


def tube(name, pts, r, col, mat=0, sides=10, ao=1.0, caps=True):
    """A round tube swept along a polyline, built directly (no SDF): cables, cords, strings, thin rods. r is one radius
    or one per point; col is a colour or a function of the points."""
    P = np.asarray(pts, float)
    n = len(P)
    R = np.broadcast_to(np.asarray(r, float), (n,)).astype(float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.zeros_like(P)
    a = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    N[0] = unit(np.cross(T[0], a))
    for i in range(1, n):
        v = N[i - 1] - (N[i - 1] @ T[i]) * T[i]
        N[i] = v / max(np.linalg.norm(v), 1e-9)
    B = np.cross(T, N)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    D = np.cos(th)[None, :, None] * N[:, None, :] + np.sin(th)[None, :, None] * B[:, None, :]
    V = (P[:, None, :] + R[:, None, None] * D).reshape(-1, 3)
    NN = D.reshape(-1, 3)
    F = []
    for i in range(n - 1):
        for j in range(sides):
            a0, b0 = i * sides + j, i * sides + (j + 1) % sides
            c0, d0 = a0 + sides, b0 + sides
            F += [(a0, c0, b0), (b0, c0, d0)]
    V, NN, F = list(V), list(NN), F
    if caps:
        for end, sgn in ((0, -1), (n - 1, 1)):
            base = len(V)
            for j in range(sides):
                V.append(P[end] + R[end] * D[end, j])
                NN.append(sgn * T[end])
            V.append(P[end])
            NN.append(sgn * T[end])
            for j in range(sides):
                F.append((base + j, base + (j + 1) % sides, base + sides))
    V, NN, F = np.array(V), np.array(NN), np.array(F, np.int64)
    base = hexcol(col) if isinstance(col, str) else np.asarray(col, float)
    C = col(V) if callable(col) else np.tile(base, (len(V), 1))
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (cr * (NN[F[:, 0]] + NN[F[:, 1]] + NN[F[:, 2]])).sum(1) > 0
    F[flip] = F[flip][:, ::-1]
    return Mesh(name, V, F, NN, C, np.full(len(V), float(ao)), np.full(len(V), mat))


def disc(name, c, r, n, col, sides=12, mat=0):
    """A flat round disc facing n (a fan of triangles): crisp dots such as perforations, built directly."""
    c, n = np.asarray(c, float), unit(n)
    u = unit(np.cross(n, (0, 0, 1)) if abs(n[2]) < 0.9 else np.cross(n, (1, 0, 0)))
    v = np.cross(n, u)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    V = np.concatenate([[c], c + r * (np.cos(th)[:, None] * u + np.sin(th)[:, None] * v)])
    F = np.array([(0, 1 + i, 1 + (i + 1) % sides) for i in range(sides)], np.int64)
    NN = np.tile(n, (len(V), 1))
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (cr * n).sum(1) > 0
    F[flip] = F[flip][:, ::-1]
    return Mesh(name, V, F, NN, np.tile(hexcol(col), (len(V), 1)), np.full(len(V), 0.9), np.full(len(V), mat))


def coil_along(path, R=0.7, pitch=0.6, steps_per_turn=10):
    """Points of a coiled cord wound round a centre path (a phone cord): radius R, a turn every pitch cm."""
    P = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    L = seg.sum()
    n = max(int(L / pitch * steps_per_turn), 8)
    s = np.linspace(0, L, n)
    cum = np.concatenate([[0], np.cumsum(seg)])
    C = np.stack([np.interp(s, cum, P[:, i]) for i in range(3)], -1)
    T = np.gradient(C, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.zeros_like(C)
    N[0] = unit(np.cross(T[0], (0, 0, 1)) if abs(T[0, 2]) < 0.9 else np.cross(T[0], (1, 0, 0)))
    for i in range(1, n):
        v = N[i - 1] - (N[i - 1] @ T[i]) * T[i]
        N[i] = v / max(np.linalg.norm(v), 1e-9)
    B = np.cross(T, N)
    a = s / pitch * 2 * np.pi
    return C + R * (np.cos(a)[:, None] * N + np.sin(a)[:, None] * B)


def ribbon(name, prof, y0, y1, thick, col, mat=0):
    """A sheet (paper, cloth) swept along Y from y0 to y1 with this (x, z) profile, thick cm thick; col is a colour or a
    function of the points."""
    P = np.asarray(prof, float)
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    Nn = np.stack([-T[:, 1], T[:, 0]], -1)
    V, NN, F = [], [], []

    def quadstrip(A, B, nA, nB):
        base = len(V)
        for i in range(len(A)):
            V.extend([A[i], B[i]])
            NN.extend([nA[i], nB[i]])
        for i in range(len(A) - 1):
            a, b, c, d = base + 2 * i, base + 2 * i + 1, base + 2 * i + 2, base + 2 * i + 3
            F.extend([(a, c, b), (b, c, d)])
    for sgn in (1, -1):
        off = P + Nn * thick / 2 * sgn
        n3 = np.stack([Nn[:, 0] * sgn, np.zeros(len(P)), Nn[:, 1] * sgn], -1)
        A = np.stack([off[:, 0], np.full(len(P), y0), off[:, 1]], -1)
        B = np.stack([off[:, 0], np.full(len(P), y1), off[:, 1]], -1)
        quadstrip(A, B, n3, n3)
    for y, sgn in ((y0, -1), (y1, 1)):
        A = np.stack([P[:, 0] + Nn[:, 0] * thick / 2, np.full(len(P), y), P[:, 1] + Nn[:, 1] * thick / 2], -1)
        B = np.stack([P[:, 0] - Nn[:, 0] * thick / 2, np.full(len(P), y), P[:, 1] - Nn[:, 1] * thick / 2], -1)
        n3 = np.tile((0, sgn, 0), (len(P), 1)).astype(float)
        quadstrip(A, B, n3, n3)
    V, NN, F = np.array(V, float), np.array(NN, float), np.array(F, np.int64)
    C = col(V) if callable(col) else np.tile(hexcol(col), (len(V), 1))
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (cr * (NN[F[:, 0]] + NN[F[:, 1]] + NN[F[:, 2]])).sum(1) > 0
    F[flip] = F[flip][:, ::-1]
    return Mesh(name, V, F, NN, C, np.full(len(V), 1.0), np.full(len(V), mat))


# ================================================================= the key ring (a pickup)
KEY_SILVER = "#cfd6dc"
KEY_IRON = "#55545c"


def _key(kind, metal, head=None):
    """One key in its own frame: the hole the ring goes through at the origin, lying flat (thickness on Z), the
    blade pointing +X."""
    m = Model("key")
    if kind == "skeleton":
        m.add(torus((0, 0, 0), 1.45, 0.46), metal, paint=grime(0.18, 0.6, 3))
        m.add(cyl((2.15, 0, 0), 0.62, 0.32, round_=0.18, axis=0), metal, k=0.2)
        m.add(capsule((2.2, 0, 0), (7.0, 0, 0), 0.4), metal, k=0.25, paint=grime(0.18, 0.6, 4))
        m.add(sphere((7.25, 0, 0), 0.5), metal, k=0.2)
        m.add(rbox((6.4, -0.98, 0), (0.62, 0.62, 0.3), 0.14), metal, k=0.15)
        m.sub(rbox((6.4, -1.25, 0), (0.17, 0.36, 1)), k=0.06)
        return m.build(voxel=0.07, pad=0.4, target_tris=1100, ao_scale=0.06)
    small = kind == "mailbox"
    s = 0.72 if small else 1.0
    if head:                                            # a coloured rubber cap over the bow
        m.add(ellipsoid((1.05 * s, 0, 0), (1.95 * s, 1.8 * s, 0.56)), head)
        m.add(rbox((2.75 * s, 0, 0), (0.4 * s, 0.98 * s, 0.4), 0.2), head, k=0.3)
    else:
        m.add(cyl((0.75 * s, 0, 0), 1.55 * s, 0.23, round_=0.11), metal, mat=1)
        m.add(rbox((2.45 * s, 0, 0), (0.42 * s, 0.98 * s, 0.21), 0.13), metal, mat=1, k=0.25)
    m.sub(cyl((0, 0, 0), 0.6, 2), k=0.08, col="#3a3a40")
    blade0, blade1 = 2.8 * s, 6.3 * s
    m.add(rbox(((blade0 + blade1) / 2, 0.12, 0), ((blade1 - blade0) / 2, 0.6 * s, 0.19), 0.15), metal, mat=1, k=0.2)
    for i, h in enumerate((0.36, 0.56, 0.3, 0.6, 0.42)):
        x = blade0 + 0.5 + i * (blade1 - blade0 - 1.1) / 4
        m.add(rbox((x, -0.42 * s - h / 2, 0), (0.3 * s, h / 2 + 0.06, 0.18), 0.12), metal, mat=1, k=0.14)
    m.sub(capsule((blade0 + 0.4, 0.2 * s, 0.21), (blade1 - 0.5, 0.2 * s, 0.21), 0.11), k=0.05)
    return m.build(voxel=0.07, pad=0.4, target_tris=900, ao_scale=0.06)


def _key_flashlight():
    """The yellow keychain flashlight in its own frame: the loop the ring goes through at the origin, lens at +X."""
    m = Model("light")
    m.add(torus((0, 0, 0), 0.75, 0.2, axis=1), STEEL, mat=1)
    m.add(cyl((1.35, 0, 0), 0.95, 0.42, round_=0.3, axis=0), INK, mat=1, k=0.2)
    m.add(capsule((1.6, 0, 0), (8.2, 0, 0), 1.05), YEL, mat=1, k=0.3,
          paint=lambda p, c: c * np.where(((np.mod(p[:, 0], 0.9) < 0.3) & (p[:, 0] < 4.4))[:, None], 0.82, 1.0))
    m.add(cyl((8.75, 0, 0), 1.28, 0.62, round_=0.3, axis=0), YEL, mat=1, k=0.25)
    m.add(cyl((9.38, 0, 0), 1.0, 0.12, round_=0.08, axis=0), "#fff6c8", mat=2, k=0.08)
    m.add(rbox((5.2, 0, 1.05), (0.6, 0.45, 0.16), 0.13), RED, mat=1, k=0.15)
    return m.build(voxel=0.07, pad=0.4, target_tris=1400, ao_scale=0.06)


def _key_tag():
    """The cream paper tag in its own frame: its hole at the origin, the tag hanging toward +X, lying flat."""
    m = Model("tag")

    def pencil(p, c):
        on = np.zeros(len(p), bool)
        for x0, x1, y in ((1.5, 3.9, 0.45), (1.5, 3.2, -0.2), (1.5, 3.6, -0.85)):
            on |= (p[:, 0] > x0) & (p[:, 0] < x1) & (np.abs(p[:, 1] - y - 0.1 * np.sin(p[:, 0] * 5)) < 0.1)
        return np.where((on & (p[:, 2] > 0.05))[:, None], hexcol("#6b6460"), c)
    m.add(rbox((2.3, 0, 0), (2.6, 1.5, 0.15), 0.12), "#f4ead2", paint=pencil)
    m.add(torus((0, 0, 0.05), 0.48, 0.14), "#d7c49a", k=0.05)
    m.sub(cyl((0, 0, 0), 0.34, 1), k=0.04)
    return m.build(voxel=0.06, pad=0.3, target_tris=700, ao_scale=0.05)


def key_ring():
    """Pivot: its centre (the middle of its bounding box). A pickup that lies roughly flat (or bobs in the air): a
    chunky double steel split ring (8.5 across) with six keys fanned off its +X side (brass, silver with a black
    head, one with a red rubber head, a blue-headed one, a little brass mailbox key and a big old iron skeleton key),
    a yellow keychain flashlight (9.5 long, its lens glows) flopped back over the ring, and a cream paper tag on a
    red string. About 19 x 18 x 3.5."""
    Rr = 4.25
    ring = Model("ring")
    for z in (-0.22, 0.22):
        ring.add(torus((0, 0, z), Rr, 0.36), "#b9c2ca", mat=1, k=0.15)
    parts = [ring.build(voxel=0.08, pad=0.4, target_tris=1300, ao_scale=0.06)]
    keys = [("house", BRASS, None, -46, 4, 0.32, 8), ("house", KEY_SILVER, INK, -22, 2, -0.3, -10),
            ("skeleton", KEY_IRON, None, 1, -3, -0.42, 6), ("house", KEY_SILVER, RED, 24, 4, 0.36, 12),
            ("house", BRASS, "#3a7bd5", 47, 6, -0.28, -8), ("mailbox", BRASS, None, 69, 10, 0.3, 10)]
    for kind, metal, head, phi, spread, dz, roll in keys:
        a = np.radians(phi)
        parts.append(moved(_key(kind, metal, head), rot(z=phi + spread, x=roll), (Rr * np.cos(a), Rr * np.sin(a), dz)))
    a = np.radians(212)
    parts.append(moved(_key_flashlight(), rot(z=345, x=6), (Rr * np.cos(a), Rr * np.sin(a), 1.05)))
    a = np.radians(146)
    ringpt = np.array([Rr * np.cos(a), Rr * np.sin(a), 0.0])
    hole = ringpt + np.array([-1.9, 2.6, -0.45])
    parts.append(moved(_key_tag(), rot(z=62, y=3), hole))
    for off in (-0.22, 0.22):
        pts = bez([ringpt + (0, off, 0.3), (ringpt + hole) / 2 + (off, 0, 0.7), hole + (off * 0.4, 0, 0.25)], 10)
        parts.append(tube("string", pts, 0.13, "#c8453a", sides=6))
    mesh = merge("SM_KeyRing", *parts)
    lo, hi = mesh.v.min(0), mesh.v.max(0)
    mesh.v = mesh.v - (lo + hi) / 2
    return mesh


# ================================================================= messes (a pile the game shrinks + a flat splat)
def goo_paint(dark=1.0, seed=0.0):
    """Purple marbled with acid-green swirls (noise-warped bands, like stirred paint)."""
    P, G = hexcol(GOO_P) * dark, hexcol(GOO_G) * dark

    def paint(p, c):
        w = fbm(p * np.array([1, 1, 0.3]), 24, seed)
        s = np.sin(p[:, 0] * 0.13 + p[:, 1] * 0.075 + w * 10.0)
        g = sstep(0.42, 0.86, s)[:, None]
        return (P * (1 - g) + G * g) * (0.92 + 0.16 * noise(p, 5, seed + 1))[:, None]
    return paint


def goo_puddle():
    """Pivot: the centre on the floor. A pile of glossy alien goo ~80 across and 3-5 high (bubbles to z 6): a blobby
    outline, a few bubbles (one popped), and a drip ridge round the -X edge where it ran, with drops beyond; purple
    marbled with acid green. Built undecimated with its bottom dropped (it lies on the floor). SM_GooSplat goes under
    it."""
    m = Model("SM_GooPuddle")
    paint = goo_paint(1.0, 2.0)
    wob = lambda f: (lambda p: f(p) - 1.0 * (noise(p, 9, 5) - 0.5))
    blobs = ((0, 0, 30, 25, 3.1), (13, -11, 21, 17, 2.8), (-15, 9, 20, 17, 3.2), (5, 19, 16, 12, 2.5),
             (-9, -20, 15, 11, 2.4), (26, 11, 12, 10, 2.3), (-29, -6, 12, 9, 2.4), (30, -16, 8, 7, 2.0))
    for (x, y, rx, ry, h) in blobs:
        m.add(wob(ellipsoid((x, y, 0), (rx, ry, h))), GOO_P, mat=1, k=6, paint=paint)
    ridge = bez([(-22, -24, 1.0), (-40, -12, 1.1), (-38, 8, 1.1), (-24, 24, 1.0)], 12)
    m.add(worm(ridge, np.linspace(2.4, 3.0, len(ridge))), GOO_P, mat=1, k=3, paint=paint)
    for (x, y, r) in ((-44, -2, 2.6), (-48, 3, 2.0), (-42, 16, 2.2)):
        m.add(ellipsoid((x, y, 0), (r * 1.3, r, r * 0.8)), GOO_P, mat=1, k=2.5, paint=paint)
    m.sub(lambda p: p[:, 2], k=0.3)
    sdf = lambda p: m.eval(p)[0]
    pile = flat(m, 5.5, H=5.5, voxel=1.25, ao_scale=0.2)
    bits = [pile]
    for (x, y, r) in ((4, 3, 2.3), (-12, 12, 1.8), (16, -6, 2.0), (-5, -12, 1.4), (9, 14, 1.3)):
        z = _drop(sdf, x, y, 20)
        b = Model("bubble")
        b.add(sphere((0, 0, 0), r), "#b88ae0", mat=1)
        b.add(sphere((r * 0.35, -r * 0.3, r * 0.5), r * 0.28), "#f4ecff", mat=1, k=0.2)
        bits.append(moved(b.build(voxel=0.18, pad=0.5, target_tris=260, ao=False), None, (x, y, z - r * 0.5)))
    z = _drop(sdf, -18, -4, 20)
    b = Model("popped")
    b.add(torus((0, 0, 0), 2.0, 0.55), GOO_G, mat=1)
    bits.append(moved(b.build(voxel=0.15, pad=0.4, target_tris=300, ao=False), None, (-18, -4, z - 0.1)))
    return merge("SM_GooPuddle", *bits)


def goo_splat():
    """Pivot: the centre on the floor. The flat splatter under SM_GooPuddle: ~130 across, 0.5 thick (z 0..0.5), a
    splashy outline with arms flung out and satellite droplets; the puddle's colours a shade darker. Glossy."""
    rng = np.random.default_rng(7)
    fs = [circ2((0, 0), 33), circ2((14, -10), 25), circ2((-16, 9), 23), circ2((6, 19), 18), circ2((-8, -19), 16)]
    for i in range(9):
        a = i * 2 * np.pi / 9 + rng.uniform(-0.25, 0.25)
        L = rng.uniform(42, 58)
        d = np.array([np.cos(a), np.sin(a)])
        fs.append(seg2(d * 22, d * L, rng.uniform(5, 7.5), 2.8))
        fs.append(circ2(d * (L + 1.5), rng.uniform(3.2, 4.4)))
    sats = []
    for i in range(16):
        a = rng.uniform(0, 2 * np.pi)
        L = rng.uniform(46, 63)
        sats.append(circ2((L * np.cos(a), L * np.sin(a)), rng.uniform(2.9, 3.8)))
    body = union(fs, 5.0)
    f2 = lambda p: np.minimum(body(p) - 1.6 * (noise(xy0(p), 6, 3) - 0.5), union(sats)(p))
    m = Model("SM_GooSplat")
    m.add(slab(f2, 6.0, 2.6), GOO_P, mat=1, paint=goo_paint(0.8, 3.0))
    return flat(m, 0.5, H=6.0, voxel=2.0)


def _fluff(c, r, seed):
    """A cotton stuffing puff: a lumpy ball."""
    return lambda p: sphere(c, r)(p) - r * 0.38 * (fbm(p, r * 0.45, seed) - 0.45)


def _torn2(w, h, seed):
    """The 2D outline of a torn scrap of fabric about w x h (half sizes), ragged edges."""
    def f(q):
        dx = np.abs(q[:, 0]) - w
        dy = np.abs(q[:, 1]) - h
        d2 = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)
        return (d2 - 2.4 * (noise(xy0(q), 2.6, seed) - 0.5) - 1.2 * (noise(xy0(q), 1.1, seed + 4) - 0.5)) * 0.8
    return f


def _torn(w, h, th, seed, bend=0.0):
    """A torn fabric scrap in its own frame (lying on XY, thickness on Z), draped by bend (curving down at the
    edges)."""
    f2 = _torn2(w, h, seed)
    return lambda q: np.maximum(f2(q), np.abs(q[:, 2] + bend * (q[:, 0] ** 2 + 0.6 * q[:, 1] ** 2)) - th)


def _drop(f, x, y, top=80.0):
    """The height where a ray falling straight down at (x, y) first meets f."""
    zs = np.linspace(top, -5, 400)
    v = f(np.stack([np.full_like(zs, x), np.full_like(zs, y), zs], -1))
    i = int(np.argmax(v < 0))
    return zs[i] if v[i] < 0 else 0.0


def _scrap(w, h, seed, R, t, bend=0.0, th=0.5):
    """A torn scrap of yellow dummy fabric with most of a black target mark on it (crisp patches), built on its own so
    it isn't decimated (the mark needs the vertices): modelled 8x thicker then squashed, draped by bend, placed."""
    m = Model("scrap")
    H = 1.3
    f2 = _torn2(w, h, seed)
    m.add(lambda q: np.maximum(f2(q), np.abs(q[:, 2]) - H), DUMMY_Y, spots=True,
          paint=lambda q, c: c * (0.93 + 0.1 * noise(q, 1.5, 7))[:, None])
    m.set_spots(target_field([((w * 0.22, h * 0.15, H), (0, 0, 1), (0, 1, 0), min(w, h) * 0.82)]))
    mesh = m.build(voxel=1.0, pad=1.5, ao=False)
    mesh = keep_faces(mesh, mesh.n[mesh.f][:, :, 2].mean(1) > -0.6)
    s = th / H
    v, n = mesh.v.copy(), mesh.n.copy()
    v[:, 2] = v[:, 2] * s - bend * (v[:, 0] ** 2 + 0.6 * v[:, 1] ** 2)
    n[:, 2] /= s
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    n[:, 0] += 2 * bend * v[:, 0] * n[:, 2]
    n[:, 1] += 1.2 * bend * v[:, 1] * n[:, 2]
    mesh.v, mesh.n = v, n / np.linalg.norm(n, axis=1, keepdims=True)
    mesh.ao = np.full(len(v), 0.95)
    return moved(mesh, R, t)


def stuffing():
    """Pivot: the centre on the floor. A heap of white and cream cotton stuffing tufts (out of a shredded crash-test
    dummy), ~70 across and ~25 high, with three torn scraps of yellow dummy fabric lying on it, each showing most of a
    black target mark (crisp patches). SM_StuffingScatter is the flat stuff round it."""
    m = Model("SM_Stuffing")
    rng = np.random.default_rng(11)
    shade = lambda p, c: c * (0.88 + 0.16 * noise(p, 2.6, 2))[:, None]
    m.add(lambda p: ellipsoid((0, 0, 4), (27, 27, 15))(p) - 3.0 * (fbm(p, 6, 40) - 0.45), STUFF_C, k=3, paint=shade)
    puffs = []
    for i in range(44):
        rho = 30 * np.sqrt(rng.uniform(0, 1))
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(5.0, 8.8) * (1.15 - 0.35 * rho / 30)
        top = 22 * (1 - (rho / 34) ** 2)
        z = max(r * 0.55, top - r * 0.7)
        puffs.append(_fluff((rho * np.cos(a), rho * np.sin(a), z), r, i))
        m.add(puffs[-1], STUFF_W if rng.uniform() < 0.6 else STUFF_C, k=2.2, paint=shade)
    for i in range(7):
        a = i * 2 * np.pi / 7 + rng.uniform(-0.3, 0.3)
        rho = rng.uniform(31, 36)
        c = (rho * np.cos(a), rho * np.sin(a), 1.5)
        m.add((lambda c, i: lambda p: ellipsoid(c, (7, 5.5, 3.2))(p) - 1.4 * (fbm(p, 3.0, i + 50) - 0.45))(c, i),
              STUFF_C if i % 2 else STUFF_W, k=2.5, paint=shade)
    m.sub(lambda p: p[:, 2], k=0.4)
    sdf = lambda p: m.eval(p)[0]
    heap = m.build(voxel=0.6, target_tris=6200, ao_scale=0.3)
    parts = [heap]
    for (x, y, ang, w, h, seed, bend) in ((3, -4, 20, 11, 8, 3, 0.006), (17, 9, 150, 9, 6.5, 5, 0.008),
                                          (-15, -11, -70, 9.5, 7, 8, 0.008)):
        e = 3.0
        hz = lambda xx, yy: _drop(sdf, xx, yy, 40)
        n = unit((-(hz(x + e, y) - hz(x - e, y)) / (2 * e), -(hz(x, y + e) - hz(x, y - e)) / (2 * e), 1.0))
        R = basis(np.cross(n, (-np.sin(np.radians(ang)), np.cos(np.radians(ang)), 0)), up=n)
        parts.append(_scrap(w, h, seed, R, (x, y, hz(x, y) + 0.3), bend))
    return merge("SM_Stuffing", *parts)


def stuffing_scatter():
    """Pivot: the centre on the floor. Flat stuffing round SM_Stuffing: ~140 across, z 0..0.8: squashed tufts (bigger
    and bunched near the middle) and four flat scraps of yellow dummy fabric with black target marks."""
    m = Model("SM_StuffingScatter")
    rng = np.random.default_rng(23)
    shade = lambda p, c: c * (0.9 + 0.14 * noise(p, 3.0, 4))[:, None]
    for i in range(30):
        rho = 64 * rng.uniform(0, 1) ** 0.85
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(3.2, 8.5) * (1.25 - 0.55 * rho / 64)
        c = (rho * np.cos(a), rho * np.sin(a))
        h = rng.uniform(4.6, 6.3)
        f2 = (lambda c, r, i: lambda p: circ2(c, r)(p) - r * 0.4 * (fbm(xy0(p), r * 0.5, i) - 0.45))(c, r, i)
        lump = (lambda f2, h, i: lambda p: slab(f2, h, 2.0)(p) - 0.9 * (noise(p, 2.4, i) - 0.5))(f2, h, i)
        m.add(lump, STUFF_W if rng.uniform() < 0.6 else STUFF_C, k=1.5, paint=shade)
    marks = []
    for (x, y, ang, w, h, seed) in ((31, -24, 25, 9.5, 7, 2), (-39, 27, -40, 8.5, 6.5, 6), (13, 46, 70, 8, 6, 9),
                                    (-27, -41, 150, 9, 6.5, 12)):
        F = Frame(m, rot(z=ang), (x, y, 0))
        F.add(slab(_torn2(w, h, seed), 7.0, 2.0), DUMMY_Y, k=0.6, spots=True)
        marks.append((F.world((w * 0.22, h * 0.15, 7.0)), (0, 0, 1), F.R @ np.array([0, 1.0, 0]), min(w, h) * 0.82))
    m.set_spots(target_field(marks))
    return flat(m, 0.8, H=7.0, voxel=1.7)


def _scorch_outline(seed=1.0):
    """Radius of the scorch as a function of direction: a ragged disc with narrow soot rays."""
    rng = np.random.default_rng(int(seed * 10))
    rays = [(rng.uniform(0, 2 * np.pi), rng.uniform(7, 16), rng.uniform(60, 150)) for _ in range(17)]

    def R(p):
        th = np.arctan2(p[:, 1], p[:, 0])
        ring = np.stack([3 * np.cos(th), 3 * np.sin(th), np.zeros(len(p))], -1)
        out = 37 + 9 * (noise(ring, 1.0, seed) - 0.5)
        for a, A, pw in rays:
            out = out + A * np.clip(np.cos(th - a), 0, 1) ** pw
        return out
    return R


def scorch():
    """Pivot: the centre on the floor. A flat charcoal scorch mark ~120 across, z 0..0.4 (the embers to 0.8): sooty
    #2a2420 in the middle, fading to a dark brown at the edge, soot rays flung out, and seven tiny embers still
    glowing orange (glow slot)."""
    R = _scorch_outline(1.0)
    f2 = lambda p: (np.hypot(p[:, 0], p[:, 1]) - R(p)) * 0.6 - 1.0 * (noise(xy0(p), 5, 2) - 0.5)
    dots = union([circ2((53, -31), 2.6), circ2((-48, 41), 3.0), circ2((-57, -14), 2.2)])
    char, brown = hexcol(CHAR), hexcol("#56402e")

    def paint(p, c):
        t = np.hypot(p[:, 0], p[:, 1]) / np.maximum(R(p), 1)
        w = sstep(0.5, 1.05, t + 0.2 * (fbm(xy0(p), 16, 3) - 0.5))[:, None]
        col = char * (1 - w) + brown * w
        return col * (0.88 + 0.22 * fbm(xy0(p), 7, 1))[:, None]
    m = Model("SM_Scorch")
    m.add(slab(lambda p: np.minimum(f2(p), dots(p)), 4.0, 1.8), CHAR, paint=paint)
    base = flat(m, 0.4, H=4.0, voxel=2.9)
    rng = np.random.default_rng(5)
    embers = []
    for i in range(7):
        a = rng.uniform(0, 2 * np.pi)
        rho = rng.uniform(4, 24)
        e = Model("ember")
        r = rng.uniform(0.8, 1.6)
        e.add(ellipsoid((0, 0, 0), (r * 1.2, r, 0.78)), "#ffb347" if i % 3 else "#ff6a1f", mat=2)
        e.add(ellipsoid((r * 0.9, 0.3, 0), (r * 0.7, r * 0.6, 0.5)), "#ff6a1f", mat=2, k=0.4)
        e.sub(lambda p: p[:, 2], k=0.05)
        embers.append(moved(e.build(voxel=0.2, pad=0.6, ao=False, target_tris=90), rot(z=np.degrees(a)),
                            (rho * np.cos(a), rho * np.sin(a), 0)))
    return merge("SM_Scorch", base, *embers)


def scorch_bits():
    """Pivot: the centre on the floor. What was left burning: a little heap (~50 across, ~15 high) of charred chunks on
    grey ash, embers glowing in the cracks between them, and a bent, heat-tinted steel bracket (with a bolt hole)
    sticking up out of the +Y side."""
    m = Model("SM_ScorchBits")
    m.add(lambda p: ellipsoid((0, 0, 0), (25, 21, 4.6))(p) - 1.8 * (fbm(p, 5, 3) - 0.5), "#6d6560",
          paint=lambda p, c: c * (0.82 + 0.3 * noise(p, 2.5, 1))[:, None])
    rng = np.random.default_rng(17)
    crisp = lambda p, c: c * (0.78 + 0.44 * noise(p, 1.6, 6))[:, None]
    chunks = [(-6, 2, 6, 9, 6, 5), (8, -5, 5, 7, 5, 4.5), (2, 10, 4, 6, 5, 4), (-14, -8, 4, 6, 4.5, 4),
              (12, 9, 3.5, 5, 4, 3.5), (-2, -12, 3, 5.5, 4, 3.5), (-16, 9, 2.5, 4.5, 3.5, 3), (5, 2, 11, 5, 4, 3.5),
              (18, -2, 2.5, 3.5, 3, 2.5), (-9, 16, 2.0, 3.5, 3, 2.5)]
    for i, (x, y, z, hx, hy, hz) in enumerate(chunks):
        c = (x, y, z)
        R = xform(rbox(c, (hx, hy, hz), 1.6), rng.uniform(0, 180), rng.uniform(-30, 30), rng.uniform(-30, 30), about=c)
        m.add((lambda R, i: lambda p: R(p) - 1.1 * (noise(p, 2.2, i) - 0.5))(R, i), CHAR if i % 3 else "#3a2e28",
              k=1.2, paint=crisp)
    for (c, h, yaw, pitch, col) in (((1, -2, 8.6), (3.2, 0.9, 0.8), 30, -10, "#ff8a2a"),
                                    ((-8, 6, 7.4), (2.4, 0.8, 0.7), -50, 8, "#ff6a1f"),
                                    ((10, 4, 7.6), (2.6, 0.8, 0.7), 80, 0, "#ffa040"),
                                    ((-3, 9, 11.6), (1.8, 0.7, 0.6), 10, 15, "#ff6a1f")):
        m.add(xform(ellipsoid(c, h), yaw, pitch, 0, about=c), col, mat=2, k=0.4)
    heat = lambda p, c: c * (1 - 0.45 * sstep(6, 16, p[:, 2])[:, None]) + 0.45 * hexcol("#8a7ab8") * sstep(
        6, 16, p[:, 2])[:, None]
    path = [(-9, 15, 1.4), (6, 17.5, 2.6), (10, 18.5, 12.0), (17.5, 17, 15.5)]
    side = unit((0.12, -1, 0))
    for a, b in zip(path, path[1:]):
        m.add(bar(a, b, 4.6, 1.1, side, 0.4), "#8d969e", mat=1, k=0.6, paint=heat)
    m.sub(capsule((8.6, 14, 7.5), (8.6, 22, 7.5), 0.9), k=0.1, col=INK)
    m.sub(lambda p: p[:, 2], k=0.3)
    return m.build(voxel=0.45, target_tris=8000, ao_scale=0.3)


def water_puddle():
    """Pivot: the centre on the floor. A clear-water puddle, pale blue and glossy, ~110 across, 0.6 thick (z 0..0.6),
    a smooth outline with a lighter edge."""
    body = union([circ2((0, 0), 34), circ2((22, -14), 27), circ2((-24, 10), 26), circ2((8, 24), 19),
                  circ2((-10, -27), 17), circ2((36, 12), 14), circ2((-38, -14), 11)], 12.0)
    f2 = lambda p: body(p) - 3.0 * (noise(xy0(p), 30, 4) - 0.5)
    base, rim = hexcol("#9fd3ea"), hexcol("#d6eef8")
    m = Model("SM_WaterPuddle")
    m.add(slab(f2, 6.0, 3.0), "#9fd3ea", mat=1,
          paint=lambda p, c: base + (rim - base) * sstep(-4.0, -0.8, f2(p))[:, None])
    return flat(m, 0.6, H=6.0, voxel=2.3)


def coffee_spill():
    """Pivot: the centre on the floor. A flat spill of coffee ~70 across, 0.5 thick (z 0..0.5), glossy brown with the
    darker drying ring round its edge, a tongue run off toward +X and a few drops."""
    body = union([circ2((-6, 0), 21), circ2((8, -7), 15), circ2((-17, 10), 13), seg2((8, 0), (27, 6), 9, 6),
                  seg2((25, 6), (31, -6), 4, 3)], 6.0)
    drops = union([circ2((33, 15), 2.8), circ2((-30, -9), 3.2), circ2((12, 22), 2.5), circ2((-24, 20), 2.2)])
    f2 = lambda p: np.minimum(body(p) - 1.4 * (noise(xy0(p), 9, 6) - 0.5), drops(p))
    base, ring = hexcol("#6b3f22"), hexcol("#3e220d")

    def paint(p, c):
        w = sstep(-4.5, -1.6, f2(p))[:, None]
        return (base * (1 - w) + ring * w) * (0.95 + 0.1 * noise(p, 6, 2))[:, None]
    m = Model("SM_CoffeeSpill")
    m.add(slab(f2, 6.0, 2.4), "#6b3f22", mat=1, paint=paint)
    return flat(m, 0.5, H=6.0, voxel=1.45)


def lathe(name, prof, mat=1, n=36):
    """A surface of revolution about Z from [((r, z), colour, ao), ...] (outside on the right of travel); each
    point's colour paints the band up to the next point (as in factory_meshes)."""
    P = np.asarray([q for q, _, _ in prof], float)
    cols = [c for _, c, _ in prof]
    ao = [a for _, _, a in prof]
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


def coffee_cup():
    """Pivot: the bottom centre where it rests. A paper coffee cup (12 tall, r 3 at its base to 4.3 at the rim) lying
    tipped on its side with its mouth toward +X: white with a red band (a white pinstripe through it), a rolled rim,
    and coffee pooled in the mouth and dribbling out of it. About 16.4 x 9.2 x 9.1 with the dribble."""
    r = lambda z: 3.0 + 1.3 * z / 12
    W, Rd, Wi, Cb = "#f6f4ee", "#d8382f", "#ebe7dd", "#e3dfd4"
    prof = [((0, 0.0), Cb, .7), ((2.9, 0.0), Cb, .75), ((3.0, 0.25), W, .9), ((r(4.3), 4.3), Rd, 1),
            ((r(6.4), 6.4), W, 1), ((r(7.0), 7.0), Rd, 1), ((r(9.1), 9.1), W, 1), ((4.3, 12.0), W, 1),
            ((4.5, 12.12), W, 1), ((4.58, 12.38), W, 1), ((4.45, 12.6), W, 1), ((4.2, 12.5), Wi, 1),
            ((4.07, 12.0), Wi, .95), ((2.8, 0.6), Wi, .7), ((0, 0.6), Wi, .65)]
    tip = 90 - np.degrees(np.arctan(1.3 / 12))
    R = rot(y=tip)
    cup = moved(lathe("cup", prof, mat=0, n=40), R)
    lowest = cup.v[:, 2].min()
    level = lowest + 1.9
    inner = frustum(0.45, 12.6, 2.76, 4.1)
    m = Model("coffee")
    m.add(lambda p: np.maximum(inner(p @ R), p[:, 2] - level), "#5a3418", mat=1)
    mouth = R @ np.array([0, 0, 12.3])
    m.add(ellipsoid((mouth[0] + 1.0, 0, lowest + 0.42), (2.8, 3.2, 0.5)), "#5a3418", mat=1, k=1.2)
    m.sub(lambda p: p[:, 2] - lowest, k=0.05)
    coffee = m.build(voxel=0.08, pad=0.4, target_tris=1200, ao_scale=0.08)
    return ground(merge("SM_CoffeeCup", cup, coffee))


# ================================================================= the specimen H-7, "the Hound"
# Bred from the plant's cattle: a bull crossed with a hyena and an armadillo. The C++ animates the parts separately, so
# every joint is a ball (or, for the jaw, a pair of knuckles) centred exactly on its pivot: it turns in place without
# opening a seam. In the body's (actor's) frame: head at (150, 0, 170), jaw at head (25, 0, -25), legs at
# (+-100, +-55, 110), tail at (-150, 0, 160).
NOSE = "#c08aa8"
MOUTH = "#4a2340"
TONGUE = "#d77fa1"
TOOTH = "#f4eedc"
PAW = "#3e3248"
TIP = "#4a3f36"


def hide(belly=None, seed=0.0, scale=26.0):
    """The Hound's mottled grey-purple hide; belly=(z0, z1) fades it to the pale belly from z0 down to z1."""
    a, b, pale = hexcol(HIDE), hexcol(HIDE_D), hexcol(BELLY)

    def paint(p, c):
        w = sstep(0.4, 0.6, fbm(p, scale, seed))[:, None]
        col = (a * (1 - w) + b * w) * (0.93 + 0.14 * noise(p, 6, seed + 2))[:, None]
        if belly is not None:
            t = sstep(belly[0], belly[1], p[:, 2])[:, None]
            col = col * (1 - t) + pale * (0.96 + 0.08 * noise(p, 9, seed + 5))[:, None] * t
        return col
    return paint


def bone(tip_from=None, seed=1.0):
    """Bone plates and spikes: #d9cfb8 with a little wear; tip_from(p) -> 0..1 darkens toward the tips."""
    a, d = hexcol(BONE), hexcol(TIP)

    def paint(p, c):
        col = a * (0.9 + 0.14 * noise(p, 4, seed))[:, None]
        if tip_from is not None:
            t = sstep(0.62, 0.9, tip_from(p))[:, None]
            col = col * (1 - t) + d * t
        return col
    return paint


def _hound_core():
    """The body's skin as one SDF (shared by the hide, the plates on it and the veins stuck to it)."""
    parts = [(ellipsoid((0, 0, 150), (112, 58, 54)), 0),           # torso
             (ellipsoid((80, 0, 178), (66, 62, 51)), 30),          # the hunched shoulders
             (ellipsoid((-100, 0, 156), (55, 56, 44)), 30),        # the hips, lower
             (ellipsoid((8, 0, 127), (90, 50, 33)), 26),           # belly
             (capsule((92, 0, 198), (150, 0, 170), 39, 33), 22),   # the neck stump, ending round the neck joint
             (sphere((-146, 0, 160), 18), 14)]                     # the tail root
    for s in (-1, 1):
        parts.append((ellipsoid((100, 48 * s, 132), (36, 25, 44)), 18))     # shoulders over the front legs
        parts.append((ellipsoid((-100, 47 * s, 138), (42, 26, 46)), 18))    # haunches over the hind legs

    def f(p):
        d = parts[0][0](p)
        for g, k in parts[1:]:
            d = smin(d, g(p), k)
        return d
    return f


def grad(f, q, e=0.8):
    q = np.asarray(q, float)
    return unit([f((q + d)[None])[0] - f((q - d)[None])[0] for d in np.eye(3) * e])


def scute(m, skin, origin, direction, radii, lift=1.2, k=2.0, seed=0.0):
    """A bony scute stuck onto a skin SDF: an oval dome where a ray from origin (inside) leaves the skin, lying on the
    surface (its local z is the skin's normal, its local x runs along the body). Returns (centre, normal)."""
    q = hit(skin, origin, direction)
    n = grad(skin, q)
    along_ = np.array([1.0, 0, 0]) - n[0] * n
    R = np.stack([unit(along_), unit(np.cross(n, along_)), n], 1)
    c = q + n * lift
    rx, ry, _ = radii
    rim = lambda p, col: col * (1 - 0.2 * sstep(0.72, 0.98, np.hypot(p[:, 0] / rx, p[:, 1] / ry)))[:, None]
    Frame(m, R, c).add(ellipsoid((0, 0, 0), radii), BONE, k=k, paint=chain(bone(None, seed), rim))
    return c, n


# glowing veins on the flanks, as (x, z) control points (stuck onto the skin either side), and spots (x, z, r)
VEINS = [[(62, 206), (52, 184), (34, 160), (26, 140)], [(52, 184), (66, 166), (70, 146)],
         [(-62, 190), (-80, 172), (-104, 160)], [(-80, 172), (-76, 150), (-88, 132)], [(8, 196), (-6, 178), (-4, 160)]]
SPOTS = [(-120, 176, 3.6), (-112, 186, 2.6), (-128, 166, 2.4), (-40, 186, 2.2), (-30, 176, 3.0), (110, 198, 2.6),
         (120, 188, 3.4)]


def spec_body():
    """Pivot: the floor point under the middle of the body (0, 0, 0); it faces +X. The Hound's body, ~300 long (x
    -165..185 with the neck stump's end round the neck joint) and ~150 wide: hunched like a hyena, the shoulders up
    at ~z 237 (x 85) sloping down to the hips at ~z 200 (x -110), the belly's underside at ~z 90; bone armour down
    the spine (a ridge of big oval scutes, each with a spike, and a row of smaller ones down each side), acid-green
    veins and spots glowing on the flanks (sparingly), a mottled grey-purple hide fading to a pale belly. The neck
    stump ends in a ball round the neck joint (150, 0, 170), the tail root in one round (-150, 0, 160), and muscled
    shoulders and haunches cover the leg tops at (+-100, +-55, 110)."""
    core = _hound_core()
    m = Model("SM_SpecBody")
    m.add(core, HIDE, paint=hide((150, 106), 0.0))
    # armour: a spiked row of big oval bone scutes down the spine and two rows of smaller ones down each side
    for i, x in enumerate(np.linspace(124, -138, 10)):
        c, n = scute(m, core, (x, 0, 150), (0, 0, 1), (17.5, 23, 6.5), 1.0, seed=i)
        L = 9 + 10 * sstep(-120, 90, x)
        d = unit(n + np.array([-0.5, 0, 0]))
        a, b = c + n * 3.5, c + n * 3.5 + d * L
        m.add(capsule(a, b, 5.0, 1.1), BONE, k=2.0, paint=bone(lambda p, a=a, b=b: ((p - a) @ unit(b - a)) / L, 4))
    for s in (-1, 1):
        for i, x in enumerate(np.linspace(110, -126, 9)):
            scute(m, core, (x, 0, 150), (0, s * np.sin(0.68), np.cos(0.68)), (15.5, 15, 5.2), 0.6, seed=20 + i)
    for s in (-1, 1):
        for vein in VEINS:
            pts = [hit(core, (x, 0, z), (0, s, 0)) - np.array([0, s * 0.9, 0]) for x, z in bez(vein, 10)[:, :2]]
            m.add(worm(pts, np.linspace(2.0, 1.2, len(pts))), ACID, mat=2, k=0.8)
        for x, z, r in SPOTS:
            q = hit(core, (x, 0, z), (0, s, 0))
            m.add(sphere(q - np.array([0, s * r * 0.55, 0]), r), ACID, mat=2, k=0.6)
    return m.build(voxel=2.0, target_tris=20000, ao_scale=1.0)


def spec_head():
    """Pivot: the neck joint (it sits at the body's (150, 0, 170)); it faces +X and reaches ~120 forward. A massive
    bull skull of a head: a bone shield over the brow, two big cream horns (dark tips) sweeping out and forward to
    about (100, +-96, 72), a cluster of six small glowing yellow eyes on the brow, a wide flat mauve nose (x ~119)
    with a brass ring through it, chunky teeth and two fangs along the upper jaw's lower edge (the mouth's roof is
    dark), floppy ears, and a yellow ear tag hanging off the right (+Y) ear: a blank flat face toward +X at x 23.3,
    centred (23.3, 61, -15), 17 wide x 14 tall, for the game's number. The underside, where SM_SpecJaw closes, is at
    z -25; the jaw hinge is at (25, 0, -25). Behind the pivot a ball (r 35) round the joint covers the neck stump's
    end."""
    m = Model("SM_SpecHead")
    hp = hide((-14, -26), 7.0, 22.0)
    parts = [(sphere((0, 0, 0), 35), 0), (ellipsoid((30, 0, 14), (46, 44, 40)), 14),
             (ellipsoid((58, 0, 22), (31, 46, 28)), 12), (rbox((80, 0, -3), (34, 35, 22), 16), 14)]
    for s in (-1, 1):
        parts.append((ellipsoid((52, 36 * s, -6), (28, 15, 19)), 12))

    def core(p):
        d = parts[0][0](p)
        for g, k in parts[1:]:
            d = smin(d, g(p), k)
        return d
    roof = lambda p, c: np.where(((p[:, 2] < -21) & (np.abs(p[:, 1]) < 27) & (p[:, 0] > 34) & (p[:, 0] < 108))[:, None],
                                 hexcol(MOUTH), c)
    m.add(core, HIDE, paint=chain(hp, roof))
    # the bone shield over the brow, and its ridge
    def shield(p):
        d = core(p)
        out = np.maximum(d - 3.5, -(d + 1.0))
        cut = np.maximum(31 - p[:, 2] - 0.42 * (p[:, 0] - 40),
                         np.abs(p[:, 1]) - 38 + 0.42 * np.maximum(p[:, 0] - 44, 0))
        return np.maximum(out, np.maximum(cut, p[:, 0] - 90))
    m.add(shield, BONE, k=1.2, paint=bone(None, 6))
    for x, z, r in ((38, 55, 5.4), (56, 50, 4.6), (72, 43, 3.6)):
        m.add(sphere((x, 0, z), r), BONE, k=3, paint=bone(None, 6))
    # horns
    for s in (-1, 1):
        path = bez([(28, 34 * s, 38), (30, 78 * s, 50), (64, 104 * s, 54), (100, 96 * s, 72)], 14)
        t = along(path)

        def horn(p, c, t=t):
            u = t(p)
            col = hexcol("#efe3c4") * (1 - 0.1 * ((np.mod(u * 9, 1) < 0.18) & (u < 0.45)))[:, None]
            return col * (1 - sstep(0.7, 0.92, u))[:, None] + hexcol("#3a302a") * sstep(0.7, 0.92, u)[:, None]
        m.add(worm(path, np.linspace(13, 2.4, len(path))), "#efe3c4", k=3.5, paint=horn)
        m.add(sphere((28, 37 * s, 37), 14), BONE, k=4, paint=bone(None, 8))
    # six eyes in a cluster on the brow, each in a dark socket
    for y, z, r in ((8, 26, 5.2), (19, 29, 4.1), (13, 16, 3.9)):
        for s in (-1, 1):
            q = hit(core, (40, y * s, z), (1, 0.15 * s, 0.1))
            d = unit((1, 0.15 * s, 0.1))
            m.sub(sphere(q, r + 1.6), k=1.0, col="#2a1b2e")
            m.add(sphere(q - d * r * 0.35, r), EYE_Y, mat=2, k=0.5)
    # the nose, its nostrils and the ring
    m.add(ellipsoid((108, 0, -3), (11, 31, 17)), NOSE, k=6,
          paint=lambda p, c: c * (0.92 + 0.12 * noise(p, 5, 2))[:, None])
    for s in (-1, 1):
        m.sub(ellipsoid((118, 13 * s, 0), (5, 6.5, 4.5)), k=1.5, col="#2a1b2e")
    m.add(torus((117, 0, -9), 8.5, 1.8, axis=1), BRASS, mat=1, k=0.5)
    # upper teeth along the jaw's edge, and two fangs
    for x in np.linspace(46, 96, 6):
        for s in (-1, 1):
            m.add(capsule((x, 29 * s, -19), (x + 1, 29 * s, -33), 4.3, 1.3), TOOTH, mat=1, k=1.2)
    for y in (-10, 0, 10):
        m.add(capsule((108, y, -19), (109, y, -32), 4.0, 1.2), TOOTH, mat=1, k=1.2)
    for s in (-1, 1):
        m.add(capsule((102, 21 * s, -17), (105, 22 * s, -41), 6.0, 1.4), TOOTH, mat=1, k=1.5)
    # ears, the right one tagged
    for s in (-1, 1):
        F = Frame(m, rot(x=-32 * s), (16, 42 * s, 12))
        F.add(ellipsoid((0, 17 * s, 0), (8, 18, 4.8)), HIDE, k=4,
              paint=lambda q, c: np.where((q[:, 0] > 3.2)[:, None], hexcol(NOSE), hide(None, 7.0)(q, c)))
    m.add(cyl((20, 59, -2), 2.4, 3.2, round_=1, axis=0), TAG_Y, k=0.8)
    m.add(rbox((22, 61, -15), (1.3, 8.5, 7), 1.0), TAG_Y, k=0.8)
    return m.build(voxel=1.2, target_tris=18000, ao_scale=0.6)


def spec_jaw():
    """Pivot: the jaw hinge (it sits at the head's (25, 0, -25)); the jaw reaches ~88 forward (+X). Hinge knuckles on
    the axis (y +-22..34), a thick U-shaped lower jaw with a heavy chin, lower teeth and two tusks pointing up from
    its top edge, a dark mouth and a thick pink tongue. Closed (no rotation) its top (z ~0) tucks under the head's
    underside with the upper teeth outside it; open it by pitching the front down about Y."""
    m = Model("SM_SpecJaw")
    hp = hide((-6, -22), 9.0, 22.0)
    for s in (-1, 1):
        m.add(cyl((0, 28 * s, 0), 10, 6, round_=3, axis=1), HIDE, paint=hp)
    m.add(rbox((44, 0, -11), (44, 24, 10.5), 9.5), HIDE, k=8, paint=hp)
    m.add(ellipsoid((76, 0, -15), (16, 24, 12)), HIDE, k=10, paint=hp)
    for s in (-1, 1):
        m.add(ellipsoid((26, 21 * s, -10), (26, 8, 11)), HIDE, k=8, paint=hp)
    m.sub(rbox((48, 0, 3), (36, 18, 9), 6), k=2, col=MOUTH)
    m.add(ellipsoid((46, 0, -4.5), (30, 12.5, 5.5)), TONGUE, mat=1, k=3)
    m.add(ellipsoid((71, 0, -3.5), (10, 10, 4.2)), TONGUE, mat=1, k=4)
    m.sub(capsule((24, 0, 1.2), (70, 0, 1.6), 1.0), k=0.6, col="#b85c84")
    for x in np.linspace(24, 70, 5):
        for s in (-1, 1):
            m.add(capsule((x, 20.5 * s, -3), (x, 20.5 * s, 8), 3.6, 1.0), TOOTH, mat=1, k=1.0)
    for s in (-1, 1):
        m.add(capsule((82, 15 * s, -4), (84, 17 * s, 13), 5.0, 1.4), TOOTH, mat=1, k=1.2)
    return m.build(voxel=0.9, target_tris=8000, ao_scale=0.5)


def spec_leg():
    """Pivot: the top joint (a ball, r 22, centred on it); the leg hangs straight down to its sole at z -110. Thick and
    muscular at the top, a wide dark paw (x -11..27, 38 wide) with three big curved bone claws (dark tips) reaching
    forward (+X) to x ~44 and down to the floor. Symmetric in Y: one mesh for all four legs."""
    m = Model("SM_SpecLeg")
    hp = hide(None, 4.0, 20.0)
    m.add(sphere((0, 0, 0), 22), HIDE, paint=hp)
    m.add(capsule((0, 0, -2), (5, 0, -52), 23, 17), HIDE, k=8, paint=hp)
    m.add(ellipsoid((10, 0, -22), (16, 20, 22)), HIDE, k=9, paint=hp)
    m.add(ellipsoid((-7, 0, -28), (14, 18, 19)), HIDE, k=9, paint=hp)
    m.add(capsule((5, 0, -54), (0, 0, -92), 17, 13.5), HIDE, k=8, paint=hp)
    m.add(ellipsoid((8, 0, -100), (19, 19, 11)), PAW, k=8)
    for y in (-12, 0, 12):
        m.add(sphere((24, y, -101), 7.5), PAW, k=4)
        path = bez([(26, y, -97), (36, y * 1.05, -96), (42, y * 1.1, -103), (43, y * 1.1, -110)], 8)
        t = along(path)
        m.add(worm(path, np.linspace(4.8, 1.3, len(path))), BONE, k=1.5, paint=bone(t, 5))
    m.sub(lambda p: p[:, 2] + 110, k=0.5)
    return m.build(voxel=0.9, target_tris=6000, ao_scale=0.5)


def spec_tail():
    """Pivot: the root (a ball, r 21, centred on it); the tail runs back along -X ~165 with a slight droop then an
    upward curl, thick at the root and tapering to a bony mace (around (-166, 0, 28), ~200 from the root to the back
    spike's tip) with six bone spikes; small bone scutes along its top and a few glowing spots."""
    m = Model("SM_SpecTail")
    hp = hide(None, 11.0, 20.0)
    path = bez([(0, 0, 0), (-50, 0, -16), (-100, 0, -14), (-138, 0, 4), (-158, 0, 22)], 16)
    radii = np.linspace(20, 9, len(path))
    tail = worm(path, radii)
    m.add(sphere((0, 0, 0), 21), HIDE, paint=hp)
    m.add(tail, HIDE, k=5, paint=hp)
    for i in (2, 4, 6, 8, 10, 12):
        P = path[i]
        scute(m, tail, P, (0.15, 0, 1), (9.5 - i * 0.3, 10 - i * 0.3, 4), 0.6, k=1.5, seed=i)
    club = np.array([-166.0, 0, 28])
    m.add(ellipsoid(club, (23, 19, 18)), BONE, k=8, paint=bone(None, 9))
    for dvec in ((0.1, 0, 1), (0, 1, 0.25), (0, -1, 0.25), (-0.75, 0, 0.6), (-0.5, 0.75, -0.25), (-0.5, -0.75, -0.25)):
        d = unit(dvec)
        a = club + d * np.array([20, 16, 15]) * 0.8
        b = a + d * 17
        m.add(capsule(a, b, 6.5, 1.2), BONE, k=2, paint=bone(lambda p, a=a, b=b: ((p - a) @ unit(b - a)) / 17, 4))
    for i, r in ((5, 2.6), (8, 2.2), (10, 2.0)):
        P = path[i]
        m.add(sphere(P + np.array([0, 0, radii[i] - r * 0.5]), r), ACID, mat=2, k=0.5)
    return m.build(voxel=1.1, target_tris=8000, ao_scale=0.6)


# ================================================================= the arena (basement)
SLICKER = "#ffe04d"        # the rain slicker: a lighter, lemon yellow than the dummy, and glossy
SLICKER_IN = "#c9a92a"
REFLECT = "#dfe4e8"
HELMET = "#e8553a"
BOOT = "#2f5a3c"
GUNMETAL = "#5d6770"


def _dummy_head(F, marks):
    """The dummy's head, miner's helmet and hook eye in F's frame (the eye's top at the origin, facing +X)."""
    F.add(torus((0, 0, -3.2), 2.3, 0.8, axis=1), STEEL, mat=1)
    F.add(capsule((0, 0, -5.6), (0, 0, -11), 0.95), STEEL, mat=1, k=0.4)
    F.add(cyl((0, 0, -10.4), 2.4, 0.7, round_=0.3), STEEL_D, mat=1, k=0.3)
    F.add(above(sphere((0.5, 0, -25.5), 15.2), -25.5), HELMET, mat=1, k=0.5)
    F.add(ellipsoid((2.5, 0, -25.5), (17, 15.5, 1.5)), HELMET, mat=1, k=1.2)
    F.add(inter(sphere((0.5, 0, -25.5), 16.2), rbox((0, 0, -12), (16, 2.2, 10))), HELMET, mat=1, k=0.8)
    F.add(rbox((13.4, 0, -18.6), (1.4, 2.8, 3.0), 0.7), INK, k=0.8)
    F.add(cyl((15.6, 0, -18.6), 3.6, 2.0, round_=0.9, axis=0), INK, mat=1, k=0.6)
    F.add(cyl((17.5, 0, -18.6), 2.85, 0.35, round_=0.2, axis=0), "#fff4c2", mat=2, k=0.2)
    F.add(capsule((12.5, -2.5, -22), (-4, -14.5, -24.5), 0.6), INK, k=0.3)
    F.add(ellipsoid((0, 0, -32), (12.5, 12, 13.5)), DUMMY_Y, spots=True)
    F.add(sphere((12.2, 0, -33.5), 2.1), DUMMY_Y, k=1.3, spots=True)
    for s in (-1, 1):
        marks.append((F.world((0, 11.6 * s, -34.5)), F.R @ np.array([0, s, 0.0]), F.R @ np.array([0, 0, 1.0]), 5.0))
    F.add(capsule((0, 0, -44), (0, 0, -52), 4.8), INK, k=1.5)
    for z in (-46.8, -49.6):
        F.add(torus((0, 0, z), 4.9, 0.7), "#3a3a40", k=0.3)


def _dummy(R=None, t=(0, 0, 0), arms=24.0, detail=1.0, name="dummy"):
    """The crash-test dummy dressed as a sewer worker (rain slicker open over its target-marked chest, rubber boots, a
    miner's helmet with a lamp), hanging from the hook eye on its helmet: in its own frame the eye's top is the
    origin and it hangs to z -190, facing +X; placed by (R, t); arms = how far the arms swing out (degrees). Built as
    three pieces, each decimated on its own, so the head and chest (the target marks) keep enough vertices."""
    head = Model(name + "_head")
    marks = []
    _dummy_head(Frame(head, R, t), marks)
    head.set_spots(target_field(marks))
    chest = Model(name + "_chest")
    C = Frame(chest, R, t)
    C.add(lambda q: np.maximum(ellipsoid((2.5, 0, -74), (13.2, 17, 21))(q), 4 - q[:, 0]), DUMMY_Y, spots=True)
    chest.set_spots(target_field([(C.world((15.4, 0, -69)), C.R @ np.array([1.0, 0, 0]), C.R @ np.array([0, 0, 1.0]),
                                   6.2)]))
    body = Model(name + "_body")
    F = Frame(body, R, t)

    def bands(q, c):
        on = ((q[:, 2] > -113) & (q[:, 2] < -108)) | ((q[:, 2] > -98) & (q[:, 2] < -95))
        return np.where(on[:, None], hexcol(REFLECT), c)
    coat = union([rbox((0, 0, -80), (14.5, 21, 27), 11), rbox((0, 0, -106), (16.5, 23.5, 13), 9)], 6)
    F.add(coat, SLICKER, mat=1, paint=bands)
    opening = lambda q: np.maximum(np.abs(q[:, 1]) - (5.5 + np.clip(-52 - q[:, 2], 0, 80) * 0.22), 5.5 - q[:, 0])
    F.sub(lambda q: np.maximum(opening(q), q[:, 2] + 51), k=1.5, col=SLICKER_IN)
    F.add(torus((0, 0, -52.5), 9.2, 3.2), SLICKER, mat=1, k=2)
    F.add(ellipsoid((-12.5, 0, -55), (6.5, 13, 8)), SLICKER, mat=1, k=3)
    for s in (-1, 1):
        for z in (-62, -76, -90, -104):
            w = 5.5 + (-52 - z) * 0.22
            F.add(sphere((14.2 + 0.03 * (z + 62), s * (w + 1.6), z), 1.0), STEEL, mat=1, k=0.3)
        F.add(rbox((15.6, 13 * s, -101), (1.4, 6, 5), 1.0), SLICKER, mat=1, k=1.0)
        a = np.radians(arms)
        sh = np.array([0, 19.5 * s, -57.0])
        d1 = unit((0.1, s * np.sin(a), -np.cos(a)))
        d2 = unit(d1 + np.array([0.3, 0, 0]))
        el = sh + d1 * 26
        wr = el + d2 * 24
        F.add(capsule(sh, el, 7.6, 7.0), SLICKER, mat=1, k=4)
        F.add(capsule(el, wr, 7.0, 6.6), SLICKER, mat=1, k=3,
              paint=lambda q, c, wr=wr, d2=d2: np.where((np.abs((q - wr) @ d2 + 4.5) < 2.2)[:, None],
                                                        hexcol(REFLECT), c))
        F.add(capsule(wr - d2 * 0.5, wr + d2 * 2.5, 3.6), INK, k=1.0)
        hd = wr + d2 * 7.5
        F.add(ellipsoid(hd, (4.4, 4.0, 6.2)), DUMMY_Y, k=1.5)
        F.add(capsule(hd + (1.5, s * 1.5, 2), hd + (4.5, s * 3.5, -1), 1.7), DUMMY_Y, k=1.2)
        hip, knee, ank = np.array([0, 9.5 * s, -104.0]), np.array([1.5, 10 * s, -140.0]), np.array([0, 10 * s, -151.0])
        F.add(capsule(hip, knee, 7.6, 7.0), DUMMY_Y, k=3)
        F.add(capsule(knee, ank, 7.0, 6.8), DUMMY_Y, k=3)
        F.add(cyl(knee + (6.8, 0, 0), 3.0, 1.2, round_=0.5, axis=0), INK, k=0.6)
        F.add(capsule((0, 10 * s, -150), (0, 10 * s, -180), 8.6), BOOT, mat=1, k=0.8)
        F.add(torus((0, 10 * s, -150), 8.4, 1.8), BOOT, mat=1, k=1)
        F.add(ellipsoid((5, 10 * s, -184), (13, 8.2, 5.6)), BOOT, mat=1, k=4)
        F.add(rbox((5, 10 * s, -188.5), (13.4, 8.4, 1.5), 1.0), "#1f3a28", mat=1, k=0.8)
    chest_tris = int(1400 * max(detail, 0.45))         # the target mark needs these even on a low-detail dummy
    return [head.build(voxel=0.4 / max(detail, 0.5) ** 0.5, target_tris=int(3000 * detail), ao_scale=0.3),
            chest.build(voxel=0.5, target_tris=chest_tris, ao_scale=0.3),
            body.build(voxel=0.7 / max(detail, 0.5) ** 0.5, target_tris=int(7000 * detail) - chest_tris, ao_scale=0.5)]


def arena_dummy():
    """Pivot: the top of the steel hook eye on its helmet (it hangs from a ceiling cable); the mesh hangs down from z
    0 to z -190, facing +X. A crash-test dummy (yellow, black-and-yellow target marks on the chest and on both sides
    of the head: crisp patches) dressed as a sewer worker: a glossy lemon rain slicker hanging open (reflective
    bands, snaps, a hood down its back), dark green rubber boots, a red-orange miner's helmet with a glowing lamp.
    Arms out a little (~94 across the hands)."""
    return merge("SM_ArenaDummy", *_dummy(arms=24.0))


def dummy_head():
    """Pivot: the bottom centre where it rests. The dummy's head knocked off (~40 x 54 x 31 with its hook eye and neck
    stub): the round yellow head with its target marks, the red-orange miner's helmet (lamp, hook eye) and the black
    neck stub with stuffing poking out, lying on its side (its -Y side down, one target mark up)."""
    m = Model("SM_DummyHead")
    marks = []
    F = Frame(m, rot(z=28, x=84), (0, 0, 0))
    _dummy_head(F, marks)
    for i, (c, r) in enumerate((((0, 0, -53.5), 4.6), ((2.5, 2.5, -55.5), 3.2), ((-2.5, -1.5, -56), 2.8))):
        F.add(_fluff(c, r, 60 + i), STUFF_W, k=1.2)
    m.set_spots(target_field(marks))
    return ground(m.build(voxel=0.3, target_tris=5500, ao_scale=0.3))


def dummy_rack():
    """Pivot: floor centre. A steel storage rack 300 wide (Y) x 72 deep x 232 tall: two end frames, a round top rail at
    z 226 and a back stretcher, with three spare dummies (as SM_ArenaDummy, arms down, a little less detail) hanging off
    S-hooks on the top rail at y -95, 0, 95, their boots ~27 off the floor."""
    dummy = merge("dummy", *_dummy(arms=7.0, detail=0.25))
    parts = []
    for y, yaw in ((-95, 8), (0, -5), (95, 12)):
        parts.append(moved(dummy, rot(z=yaw), (0, y, 216)))
        h = Model("hook")
        h.add(torus((0, 0, 226), 3.6, 0.75, axis=1), STEEL_D, mat=1)
        h.add(capsule((0, 0, 222.4), (0, 0, 217.5), 0.75), STEEL_D, mat=1, k=0.3)
        h.add(torus((0, 0, 215.6), 2.0, 0.7, axis=0), STEEL_D, mat=1, k=0.3)
        parts.append(moved(h.build(voxel=0.25, pad=0.6, target_tris=300), None, (0, y, 0)))
    for s in (-1, 1):
        e = Model("end")
        for x in (-31, 31):
            e.add(rbox((x, 0, 115), (2.2, 2.2, 115), 0.8), STEEL, mat=1, k=0.5)
        e.add(rbox((0, 0, 229), (34, 2.6, 2.2), 0.9), STEEL, mat=1, k=1)
        e.add(rbox((0, 0, 3), (36, 4, 3), 1.2), STEEL_D, mat=1, k=1)
        e.add(rbox((0, 0, 120), (31, 1.6, 1.6), 0.6), STEEL, mat=1, k=0.8)
        e.add(cyl((0, -2.8 * s, 226), 4.0, 1.2, round_=0.5, axis=1), STEEL_D, mat=1, k=0.8)
        parts.append(moved(e.build(voxel=0.7, pad=1.5, target_tris=600), None, (0, 146 * s, 0)))
    parts.append(tube("rail", [(0, -147, 226), (0, 147, 226)], 2.6, STEEL, mat=1, sides=14))
    parts.append(tube("stretch", [(-31, -145, 18), (-31, 145, 18)], 1.8, STEEL, mat=1, sides=10))
    return floor_clip(merge("SM_DummyRack", *parts))


def pen_gate():
    """Pivot: bottom centre (the spike tips touch z 0). A heavy portcullis that lifts: 420 wide (Y) x 322 tall x 22
    deep. Fourteen thick round gunmetal bars (r 6, every 30), three riveted cross straps (z 110, 200, 285), a top
    beam with two lifting eyes (y +-150, on top at z ~320) for the chains, and a bottom bar (z 22..42) in hazard
    stripes (material slot 3) with a big tooth-like spike under every bar."""
    m = Model("SM_PenGate")

    def rep(f):
        def g(p):
            i = np.clip(np.round((p[:, 1] + 195) / 30), 0, 13)
            return f(p - np.stack([np.zeros(len(p)), -195 + 30 * i, np.zeros(len(p))], -1))
        return g
    m.add(rep(capsule((0, 0, 34), (0, 0, 304), 6)), GUNMETAL, mat=1, paint=grime(0.14, 22, 2))
    for z in (110, 200, 285):
        m.add(rbox((0, 0, z), (10.5, 206, 7.5), 2.5), "#4a535c", k=1.5, paint=grime(0.12, 18, z))
        for x in (-10.6, 10.6):
            m.add(rep(sphere((x, 0, z), 2.3)), STEEL, mat=1, k=0.5)
    m.add(rbox((0, 0, 309), (11, 210, 8), 3), "#4a535c", k=2, paint=grime(0.12, 18, 5))
    for y in (-150, 150):
        m.add(rbox((0, y, 316), (6, 9, 2.5), 1.2), "#4a535c", k=1.5)
        m.add(torus((0, y, 313.5), 5.6, 2.4, axis=0), STEEL_D, mat=1, k=0.8)
    m.add(rbox((0, 0, 32), (11, 210, 10), 3), YEL, mat=3, k=2)
    m.add(rep(capsule((0, 0, 24), (0, 0, 1.0), 7.5, 1.3)), STEEL_D, mat=1, k=2)
    return floor_clip(m.build(voxel=1.5, target_tris=10000, ao_scale=1.2))


def floodlight():
    """Pivot: the bracket's mounting point at the back (x 0, on the wall or ceiling); the lamp faces +X. A stadium
    floodlight: a wall plate and arm, a yoke holding the head on two pivot knobs (y +-34), the head a chunky box
    ~30 deep x 60 wide x 45 tall with cooling fins on its back, a visor over the front, and a grille of bars over the
    glowing lens (glow slot) whose face is at x ~46."""
    m = Model("SM_Floodlight")
    HD = "#3b4048"
    m.add(rbox((1.6, 0, 0), (1.6, 11, 15), 1.5), STEEL_D, mat=1)
    for y in (-7, 7):
        for z in (-11, 11):
            m.add(sphere((3.2, y, z), 1.3), STEEL, mat=1, k=0.3)
    m.add(rbox((8, 0, 0), (5, 5.5, 5.5), 2.2), STEEL_D, mat=1, k=1.5)
    m.add(cyl((13.4, 0, 0), 7, 1.4, round_=0.6, axis=0), STEEL_D, mat=1, k=0.8)
    m.add(rbox((16.5, 0, 0), (2.4, 36.5, 4.2), 1.8), YEL, k=1)
    for s in (-1, 1):
        m.add(rbox((24.5, 35 * s, 0), (9, 2.4, 4.6), 1.8), YEL, k=2)
        m.add(cyl((32, 35.5 * s, 0), 5.5, 2.8, round_=1.2, axis=1), INK, mat=1, k=0.8)
        m.add(cyl((32, 39.5 * s, 0), 3, 2, round_=0.8, axis=1), STEEL, mat=1, k=0.6)
    m.add(rbox((34, 0, 0), (12.5, 30, 22.5), 6), HD, mat=1)
    for y in np.linspace(-24, 24, 9):
        m.add(rbox((20, y, 0), (2.5, 1.0, 18), 0.8), HD, mat=1, k=0.6)
    m.add(rbox((47, 0, 22.5), (6.5, 30, 1.6), 1.2), HD, mat=1, k=1.5)
    m.sub(rbox((48.5, 0, 0), (2.8, 26, 19), 4), k=1, col="#20242a")
    m.add(rbox((45.6, 0, 0), (0.6, 26.5, 19.5), 3.5), "#fff3cf", mat=2, k=0.3)
    for z in (-12, -4, 4, 12):
        m.add(capsule((47.4, -27, z), (47.4, 27, z), 0.75), INK, mat=1, k=0.4)
    for y in (-13, 0, 13):
        m.add(capsule((47.6, y, -20), (47.6, y, 20), 0.75), INK, mat=1, k=0.4)
    m.add(capsule((22, 10, -19), (12, 10, -26), 1.3), INK, k=0.6)
    return m.build(voxel=0.5, target_tris=8000, ao_scale=0.4)


def arena_bumper():
    """Pivot: the bottom centre of its back face (x 0, against the wall); 200 wide (Y) x 140 tall x 25 thick (x 0..25).
    Scuffed rust-red padding in tufted squares (5 x 3, buttons where they meet) between steel rails top and bottom,
    two sets of big claw gouges through to the cream foam, and two glossy goo stains with drips."""
    m = Model("SM_ArenaBumper")
    PAD = "#a8432f"

    def pillows(p):
        iy = np.clip(np.round((p[:, 1] + 80) / 40), 0, 4)
        iz = np.clip(np.round((p[:, 2] - 28.67) / 41.33), 0, 2)
        q = p - np.stack([np.zeros(len(p)), -80 + 40 * iy, 28.67 + 41.33 * iz], -1)
        return rbox((15, 0, 0), (9.5, 19.6, 20.2), 8.5)(q)
    pad = lambda p: np.maximum(union([rbox((7, 0, 70), (7, 100, 62), 2), pillows], 2.5)(p), np.abs(p[:, 1]) - 100)
    scuff = lambda p, c: c * (0.86 + 0.2 * fbm(p, 9, 4))[:, None] + 0.08 * sstep(0.68, 0.8, noise(p, 5, 7))[:, None]
    m.add(pad, PAD, paint=scuff)
    for iy in range(6):
        for iz in range(4):
            y, z = -100 + 40 * iy, 8 + 41.33 * iz
            if abs(y) < 99 and 9 < z < 131:
                m.add(sphere((19, y, z), 2.2), "#5a2018", mat=1, k=0.8)
    for y in np.linspace(-60, 60, 4):
        for z in (49.3, 90.7):
            m.add(sphere((18.5, y, z), 2.1), "#5a2018", mat=1, k=0.8)
    for (y0, z0, L, n) in ((-50, 122, 78, 3), (48, 90, 52, 3)):
        for i in range(n):
            a = np.array([26.5, y0 + i * 11, z0])
            b = a + np.array([0, L * 0.42, -L])
            m.sub(capsule(a, b, 3.3 - 0.25 * i, 1.2), k=1.2, col="#f1e7cf")
    for (yc, zc, r, drips) in ((-62, 55, 14, ((-66, 26), (-55, 33))), (35, 105, 11, ((31, 78),))):
        def mask(p, yc=yc, zc=zc, r=r, drips=drips):
            d = np.hypot(p[:, 1] - yc, p[:, 2] - zc) - r - 4 * (noise(p * np.array([0, 1, 1]), 6, yc) - 0.5)
            for (yd, zd) in drips:
                d = np.minimum(d, capsule((0, yd, zc), (0, yd, zd), 2.0)(p * np.array([0, 1, 1])))
            return d
        m.add(lambda p, mask=mask: np.maximum(np.maximum(pad(p) - 0.7, mask(p)), 14 - p[:, 0]), GOO_P, mat=1, k=0.4,
              paint=goo_paint(0.9, 5.0))
    for z in (4, 136):
        m.add(rbox((12.5, 0, z), (12.5, 100, 4), 1.5), STEEL, mat=1, k=1)
        for y in np.linspace(-90, 90, 7):
            m.add(sphere((25, y, z), 1.6), STEEL_D, mat=1, k=0.3)
    return floor_clip(floor_clip(m.build(voxel=0.9, target_tris=9000, ao_scale=0.6)), axis=0)


def console():
    """Pivot: floor centre; the operator stands on the +X side (the front). A control desk 240 wide (Y) x 92 deep x 116
    tall for the observation gallery: a teal cabinet, a cream desktop sloping up toward the back with knobs, a row of
    toggle switches, a row of coloured buttons, a big red mushroom button in a yellow collar, two chunky levers, a pair
    of little gauges and indicator lamps; two chunky built-in CRT monitors on the back (screens dark green, glow slot,
    dim) rising to ~116."""
    m = Model("SM_Console")
    m.add(rbox((0, 0, 40), (45, 118, 40), 5), TEAL_D, paint=grime(0.06, 20, 3))
    m.sub(rbox((46, 0, 5), (6, 116, 5), 2), k=1.5, col="#1f4c4b")
    for y in (-80, 0, 80):
        m.add(rbox((45, y, 45), (0.8, 36, 26), 2), TEAL, k=1)
        m.add(rbox((46.2, y, 62), (0.8, 12, 1.4), 0.6), STEEL, mat=1, k=0.4)
    m.add(rbox((-29, 0, 97), (16, 118.5, 17), 5), TEAL_D, k=3)
    ang = 14.0
    Rs = rot(y=ang)
    cs = np.array([17.0, 0, 89.0])
    m.add(xform(rbox(cs, (32, 119, 3.2), 2.2), 0, ang, 0, about=cs), "#e8dfc6", k=2)
    m.add(xform(rbox(cs + (0, 0, -3.2), (33, 119.6, 1.2), 1), 0, ang, 0, about=cs), INK, k=1)
    D = Frame(m, Rs, cs + Rs @ np.array([0, 0, 3.2]))         # the desktop surface: x toward the operator, z up off it
    D.add(cyl((2, 0, 0.8), 12, 0.8, round_=0.4), YEL, mat=3, k=0.6)
    D.add(cyl((2, 0, 3), 3.2, 2.5, round_=1), INK, k=0.6)
    D.add(above(ellipsoid((2, 0, 5.5), (7.5, 7.5, 5.5)), 5.5), RED, mat=1, k=0.6)
    D.add(cyl((2, 0, 5.8), 7.5, 0.5, round_=0.3), "#b32f2d", mat=1, k=0.4)
    for y, pos in ((-27, 8), (27, -8)):
        D.add(rbox((0, y, 0.5), (14, 3.2, 0.8), 0.8), INK, k=0.5)
        D.sub(rbox((0, y, 1.2), (12, 1.2, 1)), k=0.3, col="#101014")
        D.add(cyl((pos, y, 2), 3, 2, round_=1, axis=1), STEEL_D, mat=1, k=0.6)
        top = np.array([pos * 1.6, y, 17.0])
        D.add(capsule((pos, y, 2), top, 1.6, 1.3), STEEL, mat=1, k=0.6)
        D.add(sphere(top, 4.2), RED if y < 0 else INK, mat=1, k=0.6)
    cols = ("#e0413f", "#ffc935", "#5fd068", "#3a7bd5", "#f4f4ee", "#ff9f43")
    for i, col in enumerate(cols):
        D.add(cyl((14, -100 + i * 11, 1.2), 3.0, 1.4, round_=0.8), "#2a2a30", k=0.5)
        D.add(cyl((14, -100 + i * 11, 2.6), 2.4, 1.0, round_=0.7), col, mat=1, k=0.4)
    for i in range(6):
        y = 46 + i * 11
        D.add(rbox((14, y, 0.6), (2.6, 2.4, 0.6), 0.4), STEEL_D, mat=1, k=0.4)
        D.add(capsule((14, y, 1), (14 + (2.6 if i % 2 else -2.6), y, 5), 0.7, 0.55), CHROME, mat=1, k=0.3)
        D.add(rbox((19.5, y, 0.25), (1.4, 3.6, 0.25), 0.2), "#fbf8ee", k=0.2)
    for i, y in enumerate((-100, -84, -68, -52, 52, 68)):
        D.add(cyl((-13, y, 1.6), 3.6, 1.6, round_=0.8), "#f4ecd4", k=0.5)
        D.add(rbox((-10.5, y, 3.0), (1.4, 0.45, 0.3), 0.2), INK, k=0.2)
    for y in (86, 104):
        D.add(cyl((-12, y, 0.8), 6.2, 0.8, round_=0.4), STEEL_D, mat=1, k=0.4)
        D.add(cyl((-12, y, 1.4), 5.2, 0.3, round_=0.2), "#fbfaf4", k=0.2)
        D.add(capsule((-12, y, 1.9), (-12 + 3.2, y + 2.6, 1.9), 0.35), RED, k=0.1)
    for i, (y, col) in enumerate(((-36, "#ff3b30"), (-16, "#ffb300"), (16, "#5fd068"), (36, "#ff3b30"))):
        D.add(sphere((-26, y, 0.6), 2.0), col, mat=2, k=0.4)
    for y in (-58, 58):
        m.add(rbox((-27, y, 98), (17, 30, 18), 6), "#d9cfb2", k=3)
        m.add(xform(rbox((-11, y, 99), (2, 25, 12.5), 4), 0, -8, 0, about=(-11, y, 99)), "#bfb495", k=1)
        m.sub(xform(rbox((-9, y, 99), (2.5, 22, 10), 4), 0, -8, 0, about=(-11, y, 99)), k=1, col="#1c2a20")
        m.add(xform(ellipsoid((-10.6, y, 99), (1.6, 21.5, 9.6)), 0, -8, 0, about=(-11, y, 99)), "#1d4a2c", mat=2, k=0.4)
        for dy in (-20, 20):
            m.add(sphere((-9.5, y + dy, 86.5), 1.3), STEEL, mat=1, k=0.3)
    return floor_clip(m.build(voxel=0.9, target_tris=10000, ao_scale=0.6))


def decon_arch():
    """Pivot: bottom centre. A walk-through decontamination arch 240 wide (Y; the opening 170 wide, 215 high) x 50
    deep x 270 tall: a steel frame (#a9b4bd) with rows of nozzles down the inside faces of the pillars (3 x 6 each)
    and two rows under the top beam, yellow supply pipes up the pillars, a warning sign on the beam, a hazard-striped
    base step (material slot 3) with a drain grate in it, and a status lamp housing on top (the lamp is the glow
    slot: the game lights it), centre (0, 0, 263)."""
    m = Model("SM_DeconArch")
    for s in (-1, 1):
        m.add(rbox((0, 102.5 * s, 128), (25, 17.5, 120), 5), STEEL, mat=1, paint=grime(0.06, 30, s + 2))
        m.add(rbox((0, 85.8 * s, 120), (19, 1.2, 96), 2), "#8f9aa4", k=1)
        m.add(capsule((26.5, 112 * s, 14), (26.5, 112 * s, 232), 3.2), YEL, mat=1, k=1.5)
        m.add(capsule((-26.5, 112 * s, 14), (-26.5, 112 * s, 232), 3.2), YEL, mat=1, k=1.5)

        def nozzles(p, s=s):
            ix = np.clip(np.round(p[:, 0] / 12), -1, 1)
            iz = np.clip(np.round((p[:, 2] - 45) / 30), 0, 5)
            q = p - np.stack([12 * ix, np.full(len(p), 85 * s), 45 + 30 * iz], -1)
            return capsule((0, 0, 0), (0, -4.2 * s, 0), 2.7, 2.0)(q)
        m.add(nozzles, STEEL_D, mat=1, k=0.6)
    m.add(rbox((0, 0, 238), (25, 120, 23), 6), STEEL, mat=1, k=3, paint=grime(0.06, 30, 7))
    m.add(rbox((25.4, 0, 238), (0.6, 31, 13), 2), INK, k=0.6)
    m.add(rbox((26.0, 0, 238), (0.6, 28.5, 10.5), 1.5), YEL, k=0.3)
    m.add(torus((26.6, 0, 238), 6.0, 1.1, axis=0), INK, k=0.2)
    m.add(sphere((26.4, 0, 238), 2.0), INK, k=0.2)

    def top_nozzles(p):
        ix = np.clip(np.round((p[:, 0] + 10) / 20), 0, 1)
        iy = np.clip(np.round((p[:, 1] + 70) / 28), 0, 5)
        q = p - np.stack([-10 + 20 * ix, -70 + 28 * iy, np.full(len(p), 215.0)], -1)
        return capsule((0, 0, 0), (0, 0, -4.2), 2.7, 2.0)(q)
    m.add(top_nozzles, STEEL_D, mat=1, k=0.6)
    m.add(rbox((0, 0, 4.5), (31, 120, 4.5), 2), YEL, mat=3, k=2)
    m.sub(rbox((0, 0, 9), (14, 60, 1.5), 1), k=0.5, col="#3a3f44")
    for y in np.linspace(-56, 56, 15):
        m.add(rbox((0, y, 8.6), (13.5, 1.1, 0.6), 0.3), STEEL_D, mat=1, k=0.2)
    m.add(rbox((0, 0, 261.5), (11, 18, 3.5), 1.8), INK, k=1.5)
    m.add(above(ellipsoid((0, 0, 263), (8.5, 8.5, 5.5)), 262), "#fff8e8", mat=2, k=0.5)
    m.add(torus((0, 0, 264), 9.0, 0.8), INK, k=0.4)
    m.add(inter(torus((0, 0, 262.5), 6.6, 0.8, axis=0), lambda p: 262.5 - p[:, 2]), INK, k=0.4)
    return floor_clip(m.build(voxel=1.1, target_tris=10000, ao_scale=0.8))


def drain_big():
    """Pivot: the centre of the drain's top. A big round arena floor drain laid into the floor: a raised rim (r
    66..80, top at z 2) with bolts, a heavy cast-iron grate (16 radial bars, two rings, a hub; top at ~z 1.2) over a
    dark pit whose wall (r 70..78) and floor go down to z -40 (the floor round it is cut away), a little dark goo at
    the bottom."""
    m = Model("SM_DrainBig")
    IRON = "#4f565e"
    m.add(cut(cyl((0, 0, -19.5), 78, 21.5, round_=1), cyl((0, 0, -18), 70, 25)), "#2c3036",
          paint=lambda p, c: c * (0.35 + 0.65 * sstep(-38, 0, p[:, 2]))[:, None])
    m.add(cyl((0, 0, -38.5), 72, 2), "#121316", k=1)
    m.add(lambda p: cyl((0, 0, -37), 40, 1.2)(p) - 6 * (noise(p, 14, 3) - 0.5), "#3a2450", mat=1, k=2)
    rust = lambda p, c: c * (0.85 + 0.25 * noise(p, 8, 2))[:, None] + hexcol("#7a4a32") * 0.25 * sstep(
        0.62, 0.8, noise(p, 11, 5))[:, None]
    m.add(cut(cyl((0, 0, 0.5), 80, 1.5, round_=1.2), cyl((0, 0, 0), 66, 4)), IRON, mat=1, paint=rust, k=1)
    m.add(around_z(lambda q: rbox((38, 0, -0.6), (30, 2.4, 1.8), 0.9)(q), 16), IRON, mat=1, k=0.8, paint=rust)
    for r in (26, 48):
        m.add(cut(cyl((0, 0, -0.6), r + 2.2, 1.8, round_=0.8), cyl((0, 0, 0), r - 2.2, 4)), IRON, mat=1, k=0.8,
              paint=rust)
    m.add(cyl((0, 0, -0.4), 10, 1.6, round_=1), IRON, mat=1, k=0.8, paint=rust)
    m.add(around_z(lambda q: cyl((73, 0, 1.9), 1.8, 0.5, round_=0.3)(q), 8, np.pi / 8), STEEL_D, mat=1, k=0.3)
    return m.build(voxel=0.7, target_tris=9000, ao_scale=0.5)


def coffee_machine():
    """Pivot: bottom centre (it sits on a counter); the front is +X. A chunky office drip brewer 40 deep x 45 wide x 65
    tall: a stainless tower and head, a black brew basket, a glass pot (glossy) of coffee on the warming plate, a red
    stripe, and a little glowing red power light on the front (at (20.3, -15, 56))."""
    m = Model("SM_CoffeeMachine")
    SS = "#c8ced4"
    m.add(rbox((5, 0, 2.5), (15, 22, 2.5), 2), "#2a2c31")
    m.add(cyl((8, 0, 5.4), 10.5, 0.6, round_=0.3), "#1a1b1f", k=0.5)
    m.add(rbox((-12, 0, 32), (8, 22.5, 32), 4), SS, mat=1, k=2)
    m.add(rbox((1.5, 0, 56), (18.5, 22.5, 9), 4.5), SS, mat=1, k=3)
    m.add(rbox((1.5, 0, 52.5), (18.7, 22.7, 1.4), 1), RED, k=0.6)
    m.add(rbox((-5, 0, 65.2), (13, 19, 0.9), 0.8), "#2a2c31", k=0.6)
    m.add(at(frustum(40.5, 47, 7.0, 9.5), (8, 0, 0)), "#2a2c31", k=1)
    m.add(capsule((16, 0, 45), (20.5, 0, 45), 1.6), "#2a2c31", k=1)
    m.add(rbox((20.2, 10, 57), (0.6, 5, 2.4), 1), "#2a2c31", k=0.4)
    m.add(sphere((20.3, -15, 56), 1.25), "#ff3b2a", mat=2, k=0.3)

    def pot(p, c):
        t = sstep(16.5, 17.5, p[:, 2])[:, None]
        return hexcol("#4a2a14") * (1 - t) + hexcol("#b9d3dc") * t
    m.add(ellipsoid((8, 0, 15), (10, 10, 9.5)), "#b9d3dc", mat=1, k=1, paint=pot)
    m.add(cyl((8, 0, 26), 7.0, 3.5, round_=1.5), "#b9d3dc", mat=1, k=3)
    m.add(cyl((8, 0, 31), 7.6, 1.8, round_=0.9), "#2a2c31", mat=1, k=0.8)
    m.add(capsule((8, 7.5, 30), (8, 15, 26), 1.4), "#2a2c31", mat=1, k=0.8)
    m.add(capsule((8, 15, 26), (8, 13, 13), 1.6), "#2a2c31", mat=1, k=0.8)
    m.add(capsule((8, 13, 13), (8, 9, 11), 1.4), "#2a2c31", mat=1, k=0.8)
    m.add(capsule((14, 0, 30.5), (17.5, 0, 31.2), 1.0), "#2a2c31", k=0.5)
    for (x, y) in ((-17, 19), (-17, -19), (17, 19), (17, -19)):
        m.add(cyl((x, y, 0.6), 2, 0.6, round_=0.3), "#1a1b1f", k=0.3)
    return floor_clip(m.build(voxel=0.4, target_tris=7000, ao_scale=0.3))


# ================================================================= upstairs: the offices and the tech area
def server_rack():
    """Pivot: floor centre; the front (+X) is the door. A navy-black server rack 60 wide (Y) x 100 deep x 210 tall: a
    perforated front door (seven bands of round holes, drawn as crisp dark discs) with a row of small status LEDs
    between the bands (glow slot: green, a few amber), a chrome handle and lock, side vents, little feet, and three
    bundles of patch cables coming out of the roof, arching up (to z ~238) and draped down the back."""
    m = Model("SM_ServerRack")
    NB = "#1f2433"
    m.add(rbox((0, 0, 106), (50, 30, 102), 3), NB, paint=grime(0.05, 25, 3))
    m.add(rbox((0, 0, 207), (50.5, 30.5, 3), 2), "#151925", k=1)
    m.add(rbox((0, 0, 4.5), (49, 29, 2.5), 1.5), "#151925", k=1)
    for x in (-44, 44):
        for y in (-24, 24):
            m.add(cyl((x, y, 1.2), 2.5, 1.2, round_=0.5), INK, k=0.5)
    m.add(rbox((51.2, 0, 106), (1.4, 28.6, 96), 2), "#2a3042", k=1)

    m.add(rbox((52.5, 0, 106), (0.3, 26, 92), 0.3), "#262c3d", k=0.4)
    for i in range(7):
        m.add(rbox((52.7, -16, 22 + 25.5 * i + 12.75), (0.3, 6, 1.3), 0.3), "#c9cfd6", k=0.3)
    m.add(capsule((53.4, -25, 92), (53.4, -25, 124), 1.0), CHROME, mat=1, k=0.4)
    for z in (92, 124):
        m.add(capsule((52.4, -25, z), (53.4, -25, z), 0.9), CHROME, mat=1, k=0.3)
    m.add(cyl((53, -25, 134), 1.4, 0.6, round_=0.3, axis=0), CHROME, mat=1, k=0.3)
    for s in (-1, 1):
        for z in (170, 176, 182, 188):
            m.sub(rbox((10, 30 * s, z), (30, 2, 1.0), 0.8), k=0.3, col="#0b0d12")
    for x, y in ((-28, -12), (-28, 0), (-28, 12)):
        m.add(cyl((x, y, 210.2), 4.5, 0.6, round_=0.3), INK, k=0.3)
    rack = m.build(voxel=0.6, target_tris=5400, ao_scale=0.6)
    parts = [rack]
    rng = np.random.default_rng(4)
    for i in range(7):
        for dz in (-3.3, 3.3):
            for j in range(7):
                parts.append(disc("hole", (52.88, -18.6 + 6.2 * j, 22 + 25.5 * i + dz), 1.5, (1, 0, 0), "#0b0d12", 10))
        for j in range(6):      # the status LEDs, flat glowing discs (a bump this small would be decimated away)
            col = "#ffb02e" if rng.uniform() < 0.2 else "#4dff6a"
            parts.append(disc("led", (52.92, 4 + j * 3.6, 22 + 25.5 * i + 12.75), 1.05, (1, 0, 0), col, 10, mat=2))
    cols = ("#3a7bd5", "#ffc935", "#9aa3ab", "#e0413f", "#3a7bd5", "#5fd068")
    for b, y0 in enumerate((-12, 0, 12)):
        for c in range(3):
            dy = (c - 1) * 1.6
            dz = (c % 2) * 1.2
            pts = bez([(-26, y0 + dy * 1.4, 209), (-24, y0 + dy * 1.5, 232 + dz + b * 2),
                       (-50, y0 + dy * 1.6, 230 + dz + b * 2), (-54, y0 + dy * 1.8, 205),
                       (-54.5, y0 + dy * 2, 150 + b * 8)], 20)
            parts.append(tube("cable", pts, 1.25, cols[(b * 2 + c) % len(cols)], mat=1, sides=7))
        tie = Model("tie")
        tie.add(torus((0, 0, 0), 2.6, 0.5, axis=0), INK)
        parts.append(moved(tie.build(voxel=0.2, pad=0.5, target_tris=200), rot(y=75), (-36, y0, 232 + b * 2)))
    return floor_clip(merge("SM_ServerRack", *parts))


def filing_cabinet():
    """Pivot: floor centre; the drawers face +X. A four-drawer filing cabinet 50 wide (Y) x 65 deep x 135 tall in
    olive-beige (#c9c0a0): chrome pulls and label slots (white cards) on the drawer fronts, the third drawer pulled out
    ~11 cm with hanging folders (manila and green, coloured tabs) showing inside."""
    m = Model("SM_FilingCabinet")
    OL, OLF = "#c9c0a0", "#d4cbab"
    m.add(rbox((0, 0, 67.5), (32.5, 25, 67.5), 2.2), OL, paint=grime(0.07, 14, 2))
    m.add(rbox((0, 0, 134.5), (32.8, 25.3, 1.2), 1), "#b8ae8c", k=0.6)
    m.sub(rbox((33.5, 0, 3.5), (2, 23, 3.5), 1), k=1, col="#8a8366")
    zs = (24.5, 57.0, 89.5, 122.0)
    m.sub(rbox((24.5, 0, zs[2]), (9.5, 22.6, 14.6), 1), k=0.6, col="#2e2b22")
    for i, zc in enumerate(zs):
        x = 33.3 + (11 if i == 2 else 0)
        m.add(rbox((x, 0, zc), (0.9, 23.6, 15.3), 1.4), OLF, k=0.6, paint=grime(0.05, 10, i))
        m.add(capsule((x + 2.0, -6, zc + 6.5), (x + 2.0, 6, zc + 6.5), 0.85), CHROME, mat=1, k=0.3)
        for y in (-6, 6):
            m.add(capsule((x + 0.6, y, zc + 6.5), (x + 2.0, y, zc + 6.5), 0.75), CHROME, mat=1, k=0.3)
        m.add(rbox((x + 1.0, 0, zc + 11.5), (0.25, 5.2, 1.9), 0.4), CHROME, mat=1, k=0.2)
        m.add(rbox((x + 1.1, 0, zc + 11.5), (0.2, 4.4, 1.3), 0.2), "#fbf9f0", k=0.1)
    zc = zs[2]
    for s in (-1, 1):
        m.add(rbox((36, 21.8 * s, zc - 3), (8.6, 0.6, 10.5), 0.4), OLF, k=0.4)
    m.add(rbox((36, 0, zc - 13.5), (8.6, 22.4, 0.6), 0.3), OLF, k=0.4)
    for i, x in enumerate(np.linspace(27.5, 41.5, 6)):
        col = "#e8cf8a" if i % 2 == 0 else "#6fae7a"
        F = Frame(m, rot(y=(-6 + 3 * i)), (x, 0, zc - 4))
        F.add(rbox((0, 0, 0), (0.3, 20.2, 8.5), 0.2), col, k=0.2)
        F.add(rbox((0, -14 + 6 * i, 9.5), (0.3, 3, 1.6), 0.3), ("#e0413f", "#3a7bd5", "#ffc935")[i % 3], k=0.2)
    return floor_clip(m.build(voxel=0.45, target_tris=8000, ao_scale=0.5))


def water_cooler():
    """Pivot: floor centre; the taps face +X. A water cooler 35 x 35 x 125: a white cabinet with a recessed alcove (a
    drip tray, a red and a blue tap), a cup dispenser on its +Y side, and an upturned pale-blue bottle on top (glossy,
    ribbed, the air at its top a lighter blue)."""
    m = Model("SM_WaterCooler")
    m.add(rbox((0, 0, 47), (17.5, 17.5, 47), 4), "#eeede6", paint=grime(0.05, 20, 3))
    m.add(cyl((0, 0, 95.5), 13.8, 2.2, round_=1.2), "#d9d9d2", k=1.2)
    m.sub(rbox((18.5, 0, 66), (5.5, 11, 15.5), 3), k=2, col="#cfcfc8")
    m.add(rbox((14.5, 0, 51.6), (4, 10.4, 1.1), 0.5), "#8d949a", mat=1, k=0.4)
    for y in np.linspace(-8, 8, 6):
        m.sub(rbox((14.5, y, 52.6), (3.2, 0.5, 0.6), 0.2), k=0.1, col="#3a3f44")
    for y, col in ((-5.5, RED), (5.5, "#3a7bd5")):
        m.add(rbox((15.3, y, 77), (2.4, 2.4, 2.6), 1.0), col, mat=1, k=0.6)
        m.add(capsule((16.8, y, 75), (16.8, y, 71.8), 0.95), "#9aa3ab", mat=1, k=0.4)
        m.add(rbox((18.4, y, 79.5), (0.6, 1.9, 2.3), 0.5), col, mat=1, k=0.4)
    for z in (8, 11, 14, 17):
        m.sub(rbox((17.8, 0, z), (1, 11, 0.7), 0.4), k=0.3, col="#b9b9b2")
    m.add(cyl((3, 19.8, 64), 3.8, 11, round_=1.5), "#f4f4ee", k=1)
    m.add(at(frustum(50.5, 53.5, 2.6, 3.4), (3, 19.8, 0)), "#ffffff", k=0.6)
    W, A = hexcol("#a9d8ee"), hexcol("#d6eef8")
    water = lambda p, c: np.where((p[:, 2] > 119)[:, None], A, W)
    m.add(cyl((0, 0, 99), 4.2, 3.5, round_=1), "#a9d8ee", mat=1, k=1, paint=water)
    m.add(at(frustum(101.5, 106, 4.2, 14), (0, 0, 0)), "#a9d8ee", mat=1, k=1.5, paint=water)
    m.add(cyl((0, 0, 115.5), 14, 9.5, round_=4), "#a9d8ee", mat=1, k=1.5, paint=water)
    for z in (109, 113.5, 118):
        m.add(torus((0, 0, z), 14.0, 0.7), "#a9d8ee", mat=1, k=0.6, paint=water)
    return floor_clip(m.build(voxel=0.4, target_tris=7000, ao_scale=0.4))


def desk_phone():
    """Pivot: bottom centre of the base; the keypad faces +X. A beige desk phone 22 x 20 x 10: a wedge-shaped base
    (its top slopes down toward +X) with a 3 x 4 keypad, function buttons (a red one) and a little display, the handset
    lying across the back in its cradle, and its coiled cord looping down the -Y side onto the desk and back in."""
    m = Model("SM_DeskPhone")
    BEI = "#d9ccb0"
    slope = np.radians(12.4)
    top = lambda x: 8.2 - np.tan(slope) * (x + 11)
    m.add(lambda p: smax(rbox((0, 0, 4.1), (11, 10, 4.1), 2.0)(p), (p[:, 2] - top(p[:, 0])) * np.cos(slope), 1.4), BEI,
          paint=grime(0.05, 6, 2))
    m.add(rbox((0, 0, 0.5), (10.6, 9.6, 0.5), 0.4), "#a99c80", k=0.4)
    K = Frame(m, rot(y=12.4), (3.5, 0, top(3.5) - 0.1))
    K.add(rbox((0.5, -1.0, 0.1), (5.4, 4.6, 0.25), 0.4), "#c4b597", k=0.3)
    for i, x in enumerate((-4.2, -1.6, 1.0, 3.6)):
        for j, y in enumerate((-3.6, -1.0, 1.6)):
            K.add(rbox((x, y, 0.55), (0.95, 0.95, 0.42), 0.35), "#f4ecd8", k=0.15)
    for i, x in enumerate((-4.2, -1.6, 1.0, 3.6)):
        K.add(rbox((x, 5.3, 0.45), (0.8, 1.2, 0.35), 0.3), RED if i == 0 else "#f4ecd8", k=0.15)
    K.add(rbox((-7.6, -1.0, 0.25), (1.2, 4.0, 0.25), 0.25), "#5d6b5a", k=0.15)
    for s in (-1, 1):
        m.add(rbox((-5.5, 8.3 * s, 7.9), (2.4, 1.8, 1.0), 0.8), BEI, k=0.8)
    m.add(capsule((-5.5, -8.0, 9.8), (-5.5, 8.0, 9.8), 1.7), BEI, k=1.0)
    for s in (-1, 1):
        m.add(ellipsoid((-5.5, 8.4 * s, 9.2), (3.3, 2.7, 1.9)), BEI, k=1.2)
    body = m.build(voxel=0.13, target_tris=3600, ao_scale=0.15)
    path = bez([(-5.5, -10.6, 8.2), (-4, -14, 3.0), (0, -15, 0.8), (5, -13.5, 0.8), (6.5, -10.4, 2.6)], 30)
    cord = tube("cord", coil_along(path, 0.6, 0.6, 6), 0.22, BEI, sides=5, caps=False)
    return floor_clip(merge("SM_DeskPhone", body, cord))


def badge_cam():
    """Pivot: floor centre under the tripod; the lens faces +X. A studio instant camera on a tripod: three splayed
    legs (two forward, one back) to a centre column and pan head with a handle; the camera (~155 up, ~38 wide) is a
    chunky box, cream above and black below, with a big lens, the rainbow stripe, a flash bar on posts, a red shutter
    button and an ID photo half out of its slot; its cable runs down the back and off across the floor to a little
    plug box."""
    parts = []
    hub = np.array([0, 0, 110.0])
    for a in (180, 60, -60):
        d = np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0])
        foot = d * 48
        knee = hub + (foot - hub) * 0.5
        parts.append(tube("leg", [hub + d * 3, knee], 1.7, INK, mat=1, sides=10))
        parts.append(tube("leg", [knee, foot + (0, 0, 1.5)], 1.25, CHROME, mat=1, sides=10))
        c = Model("clamp")
        c.add(sphere((0, 0, 0), 2.4), INK)
        parts.append(moved(c.build(voxel=0.25, pad=0.5, target_tris=200), None, knee))
        f = Model("foot")
        f.add(sphere((0, 0, 1.6), 2.2), "#1a1b1f")
        parts.append(moved(f.build(voxel=0.25, pad=0.5, target_tris=200), None, foot))
    h = Model("head")
    h.add(cyl(hub, 4.8, 2.4, round_=1), INK, mat=1)
    h.add(cyl((0, 0, 124), 1.7, 14, round_=0.5), CHROME, mat=1, k=0.6)
    h.add(cyl((0, 0, 116), 2.6, 1.4, round_=0.5), INK, k=0.5)
    h.add(cyl((0, 0, 139), 4.2, 1.4, round_=0.6), INK, mat=1, k=0.8)
    h.add(rbox((0, 0, 141.6), (5, 4, 1.4), 0.8), INK, mat=1, k=0.8)
    h.add(capsule((-3, -1, 140), (-24, -7, 129), 0.85), CHROME, mat=1, k=0.5)
    h.add(capsule((-20, -6, 130), (-27, -8.2, 127.6), 1.6), "#1a1b1f", k=0.5)
    parts.append(h.build(voxel=0.3, target_tris=2000, ao_scale=0.3))
    cam = Model("cam")
    cream, ink = hexcol("#f3ebdd"), hexcol("#2b2b35")
    cam.add(rbox((0, 0, 153), (11, 15, 10), 4), "#f3ebdd",
            paint=lambda p, c: np.where((p[:, 2] < 148.5)[:, None], ink, cream))
    cam.add(cyl((12.6, 3, 153), 6.8, 2.6, round_=1.2, axis=0), "#2b2b35", k=0.8)
    cam.add(cyl((15.4, 3, 153), 4.6, 0.5, round_=0.3, axis=0), "#5aa7d6", mat=1, k=0.3)
    cam.add(torus((15.2, 3, 153), 5.4, 0.6, axis=0), "#4a4a55", mat=1, k=0.3)
    for i, col in enumerate(("#ff5a5a", "#ffc43d", "#4cc9f0")):
        cam.add(rbox((11.15, -12.6 + i * 1.9, 156.5), (0.3, 0.85, 3.2), 0.2), col, k=0.15)
    for y in (-9, 9):
        cam.add(capsule((1, y, 162), (1, y, 165.5), 0.9), "#2b2b35", k=0.5)
    cam.add(rbox((1.5, 0, 168), (2.6, 13.5, 2.6), 1.2), "#2b2b35", k=0.8)
    cam.add(rbox((4.2, 0, 168), (0.35, 11.5, 1.7), 0.6), "#ffffff", mat=1, k=0.3)
    cam.add(cyl((-2, 10, 163.3), 1.7, 0.6, round_=0.3), RED, mat=1, k=0.4)
    cam.add(rbox((-11.6, -8, 158), (1.2, 3, 2.1), 0.8), "#2b2b35", k=0.6)
    cam.add(rbox((11.4, 0, 145.2), (0.6, 8.5, 0.6), 0.3), "#111116", k=0.3)
    F = Frame(cam, rot(y=-6), (14.2, 0, 145.0))
    F.add(rbox((0, 0, 0), (3.6, 5, 0.22), 0.2), "#fbfbf6",
          paint=lambda q, c: np.where(((q[:, 0] > -2.6) & (q[:, 0] < 1.2) & (np.abs(q[:, 1] + 1.4) < 2.4))[:, None],
                                      hexcol("#8fb3c9"), c))
    cam.add(rbox((0, 0, 142.6), (4.5, 4.5, 1.4), 1), INK, k=0.6)
    cmesh = cam.build(voxel=0.2, target_tris=3600, ao_scale=0.2)
    c0 = np.array([0, 0, 143.0])
    parts.append(moved(cmesh, None, c0 - 1.25 * c0, scale=1.25))
    pts = bez([(-11.5, -9, 150), (-16, -12, 128), (-14, -10, 60), (-24, -18, 3), (-48, -30, 0.7), (-80, -26, 0.7)], 30)
    parts.append(tube("cable", pts, 0.6, "#1a1b1f", sides=8))
    b = Model("plug")
    b.add(rbox((0, 0, 2.2), (4, 3, 2.2), 1), "#d9d2bd")
    b.add(rbox((3.4, 0, 2.4), (1, 1.6, 0.9), 0.4), INK, k=0.4)
    parts.append(moved(b.build(voxel=0.2, pad=0.5, target_tris=300), rot(z=170), (-82, -26, 0)))
    return floor_clip(merge("SM_BadgeCam", *parts))


def backdrop():
    """Pivot: bottom centre on the stands' line (x 0); the paper faces +X. A photo backdrop: two light stands (tripod
    bases set behind and outside the paper) at y +-120 with poles to ~250, and between their tops (z 247) a roll of
    sky-blue paper (#7fb8d6, 216 wide) on a chrome axle, doing for the crossbar, whose sheet hangs down in front of
    the stands and curves onto the floor toward +X (a sweep, lying on the floor out to x ~175, 1 thick)."""
    parts = []
    for s in (-1, 1):
        y = 120.0 * s
        parts.append(tube("pole", [(0, y, 2), (0, y, 124)], 1.9, INK, mat=1, sides=12))
        parts.append(tube("pole", [(0, y, 124), (0, y, 250)], 1.45, CHROME, mat=1, sides=12))
        for a in (90 * s, 90 * s + 60 * s, 90 * s + 120 * s):
            d = np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0])
            parts.append(tube("leg", [(0, y, 44), (d[0] * 40, y + d[1] * 40, 1.4)], 1.2, INK, mat=1, sides=8))
        c = Model("collar")
        c.add(cyl((0, 0, 44), 3.4, 3.0, round_=1), INK, mat=1)
        c.add(cyl((0, 0, 124), 2.8, 2.0, round_=0.8), INK, mat=1)
        c.add(cyl((0, 4.2 * s, 124), 1.4, 1.6, round_=0.5, axis=1), RED, k=0.4)
        c.add(cyl((0, 0, 246), 3.0, 4.0, round_=1), INK, mat=1)
        parts.append(moved(c.build(voxel=0.35, pad=0.8, target_tris=900), None, (0, y, 0)))
    r = Model("roll")
    r.add(cyl((0, 0, 247), 6.2, 108, round_=1.5, axis=1), "#7fb8d6")
    for s in (-1, 1):
        r.add(cyl((0, 108.2 * s, 247), 3.0, 1.0, round_=0.4, axis=1), "#b9925a", k=0.4)
        r.add(cyl((0, 114 * s, 247), 1.5, 6.5, round_=0.4, axis=1), CHROME, mat=1, k=0.4)
    parts.append(r.build(voxel=0.6, target_tris=1600, ao_scale=0.3))
    R0 = 44.0
    prof = [(6.6, 247.0)] + [(6.6, z) for z in np.linspace(240, R0 + 0.6, 18)]
    for a in np.linspace(np.pi, 1.5 * np.pi, 14)[1:]:
        prof.append((6.6 + R0 + R0 * np.cos(a), R0 + 0.6 + R0 * np.sin(a)))
    prof += [(x, 0.6) for x in np.linspace(56, 175, 10)]
    top, bot = hexcol("#6faad0"), hexcol("#9ccbe2")
    col = lambda V: top + (bot - top) * sstep(240, 30, V[:, 2])[:, None]
    parts.append(ribbon("sheet", prof, -108, 108, 1.0, col))
    return floor_clip(merge("SM_Backdrop", *parts))


def stool():
    """Pivot: floor centre. A round photo stool 45 tall: a red vinyl seat (r 18) with white piping, a chrome post with
    a height collar, a chrome footring on three spokes, and a round black base."""
    m = Model("SM_Stool")
    m.add(cyl((0, 0, 41.5), 18, 3.5, round_=2.8), "#d8463a", mat=1)
    m.add(torus((0, 0, 41.3), 17.6, 0.9), "#f4f1ea", k=0.4)
    m.add(cyl((0, 0, 37.6), 12, 0.9, round_=0.4), INK, k=0.6)
    m.add(cyl((0, 0, 21), 2.3, 17, round_=0.5), CHROME, mat=1, k=0.8)
    m.add(cyl((0, 0, 34.5), 3.6, 1.4, round_=0.6), INK, k=0.6)
    m.add(torus((0, 0, 19), 15, 1.1), CHROME, mat=1, k=0.5)
    m.add(around_z(lambda q: capsule((2.3, 0, 19), (14.5, 0, 19), 0.8)(q), 3), CHROME, mat=1, k=0.5)
    m.add(cyl((0, 0, 1.4), 20.5, 1.4, round_=1.1), INK, mat=1, k=0.8)
    m.add(at(frustum(2.5, 8, 7, 2.6), (0, 0, 0)), INK, mat=1, k=1.5)
    return floor_clip(m.build(voxel=0.35, target_tris=4500, ao_scale=0.3))


def reject_bin():
    """Pivot: floor centre; the front is +X. A grey plastic wheelie bin 50 deep x 70 wide (Y) x 85 tall with a red
    band round it, its lid flipped open backwards and hanging down behind it (hinge at the back top, x -26.5, z 84),
    wheels at the back, and inside, heaped to about z 68-70, crumpled paper and discarded ID cards; one card lies
    flat in the middle at z ~69.5 (where the camera pickup goes)."""
    m = Model("SM_RejectBin")
    GR = "#8d949a"
    m.add(taper_box(4, 80, (22.5, 32), (25, 35), 5), GR, paint=grime(0.07, 16, 3))
    m.add(lambda p: np.maximum(taper_box(4, 80, (22.85, 32.35), (25.35, 35.35), 5.2)(p), np.abs(p[:, 2] - 60.5) - 4.5),
          "#d8382f", k=0.3)
    m.add(taper_box(79, 83, (26, 36), (26.2, 36.2), 2.0), "#7d848a", k=1)
    m.sub(taper_box(9, 95, (20, 29.5), (23, 32.8), 4), k=1.5, col="#5d6368")
    rng = np.random.default_rng(14)
    m.add(lambda p: ellipsoid((0, 0, 56), (22, 31, 10.5))(p) - 2.2 * (fbm(p, 4, 9) - 0.5), "#e9e4d6", k=2,
          paint=lambda p, c: c * (0.85 + 0.25 * noise(p, 2, 3))[:, None])
    papers = ("#f7f5ee", "#efe7cf", "#f6e7a6", "#dfe8f2", "#f7f5ee")
    for i in range(15):
        a = rng.uniform(0, 2 * np.pi)
        rho = rng.uniform(4, 22)
        c = (rho * np.cos(a) * 0.8, rho * np.sin(a) * 1.15, rng.uniform(62, 66))
        r = rng.uniform(4, 6.5)
        m.add((lambda c, r, i: lambda p: sphere(c, r)(p) - r * 0.22 * np.abs(noise(p, r * 0.5, i) - 0.5) * 2)(c, r, i),
              papers[i % len(papers)], k=1.2, paint=lambda p, c: c * (0.86 + 0.2 * noise(p, 1.2, 4))[:, None])
    crumple = lambda p, c: c * (0.86 + 0.2 * noise(p, 1.2, 4))[:, None]
    peeking = ((-14, 21, 73.5, 6.2), (15, -20, 74, 5.6), (-16, -23, 72.5, 5.2), (17, 22, 72, 5))
    for i, (x, y, z, r) in enumerate(peeking):
        m.add((lambda c, r, i: lambda p: sphere(c, r)(p) - r * 0.22 * np.abs(noise(p, r * 0.5, i + 30) - 0.5) * 2)(
            (x, y, z), r, i), papers[i % len(papers)], k=1.2, paint=crumple)
    cards = ((0, 0, 69.0, 15, 0, 0, TEAL), (-11, 14, 68, 70, 12, -8, "#e0413f"), (9, -16, 67.5, -30, -10, 14, TEAL),
             (13, 12, 67, 120, 8, 18, NAVY), (-12, -13, 67.5, 200, -14, -6, "#e0413f"))
    for (x, y, z, yaw, pitch, roll, stripe) in cards:
        F = Frame(m, rot(z=yaw, y=pitch, x=roll), (x, y, z))

        def card(q, c, stripe=stripe):
            col = np.where((q[:, 0] > 2.6)[:, None], hexcol(stripe), c)
            ph = (q[:, 0] > -2.4) & (q[:, 0] < 1.8) & (q[:, 1] > -2.2) & (q[:, 1] < 0.6) & (q[:, 2] > 0)
            col = np.where(ph[:, None], hexcol("#8fb3c9"), col)
            ln = (q[:, 1] > 1.2) & (q[:, 1] < 2.3) & (np.mod(q[:, 0], 1.3) < 0.45) & (q[:, 0] < 1.8) & (q[:, 2] > 0)
            return np.where(ln[:, None], hexcol("#9a9aa0"), col)
        F.add(rbox((0, 0, 0.25), (4.3, 2.75, 0.25), 0.3), "#fbfbf6", k=0.3, paint=card)
    for s in (-1, 1):
        m.add(cyl((-24, 31 * s, 9), 9, 3.2, round_=1.5, axis=1), INK, k=1)
        m.add(cyl((-24, 34.4 * s, 9), 3.4, 0.6, round_=0.3, axis=1), "#b9c0c6", k=0.4)
        m.add(rbox((21, 28 * s, 2.2), (3, 4.5, 2.2), 1), "#6b7278", k=1)
    m.add(cyl((-24, 0, 9), 1.6, 34, axis=1), STEEL_D, mat=1, k=0.5)
    m.add(capsule((-28.5, -24, 74), (-28.5, 24, 74), 1.8), "#7d848a", k=1)
    for s in (-1, 1):
        m.add(cyl((-26.5, 26 * s, 84), 2.0, 5, round_=0.6, axis=1), "#7d848a", k=0.8)
    L = Frame(m, rot(y=-252), (-26.5, 0, 84))
    L.add(rbox((26, 0, 1.5), (26, 36.5, 2.0), 1.8), "#7d848a", paint=grime(0.07, 16, 6))
    L.add(rbox((51.5, 0, 0), (1.5, 30, 2.5), 1.0), "#6b7278", k=0.8)
    return floor_clip(m.build(voxel=0.5, target_tris=10000, ao_scale=0.5))


def _leaf(L, col, seed):
    """A rubber-plant leaf in its own frame: the stalk at the origin, the blade along +X (L long), drooping at its
    tip."""
    m = Model("leaf")
    midrib = lambda p, c: np.where((np.abs(p[:, 1]) < 0.45 + 0.02 * L)[:, None], c * 0.55 + 0.45 * hexcol("#9ccf8a"), c)
    m.add(capsule((0, 0, 0), (0.16 * L, 0, 0.3), 0.55), "#5e7a3a")
    m.add(ellipsoid((0.46 * L, 0, 0), (0.33 * L, 0.24 * L, 0.65)), col, mat=1, k=1.2, paint=midrib)
    m.add(xform(ellipsoid((0.78 * L, 0, -0.08 * L), (0.22 * L, 0.18 * L, 0.55)), 0, 18, 0, about=(0.66 * L, 0, 0)),
          col, mat=1, k=1.5, paint=midrib)
    return m.build(voxel=0.32, pad=0.6, target_tris=190, ao_scale=0.15)


def potted_plant():
    """Pivot: floor centre. A corporate rubber plant ~135 tall in a glossy white pot (r 19..23.5, 40 tall) of dark
    soil: three stems with big glossy dark-green leaves (lighter midribs, newer leaves lighter and more upright
    toward the top) and a red-brown new-leaf sheath at the tip."""
    parts = []
    pot = Model("pot")
    pot.add(at(frustum(0, 38, 19, 23.5), (0, 0, 0)), "#f6f6f2", mat=1)
    pot.add(torus((0, 0, 38), 23.3, 2.2), "#f6f6f2", mat=1, k=1)
    pot.add(cyl((0, 0, 1.2), 18.5, 1.2, round_=0.6), "#d9d9d2", k=0.8)
    pot.sub(cyl((0, 0, 42), 21, 5), k=1, col="#e6e6e0")
    pot.add(lambda p: cyl((0, 0, 36.6), 21.2, 1.4)(p) - 0.8 * (noise(p, 3, 2) - 0.5), "#4a3222", k=0.4,
            paint=lambda p, c: c * (0.8 + 0.35 * noise(p, 1.5, 5))[:, None])
    parts.append(pot.build(voxel=0.45, target_tris=2000, ao_scale=0.4))
    stems = [bez([(0, 0, 35), (3, 2, 70), (-2, 4, 100), (2, 3, 126)], 20),
             bez([(2, -3, 35), (0, -6, 60), (-8, -8, 80), (-12, -10, 100)], 16),
             bez([(-2, 2, 35), (-4, 6, 55), (4, 10, 70), (9, 11, 84)], 14)]
    for i, P in enumerate(stems):
        parts.append(tube("stem", P, np.linspace((1.6, 1.3, 1.2)[i], 0.8, len(P)), "#6b5a3a", sides=8))
    rng = np.random.default_rng(8)
    yaw = 0.0
    for i, P in enumerate(stems):
        ts = np.linspace(0.2, 0.97, (12, 9, 7)[i])
        for j, t in enumerate(ts):
            k = int(t * (len(P) - 1))
            yaw += 137.5
            up = t * (1.0, 0.75, 0.6)[i]
            L = 31 - 12 * up + rng.uniform(-1.5, 1.5)
            elev = 4 + 40 * up
            col = "#2f6b3a" if up < 0.72 else "#4f8f4a"
            parts.append(moved(_leaf(L, col, i * 20 + j), rot(z=yaw, y=-elev), P[k]))
    tip = Model("sheath")
    tip.add(capsule((0, 0, 0), (0.5, 0.3, 9), 1.3, 0.2), "#a0453a", mat=1)
    parts.append(moved(tip.build(voxel=0.15, pad=0.4, target_tris=200), None, stems[0][-1]))
    return floor_clip(merge("SM_PottedPlant", *parts))


def monitor():
    """Pivot: bottom centre of its stand; the screen faces +X. A chunky beige desk monitor 45 wide (Y) x 30 deep x 40
    tall on a little stand. The screen area is left as a dark recessed glossy panel 38 x 26 (its face at x 10.0,
    centre (10, 0, 24)) for the game's image plane; a power button and a green glowing LED on the bezel, ribs on the
    back."""
    m = Model("SM_Monitor")
    BG = "#d9d2bd"
    m.add(rbox((-3, 0, 1.0), (9, 12, 1.0), 0.8), "#bdb59e")
    m.add(rbox((-5.5, 0, 6.0), (2.6, 4.5, 5.5), 1.2), "#bdb59e", k=1.5)
    m.add(rbox((8, 0, 24.5), (4, 22.5, 15.5), 3), BG, k=1.5)
    m.add(rbox((-5, 0, 24.5), (11, 17, 12), 6), BG, k=4)
    m.sub(rbox((12, 0, 24), (2, 19, 13), 1.2), k=0.3, col="#15181c", mat=1)
    m.add(cyl((12.2, 17.5, 11.8), 1.0, 0.4, round_=0.2, axis=0), "#bdb59e", k=0.2)
    m.add(sphere((12.1, 14.8, 11.8), 0.5), "#5fff6a", mat=2, k=0.1)
    for z in (19, 22.5, 26, 29.5):
        m.add(rbox((-15.6, 0, z), (0.8, 9, 0.7), 0.5), "#c4bca5", k=0.5)
    return floor_clip(m.build(voxel=0.28, target_tris=5500, ao_scale=0.3))


def uplink_mast():
    """Pivot: floor centre; its gauges and dish face +X. The signal room's cartoon transmitter: a squat navy cabinet
    (120 x 120 x 90) with a cream front panel, gauges (three on the front, one each side), lamps and vents; on it a
    red-and-white lattice mast tapering to ~300, two stacks of cream insulator rings round it (z ~165 and ~245), a rod
    up to a glowing red ball on top (centre (0, 0, 326), r 8: glow slot), and a small dish at (30, 0, 262) pointing up
    and toward +X, its cable running down the mast."""
    parts = []
    c = Model("cabinet")
    c.add(rbox((0, 0, 45), (60, 60, 45), 8), NAVY, paint=grime(0.06, 30, 2))
    c.add(rbox((0, 0, 4), (62, 62, 4), 3), INK, k=2)
    c.add(rbox((0, 0, 89), (52, 52, 2.5), 2), YEL, k=1.5)
    c.add(rbox((60.3, 0, 52), (1.2, 48, 30), 3), "#efe6cc", k=1)
    for y in (-28, 0, 28):
        c.add(cyl((61.6, y, 62), 10.5, 1.0, round_=0.5, axis=0), STEEL_D, mat=1, k=0.4)
        c.add(cyl((62.2, y, 62), 9.0, 0.6, round_=0.3, axis=0), "#fbfaf4", k=0.2)
        a = np.radians(-50 + 45 * (y / 28 + 1))
        c.add(capsule((62.9, y, 62), (62.9, y + 7 * np.sin(a), 62 + 7 * np.cos(a)), 0.5), RED, k=0.1)
    for s in (-1, 1):
        c.add(cyl((0, 61.6 * s, 62), 10.5, 1.0, round_=0.5, axis=1), STEEL_D, mat=1, k=0.4)
        c.add(cyl((0, 62.2 * s, 62), 9.0, 0.6, round_=0.3, axis=1), "#fbfaf4", k=0.2)
        c.add(capsule((0, 62.9 * s, 62), (5, 62.9 * s, 67), 0.5), RED, k=0.1)
        for z in (20, 26, 32):
            c.sub(rbox((-30, 60 * s, z), (20, 2, 1.2), 0.8), k=0.4, col="#141a30")
    for i, (y, col) in enumerate(((-36, "#5fff6a"), (-26, "#ffb02e"), (26, "#ff3b30"), (36, "#5fff6a"))):
        c.add(sphere((61.2, y, 37), 2.2), col, mat=2, k=0.4)
    c.add(cyl((61.6, 0, 34), 5, 2, round_=1, axis=0), INK, k=0.6)
    c.add(rbox((62.4, 0, 34), (1.0, 0.7, 3.5), 0.4), "#efe6cc", k=0.3)
    parts.append(c.build(voxel=0.8, target_tris=3500, ao_scale=0.8))
    w = lambda z: 24 - 18 * (z - 90) / 210
    band = lambda p, c: np.where((np.mod(np.floor((p[:, 2] - 90) / 35), 2) == 0)[:, None], hexcol(RED), hexcol(WHITE))
    mast = Model("mast")
    levels = np.linspace(91, 300, 7)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mast.add(capsule((sx * w(91), sy * w(91), 91), (sx * w(300), sy * w(300), 300), 2.2), RED, k=1, paint=band)
    for z in levels:
        h = w(z)
        for a, b in (((-h, -h), (h, -h)), ((h, -h), (h, h)), ((h, h), (-h, h)), ((-h, h), (-h, -h))):
            mast.add(capsule((a[0], a[1], z), (b[0], b[1], z), 1.4), RED, k=0.8, paint=band)
    for z0, z1 in zip(levels[:-1], levels[1:]):
        h0, h1 = w(z0), w(z1)
        for face in range(4):
            R = rot(z=90 * face)
            for (ya, yb) in ((-1, 1), (1, -1)):
                a = R @ np.array([h0, ya * h0, z0])
                b = R @ np.array([h1, yb * h1, z1])
                mast.add(capsule(a, b, 1.1), RED, k=0.6, paint=band)
    mast.add(capsule((0, 0, 296), (0, 0, 320), 1.6), STEEL, mat=1, k=1)
    mast.add(sphere((0, 0, 326), 8), "#ff3b30", mat=2, k=0.8)
    for zc in (165, 245):
        for dz in (-5, 0, 5):
            R0 = w(zc + dz) * 1.414 + 4.5
            mast.add(torus((0, 0, zc + dz), R0, 2.6), "#efe7d6", mat=1, k=0.6)
    parts.append(mast.build(voxel=0.75, target_tris=4200, ao_scale=0.5))
    d = Model("dish")
    D = Frame(d, basis((-1, 0, 1), up=(1, 0, 1)), (30, 0, 262))
    R0 = (20 ** 2 + 6 ** 2) / 12
    D.add(lambda q: np.maximum(np.abs(sphere((0, 0, R0), R0)(q)) - 0.7, q[:, 2] - 6), "#f0f0ea", mat=1)
    D.add(capsule((0, 0, 0), (0, 0, 17), 0.8), STEEL_D, mat=1, k=0.5)
    D.add(cyl((0, 0, 18), 1.8, 1.6, round_=0.6), INK, k=0.5)
    for k in range(3):
        a = k * 2 * np.pi / 3
        D.add(capsule((19.5 * np.cos(a), 19.5 * np.sin(a), 5.6), (0, 0, 16.5), 0.45), STEEL_D, mat=1, k=0.3)
    D.add(capsule((0, 0, -0.5), (0, 0, -6), 2.0), STEEL_D, mat=1, k=1)
    d.add(capsule((30 - 4.2, 0, 262 - 4.2), (w(258), 0, 258), 1.8), STEEL_D, mat=1, k=1.5)
    parts.append(d.build(voxel=0.4, target_tris=1600, ao_scale=0.3))
    cable = bez([(w(255) - 1, 4, 255), (w(200) + 1, 4, 200), (w(120) + 1, 4, 120), (30, 10, 91)], 24)
    parts.append(tube("cable", cable, 0.9, INK, sides=8))
    return floor_clip(merge("SM_UplinkMast", *parts))


FLOOR_BUILDERS = {
    "SM_KeyRing": key_ring,
    "SM_GooPuddle": goo_puddle, "SM_GooSplat": goo_splat, "SM_Stuffing": stuffing,
    "SM_StuffingScatter": stuffing_scatter, "SM_Scorch": scorch, "SM_ScorchBits": scorch_bits,
    "SM_WaterPuddle": water_puddle, "SM_CoffeeSpill": coffee_spill, "SM_CoffeeCup": coffee_cup,
    # the specimen
    "SM_SpecBody": spec_body, "SM_SpecHead": spec_head, "SM_SpecJaw": spec_jaw, "SM_SpecLeg": spec_leg,
    "SM_SpecTail": spec_tail,
    # the arena
    "SM_ArenaDummy": arena_dummy, "SM_DummyHead": dummy_head, "SM_PenGate": pen_gate, "SM_Floodlight": floodlight,
    "SM_ArenaBumper": arena_bumper, "SM_Console": console, "SM_DeconArch": decon_arch, "SM_DummyRack": dummy_rack,
    "SM_DrainBig": drain_big, "SM_CoffeeMachine": coffee_machine,
    # upstairs: the offices, the badge studio and the tech area
    "SM_ServerRack": server_rack, "SM_FilingCabinet": filing_cabinet, "SM_WaterCooler": water_cooler,
    "SM_DeskPhone": desk_phone, "SM_BadgeCam": badge_cam, "SM_Backdrop": backdrop, "SM_Stool": stool,
    "SM_RejectBin": reject_bin, "SM_PottedPlant": potted_plant, "SM_Monitor": monitor, "SM_UplinkMast": uplink_mast,
}


def _slots_fixed(fn):
    def build():
        return fix_slots(fn())
    build.__name__, build.__doc__ = fn.__name__, fn.__doc__
    return build


# every floor mesh gets its faces' material slots by majority (see fix_slots)
FLOOR_BUILDERS = {name: _slots_fixed(fn) for name, fn in FLOOR_BUILDERS.items()}
