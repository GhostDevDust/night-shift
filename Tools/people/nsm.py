"""Writes a finished person as Art/rig/<Name>.nsm, the skinned-mesh file the game loads (UNSSkin::Load).

Layout: "NSM1", the bone names, then one section per material (positions, normals, sRGB colour + ambient occlusion in
alpha, uv, 4 bone indices, 4 weights, triangle indices), then an "EXT2" block that carries everything else the game
needs to know about this body: its proportions, its scale, how the arms and legs are held, and where the eyes go.
"""
import os
import struct

import numpy as np

from skel import FACTORS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RIG = os.path.join(ROOT, "Art", "rig")


def _lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def write(person, path=None):
    b = person.bp["build"]
    path = path or os.path.join(RIG, person.name + ".nsm")
    parts = person.parts
    bone_list = sorted(set(n for m in parts for n in m.bones.ravel().tolist()))
    lut = {n: i for i, n in enumerate(bone_list)}
    scale = float(b.get("height_cm", person.height)) / max(person.height, 1.0)
    tris = 0
    sections = []
    for m in parts:
        # a part whose every vertex rides one bone (the head) is flagged: the game draws it as its own mesh on that
        # bone instead of skinning it every frame
        rigid = bool(np.all(m.w[:, 0] > 0.999) and len(set(m.bones[:, 0].tolist())) == 1)
        bidx = np.vectorize(lut.get)(m.bones).astype(np.uint8)
        srgb = (np.clip(m.c, 0, 1) * 255 + 0.5).astype(np.uint8)
        ao = (np.clip(m.ao, 0, 1) * 255 + 0.5).astype(np.uint8)
        col = np.concatenate([srgb, ao[:, None]], 1)
        fm = m.mat[m.f[:, 0]]
        tris += len(m.f)
        for mt in sorted(set(fm.tolist())):
            fs = m.f[fm == mt]
            used = np.unique(fs)
            remap = -np.ones(len(m.v), np.int64)
            remap[used] = np.arange(len(used))
            sections.append((int(mt) | (0x100 if rigid else 0), m.v[used], m.n[used], col[used], bidx[used], m.w[used],
                             remap[fs].astype(np.uint32).reshape(-1)))
    with open(path, "wb") as fh:
        fh.write(b"NSM1")
        fh.write(struct.pack("<i", len(bone_list)))
        for n in bone_list:
            e = n.encode()
            fh.write(struct.pack("<i", len(e)) + e)
        fh.write(struct.pack("<i", len(sections)))
        for (mt, v, n, c, bi, w, idx) in sections:
            fh.write(struct.pack("<iii", mt, len(v), len(idx)))
            fh.write(v.astype(np.float32).tobytes())
            fh.write(n.astype(np.float32).tobytes())
            fh.write(c.tobytes())
            fh.write(np.zeros((len(v), 2), np.float32).tobytes())
            fh.write(bi.tobytes())
            fh.write(w.astype(np.float32).tobytes())
            fh.write(idx.tobytes())
        fh.write(b"EXT2")
        e = person.bp.get("name", "person").encode()
        fh.write(struct.pack("<i", len(e)) + e)
        fh.write(struct.pack("<8f", *[float(person.sk.shape[k]) for k in FACTORS]))
        fh.write(struct.pack("<5f", scale, float(b.get("arm_spread", 0.0)), float(person.height),
                             float(person.sk.bind_arm_raise), float(b.get("leg_spread", 0.0))))
        fh.write(struct.pack("<i", len(person.eyes)))
        for ey in person.eyes:
            lc = _lin(ey["lid_col"])
            fh.write(struct.pack("<12f", *ey["pos"], ey["r"], ey["pupil"], *ey["dir"], ey.get("lid", -1.0), *lc))
    return path, tris, scale
