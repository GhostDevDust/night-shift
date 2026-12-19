"""Quick offline preview of Art/rig/<name>.nsm (bind pose) with its googly eyes: front 3/4 + side views, flat-shaded
painter's-algorithm render with PIL. For fast iteration on faces and proportions without launching the engine.

    python preview_nsm.py Plimpton [Gus ...]  -> Art/rig/preview_<name>.png
"""
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RIG = os.path.join(ROOT, "Art", "rig")


def load(name):
    b = open(os.path.join(RIG, name + ".nsm"), "rb").read()
    o = 4

    def i32():
        nonlocal o
        v = struct.unpack_from("<i", b, o)[0]
        o += 4
        return v
    nb = i32()
    for _ in range(nb):
        L = i32()
        o += L
    ns = i32()
    V, F, C = [], [], []
    base = 0
    for _ in range(ns):
        m, nv, ni = struct.unpack_from("<iii", b, o)
        o += 12
        pos = np.frombuffer(b, np.float32, nv * 3, o).reshape(-1, 3); o += nv * 12
        o += nv * 12                     # normals
        col = np.frombuffer(b, np.uint8, nv * 4, o).reshape(-1, 4); o += nv * 4
        o += nv * 8 + nv * 4 + nv * 16   # uv, bones, weights
        idx = np.frombuffer(b, np.uint32, ni, o).reshape(-1, 3); o += ni * 4
        V.append(pos); C.append(col); F.append(idx + base)
        base += nv
    eyes = []
    if b[o:o + 4] == b"EXT1":
        o += 4
        L = i32(); o += L
        ne = i32()
        for _ in range(ne):
            e = struct.unpack_from("<8f", b, o); o += 32
            eyes.append(e)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C), eyes


def sphere_mesh(c, r, col, n=18):
    th = np.linspace(0, np.pi, n)
    ph = np.linspace(0, 2 * np.pi, 2 * n)
    T, P = np.meshgrid(th, ph, indexing="ij")
    v = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], -1).reshape(-1, 3) * r + c
    f = []
    for i in range(n - 1):
        for j in range(2 * n - 1):
            a = i * 2 * n + j
            f += [(a, a + 2 * n, a + 1), (a + 1, a + 2 * n, a + 2 * n + 1)]
    cc = np.tile(np.array(list(col) + [255], np.uint8), (len(v), 1))
    return v, np.array(f), cc


def render(V, F, C, yaw, size=900, zoom=1.0, center=None):
    a = np.radians(yaw)
    R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    P = V @ R.T
    # view from -Y looking toward +Y... character faces +Y, so look from +Y back toward -Y: x' = -x
    cx = P[:, 0].mean() if center is None else center[0]
    zc = (P[:, 2].max() + P[:, 2].min()) / 2 if center is None else center[1]
    h = (P[:, 2].max() - P[:, 2].min()) * 1.08 / zoom
    sc = size / h
    X = (-(P[:, 0] - cx)) * sc + size / 2
    Y = (-(P[:, 2] - zc)) * sc + size / 2
    D = P[:, 1]
    tri = F
    depth = D[tri].mean(1)
    order = np.argsort(depth)            # far (low y) first... viewer at +y: draw smallest y first
    e1 = P[tri[:, 1]] - P[tri[:, 0]]
    e2 = P[tri[:, 2]] - P[tri[:, 0]]
    n = np.cross(e1, e2)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    L = np.array([-0.45, 0.75, 0.5]); L /= np.linalg.norm(L)
    lam = np.clip(np.abs(n @ L), 0, 1) * 0.65 + 0.35
    col = C[tri][:, :, :3].mean(1) / 255.0
    ao = C[tri][:, :, 3].mean(1) / 255.0
    shade = np.clip(col * (lam * (0.55 + 0.45 * ao))[:, None] * 1.15, 0, 1)
    im = Image.new("RGB", (size, size), (52, 56, 66))
    dr = ImageDraw.Draw(im)
    for t in order:
        pts = [(X[k], Y[k]) for k in tri[t]]
        c = tuple(int(255 * x) for x in shade[t])
        dr.polygon(pts, fill=c)
    return im


def preview(name):
    V, F, C, eyes = load(name)
    Vs, Fs, Cs = [V], [F], [C]
    base = len(V)
    for e in eyes:
        c = np.array(e[:3]); r = e[3]; pr = e[4]; d = np.array(e[5:8])
        v, f, cc = sphere_mesh(c, r, (250, 250, 244))
        Vs.append(v); Fs.append(f + base); Cs.append(cc); base += len(v)
        v, f, cc = sphere_mesh(c + d * r * 0.93, pr, (16, 16, 20))
        v = (v - (c + d * r * 0.93)) * np.array([1, 0.45, 1]) + (c + d * r * 0.93)
        Vs.append(v); Fs.append(f + base); Cs.append(cc); base += len(v)
    V, F, C = np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Cs)
    out = Image.new("RGB", (2700, 900))
    out.paste(render(V, F, C, -25), (0, 0))
    out.paste(render(V, F, C, 90), (900, 0))
    hz = V[:, 2].max()
    out.paste(render(V, F, C, -15, zoom=3.2, center=(0, hz - 25)), (1800, 0))
    p = os.path.join(RIG, "preview_%s.png" % name)
    out.save(p)
    print(p)


if __name__ == "__main__":
    for n in sys.argv[1:]:
        preview(n)
