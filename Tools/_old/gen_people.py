"""The people of Happy Acres, in a chunky claymation style: tall bean heads as wide as the shoulders, huge googly eyes
(separate in-engine so they can look around and blink), bulb noses, sticky-out ears, skinny noodle arms with big
four-fingered hands, short legs, clunky shoes.

Bodies are modelled around the STYLIZED mannequin skeleton (Art/rig/rig_<shape>.json, written by ns.DumpRig), part by
part (head, neck, torso, arms, hands, legs, shoes), each part at its own resolution and weighted only to its own bones,
so faces never warp. Output: Art/rig/<Name>.nsm (sections per material, 4 weights per vertex) + an EXT block with the
body shape and the eye placements. Mesh space: +Y forward, +X the character's LEFT, Z up, cm, feet at z=0.

    python gen_people.py [name ...]
"""
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdf import Model, sphere, ellipsoid, capsule, rbox, torus, inter, cut, hexcol, noise, fbm, Mesh  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RIG = os.path.join(ROOT, "Art", "rig")
MATTE, GLOSS, GLOW, HAZARD, SKIN, CLOTH = 0, 1, 2, 3, 4, 5


def load_rig(shape):
    d = json.load(open(os.path.join(RIG, "rig_%s.json" % shape)))
    return {b["name"]: np.array(b["pos"], float) for b in d["bones"]}


# half-spaces as SDFs (negative = inside): use with inter(shape, ...) to keep that side of a shape
def above(z0):
    return lambda p: z0 - p[:, 2]


def below(z0):
    return lambda p: p[:, 2] - z0


def ahead(y0):
    return lambda p: y0 - p[:, 1]


def behind(y0):
    return lambda p: p[:, 1] - y0


def lerp(a, b, t):
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def T(v):
    return tuple(float(x) for x in v)


# ------------------------------------------------------------------------------------------------ colour helpers
def cloth_paint(col, amt=0.07, scale=6.0, seed=0.0):
    """Soft woven mottling so fabric isn't plastic-flat."""
    c = hexcol(col)

    def paint(p, base):
        n = fbm(p, scale, seed)[:, None]
        return base * (1 - amt + 2 * amt * n)
    return paint


def skin_paint(col, blush=None, blush_r=5.0, amt=0.55, ruddy=0.0):
    c = hexcol(col)
    bl = hexcol("#e97a7a")

    def paint(p, base):
        out = base * (0.97 + 0.06 * noise(p, 4, 3)[:, None])
        if blush:
            for cc in blush:
                d = np.linalg.norm(p - np.asarray(cc), axis=1)
                t = np.clip(1 - d / blush_r, 0, 1)[:, None] ** 1.6 * amt
                out = out * (1 - t) + bl * t
        return out
    return paint


# ------------------------------------------------------------------------------------------------ parts -> one mesh
class Part:
    def __init__(self, name, model, voxel, tris, bones, segs, rigid=None):
        self.name, self.model, self.voxel, self.tris = name, model, voxel, tris
        self.bones, self.segs, self.rigid = bones, segs, rigid


def seg_dist(p, a, b):
    a, b = np.asarray(a), np.asarray(b)
    ba = b - a
    t = np.clip(((p - a) @ ba) / max(ba @ ba, 1e-9), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ba), axis=1)


def weights_for(verts, segs, power=6.0):
    """segs: [(bone, a, b, radius)] -> (bone names per vertex x4, weights x4)"""
    D = np.stack([seg_dist(verts, a, b) / r for (_, a, b, r) in segs], 1)
    W = 1.0 / np.maximum(D, 0.04) ** power
    k = min(4, len(segs))
    top = np.argsort(-W, axis=1)[:, :k]
    w = np.take_along_axis(W, top, 1)
    w /= w.sum(1, keepdims=True)
    w[w < 0.03] = 0
    w /= w.sum(1, keepdims=True)
    names = [[segs[j][0] for j in row] for row in top]
    if k < 4:
        w = np.concatenate([w, np.zeros((len(w), 4 - k))], 1)
        names = [r + [r[0]] * (4 - k) for r in names]
    return names, w


def assemble(parts):
    V, F, N, C, A, M, BN, BW = [], [], [], [], [], [], [], []
    off = 0
    for p in parts:
        mesh = p.model.build(voxel=p.voxel, target_tris=p.tris)
        if p.rigid:
            names = [[p.rigid] * 4 for _ in range(len(mesh.v))]
            w = np.zeros((len(mesh.v), 4))
            w[:, 0] = 1
        else:
            names, w = weights_for(mesh.v, p.segs)
        V.append(mesh.v); F.append(mesh.f + off); N.append(mesh.n); C.append(mesh.c); A.append(mesh.ao); M.append(mesh.mat)
        BN += names
        BW.append(w)
        off += len(mesh.v)
        print("   %-10s %6d tris" % (p.name, len(mesh.f)))
    return (np.concatenate(V), np.concatenate(F), np.concatenate(N), np.concatenate(C), np.concatenate(A),
            np.concatenate(M), BN, np.concatenate(BW))


def write_nsm(path, asm, shape, eyes):
    V, F, Nn, C, A, M, BN, BW = asm
    bone_list = sorted(set(b for row in BN for b in row))
    bidx = np.array([[bone_list.index(b) for b in row] for row in BN], np.uint8)
    srgb = (np.clip(C, 0, 1) * 255 + 0.5).astype(np.uint8)
    ao = (np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8)
    col = np.concatenate([srgb, ao[:, None]], 1)
    uv = np.zeros((len(V), 2), np.float32)
    fm = np.round(M[F].mean(1)).astype(int)
    with open(path, "wb") as fh:
        fh.write(b"NSM1")
        fh.write(struct.pack("<i", len(bone_list)))
        for b in bone_list:
            e = b.encode()
            fh.write(struct.pack("<i", len(e)) + e)
        mats = sorted(set(fm.tolist()))
        fh.write(struct.pack("<i", len(mats)))
        for m in mats:
            fs = F[fm == m]
            used = np.unique(fs)
            remap = -np.ones(len(V), np.int64)
            remap[used] = np.arange(len(used))
            idx = remap[fs].astype(np.uint32).reshape(-1)
            fh.write(struct.pack("<iii", m, len(used), len(idx)))
            fh.write(V[used].astype(np.float32).tobytes())
            fh.write(Nn[used].astype(np.float32).tobytes())
            fh.write(col[used].astype(np.uint8).tobytes())
            fh.write(uv[used].tobytes())
            fh.write(bidx[used].tobytes())
            fh.write(BW[used].astype(np.float32).tobytes())
            fh.write(idx.tobytes())
        fh.write(b"EXT1")
        e = shape.encode()
        fh.write(struct.pack("<i", len(e)) + e)
        fh.write(struct.pack("<i", len(eyes)))
        for (pos, r, pr, d) in eyes:
            fh.write(struct.pack("<8f", *pos, r, pr, *d))
    return len(F)


