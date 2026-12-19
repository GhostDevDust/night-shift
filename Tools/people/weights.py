"""Skin weights by diffusion through the inside of the body.

The body is filled with small cubes. Cubes a bone passes through are pinned to that bone; every other cube takes the
average of its neighbours (a harmonic field, solved exactly). A weight can therefore only reach a patch of skin
THROUGH the flesh: an arm hanging beside the torso does not pick up the spine, a finger does not pick up its neighbour
across the gap, and around each joint the bones blend over about the limb's own thickness, which is what bends well.
(The old people were weighted by straight-line distance to the nearest bones, part by part: that is what let the arms
come away from the shoulders.)
"""
import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.linalg import splu


def seg_dist(p, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba = b - a
    t = np.clip(((p - a) @ ba) / max(ba @ ba, 1e-9), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ba), axis=1)


def harmonic(dist_fn, segs, pts, voxel=1.0, lo=None, hi=None, fat=0.75, pins=None):
    """dist_fn: the solid's signed distance. segs: [(bone, a, b)] pinned lines (a bone may have several).
    pins: [(bone, fn)] with fn(points) -> bool, whole regions pinned to a bone (a rigid head).
    Returns (bone names, weights[len(pts), n_bones]) for the points pts (on or near the surface)."""
    names = []
    for s in segs:
        if s[0] not in names:
            names.append(s[0])
    for b, _ in (pins or []):
        if b not in names:
            names.append(b)
    lo = (pts.min(0) if lo is None else np.asarray(lo, float)) - 2.5 * voxel
    hi = (pts.max(0) if hi is None else np.asarray(hi, float)) + 2.5 * voxel
    n = np.ceil((hi - lo) / voxel).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    d = np.concatenate([dist_fn(g[i:i + 300000]) for i in range(0, len(g), 300000)])
    inside = (d < fat * voxel).reshape(n)
    # keep only the flesh that is connected to a bone (drops stray crumbs)
    gi = np.flatnonzero(inside.ravel())
    gp = g[gi]
    lab = np.full(len(gi), -1)
    best = np.full(len(gi), 1e9)
    for (bone, a, b) in segs:
        ds = seg_dist(gp, a, b)
        m = (ds < 0.8 * voxel) & (ds < best)
        lab[m] = names.index(bone)
        best[m] = ds[m]
    for bone, fn in (pins or []):
        m = fn(gp)
        lab[m] = names.index(bone)
    # 6-neighbour graph over the inside cubes
    idx = -np.ones(n, np.int64)
    idx.ravel()[gi] = np.arange(len(gi))
    rows, cols = [], []
    for axis in range(3):
        sl_a = [slice(None)] * 3
        sl_b = [slice(None)] * 3
        sl_a[axis] = slice(0, -1)
        sl_b[axis] = slice(1, None)
        a = idx[tuple(sl_a)].ravel()
        b = idx[tuple(sl_b)].ravel()
        m = (a >= 0) & (b >= 0)
        rows += [a[m], b[m]]
        cols += [b[m], a[m]]
    rows = np.concatenate(rows)
    cols = np.concatenate(cols)
    N = len(gi)
    A = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(N, N))
    deg = np.asarray(A.sum(1)).ravel()
    L = sparse.diags(deg + 1e-7) - A
    U = np.flatnonzero(lab < 0)
    C = np.flatnonzero(lab >= 0)
    W = np.zeros((N, len(names)))
    W[C, lab[C]] = 1.0
    if len(U):
        Luu = L[U][:, U].tocsc()
        rhs = -(L[U][:, C] @ W[C])
        W[U] = splu(Luu).solve(rhs)
    W = np.clip(W, 0, 1)
    # sample at the points: trilinear over the 8 surrounding cubes, each cube outside the flesh standing in for
    # its nearest inside cube
    _, nearest = ndimage.distance_transform_edt(~inside, return_indices=True)
    near_idx = idx[tuple(nearest)]                       # inside index of the nearest inside cube, per cube
    q = (pts - lo) / voxel
    i0 = np.clip(np.floor(q).astype(int), 0, n - 2)
    t = np.clip(q - i0, 0, 1)
    out = np.zeros((len(pts), len(names)))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                k = near_idx[i0[:, 0] + dx, i0[:, 1] + dy, i0[:, 2] + dz]
                out += w[:, None] * W[k]
    s = out.sum(1, keepdims=True)
    lost = s[:, 0] < 0.5                                  # flesh with no bone in reach: nearest bone line
    if lost.any():
        ds = np.stack([seg_dist(pts[lost], a, b) for (_, a, b) in segs], 1)
        j = ds.argmin(1)
        out[lost] = 0
        out[np.flatnonzero(lost), [names.index(segs[k][0]) for k in j]] = 1.0
        s = out.sum(1, keepdims=True)
    return names, out / np.maximum(s, 1e-9)


def smooth_on_mesh(W, faces, n_verts, iters=2, lam=0.5):
    """A little Laplacian smoothing of the weights along the mesh, to take the cube pattern out."""
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    A = sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n_verts, n_verts))
    A.data[:] = 1.0
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(iters):
        W = (1 - lam) * W + lam * (A @ W) / deg[:, None]
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def top4(names, W):
    """Keep each vertex's four strongest bones. Returns (bone names (N, 4) as indices into names, weights (N, 4))."""
    k = min(4, W.shape[1])
    top = np.argsort(-W, axis=1)[:, :k]
    w = np.take_along_axis(W, top, 1)
    w[w < 0.02] = 0
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    if k < 4:
        top = np.concatenate([top, np.repeat(top[:, :1], 4 - k, 1)], 1)
        w = np.concatenate([w, np.zeros((len(w), 4 - k))], 1)
    return top, w
