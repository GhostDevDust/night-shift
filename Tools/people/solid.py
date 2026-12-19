"""Layered solids for the blueprint people.

A Solid is a stack of named layers (skin, shirt, trousers, shoes, hair...), each a signed-distance function with a
colour, a material and an optional paint function. The layers are smooth-unioned into ONE surface, so a body and its
clothes come out as a single connected mesh: arms cannot come apart from shoulders, sleeves cannot gap from the torso.
Each vertex then belongs to exactly one layer (the one that forms the surface there), so colour edges between skin and
cloth are crisp and follow the geometry.

Space: +Y forward, +X the character's LEFT, +Z up, centimetres.
"""
import os
import sys

import numpy as np
from scipy import ndimage
from skimage import measure

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sdf import hexcol, noise, fbm, sphere, ellipsoid, rbox, capsule, cyl, torus, cut, inter, xform  # noqa: E402,F401

MATTE, GLOSS, GLOW, HAZARD, SKIN, CLOTH = 0, 1, 2, 3, 4, 5


# ------------------------------------------------------------------------------------------------ sdf helpers
def smin(a, b, k):
    """Smooth union of two distance arrays (k = blend width in cm; 0 = hard)."""
    if k <= 1e-6:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(*fs, k=0.0):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smin(d, g(p), k)
        return d
    return f


def offset(f, t):
    """Grow (t > 0) or shrink a shape."""
    return lambda p: f(p) - t


def sub(f, g, k=0.0):
    """f with g carved out."""
    return lambda p: smax(f(p), -g(p), k)


def clip(f, g, k=0.0):
    """f kept only inside g."""
    return lambda p: smax(f(p), g(p), k)


def half(axis, at, keep_above=True):
    """Half-space as an SDF: negative on the kept side."""
    s = 1.0 if keep_above else -1.0
    return lambda p: s * (at - p[:, axis])


def plane(point, normal):
    """Half-space behind a plane: negative where (p - point) . normal < 0."""
    pt = np.asarray(point, float)
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    return lambda p: (p - pt) @ n


def slab(axis, lo, hi):
    """Between two axis-aligned planes."""
    return lambda p: np.maximum(lo - p[:, axis], p[:, axis] - hi)