# ------------------------------------------------------------------------------------------------ the person builder
DEFAULT = dict(
    shape="std", skin="#e8b48c", head="bean", head_w=15.0, head_d=13.5, head_h=26.0, eye_r=6.0, pupil=2.1, lids=0.0,
    brow="#3b2618", brow_angle=0.0, brow_r=1.5, nose_r=5.0, nose="bulb", lips="#b8606a", mouth_w=4.0, ears=True,
    hair=None, hair_col="#2b1d16", facial=None, facial_col="#3b2618", hat=None, hat_col="#d64545", glasses=None,
    top="tee", top_col="#4f6d8f", top_lo=None, collar=None, tie=None, belly=1.0, sleeves="short", sleeve_col=None,
    bottoms="pants", bottoms_col="#4f5d6a", pockets=False, shoes_col="#2b2b35", gloves=None, apron=None,
    patch=None, pearls=False, alien=None, smile=0.0,
)


class Person:
    def __init__(self, spec):
        self.s = dict(DEFAULT)
        self.s.update(spec)
        self.J = load_rig(self.s["shape"])
        J = self.J
        s = self.s
        self.HC = J["head"] + np.array([0, 1.5, s["head_h"] - 5])          # head centre: the head sits on the neck
        self.front = self.HC[1] + s["head_d"]
        self.eye_z = self.HC[2] + s["head_h"] * 0.12
        self.eyes = []

    def face_y(self, z):
        s = self.s
        if s["head"] == "round":
            dz = (z - self.HC[2]) / (s["head_h"] * 0.92)
            return self.HC[1] + s["head_d"] * 1.05 * np.sqrt(max(0.0, 1 - dz * dz))
        return self.front

    # ------------------------------------------------------------------ head (rigid on the head bone)
    def head(self):
        s, HC = self.s, self.HC
        alien = s["alien"]
        m = Model("head")
        W, D, H = s["head_w"], s["head_d"], s["head_h"]
        skin_col = alien["skin"] if alien else s["skin"]
        er = s["eye_r"]
        ex = er + 0.9
        cheeks = [T(HC + (W * 0.62, D * 0.62, -H * 0.18)), T(HC + (-W * 0.62, D * 0.62, -H * 0.18))]
        sp = (alien_paint(alien) if alien else skin_paint(skin_col, cheeks, 5.5, 0.45))
        if alien:
            # a big lightbulb head: wider at the top, a narrow chin
            m.add(ellipsoid(T(HC + (0, 0, H * 0.25)), (W * 1.12, D * 1.08, H * 0.82)), skin_col, mat=GLOSS, paint=sp, k=8)
            m.add(ellipsoid(T(HC - (0, -1, H * 0.45)), (W * 0.62, D * 0.7, H * 0.4)), skin_col, mat=GLOSS, paint=sp, k=9)
        elif s["head"] == "block":
            m.add(rbox(T(HC), (W, D, H), 7.5), skin_col, mat=SKIN, paint=sp)
            m.add(rbox(T(HC - (0, 0, H * 0.55)), (W * 1.04, D * 0.98, H * 0.45), 7.0), skin_col, mat=SKIN, paint=sp, k=4)
        elif s["head"] == "round":
            m.add(ellipsoid(T(HC), (W * 1.05, D * 1.05, H * 0.92)), skin_col, mat=SKIN, paint=sp)
            m.add(ellipsoid(T(HC - (0, -1, H * 0.45)), (W * 1.02, D * 0.95, H * 0.5)), skin_col, mat=SKIN, paint=sp, k=6)
        else:   # bean: a tall rounded pill, a touch wider at the jaw
            m.add(rbox(T(HC), (W, D, H), min(W, D) * 0.92), skin_col, mat=SKIN, paint=sp)
            m.add(ellipsoid(T(HC - (0, -0.5, H * 0.55)), (W * 1.06, D * 0.97, H * 0.42)), skin_col, mat=SKIN, paint=sp, k=6)

        if alien:
            self.alien_face(m)
            return Part("head", m, 0.45, 16000, None, None, rigid="head")

        front = self.front
        ez = self.eye_z
        # eyes are separate googly balls in-engine; record them. A shallow socket so they sit in, not on.
        for sx in (1, -1):
            c = np.array([sx * ex, front - er * 0.45, ez])
            self.eyes.append((T(c), er, s["pupil"], (0.0, 1.0, 0.0)))
            if s["lids"] > 0:   # heavy upper lids
                lid = inter(cut(sphere(T(c), er + 0.7), sphere(T(c), er + 0.05)),
                            lambda p, z0=c[2] + er * (0.55 - s["lids"]): z0 - p[:, 2])
                m.add(lid, skin_col, mat=SKIN, paint=sp, k=0.6)
            # brows: thick dark bars
            a = np.radians(s["brow_angle"]) * sx
            b0 = c + np.array([sx * er * 1.05, 1.0, er + 2.6 - np.sin(a) * er * 0.6])
            b1 = c + np.array([-sx * er * 0.55, 2.2, er + 2.6 + np.sin(a) * er * 0.6])
            m.add(capsule(T(b0), T(b1), s["brow_r"], s["brow_r"] * 1.15), s["brow"], mat=MATTE, k=0.8)
        # nose
        nz = ez - er - 2.5
        if s["nose"] == "bulb":
            m.add(sphere((0, front + 2.2, nz), s["nose_r"]), skin_col, mat=SKIN, paint=skin_paint(skin_col), k=2.5)
            m.add(capsule((0, front - 0.5, ez - er * 0.4), (0, front + 1.2, nz + 1), 2.6), skin_col, mat=SKIN, k=2)
            for sx in (1, -1):
                m.sub(sphere((sx * 1.9, front + 2.6, nz - s["nose_r"] * 0.55), 1.0), k=0.6, col="#5a2a2a")
        else:   # long pointy
            m.add(capsule((0, front - 0.5, ez - er * 0.3), (0, front + 6.5, nz - 0.5), 2.6, 1.8), skin_col, mat=SKIN, k=2)
        # mouth: small lips with a dark line
        mz = nz - s["nose_r"] - 3.6
        mw = s["mouth_w"]
        fz = self.face_y(mz)
        m.add(capsule((-mw, fz - 0.3, mz + 0.9), (mw, fz - 0.3, mz + 0.9), 1.55), s["lips"], mat=SKIN, k=0.9)
        m.add(capsule((-mw * 0.85, fz - 0.5, mz - 1.0), (mw * 0.85, fz - 0.5, mz - 1.0), 1.7), s["lips"], mat=SKIN, k=0.9)
        if s.get("smile", 0) > 0:
            R = 7.0 / s["smile"]
            cz = mz + R
            arc = inter(torus((0, fz + 1.4, cz), R, 0.6, axis=1), below(cz - np.sqrt(max(R * R - (mw * 1.05) ** 2, 0.1))))
            m.sub(arc, k=0.4, col="#3a1416")
        else:
            m.sub(capsule((-mw * 1.05, fz + 1.4, mz), (mw * 1.05, fz + 1.4, mz), 0.55), k=0.4, col="#3a1416")
        # chin dimple / jaw
        m.add(sphere((0, self.face_y(mz - 6) - 3.0, mz - 6), 4.5), skin_col, mat=SKIN, k=4)
        # ears: C-shaped cups that stick out
        if s["ears"]:
            for sx in (1, -1):
                ec = HC + np.array([sx * (W + 1.2), -1.0, -1.5])
                ring = inter(torus(T(ec), 4.2, 1.7, axis=0), lambda p, x0=ec[0], sx=sx: (x0 - sx * 1.0 - p[:, 0]) * sx)
                m.add(ring, skin_col, mat=SKIN, k=1.0)
                m.add(ellipsoid(T(ec - (sx * 0.6, 0, 0)), (1.8, 3.6, 4.6)), skin_col, mat=SKIN, k=1.6)
        self.hair_and_hats(m)
        return Part("head", m, 0.42, 18000, None, None, rigid="head")

    def alien_face(self, m):
        s, HC, al = self.s, self.HC, self.s["alien"]
        W, D, H = s["head_w"], s["head_d"], s["head_h"]
        front = HC[1] + D * 1.08
        # googly eyes baked in (true forms only show up in photos)
        spots = {1: [(0, 6, 9.5)], 2: [(-7.5, 5, 7.0), (7.5, 5, 7.0)], 3: [(-8.5, 3, 6.2), (8.5, 3, 6.2), (0, 14, 6.8)]}[al["eyes"]]
        for (dx, dz, r) in spots:
            c = np.array([dx, front - r * 0.5, HC[2] + H * 0.12 + dz])
            m.add(sphere(T(c), r), "#fbfbf6", mat=GLOSS, k=0.8)
            m.add(sphere(T(c + (dx * 0.04, r * 0.86, -r * 0.08)), r * 0.32), "#101018", mat=GLOSS, k=0.3)
        # a wide toothy grin
        gz = HC[2] - H * 0.28
        grin = inter(torus((0, front - 4.5, gz + 5), 8.5, 1.9, axis=1), lambda p: (gz + 4.0) - p[:, 2])
        m.add(grin, "#2a0f2e", mat=GLOSS, k=0.6)
        for i in range(-3, 4):
            m.add(rbox((i * 2.2, front - 3.2, gz - 2.6 + abs(i) * 0.6), (0.9, 0.8, 1.0), 0.4), "#fbf3d2", mat=GLOSS, k=0.3)
        # antennae
        for sx in ([0] if al["eyes"] == 2 else [-1, 1]) if al.get("antennae", True) else []:
            a0 = HC + np.array([sx * 6, -2, H * 0.9])
            a1 = HC + np.array([sx * 11, -5, H * 1.55])
            m.add(capsule(T(a0), T(a1), 1.6, 0.9), al["skin"], mat=GLOSS, k=2.5, paint=alien_paint(al))
            m.add(sphere(T(a1), 2.8), al["bulb"], mat=GLOW, k=0.8)

    def hair_and_hats(self, m):
        s, HC = self.s, self.HC
        W, D, H = s["head_w"], s["head_d"], s["head_h"]
        hc = s["hair_col"]
        hair = s["hair"]
        rng = np.random.default_rng(abs(hash(s.get("name", "x"))) % (2 ** 32))
        top = HC[2] + H
        if hair == "afro":
            for _ in range(70):
                th = rng.uniform(0, 2 * np.pi)
                ph = rng.uniform(0.0, 1.25)
                r = rng.uniform(3.4, 4.6)
                p = HC + np.array([np.cos(th) * np.sin(ph) * (W + 1), np.sin(th) * np.sin(ph) * (D + 1) - 1.5,
                                   H * 0.62 + np.cos(ph) * 7])
                if p[1] > HC[1] + D * 0.55 and p[2] < top - 4:   # keep the forehead clear
                    continue
                m.add(sphere(T(p), r), hc, mat=MATTE, k=1.2, paint=cloth_paint(hc, 0.12, 2.5))
        elif hair == "buzz":
            cap = inter(ellipsoid(T(HC + (0, -0.6, H * 0.18)), (W + 0.9, D + 0.9, H + 0.9)), above(HC[2] + H * 0.38))
            cap = inter(cap, lambda p: p[:, 1] - (HC[1] + D * 0.55))
            m.add(cap, hc, mat=MATTE, k=0.6, paint=cloth_paint(hc, 0.15, 1.2))
        elif hair == "combover":
            m.add(ellipsoid(T(HC + (2, -3, H * 0.78)), (W * 0.95, D * 0.92, 4.5)), hc, mat=GLOSS, k=1.5)
            for i in range(5):
                m.add(capsule(T(HC + (-W * 0.8, -4 + i * 2.6, H * 0.84)), T(HC + (W * 0.7, -3 + i * 2.6, H * 0.9)), 1.2), hc, mat=GLOSS, k=1)
        elif hair == "slick":
            cap = inter(ellipsoid(T(HC + (0, -1.5, H * 0.05)), (W + 1.3, D + 1.2, H + 1.2)), above(HC[2] + H * 0.32))
            cap = inter(cap, lambda p: p[:, 1] - (HC[1] + D * 0.55))
            m.add(cap, hc, mat=GLOSS, k=0.8)
            m.add(ellipsoid(T(HC + (-3, D * 0.42, H * 0.82)), (10, 6, 3.6)), hc, mat=GLOSS, k=2)   # the swoop
            m.sub(capsule(T(HC + (5, -D, top + 2)), T(HC + (5, D * 0.5, top + 1)), 0.6), k=0.3, col="#141414")
        elif hair == "bob":
            vol = inter(ellipsoid(T(HC + (0, -1.8, H * 0.12)), (W + 3.2, D + 2.8, H + 2.6)), above(HC[2] - H * 0.45))
            vol = cut(vol, ahead(HC[1] + D * 0.4))     # open the face
            vol = cut(vol, lambda p: np.maximum(ahead(HC[1] + D * 0.1)(p), below(HC[2] + H * 0.55)(p)))
            m.add(vol, hc, mat=GLOSS, k=1.2)
            m.add(ellipsoid(T(HC + (0, D * 0.55, H * 0.62)), (W * 0.95, 5, 6)), hc, mat=GLOSS, k=2)   # fringe
        elif hair == "bun":
            cap = inter(ellipsoid(T(HC + (0, -0.6, H * 0.18)), (W + 1.0, D + 1.0, H + 1.0)), above(HC[2] + H * 0.32))
            cap = inter(cap, lambda p: p[:, 1] - (HC[1] + D * 0.5))
            m.add(cap, hc, mat=MATTE, k=0.6)
            m.add(sphere(T(HC + (0, -D * 0.7, H * 0.95)), 6.5), hc, mat=MATTE, k=1.5)
        # facial hair
        fc = s["facial_col"]
        front, ez, er = self.front, self.eye_z, s["eye_r"]
        nz = ez - er - 2.5
        if s["facial"] == "stache":
            for sx in (1, -1):
                m.add(capsule((sx * 0.5, front + 2.6, nz - s["nose_r"] * 0.85), (sx * 9.0, front - 0.6, nz - s["nose_r"] - 2.6), 3.3, 2.0), fc, mat=MATTE, k=1.4, paint=cloth_paint(fc, 0.15, 1.5))
        elif s["facial"] == "beard":
            b = inter(ellipsoid(T(HC + (0, 1.5, -H * 0.45)), (W * 1.08, D * 1.02, H * 0.62)), below(nz - 3.5))
            b = inter(b, ahead(HC[1]))
            m.add(b, fc, mat=MATTE, k=1.5, paint=cloth_paint(fc, 0.15, 1.5))
        # hats
        hat, hcol = s["hat"], s["hat_col"]
        if hat == "hardhat":
            hz = HC[2] + H * 0.66
            dome = inter(ellipsoid((HC[0], HC[1] - 0.5, hz), (W + 2.6, D + 2.6, H * 0.62)), above(hz))
            m.add(dome, hcol, mat=GLOSS, k=1.2)
            m.add(ellipsoid((HC[0], HC[1] + 2.0, hz + 0.5), (W + 5.5, D + 7.5, 1.5)), hcol, mat=GLOSS, k=1.5)   # brim, longer in front
            m.add(inter(ellipsoid((HC[0], HC[1] - 0.5, hz), (W + 3.4, D + 3.4, H * 0.66)), rbox((HC[0], HC[1], hz + H * 0.6), (2.0, D + 6, H * 0.6))), hcol, mat=GLOSS, k=0.8)
        elif hat == "cap":
            hz = HC[2] + H * 0.46
            dome = inter(ellipsoid((HC[0], HC[1] - 0.8, hz - 3), (W + 2.0, D + 2.0, H * 0.82)), above(hz))
            m.add(dome, hcol, mat=CLOTH, k=1.0, paint=cloth_paint(hcol))
            m.add(ellipsoid((HC[0], HC[1] + D + 5.0, hz + 0.6), (W * 0.82, 8.5, 1.4)), hcol, mat=CLOTH, k=1.5)   # bill
            m.add(sphere((HC[0], HC[1] - 1, hz - 3 + H * 0.82 + 0.6), 1.5), hcol, mat=CLOTH, k=0.6)
        elif hat == "hairnet":
            nz = HC[2] + H * 0.5
            net = inter(ellipsoid((HC[0], HC[1] - 1.5, nz - 1), (W + 4.0, D + 4.0, H * 0.78)), above(nz))
            m.add(net, hcol, mat=MATTE, k=2.0, paint=lambda p, b: b * (0.84 + 0.16 * ((np.sin(p[:, 0] * 1.3 + p[:, 2] * 0.7) * np.sin(p[:, 1] * 1.3 - p[:, 2] * 0.7)) > 0)[:, None]))
            m.add(torus((HC[0], HC[1] - 1.2, nz + 0.4), W + 2.2, 1.3), hcol, mat=MATTE, k=0.8)
        # glasses: wire rings around the eyeballs
        if s["glasses"]:
            for sx in (1, -1):
                c = np.array([sx * (er + 0.9), front - er * 0.45 + er * 0.86, ez])
                m.add(torus(T(c), er + 1.2, 0.55, axis=1), s["glasses"], mat=GLOSS, k=0.2)
                m.add(capsule(T(c + (sx * (er + 1.3), 0, 0)), (sx * (W + 0.5), c[1] - 8, ez + 0.5), 0.5), s["glasses"], mat=GLOSS, k=0.2)
            m.add(capsule((1.6, front + er * 0.45, ez + 1), (-1.6, front + er * 0.45, ez + 1), 0.55), s["glasses"], mat=GLOSS, k=0.2)

    # ------------------------------------------------------------------ neck
    def neck(self):
        J, s = self.J, self.s
        skin_col = s["alien"]["skin"] if s["alien"] else s["skin"]
        m = Model("neck")
        m.add(capsule(T(J["spine_05"] + (0, 0, -2)), T(J["head"] + (0, 1, 8)), 7.2, 7.8), skin_col,
              mat=GLOSS if s["alien"] else SKIN, paint=alien_paint(s["alien"]) if s["alien"] else skin_paint(skin_col))
        segs = [("spine_05", J["spine_05"], J["neck_01"], 9), ("neck_01", J["neck_01"], J["neck_02"], 8),
                ("neck_02", J["neck_02"], J["head"], 8), ("head", J["head"], J["head"] + (0, 0, 20), 9)]
        return Part("neck", m, 0.6, 2500, None, segs)

    # ------------------------------------------------------------------ torso
    def torso(self):
        J, s = self.J, self.s
        m = Model("torso")
        top, col = s["top"], s["top_col"]
        b = s["belly"]
        cp = cloth_paint(col)
        hem = J["pelvis"][2] + 3.0
        lo = s["top_lo"] or s["bottoms_col"]
        def two_tone(p, base, hem=hem, top_c=hexcol(col), lo_c=hexcol(lo)):
            t = np.clip((p[:, 2] - hem) / 1.0 + 0.5, 0, 1)[:, None]
            return (lo_c * (1 - t) + top_c * t) * (0.94 + 0.12 * fbm(p, 6, 2)[:, None])
        sh = J["upperarm_l"]
        # chest, belly, hips: a small, slightly pear-shaped body
        m.add(ellipsoid(T(J["spine_04"] + (0, 0.5, 2)), (abs(sh[0]) - 1.5, 10.5, 12)), col, mat=CLOTH, paint=two_tone, k=5)
        m.add(ellipsoid(T(J["spine_02"] + (0, 2.5 * b, -1)), (13.5 * b ** 0.4, 10.0 * b, 11.5)), col, mat=CLOTH, paint=two_tone, k=7)
        m.add(ellipsoid(T(J["pelvis"] + (0, 0.5, 0)), (13.0, 9.5, 9.0)), lo, mat=CLOTH, paint=two_tone, k=6)
        for sd in ("l", "r"):
            m.add(sphere(T(J["upperarm_" + sd] + (0, 0, -1)), 5.6), col if s["sleeves"] != "none" else (s["alien"]["skin"] if s["alien"] else s["skin"]),
                  mat=CLOTH if s["sleeves"] != "none" else SKIN, k=4)
        # hem lip where the top meets the bottoms
        if top in ("tee", "tank", "polo", "jacket"):
            m.add(inter(torus(T((0, J["pelvis"][1] + 0.5 + 1.5 * b, hem)), 12.2 * b ** 0.4, 1.3), lambda p: np.abs(p[:, 1] - 0) - 40), col, mat=CLOTH, k=1.5, paint=cp)
        # collar / neckline
        nk = J["spine_05"] + (0, 0, 1.5)
        if top in ("tee", "polo"):
            m.sub(ellipsoid(T(nk + (0, 5.5, 0.5)), (5.5, 4.0, 3.2)), k=1.5, col=s["skin"])     # a plain crew neckline
        if top == "tank":
            m.sub(ellipsoid(T(nk + (0, 6, -2)), (6.5, 6, 6)), k=2, col=s["skin"])
        if top == "jacket":
            # shirt V, lapels, buttons
            # a white shirt V on the chest (a thin shell just proud of the jacket) with raised lapels along its edges
            zb = J["spine_03"][2] - 1.0
            chest = ellipsoid(T(J["spine_04"] + (0, 1.2, 2)), (abs(sh[0]) - 0.6, 11.3, 12.6))
            wedge = lambda p, zb=zb: np.abs(p[:, 0]) - (p[:, 2] - zb) * 0.42
            v = inter(inter(chest, wedge), lambda p: J["spine_04"][1] + 4.0 - p[:, 1])
            m.add(v, s["collar"] or "#f4f1ea", mat=CLOTH, k=0.6)
            top_z = J["spine_05"][2] + 0.5
            for sx in (1, -1):
                a = np.array([sx * (top_z - zb) * 0.42, J["spine_04"][1] + 9.5, top_z])
                bpt = np.array([0, J["spine_03"][1] + 11.0 * b ** 0.5, zb])
                m.add(capsule(T(a + (sx * 1.2, 0, 0)), T(bpt + (sx * 1.0, 0, 1.0)), 1.5, 1.1), col, mat=CLOTH, k=0.7, paint=cp)
            for i in range(2):
                m.add(sphere(T(J["spine_02"] + (0, 2.5 * b + 10.0 * b, 3 - i * 6)), 0.9), "#1a1a22", mat=GLOSS, k=0.3)
        if s["tie"]:
            m.add(capsule(T(J["spine_05"] + (0, 10.5, -3)), T(J["spine_02"] + (0, 2.5 * b + 10.5 * b, -4)), 1.6, 2.6), s["tie"], mat=GLOSS, k=0.6)
            m.add(sphere(T(J["spine_05"] + (0, 11, -2.5)), 2.0), s["tie"], mat=GLOSS, k=0.5)
        if top == "coveralls":
            m.add(capsule(T(J["spine_05"] + (0, 10.8, -2)), T(J["pelvis"] + (0, 10.5 * b ** 0.5, 6)), 0.7), "#2c3e55", mat=GLOSS, k=0.4)   # zip
            for sx in (1, -1):
                m.add(rbox(T(J["spine_04"] + (sx * 6.5, 10.5, 1)), (3.0, 0.9, 3.0), 0.6), col, mat=CLOTH, k=0.6, paint=cp)   # chest pockets
            m.add(torus(T(nk), 7.8, 1.6), col, mat=CLOTH, k=1.2, paint=cp)
        if s["patch"]:
            m.add(rbox(T(J["spine_04"] + (-6.5, 11.2, 2.2)), (3.4, 0.6, 1.6), 0.5), s["patch"], mat=CLOTH, k=0.4)
        if s["apron"]:
            # a thin cloth layer hugging the belly and hips (offset of the same torso shapes)
            e1 = ellipsoid(T(J["spine_04"] + (0, 0.5, 2)), (abs(sh[0]) - 1.5, 10.5, 12))
            e2 = ellipsoid(T(J["spine_02"] + (0, 2.5 * b, -1)), (13.5 * b ** 0.4, 10.0 * b, 11.5))
            e3 = ellipsoid(T(J["pelvis"] + (0, 0.5, 0)), (13.0, 9.5, 9.0))
            body = lambda p: np.minimum(np.minimum(e1(p), e2(p)), e3(p))
            layer = lambda p: np.abs(body(p) - 0.9) - 0.5
            ap = inter(inter(layer, ahead(J["spine_02"][1] + 2.0)), rbox(T(J["spine_02"] + (0, 10, -7)), (9.5, 20, 14), 3))
            m.add(ap, s["apron"], mat=CLOTH, k=0.8, paint=cloth_paint(s["apron"], 0.05))
            m.add(inter(torus(T(J["spine_05"] + (0, 1.5, 1.5)), 8.0, 0.7), above(J["spine_05"][2] + 0.5)), s["apron"], mat=CLOTH, k=0.5)   # neck strap
        if s["pearls"]:
            for i in range(9):
                a = np.radians(-80 + i * 20)
                m.add(sphere(T(nk + (np.sin(a) * 8.2, np.cos(a) * 6.5 + 1.0, -2 - np.cos(a) * 3.0)), 1.15), "#fbf6ec", mat=GLOSS, k=0.2)
        segs = [("pelvis", J["pelvis"] + (0, 0, -8), J["spine_01"], 14), ("spine_01", J["spine_01"], J["spine_02"], 14),
                ("spine_02", J["spine_02"], J["spine_03"], 14), ("spine_03", J["spine_03"], J["spine_04"], 14),
                ("spine_04", J["spine_04"], J["spine_05"], 14), ("spine_05", J["spine_05"], J["neck_01"], 12)]
        for sd in ("l", "r"):
            segs += [("clavicle_" + sd, J["clavicle_" + sd], J["upperarm_" + sd], 7),
                     ("upperarm_" + sd, J["upperarm_" + sd], J["lowerarm_" + sd], 5),
                     ("thigh_" + sd, J["thigh_" + sd], J["calf_" + sd], 8)]
        return Part("torso", m, 0.7, 11000, None, segs)

    # ------------------------------------------------------------------ arms (sleeves or skin), hands
    def arm(self, sd):
        J, s = self.J, self.s
        m = Model("arm_" + sd)
        skin_col = s["alien"]["skin"] if s["alien"] else s["skin"]
        smat = GLOSS if s["alien"] else SKIN
        sp = alien_paint(s["alien"]) if s["alien"] else skin_paint(skin_col)
        sc = s["sleeve_col"] or s["top_col"]
        ua, la, h = J["upperarm_" + sd], J["lowerarm_" + sd], J["hand_" + sd]
        # skinny noodle arm underneath
        m.add(capsule(T(ua), T(la), 4.3, 3.9), skin_col, mat=smat, paint=sp)
        m.add(capsule(T(la), T(lerp(la, h, 0.95)), 3.8, 3.1), skin_col, mat=smat, paint=sp, k=1.5)
        if s["sleeves"] in ("short", "long"):
            end = lerp(ua, la, 0.55) if s["sleeves"] == "short" else lerp(la, h, 0.86)
            m.add(capsule(T(ua), T(end), 5.6, 5.0 if s["sleeves"] == "short" else 4.6), sc, mat=CLOTH, k=1.5, paint=cloth_paint(sc))
            d = (end - ua) / np.linalg.norm(end - ua)
            cuff = inter(sphere(T(end), 5.9 if s["sleeves"] == "short" else 5.2),
                         lambda p, e=end, d=d: np.abs((p - e) @ d) - 1.4)
            m.add(cuff, sc, mat=CLOTH, k=0.8, paint=cloth_paint(sc))
        segs = [("clavicle_" + sd, J["clavicle_" + sd], ua, 6), ("upperarm_" + sd, ua, la, 4.5),
                ("lowerarm_" + sd, la, h, 4.0), ("hand_" + sd, h, J["middle_01_" + sd], 4.0)]
        return Part("arm_" + sd, m, 0.55, 3500, None, segs)

    def hand(self, sd):
        J, s = self.J, self.s
        m = Model("hand_" + sd)
        al = s["alien"]
        col = s["gloves"] or (al["skin"] if al else s["skin"])
        mat = GLOSS if (al and not s["gloves"]) else (CLOTH if s["gloves"] else SKIN)
        sp = alien_paint(al) if (al and not s["gloves"]) else skin_paint(col)
        h = J["hand_" + sd]
        knuckles = [J[f + "_01_" + sd] for f in ("index", "middle", "ring", "pinky")]
        palm_c = lerp(h, np.mean(knuckles[:3], 0), 0.55)
        # a big mitten palm
        m.add(sphere(T(lerp(h, palm_c, 0.4)), 3.6), col, mat=mat, paint=sp)
        m.add(sphere(T(palm_c), 4.2), col, mat=mat, paint=sp, k=3)
        for kn in knuckles[:3]:
            m.add(sphere(T(kn), 2.9), col, mat=mat, paint=sp, k=2.5)
        segs = [("hand_" + sd, h, palm_c, 5), ("lowerarm_" + sd, J["lowerarm_" + sd], h, 3.5)]
        fingers = ("index", "middle", "ring") if not al else ("index", "ring")      # cartoon four fingers (aliens: three)
        for f in fingers:
            a, b, c = J[f + "_01_" + sd], J[f + "_02_" + sd], J[f + "_03_" + sd]
            tip = c + (c - b) * 0.95
            r = 2.05 if not al else 1.7
            m.add(capsule(T(a), T(b), r, r * 0.97), col, mat=mat, paint=sp, k=1.0)
            m.add(capsule(T(b), T(c), r * 0.97, r * 0.94), col, mat=mat, paint=sp, k=0.8)
            m.add(capsule(T(c), T(tip), r * 0.94, r * 0.9), col, mat=mat, paint=sp, k=0.8)
            segs += [(f + "_01_" + sd, a, b, 2.2), (f + "_02_" + sd, b, c, 2.0), (f + "_03_" + sd, c, tip, 2.0)]
        t1, t2, t3 = J["thumb_01_" + sd], J["thumb_02_" + sd], J["thumb_03_" + sd]
        ttip = t3 + (t3 - t2) * 0.9
        m.add(capsule(T(t1), T(t2), 2.5, 2.3), col, mat=mat, paint=sp, k=1.5)
        m.add(capsule(T(t2), T(t3), 2.3, 2.15), col, mat=mat, paint=sp, k=0.8)
        m.add(capsule(T(t3), T(ttip), 2.15, 2.0), col, mat=mat, paint=sp, k=0.8)
        segs += [("thumb_01_" + sd, t1, t2, 2.4), ("thumb_02_" + sd, t2, t3, 2.2), ("thumb_03_" + sd, t3, ttip, 2.2)]
        if s["gloves"]:
            wr = J["hand_" + sd] - (J["hand_" + sd] - J["lowerarm_" + sd]) * 0.12
            m.add(sphere(T(wr), 4.4), col, mat=mat, k=2)   # glove cuff
        return Part("hand_" + sd, m, 0.32, 3200, None, segs)

    # ------------------------------------------------------------------ legs, shoes
    def leg(self, sd):
        J, s = self.J, self.s
        m = Model("leg_" + sd)
        col = s["bottoms_col"]
        cp = cloth_paint(col, 0.08, 5)
        th, ca, ft = J["thigh_" + sd], J["calf_" + sd], J["foot_" + sd]
        sx = 1 if sd == "l" else -1
        if s["bottoms"] == "skirt":
            al = s["alien"]
            skin_col = al["skin"] if al else s["skin"]
            lm, lp = (GLOSS, alien_paint(al)) if al else (SKIN, skin_paint(skin_col))
            m.add(capsule(T(th), T(ca), 5.4, 4.6), skin_col, mat=lm, paint=lp)
            m.add(capsule(T(ca), T(ft + (0, 0, 2)), 4.4, 3.6), skin_col, mat=lm, paint=lp, k=1.5)
        else:
            m.add(capsule(T(th + (0, 0, 2)), T(ca), 7.0, 6.0), col, mat=CLOTH, paint=cp)
            m.add(capsule(T(ca), T(ft + (0, 0, 3)), 5.9, 5.4), col, mat=CLOTH, paint=cp, k=1.6)
            cuff = inter(sphere(T(ft + (0, 0, 3.2)), 6.2), lambda p, z0=ft[2] + 3.2: np.abs(p[:, 2] - z0) - 1.5)
            m.add(cuff, col, mat=CLOTH, k=0.8, paint=cp)
            if s["pockets"]:   # cargo pockets on the outside of the thigh
                pc = lerp(th, ca, 0.5) + np.array([sx * 6.2, 0.5, 0])
                m.add(rbox(T(pc), (1.4, 4.2, 4.8), 1.0), col, mat=CLOTH, k=0.8, paint=cloth_paint(col, 0.1, 5, 4))
                m.add(rbox(T(pc + (sx * 0.4, 0, 4.4)), (1.6, 4.4, 1.0), 0.5), col, mat=CLOTH, k=0.4, paint=cloth_paint(col, 0.1, 5, 5))
        segs = [("pelvis", J["pelvis"], th, 9), ("thigh_" + sd, th, ca, 6.5), ("calf_" + sd, ca, ft, 5.5), ("foot_" + sd, ft, J["ball_" + sd], 5)]
        return Part("leg_" + sd, m, 0.6, 4000, None, segs)

    def skirt(self):
        J, s = self.J, self.s
        m = Model("skirt")
        col = s["bottoms_col"]
        knee = (J["calf_l"][2] + J["calf_r"][2]) / 2 + 6
        top = J["pelvis"] + (0, 0.5, 4)
        bell = capsule(T(top), (0, top[1] + 1.5, knee - 6), 12.5, 15.5)
        m.add(inter(bell, above(knee)), col, mat=CLOTH, paint=cloth_paint(col, 0.08, 5))
        hem = inter(cut(capsule(T(top), (0, top[1] + 1.5, knee - 6), 13.2, 16.2), capsule(T(top), (0, top[1] + 1.5, knee - 6), 12.0, 15.0)),
                    lambda p: np.abs(p[:, 2] - (knee + 1.2)) - 1.2)
        m.add(hem, col, mat=CLOTH, k=0.6, paint=cloth_paint(col, 0.1, 5, 2))
        segs = [("pelvis", J["pelvis"] + (0, 0, -10), J["pelvis"] + (0, 0, 6), 9),
                ("thigh_l", J["thigh_l"], J["calf_l"], 16), ("thigh_r", J["thigh_r"], J["calf_r"], 16)]
        return Part("skirt", m, 0.6, 5000, None, segs)

    def shoe(self, sd):
        J, s = self.J, self.s
        m = Model("shoe_" + sd)
        ft, ba = J["foot_" + sd], J["ball_" + sd]
        toe = ba + np.array([0, 7.5, 0])
        heel = ft + np.array([0, -5, -4])
        col = s["shoes_col"]
        al = s["alien"]
        if al and al.get("feet") == "blob":
            m.add(ellipsoid(T(lerp(heel, toe, 0.5) + (0, 0, 1)), (6.5, 12, 4.5)), al["skin"], mat=GLOSS, paint=alien_paint(al))
        else:
            m.add(ellipsoid(T(lerp(heel, toe, 0.5) + (0, 0, 2.2)), (6.4, 12.5, 5.4)), col, mat=GLOSS)
            m.add(capsule(T(ft + (0, -1, 2)), T(ft + (0, -1, 6)), 5.2), col, mat=GLOSS, k=2)
            sole = inter(ellipsoid(T(lerp(heel, toe, 0.5) + (0, 0, 1.6)), (6.9, 13.0, 5.4)), below(1.6))
            m.add(sole, "#efe6d8" if col != "#efe6d8" else "#3a3a3a", mat=MATTE, k=0.8)  # sole
            for i in range(3):   # laces
                m.add(capsule(T(lerp(ft, ba, 0.25 + i * 0.22) + (-2.2, 2, 5.2 - i * 0.9)), T(lerp(ft, ba, 0.25 + i * 0.22) + (2.2, 2, 5.2 - i * 0.9)), 0.55), "#f2ede2", mat=MATTE, k=0.3)
        segs = [("foot_" + sd, ft, ba, 6), ("ball_" + sd, ba, toe, 5)]
        return Part("shoe_" + sd, m, 0.5, 2400, None, segs)

    def build(self):
        parts = [self.head(), self.neck(), self.torso()]
        if self.s["bottoms"] == "skirt":
            parts.append(self.skirt())
        for sd in ("l", "r"):
            parts += [self.arm(sd), self.hand(sd), self.leg(sd), self.shoe(sd)]
        return parts


