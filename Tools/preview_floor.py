"""Builds the arena and upstairs meshes (floor_meshes.py) into Art/meshes/*.glb like gen_meshes.py does, and renders a
look at each into Saved/floor-previews/<name>.png with the offline renderer the people sheets use (Tools/people/
render.py): two views side by side, the front three-quarter (from +X and the right, +Y) and the back three-quarter,
drawn the way Unreal shows them (not mirrored), with the material's crisp patches (UV0, the target marks) and hazard
stripes approximated per vertex. Flat messes are seen from higher up. The console line gives tris and the bounds.

  python Tools/preview_floor.py                  all of them
  python Tools/preview_floor.py SM_PenGate ...   just those
  python Tools/preview_floor.py --no-glb ...     previews only
  python Tools/preview_floor.py --hound          also the specimen put together from its parts (_hound.png)
"""
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "people"))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "Art", "meshes")
PREV = os.path.join(ROOT, "Saved", "floor-previews")
CACHE = os.path.join(PREV, "_cache")
HOUND = ["SM_SpecBody", "SM_SpecHead", "SM_SpecJaw", "SM_SpecLeg", "SM_SpecTail"]
SPOT = np.array([0.16, 0.15, 0.15])       # the material's SpotColor (linear 0.022, 0.018, 0.018), sRGB
STRIPE = np.array([0.14, 0.14, 0.17])     # its hazard Ink


def as_render(m):
    """Unreal is left-handed: flip Y so the picture isn't mirrored (obj keeps the real coords for the stripes)."""
    uv = m.uv if m.uv is not None else np.zeros((len(m.v), 2))
    return dict(v=m.v * np.array([1, -1, 1]), n=m.n * np.array([1, -1, 1]), c=m.c, ao=m.ao, mat=m.mat, f=m.f, uv=uv,
                obj=m.v)


def shot(meshes, yaw, pitch, size, cen, span, floor=True, floor_z=0.0):
    """One view, then the material's per-pixel extras drawn over it: the crisp patches (UV0.x > 0.6 where UV0.y) and
    the hazard slot's stripes (object space, as M_VC draws them)."""
    import render
    img = render.render(meshes, yaw=yaw, pitch=pitch, size=(size, size), center=tuple(cen), span=span, ss=1,
                        floor=floor, floor_z=floor_z)
    V = render.view_matrix(yaw, pitch)
    sc = size / span
    A = np.zeros((size, size, 3))
    B = np.zeros((size, size, 3))
    for buf, key in ((A, "a"), (B, "obj")):
        zb = np.full((size, size), 1e9)
        for m in meshes:
            v = m["v"] - np.asarray(cen)
            px = (v @ V[0]) * sc + size / 2
            py = -(v @ V[1]) * sc + size / 2
            pz = -(v @ V[2])
            col = np.stack([m["uv"][:, 0], m["uv"][:, 1], (m["mat"] == 3).astype(float)], -1) if key == "a" else m["obj"]
            render._raster(px.astype(np.float64), py.astype(np.float64), pz.astype(np.float64),
                           m["f"].astype(np.int64), col.astype(np.float64), size, size, zb, buf)
    spot = (A[:, :, 1] > 0.5) & (A[:, :, 0] > 0.6)
    img[spot] = SPOT
    s = (np.arctan2(B[:, :, 1], B[:, :, 0]) * np.hypot(B[:, :, 0], B[:, :, 1]) + B[:, :, 2]) / 22.0
    dark = (A[:, :, 2] > 0.5) & (np.abs(np.mod(s, 1.0) - 0.5) * 2 > 0.5)
    img[dark] = img[dark] * 0.25 + STRIPE * 0.75
    return img