def rcone(a, b, ra, rb):
    """Round cone (exact): a capsule whose radius goes from ra at a to rb at b."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)

    def f(p):
        ba = b - a
        l2 = ba @ ba
        rr = ra - rb
        a2 = l2 - rr * rr
        il2 = 1.0 / max(l2, 1e-9)
        pa = p - a
        y = pa @ ba
        z = y - l2
        xv = pa * l2 - ba[None, :] * y[:, None]
        x2 = (xv * xv).sum(1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - ra
        d = np.where(np.sign(z) * a2 * z2 > k, np.sqrt(np.maximum(x2 + z2, 0)) * il2 - rb, d)
        d = np.where(np.sign(y) * a2 * y2 < k, np.sqrt(np.maximum(x2 + y2, 0)) * il2 - ra, d)
        return d
    return f


def limb(pts, radii, k=1.5):
    """A chain of round cones through pts with the given radii (a bendy tapering limb)."""
    parts = [rcone(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)]
    return union(*parts, k=k)


def oriented(f, origin, x_axis, up=(0, 0, 1)):
    """f defined in a local frame (x along x_axis, z as close to up as possible), placed at origin."""
    o = np.asarray(origin, float)
    x = np.asarray(x_axis, float)
    x = x / np.linalg.norm(x)
    u = np.asarray(up, float)
    y = np.cross(u, x)
    if np.linalg.norm(y) < 1e-6:
        y = np.cross((0, 1, 0), x)
    y = y / np.linalg.norm(y)
    z = np.cross(x, y)
    m = np.stack([x, y, z], 0)            # rows: local axes in world space
    return lambda p: f((p - o) @ m.T)


def squircle(c, half, n=4.0):
    """A superellipsoid (boxy with soft corners): n = 2 an ellipsoid, larger n squarer. Approximate distance."""
    c = np.asarray(c, float)
    h = np.asarray(half, float)

    def f(p):
        q = np.abs(p - c) / h
        g = (q ** n).sum(1) ** (1.0 / n)
        return (g - 1.0) * h.min() * 0.9
    return f


def mottle(amt=0.06, scale=5.0, seed=0.0):
    """Soft clay unevenness so nothing is plastic-flat."""
    def paint(p, base):
        return base * (1 - amt + 2 * amt * fbm(p, scale, seed)[:, None])
    return paint


# ------------------------------------------------------------------------------------------------ the layered solid
class Layer:
    def __init__(self, name, fn, col, mat, k, paint, bias, op, soft):
        self.name, self.fn, self.mat, self.k, self.paint, self.bias, self.op, self.soft = name, fn, mat, k, paint, bias, op, soft
        self.col = hexcol(col) if isinstance(col, str) else (None if col is None else np.asarray(col, float))


class Solid:
    def __init__(self, name):
        self.name = name
        self.layers = []

    def add(self, name, fn, col, mat=MATTE, k=1.0, paint=None, bias=0.0, soft=0.0):
        """Smooth-union a layer in. bias > 0 lets it win the surface where it nearly ties with what is under it
        (cloth over skin); soft > 0 blends its colour into its neighbours over that many cm (same-material lumps)."""
        self.layers.append(Layer(name, fn, col, mat, k, paint, bias, "u", soft))
        return self

    def carve(self, name, fn, col=None, mat=None, k=0.6, paint=None):
        """Cut a shape out of everything added so far; the cut surface takes col (a mouth, an eye socket)."""
        self.layers.append(Layer(name, fn, col, mat, k, paint, 0.0, "s", 0.0))
        return self

    def dist(self, p):
        d = None
        for L in self.layers:
            di = L.fn(p)
            if L.op == "u":
                d = di if d is None else smin(d, di, L.k)
            else:
                d = smax(d, -di, L.k)
        return d

    def dist_chunked(self, p, chunk=300000):
        if len(p) <= chunk:
            return self.dist(p)
        return np.concatenate([self.dist(p[i:i + chunk]) for i in range(0, len(p), chunk)])

    def classify(self, p):
        """Per point: the index of the layer that forms the surface there, its colour and its material."""
        n = len(p)
        best = np.full(n, 1e9)
        lay = np.zeros(n, int)
        dists = []
        for i, L in enumerate(self.layers):
            di = L.fn(p)
            dists.append(di)
            if L.op == "u":
                win = di - L.bias < best
                best = np.where(win, di - L.bias, best)
                lay = np.where(win, i, lay)
            else:
                # the carved surface: where the cutter's own surface is what we are standing on
                hit = (-di) > best - 0.35
                best = np.where(hit, -di, best)
                lay = np.where(hit & (L.col is not None), i, lay)
        col = np.zeros((n, 3))
        mat = np.zeros(n, int)
        for i, L in enumerate(self.layers):
            m = lay == i
            if not m.any():
                continue
            if L.col is None:
                continue
            c = np.broadcast_to(L.col, (int(m.sum()), 3)).copy()
            if L.paint is not None:
                c = L.paint(p[m], c)
            col[m] = c
            mat[m] = L.mat if L.mat is not None else 0
        # soft layers: fade their colour into whatever lies next to them
        for i, L in enumerate(self.layers):
            if L.soft <= 0 or L.col is None or L.op != "u":
                continue
            near = (~(lay == i)) & (dists[i] < L.soft)
            if not near.any():
                continue
            c = np.broadcast_to(L.col, (int(near.sum()), 3)).copy()
            if L.paint is not None:
                c = L.paint(p[near], c)
            t = np.clip(1 - dists[i][near] / L.soft, 0, 1)[:, None] ** 1.5
            col[near] = col[near] * (1 - t) + c * t
        return lay, col, mat

    def bounds(self, pad=3.0):
        lo = np.full(3, -160.0)
        hi = np.array([160.0, 160.0, 260.0])
        for _ in range(2):
            n = 64
            xs = [np.linspace(lo[i], hi[i], n) for i in range(3)]
            g = np.stack(np.meshgrid(*xs, indexing="ij"), -1).reshape(-1, 3)
            d = self.dist_chunked(g)
            cell = (hi - lo) / (n - 1)
            ins = g[d < cell.max()]
            lo = ins.min(0) - cell - pad
            hi = ins.max(0) + cell + pad
        return lo, hi

    def grid(self, voxel, coarse=4, pad=3.0):
        """The distance field on a regular grid, evaluated exactly only near the surface (a narrow band)."""
        lo, hi = self.bounds(pad)
        n = (np.ceil((hi - lo) / (voxel * coarse)).astype(int) + 1)
        nf = (n - 1) * coarse + 1
        cx = [lo[i] + np.arange(n[i]) * voxel * coarse for i in range(3)]
        g = np.stack(np.meshgrid(*cx, indexing="ij"), -1).reshape(-1, 3)
        dc = self.dist_chunked(g).reshape(n)
        # the coarse field interpolated onto the fine lattice: good enough away from the surface
        idx = [(np.arange(nf[i]) / coarse).astype(np.float32) for i in range(3)]
        gi = np.stack(np.meshgrid(*idx, indexing="ij"), 0)
        d = ndimage.map_coordinates(dc, gi, order=1, mode="nearest")
        del gi
        band = np.abs(d) < voxel * coarse * 1.8
        ii = np.argwhere(band)
        pts = lo + ii * voxel
        d[band] = self.dist_chunked(pts)
        return d, lo

    def mesh(self, voxel=0.5, tris=20000, ao_scale=1.0, relax=2, occluder=None):
        """Marching cubes on the band grid, simplified to the triangle budget, then every vertex is pulled back onto
        the true surface and takes its normal from the distance field (so the result is smooth, not faceted)."""
        import fast_simplification
        d, lo = self.grid(voxel)
        v, f, _, _ = measure.marching_cubes(d, 0.0, spacing=(voxel,) * 3)
        v = v + lo
        if tris and len(f) > tris:
            v, f = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int64), 1 - tris / len(f), agg=5)
            v = v.astype(float)
        e = voxel * 0.4

        def grad(p):
            g = np.zeros_like(p)
            for i in range(3):
                o = np.zeros(3)
                o[i] = e
                g[:, i] = self.dist_chunked(p + o) - self.dist_chunked(p - o)
            return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        for _ in range(relax):
            n = grad(v)
            v = v - n * np.clip(self.dist_chunked(v), -voxel, voxel)[:, None]
        n = grad(v)
        lay, col, mat = self.classify(v)
        occ = np.zeros(len(v))
        tot = 0.0
        # ambient occlusion from the distance field (plus anything else that shades this part, e.g. the head over
        # the shoulders): how much closer than "step" is the nearest surface, a step out along the normal
        def near(p):
            dd = self.dist_chunked(p)
            return dd if occluder is None else np.minimum(dd, occluder(p))
        for i, step in enumerate([2.0 * ao_scale, 4.0 * ao_scale, 7 * ao_scale, 13 * ao_scale, 22 * ao_scale]):
            w = (0.55, 0.8, 1.0, 0.8, 0.6)[i]          # broad soft shading; go easy on the tightest creases
            occ += w * np.clip(step - near(v + n * step), 0, None) / step
            tot += w
        occ = np.clip(1.0 - 1.0 * occ / tot, 0.42, 1.0)
        f = f[:, ::-1].copy()                 # the winding Unreal treats as front-facing
        return Mesh(v, f, n, col, occ, mat, lay)


class Mesh:
    def __init__(self, v, f, n, c, ao, mat, lay):
        self.v, self.f, self.n, self.c, self.ao, self.mat, self.lay = v, f, n, c, ao, mat, lay
        self.bones = None       # (N, 4) bone names
        self.w = None           # (N, 4) weights

    def cut_layers(self, solid, iters=6, smooth=4):
        """Where two layers meet (a sleeve's edge on an arm, a hem on trousers), cut the triangles along the true
        boundary instead of letting it zigzag from vertex to vertex: every edge that crosses from one layer to
        another gets a new vertex exactly where the layer changes (found by bisection), one copy for each side."""
        f, lay = self.f, self.lay
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        e = np.unique(np.sort(e[lay[e[:, 0]] != lay[e[:, 1]]], axis=1), axis=0)
        if len(e) == 0:
            return self
        a, b = self.v[e[:, 0]], self.v[e[:, 1]]
        la = lay[e[:, 0]]
        lo, hi = np.zeros(len(e)), np.ones(len(e))
        for _ in range(iters):
            t = (lo + hi) * 0.5
            lm, _, _ = solid.classify(a + (b - a) * t[:, None])
            same = lm == la
            lo = np.where(same, t, lo)
            hi = np.where(same, hi, t)
        t = (lo + hi) * 0.5
        p = a + (b - a) * t[:, None]
        eps = 0.35
        # The cut points of one boundary form a line across the surface. Straighten its kinks: each point moves
        # toward the middle of its two neighbours along the line (found through the triangles the line crosses).
        key0 = {(int(u), int(w)): k for k, (u, w) in enumerate(e)}
        nb = [[] for _ in range(len(e))]
        for tri in f:
            l0, l1, l2 = lay[tri[0]], lay[tri[1]], lay[tri[2]]
            if (l0 == l1 == l2) or (l0 != l1 and l1 != l2 and l0 != l2):
                continue
            if l1 == l2:
                a_, b_, c_ = tri[0], tri[1], tri[2]
            elif l0 == l2:
                a_, b_, c_ = tri[1], tri[2], tri[0]
            else:
                a_, b_, c_ = tri[2], tri[0], tri[1]
            k1 = key0[(min(a_, b_), max(a_, b_))]
            k2 = key0[(min(a_, c_), max(a_, c_))]
            nb[k1].append(k2)
            nb[k2].append(k1)
        two = np.array([len(x) == 2 for x in nb])
        n0 = np.array([x[0] if len(x) == 2 else 0 for x in nb])
        n1 = np.array([x[1] if len(x) == 2 else 0 for x in nb])
        for _ in range(smooth):
            mid = (p[n0] + p[n1]) * 0.5
            p = np.where(two[:, None], p * 0.45 + mid * 0.55, p)

        def grad(q):
            g = np.zeros_like(q)
            for i in range(3):
                o = np.zeros(3)
                o[i] = eps
                g[:, i] = solid.dist_chunked(q + o) - solid.dist_chunked(q - o)
            return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        n = grad(p)
        p = p - n * np.clip(solid.dist_chunked(p), -0.5, 0.5)[:, None]
        n = grad(p)
        ao = self.ao[e[:, 0]] * (1 - t) + self.ao[e[:, 1]] * t
        # the two copies take their colour from just inside their own side of the boundary
        d = b - a
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        la2, ca, ma = solid.classify(p - d * 0.12)
        lb2, cb, mb = solid.classify(p + d * 0.12)
        # if the nudge did not land in the expected layer, fall back to the end vertex's own colour
        bad_a = la2 != la
        bad_b = lb2 != lay[e[:, 1]]
        ca[bad_a], ma[bad_a] = self.c[e[bad_a, 0]], self.mat[e[bad_a, 0]]
        cb[bad_b], mb[bad_b] = self.c[e[bad_b, 1]], self.mat[e[bad_b, 1]]
        base = len(self.v)
        ne = len(e)
        self.v = np.concatenate([self.v, p, p])
        self.n = np.concatenate([self.n, n, n])
        self.ao = np.concatenate([self.ao, ao, ao])
        self.c = np.concatenate([self.c, ca, cb])
        self.mat = np.concatenate([self.mat, ma, mb])
        self.lay = np.concatenate([self.lay, la, lay[e[:, 1]]])
        lay = self.lay
        key = {(int(u), int(w)): k for k, (u, w) in enumerate(e)}

        def cut(u, w):
            """Index of the cut vertex on edge u-w that belongs to u's side."""
            if u < w:
                return base + key[(u, w)]
            return base + ne + key[(w, u)]
        out = []
        for tri in f:
            l0, l1, l2 = lay[tri[0]], lay[tri[1]], lay[tri[2]]
            if l0 == l1 == l2:
                out.append(tri)
                continue
            if l0 != l1 and l1 != l2 and l0 != l2:
                out.append(tri)                    # three layers meet: left as it is (rare, tiny)
                continue
            # rotate so that corner a is the odd one out
            if l1 == l2:
                a_, b_, c_ = tri[0], tri[1], tri[2]
            elif l0 == l2:
                a_, b_, c_ = tri[1], tri[2], tri[0]
            else:
                a_, b_, c_ = tri[2], tri[0], tri[1]
            out.append((a_, cut(a_, b_), cut(a_, c_)))
            out.append((cut(b_, a_), b_, c_))
            out.append((cut(b_, a_), c_, cut(c_, a_)))
        self.f = np.array(out)
        return self

    def split_layers(self):
        """Give every layer its own vertices along layer boundaries: each triangle takes the layer most of its
        corners have, and corners of other layers are duplicated with that layer's colour. Colour edges become
        crisp lines along mesh edges instead of smears across triangles."""
        lay = self.lay
        fl = lay[self.f]
        # majority layer per triangle (ties: the first corner's)
        tri_lay = np.where(fl[:, 1] == fl[:, 2], fl[:, 1], fl[:, 0])
        need = fl != tri_lay[:, None]
        if not need.any():
            return self
        # representative colour/material per (triangle layer): copy from a corner of that layer in the same triangle
        key = {}
        newf = self.f.copy()
        V, N, C, A, M, L = [self.v], [self.n], [self.c], [self.ao], [self.mat], [self.lay]
        add_v, add_n, add_c, add_a, add_m, add_l = [], [], [], [], [], []
        base = len(self.v)
        own = np.argmax(~need, axis=1)            # a corner that does have the triangle's layer
        for t, c in zip(*np.nonzero(need)):
            vi = self.f[t, c]
            src = self.f[t, own[t]]
            k = (int(vi), int(tri_lay[t]))
            if k not in key:
                key[k] = base + len(add_v)
                add_v.append(self.v[vi]); add_n.append(self.n[vi]); add_a.append(self.ao[vi])
                add_c.append(self.c[src]); add_m.append(self.mat[src]); add_l.append(tri_lay[t])
            newf[t, c] = key[k]
        if add_v:
            self.v = np.concatenate([self.v, np.array(add_v)])
            self.n = np.concatenate([self.n, np.array(add_n)])
            self.c = np.concatenate([self.c, np.array(add_c)])
            self.ao = np.concatenate([self.ao, np.array(add_a)])
            self.mat = np.concatenate([self.mat, np.array(add_m)])
            self.lay = np.concatenate([self.lay, np.array(add_l)])
            if self.bones is not None:
                src_idx = np.array([k[0] for k in key])
                self.bones = np.concatenate([self.bones, self.bones[src_idx]])
                self.w = np.concatenate([self.w, self.w[src_idx]])
        self.f = newf
        return self

    @staticmethod
    def merge(meshes):
        off = 0
        fs = []
        for m in meshes:
            fs.append(m.f + off)
            off += len(m.v)
        out = Mesh(np.concatenate([m.v for m in meshes]), np.concatenate(fs), np.concatenate([m.n for m in meshes]),
                   np.concatenate([m.c for m in meshes]), np.concatenate([m.ao for m in meshes]),
                   np.concatenate([m.mat for m in meshes]), np.concatenate([m.lay for m in meshes]))
        out.bones = np.concatenate([m.bones for m in meshes])
        out.w = np.concatenate([m.w for m in meshes])
        return out