def alien_paint(al):
    a, b = hexcol(al["skin"]), hexcol(al["belly"])

    def paint(p, base):
        t = np.clip((p[:, 2] - 30) / 140, 0, 1)[:, None]
        n = noise(p, 7, 5)[:, None]
        spots = (noise(p, 3.2, 9) > 0.72)[:, None] * 0.18
        return (b * (1 - t) + a * t) * (0.86 + 0.26 * n) * (1 - spots)
    return paint


# ------------------------------------------------------------------------------------------------ the cast
CAST = {
    # Mr. Plimpton: stout floor supervisor. Navy suit, red tie, white hard hat, round glasses, a comb-over.
    "Plimpton": dict(shape="stout", skin="#f0bfa0", head="block", head_w=15.5, head_d=14.0, head_h=22.0, eye_r=5.6,
                     brow="#5a3a28", brow_angle=-8, hair="combover", hair_col="#5a3a28", hat="hardhat", hat_col="#f7f7f2",
                     glasses="#2a2a30", top="jacket", top_col="#2e3a66", collar="#f4f1ea", tie="#d8323c", belly=1.35, smile=0.9,
                     sleeves="long", bottoms="pants", bottoms_col="#26304f", shoes_col="#1c1c22", lips="#c46d74"),
    # Gus: the other janitor. Blue-grey coveralls, red cap, big mustache, yellow rubber gloves.
    "Gus": dict(shape="stout", skin="#d9a27c", head="bean", head_w=15.0, head_d=13.5, head_h=24.0, eye_r=6.2, lids=0.12,
                brow="#3b2618", brow_angle=6, hair=None, hair_col="#3b2618", facial="stache", facial_col="#3a2416",
                hat="cap", hat_col="#d64545", top="coveralls", top_col="#4f6d8f", top_lo="#4f6d8f", belly=1.3,
                sleeves="long", bottoms="pants", bottoms_col="#4f6d8f", shoes_col="#3a2a20", gloves="#f2c94c",
                patch="#f4f1ea", nose_r=5.6, smile=0.6),
    # line workers: hairnets, aprons
    "WorkerA": dict(shape="std", skin="#8d5a3b", head="bean", head_w=14.5, head_d=13.0, head_h=26.0, eye_r=6.4,
                    brow="#1e1410", hair=None, hair_col="#1e1410", hat="hairnet", hat_col="#cfe3ff",
                    top="tee", top_col="#6fc7b0", sleeves="short", apron="#f4f1ea", bottoms="pants", pockets=True,
                    bottoms_col="#5b6b7a", shoes_col="#f2c94c", gloves="#4a90d9", lips="#7a3d3a", smile=0.4),
    "WorkerB": dict(shape="std", skin="#c68b5e", head="round", head_w=15.0, head_d=13.8, head_h=23.0, eye_r=6.0,
                    brow="#2b1d16", brow_angle=-5, hair=None, hair_col="#2b1d16", hat="hairnet", hat_col="#ffd1dc",
                    top="tee", top_col="#e8925a", sleeves="short", apron="#f4f1ea", bottoms="pants", pockets=True,
                    bottoms_col="#3d4752", shoes_col="#2b2b35", gloves="#e8e8e8", lips="#9a4f4a"),
    # the executives on the tour
    "ExecA": dict(shape="tall", skin="#f0c7a5", head="bean", head_w=14.0, head_d=13.0, head_h=28.0, eye_r=5.8,
                  lids=0.16, brow="#1e1e24", brow_angle=-12, hair="slick", hair_col="#1e1e24", nose="pointy",
                  top="jacket", top_col="#5d6170", collar="#f4f1ea", tie="#2f8f6b", sleeves="long",
                  bottoms="pants", bottoms_col="#4c505e", shoes_col="#1c1c22", mouth_w=3.4, smile=1.3),
    "ExecB": dict(shape="std", skin="#d9a07a", head="bean", head_w=14.5, head_d=13.2, head_h=25.0, eye_r=6.0, brow="#4a2c20", brow_angle=-6, hair="bob", hair_col="#4a2c20", top="jacket",
                  top_col="#8e2b4a", collar="#f7e6ea", pearls=True, sleeves="long", bottoms="skirt",
                  bottoms_col="#8e2b4a", shoes_col="#1c1c22", lips="#b0304a", smile=1.0),
}
ALIENS = {
    "Plimpton_Alien": ("Plimpton", dict(skin="#7bd66f", belly="#8a5bd6", bulb="#ff5fd2", eyes=3)),
    "WorkerA_Alien": ("WorkerA", dict(skin="#58c4e0", belly="#3a5bd6", bulb="#ffe14d", eyes=1, feet="blob")),
    "WorkerB_Alien": ("WorkerB", dict(skin="#ff8ad8", belly="#b03a8a", bulb="#7cff6b", eyes=2)),
    "ExecA_Alien": ("ExecA", dict(skin="#ff9a3d", belly="#c2452b", bulb="#5fd3ff", eyes=2)),
    "ExecB_Alien": ("ExecB", dict(skin="#b58cff", belly="#5b3ab0", bulb="#ffe14d", eyes=1)),
}


def make(name):
    if name in CAST:
        spec = dict(CAST[name], name=name)
    else:
        base, al = ALIENS[name]
        spec = dict(CAST[base], name=name, alien=al, hat=None, hair=None, facial=None, glasses=None, gloves=None)
        spec["head_w"] *= 1.05
        spec["head_h"] = max(spec["head_h"], 25.0)
    p = Person(spec)
    print(name)
    asm = assemble(p.build())
    eyes = [] if spec.get("alien") else p.eyes
    tris = write_nsm(os.path.join(RIG, name + ".nsm"), asm, spec["shape"], eyes)
    print("  total %d tris, %d verts" % (tris, len(asm[0])))


if __name__ == "__main__":
    for n in (sys.argv[1:] or list(CAST) + list(ALIENS)):
        make(n)
