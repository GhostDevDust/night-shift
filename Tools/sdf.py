"""Tiny SDF modelling kit: build soft, toy-like meshes in code and write them as .glb.

Coordinates are Unreal's: X forward, Y right, Z up, centimetres. Every primitive carries a colour and a material
slot (0 matte, 1 gloss, 2 glow, 3 hazard stripes). Colours blend with the same smooth-min as the shape, and a baked ambient-occlusion
term goes in the vertex alpha (the material multiplies it in), which gives the soft clay look without Lumen.
"""
import json
import struct

import numpy as np
from skimage import measure

MAT_NAMES = ["matte", "gloss", "glow", "hazard"]   # 3 = yellow/black stripes drawn by the material


def hexcol(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


# ----------------------------------------------------------------- primitives (p: (N,3) array, return (N,) dist)
def _len(v):
    return np.sqrt((v * v).sum(-1))


def sphere(c, r):
    c = np.asarray(c, float)
    return lambda p: _len(p - c) - r


def ellipsoid(c, radii):
    c = np.asarray(c, float)
    rr = np.asarray(radii, float)

    def f(p):
        q = (p - c) / rr
        k0 = _len(q)
        k1 = _len(q / rr)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
    return f


def rbox(c, half, r=0.0):
    c = np.asarray(c, float)
    h = np.asarray(half, float) - r

    def f(p):
        q = np.abs(p - c) - h
        return _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
    return f


def capsule(a, b, r, r2=None):
    """Capsule from a to b; r2 makes it a cone-ish round taper."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    r2 = r if r2 is None else r2

    def f(p):
        pa = p - a
        ba = b - a
        h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
        return _len(pa - h[:, None] * ba) - (r + (r2 - r) * h)
    return f


def cyl(c, r, h, round_=0.0, axis=2):
    """Capped cylinder centred at c, radius r, half-height h, along axis; round_ bevels the edges."""
    c = np.asarray(c, float)
    ax = [i for i in range(3) if i != axis]

    def f(p):
        q = p - c
        d = np.stack([np.sqrt(q[:, ax[0]] ** 2 + q[:, ax[1]] ** 2) - (r - round_), np.abs(q[:, axis]) - (h - round_)], -1)
        return np.minimum(np.maximum(d[:, 0], d[:, 1]), 0) + _len(np.maximum(d, 0)) - round_
    return f


def torus(c, R, r, axis=2):
    c = np.asarray(c, float)
    ax = [i for i in range(3) if i != axis]

    def f(p):
        q = p - c
        xz = np.sqrt(q[:, ax[0]] ** 2 + q[:, ax[1]] ** 2) - R
        return np.sqrt(xz ** 2 + q[:, axis] ** 2) - r
    return f


def shell(f, t):
    return lambda p: np.abs(f(p)) - t


def cut(f, g):
    return lambda p: np.maximum(f(p), -g(p))


def inter(f, g):
    return lambda p: np.maximum(f(p), g(p))


def xform(f, rot_deg_z=0.0, rot_deg_y=0.0, rot_deg_x=0.0, about=(0, 0, 0)):
    """Rotate a primitive (yaw about Z, pitch about Y, roll about X) around a point."""
    about = np.asarray(about, float)
    rz, ry, rx = np.radians([rot_deg_z, rot_deg_y, rot_deg_x])
    Rz = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    R = Rz @ Ry @ Rx
    Ri = R.T
    return lambda p: f((p - about) @ Ri.T + about)


# ----------------------------------------------------------------- model
class Model:
    def __init__(self, name):
        self.name = name
        self.parts = []   # (fn, colour, mat, k, op, paint)
        self.spot_fn = None   # p -> [0,1] field; the material turns it into crisp patches where the part allows
        self.spots = []       # per part: 1 if the part shows spots

    def set_spots(self, fn):
        """Patches drawn per pixel by the material (UV0.x = field, UV0.y = mask), for crisp edges close up."""
        self.spot_fn = fn
        return self

    def add(self, fn, col, mat=0, k=4.0, paint=None, spots=False):
        """Smooth-union fn into the model. paint(p, base_rgb)->rgb can pattern the colour (spots, stripes).
        spots=True lets the material's spot field show on this part (see set_spots)."""
        self.parts.append((fn, hexcol(col) if isinstance(col, str) else np.asarray(col, float), mat, k, "u", paint))
        self.spots.append(1.0 if spots else 0.0)
        return self

    def sub(self, fn, k=1.0, col=None, mat=None):
        """Carve fn out. If col is given, the carved surface takes that colour (e.g. dark mouth)."""
        self.parts.append((fn, None if col is None else hexcol(col), mat, k, "s", None))
        self.spots.append(0.0)
        return self

    # evaluate distance, colour and material at points
    def eval(self, p, want_col=False):
        d = None
        col = None
        mat = None
        self._mask = None
        for (fn, c, m, k, op, paint), sp in zip(self.parts, self.spots):
            di = fn(p)
            if op == "u":
                ci = None
                if want_col:
                    ci = np.broadcast_to(c, (len(p), 3)).copy()
                    if paint is not None:
                        ci = paint(p, ci)
                if d is None:
                    d, col, mat = di, ci, np.full(len(p), m)
                    self._mask = np.full(len(p), sp)
                    continue
                h = np.clip(0.5 + 0.5 * (di - d) / max(k, 1e-6), 0, 1)
                nd = di * (1 - h) + d * h - k * h * (1 - h)
                if want_col:
                    w = (1 - h)[:, None]   # weight of the new part
                    col = ci * w + col * (1 - w)
                    mat = np.where(h < 0.5, m, mat)
                    self._mask = np.where(h < 0.5, sp, self._mask) if sp in (0.0, 1.0) else self._mask
                d = nd
            else:
                h = np.clip(0.5 - 0.5 * (d + di) / max(k, 1e-6), 0, 1)
                nd = d * (1 - h) + (-di) * h + k * h * (1 - h)
                if want_col and c is not None:
                    hit = (-di > d - k * 0.6)
                    col = np.where(hit[:, None], c, col)
                    if mat is not None and m is not None:
                        mat = np.where(hit, m, mat)
                    self._mask = np.where(hit, 0.0, self._mask)
                d = nd
        return d, col, mat

    def build(self, voxel=2.0, pad=6.0, ao=True, target_tris=None, ao_scale=1.0):
        # bounds by sampling a coarse grid over a generous box
        lo, hi = self._bounds(pad)
        n = np.ceil((hi - lo) / voxel).astype(int) + 1
        xs = [np.linspace(lo[i], lo[i] + (n[i] - 1) * voxel, n[i]) for i in range(3)]
        G = np.stack(np.meshgrid(*xs, indexing="ij"), -1).reshape(-1, 3)
        d = np.concatenate([self.eval(G[i:i + 400000])[0] for i in range(0, len(G), 400000)]).reshape(n)
        verts, faces, _, _ = measure.marching_cubes(d, 0.0, spacing=(voxel,) * 3)
        verts = verts + lo
        faces = faces[:, ::-1]   # outward winding for Unreal (left-handed)
        if target_tris and len(faces) > target_tris:
            import fast_simplification
            verts, faces = fast_simplification.simplify(verts.astype(np.float32), faces.astype(np.int64),
                                                        1 - target_tris / len(faces))
            verts = verts.astype(float)
        # smooth normals from the SDF gradient
        e = voxel * 0.5
        nrm = np.zeros_like(verts)
        for i in range(3):
            o = np.zeros(3)
            o[i] = e
            nrm[:, i] = self.eval(verts + o)[0] - self.eval(verts - o)[0]
        nrm /= np.maximum(_len(nrm)[:, None], 1e-9)
        _, col, mat = self.eval(verts, want_col=True)
        uv = np.zeros((len(verts), 2))
        if self.spot_fn is not None:
            uv[:, 0] = self.spot_fn(verts)
            uv[:, 1] = self._mask
        occ = np.ones(len(verts))
        if ao:
            s = 0.0
            tot = 0.0
            for i, step in enumerate([3 * ao_scale, 7 * ao_scale, 13 * ao_scale, 22 * ao_scale, 34 * ao_scale]):
                w = 0.6 ** i
                di = self.eval(verts + nrm * step)[0]
                s += w * np.clip(step - di, 0, None) / step
                tot += w
            occ = np.clip(1.0 - 1.1 * s / tot, 0.25, 1.0)
        return Mesh(self.name, verts, faces, nrm, col, occ, mat, uv)

    def _bounds(self, pad):
        lo = np.full(3, -1000.0)
        hi = np.full(3, 1000.0)
        for _ in range(2):
            n = 72
            xs = [np.linspace(lo[i], hi[i], n) for i in range(3)]
            G = np.stack(np.meshgrid(*xs, indexing="ij"), -1).reshape(-1, 3)
            d = self.eval(G)[0]
            cell = (hi - lo) / (n - 1)
            inside = G[d < cell.max()]
            if len(inside) == 0:
                lo, hi = lo * 3, hi * 3
                continue
            lo = inside.min(0) - cell - pad
            hi = inside.max(0) + cell + pad
        return lo, hi


class Mesh:
    def __init__(self, name, v, f, n, c, ao, mat, uv=None):
        self.name, self.v, self.f, self.n, self.c, self.ao, self.mat = name, v, f, n, c, ao, mat
        self.uv = np.zeros((len(v), 2)) if uv is None else uv

    def write_glb(self, path):
        """glTF is Y-up, right-handed, metres. Unreal's importer maps glTF (x, y, z) to UE (x, z, y)*100 here,
        so write UE (X, Y, Z) cm as glTF (X, Z, Y) m (verified with Tools/axis_test)."""
        def to_gltf(a):
            return np.stack([a[:, 0], a[:, 2], a[:, 1]], -1)
        pos = (to_gltf(self.v) / 100.0).astype(np.float32)
        nrm = to_gltf(self.n).astype(np.float32)
        # self.f is already in the order Unreal treats as front-facing after its glTF axis swap (checked in-game)
        faces = self.f
        lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
        col = np.concatenate([lin(np.clip(self.c, 0, 1)), self.ao[:, None]], -1).astype(np.float32)

        # split faces by material (majority of the 3 verts)
        fm = np.round(self.mat[faces].mean(1)).astype(int)
        bin_parts = []
        views = []
        accessors = []

        def add_view(data, target=None):
            off = sum(len(b) for b in bin_parts)
            b = data.tobytes()
            pad = (-len(b)) % 4
            bin_parts.append(b + b"\0" * pad)
            v = {"buffer": 0, "byteOffset": off, "byteLength": len(b)}
            if target:
                v["target"] = target
            views.append(v)
            return len(views) - 1

        def add_acc(view, ctype, count, typ, mn=None, mx=None):
            a = {"bufferView": view, "componentType": ctype, "count": count, "type": typ}
            if mn is not None:
                a["min"], a["max"] = mn, mx
            accessors.append(a)
            return len(accessors) - 1

        a_pos = add_acc(add_view(pos, 34962), 5126, len(pos), "VEC3", pos.min(0).tolist(), pos.max(0).tolist())
        a_nrm = add_acc(add_view(nrm, 34962), 5126, len(nrm), "VEC3")
        a_col = add_acc(add_view(col, 34962), 5126, len(col), "VEC4")
        a_uv = add_acc(add_view(self.uv.astype(np.float32), 34962), 5126, len(self.uv), "VEC2")
        prims = []
        mats = []
        for m in sorted(set(fm.tolist())):
            idx = faces[fm == m].astype(np.uint32).reshape(-1)
            a_idx = add_acc(add_view(idx, 34963), 5125, len(idx), "SCALAR")
            mats.append({"name": MAT_NAMES[m], "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1]}})
            prims.append({"attributes": {"POSITION": a_pos, "NORMAL": a_nrm, "COLOR_0": a_col, "TEXCOORD_0": a_uv},
                          "indices": a_idx, "material": len(mats) - 1})
        binb = b"".join(bin_parts)
        gl = {"asset": {"version": "2.0", "generator": "night-shift sdf.py"},
              "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": self.name}],
              "meshes": [{"name": self.name, "primitives": prims}], "materials": mats,
              "buffers": [{"byteLength": len(binb)}], "bufferViews": views, "accessors": accessors}
        js = json.dumps(gl).encode()
        js += b" " * ((-len(js)) % 4)
        with open(path, "wb") as fh:
            fh.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binb)))
            fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            fh.write(struct.pack("<II", len(binb), 0x004E4942) + binb)
        return len(self.f)


# ----------------------------------------------------------------- patterns
def _hash3(i):
    h = np.sin(i[..., 0] * 127.1 + i[..., 1] * 311.7 + i[..., 2] * 74.7) * 43758.5453
    return h - np.floor(h)


def noise(p, scale=30.0, seed=0.0):
    """Smooth 3D value noise in [0,1] (per point), feature size ~scale cm."""
    q = p / scale + seed * 17.13
    i = np.floor(q)
    f = q - i
    u = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1]) * (u[:, 2] if dz else 1 - u[:, 2])
                out = out + w * _hash3(i + np.array([dx, dy, dz]))
    return out


def fbm(p, scale=30.0, seed=0.0):
    return 0.65 * noise(p, scale, seed) + 0.35 * noise(p, scale * 0.45, seed + 3.1)


def stripes(p, period=24.0, axis_mix=(1, 0, 1)):
    """Diagonal hazard stripes: True where the dark stripe is."""
    s = (p[:, 0] * axis_mix[0] + p[:, 1] * axis_mix[1] + p[:, 2] * axis_mix[2]) / period
    return (s - np.floor(s)) < 0.5