def views(meshes, size=520, flat_=False, floor=True):
    allv = np.concatenate([d["v"] for d in meshes])
    lo, hi = allv.min(0), allv.max(0)
    cen = (lo + hi) / 2
    ext = hi - lo
    imgs = []
    shots = ((125, 50), (125, 78)) if flat_ else ((125, 16), (-55, 22))
    for yaw, pitch in shots:
        span = float(max(ext[2] * (0.4 if flat_ else 1.0), ext[0] * 0.9, ext[1] * 0.9)) * 1.25 + 2
        imgs.append(shot(meshes, yaw, pitch, size, cen, span, floor, float(lo[2])))
    return np.concatenate(imgs, 1)


def _one(args):
    name, glb = args
    from floor_meshes import FLOOR_BUILDERS
    import render
    m = FLOOR_BUILDERS[name]()
    tris = len(m.f)
    if glb:
        tris = m.write_glb(os.path.join(OUT, name + ".glb"))
    if name in HOUND:
        np.savez(os.path.join(CACHE, name + ".npz"), v=m.v, n=m.n, c=m.c, ao=m.ao, mat=m.mat, f=m.f, uv=m.uv)
    lo, hi = m.v.min(0), m.v.max(0)
    flat_ = (hi[2] - lo[2]) < 3.0 and max(hi[0] - lo[0], hi[1] - lo[1]) > 30
    img = views([as_render(m)], flat_=flat_, floor=lo[2] > -5)
    render.to_image(img).save(os.path.join(PREV, name + ".png"))
    return "%-20s %6d tris  x %7.1f..%7.1f  y %7.1f..%7.1f  z %7.1f..%7.1f" % (name, tris, lo[0], hi[0], lo[1], hi[1],
                                                                            lo[2], hi[2])


def hound(jaw_open=24.0, head_yaw=0.0, head_pitch=0.0):
    """The specimen put together the way the C++ will: the parts at their pivots in the body's frame."""
    from sdf import Mesh
    from floor_meshes import moved, rot, merge
    import render
    parts = {}
    for n in HOUND:
        d = np.load(os.path.join(CACHE, n + ".npz"))
        parts[n] = Mesh(n, d["v"], d["f"], d["n"], d["c"], d["ao"], d["mat"], d["uv"])
    Rh = rot(z=head_yaw, y=head_pitch)
    head_at = np.array([150.0, 0, 170])
    bits = [parts["SM_SpecBody"], moved(parts["SM_SpecHead"], Rh, head_at),
            moved(parts["SM_SpecJaw"], Rh @ rot(y=jaw_open), head_at + Rh @ np.array([25.0, 0, -25])),
            moved(parts["SM_SpecTail"], None, (-150, 0, 160))]
    for x in (100, -100):
        for y in (55, -55):
            bits.append(moved(parts["SM_SpecLeg"], None, (x, y, 110)))
    whole = as_render(merge("hound", *bits))
    lo, hi = whole["v"].min(0), whole["v"].max(0)
    rows = []
    for pair in (((125, 14), (-55, 20)), ((180, 4), (90, 6))):
        rows.append(np.concatenate([shot([whole], y, p, 520, (lo + hi) / 2, float(max(hi - lo)) * 1.1, True, 0.0)
                                    for y, p in pair], 1))
    img = np.concatenate(rows, 0)
    render.to_image(img).save(os.path.join(PREV, "_hound.png"))
    print("_hound.png  %d tris" % len(whole["f"]))


if __name__ == "__main__":
    from floor_meshes import FLOOR_BUILDERS
    os.makedirs(PREV, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    glb = "--no-glb" not in sys.argv
    names = args or list(FLOOR_BUILDERS)
    if "--hound" in sys.argv:       # the assembly needs every part: build the ones not cached yet
        names += [n for n in HOUND if n not in names and not os.path.exists(os.path.join(CACHE, n + ".npz"))]
    if names:
        with Pool(min(8, len(names))) as pool:
            for line in pool.imap_unordered(_one, [(n, glb) for n in names]):
                print(line, flush=True)
    if "--hound" in sys.argv:
        hound()
