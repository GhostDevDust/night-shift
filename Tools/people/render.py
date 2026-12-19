"""Offline renderer for the blueprint people: a z-buffered software rasteriser (numba) with soft clay lighting, used for
model sheets and for checking poses frame by frame without launching the game.

Meshes are in mesh space (+Y forward, +X the character's left, +Z up, cm). The camera is orthographic by default.
"""
import numpy as np
from numba import njit


@njit(cache=True)
def _raster(px, py, pz, tri, col, W, H, zbuf, img):
    for t in range(tri.shape[0]):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        x0, y0, x1, y1, x2, y2 = px[a], py[a], px[b], py[b], px[c], py[c]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        xmin = int(max(0, np.floor(min(x0, x1, x2))))
        xmax = int(min(W - 1, np.ceil(max(x0, x1, x2))))
        ymin = int(max(0, np.floor(min(y0, y1, y2))))
        ymax = int(min(H - 1, np.ceil(max(y0, y1, y2))))
        if xmin > xmax or ymin > ymax:
            continue
        inv = 1.0 / area
        for y in range(ymin, ymax + 1):
            fy = y + 0.5
            for x in range(xmin, xmax + 1):
                fx = x + 0.5
                w0 = ((x1 - fx) * (y2 - fy) - (x2 - fx) * (y1 - fy)) * inv
                w1 = ((x2 - fx) * (y0 - fy) - (x0 - fx) * (y2 - fy)) * inv
                w2 = 1.0 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                    continue
                z = w0 * pz[a] + w1 * pz[b] + w2 * pz[c]
                if z < zbuf[y, x]:
                    zbuf[y, x] = z
                    img[y, x, 0] = w0 * col[a, 0] + w1 * col[b, 0] + w2 * col[c, 0]
                    img[y, x, 1] = w0 * col[a, 1] + w1 * col[b, 1] + w2 * col[c, 1]
                    img[y, x, 2] = w0 * col[a, 2] + w1 * col[b, 2] + w2 * col[c, 2]


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def view_matrix(yaw, pitch):
    """Rows: screen right, screen up, toward the viewer, for a camera circling the figure. yaw 0 = from the front
    (the figure faces the camera); positive yaw moves the camera round to the figure's left side."""
    a, b = np.radians(yaw), np.radians(pitch)
    # camera position direction (unit, from the figure): front is +Y
    d = np.array([np.sin(a) * np.cos(b), np.cos(a) * np.cos(b), np.sin(b)])
    up = np.array([0.0, 0.0, 1.0])
    right = np.cross(up, d)                 # screen right: the viewer facing the figure sees its left on their right
    right /= np.linalg.norm(right)
    upv = np.cross(d, right)
    return np.stack([right, upv, d], 0)


GLOSS_MATS = (1, 2)


def shade(n, c, ao, mat, V, key=(-0.45, 0.75, 0.62), exposure=1.08):
    """Per-vertex lit colour (sRGB in, sRGB out). V = view matrix (for the rim and highlights)."""
    lin = _lin(np.clip(c, 0, 1))
    k = np.asarray(key, float)
    k = (V.T @ (k / np.linalg.norm(k)))          # the key light is fixed to the camera: every view is well lit
    nl = n @ k
    wrap = np.clip(nl * 0.62 + 0.38, 0, 1) ** 1.35
    sky = 0.5 + 0.5 * n[:, 2]
    amb = 0.30 + 0.20 * sky
    view = V[2]
    nv = np.clip(n @ view, 0, 1)
    rim = (1 - nv) ** 3.0 * 0.20 * np.clip(n[:, 2] * 0.5 + 0.6, 0, 1)
    h = k + view
    h /= np.linalg.norm(h)
    gloss = np.isin(mat, GLOSS_MATS)
    skin = mat == 4
    spec = np.clip(n @ h, 0, 1) ** np.where(gloss, 60.0, 18.0) * np.where(gloss, 0.55, np.where(skin, 0.10, 0.04))
    aoo = (0.45 + 0.55 * ao)
    light = (wrap * 0.95 + amb) * aoo
    out = lin * light[:, None] * exposure + (spec * aoo + rim)[:, None]
    # skin: a touch of warmth where the light falls off (cheap subsurface)
    out[skin] += (np.array([0.10, 0.02, 0.0]) * (np.clip(0.55 - wrap[skin], 0, 1) * aoo[skin] * 0.35)[:, None]) * lin[skin]
    glow = mat == 2
    out[glow] = lin[glow] * 1.5 + 0.1
    return _srgb(out)


def render(meshes, yaw=20.0, pitch=6.0, size=(640, 900), center=(0.0, 0.0, 62.0), span=140.0, bg=(0.93, 0.92, 0.89),
           ss=2, floor=True, floor_z=0.0):
    """meshes: [dict(v, n, c, ao, mat, f)]. span: world cm that fit the image height. Returns float image (H, W, 3)."""
    W, H = size[0] * ss, size[1] * ss
    V = view_matrix(yaw, pitch)
    sc = H / span
    cen = np.asarray(center, float)
    img = np.zeros((H, W, 3))
    # backdrop: a soft vertical gradient
    gy = np.linspace(0, 1, H)[:, None, None]
    img[:] = np.asarray(bg) * (1.0 - 0.10 * gy)
    zbuf = np.full((H, W), 1e9)
    if floor:
        # contact shadow: a soft blob on the floor under the figure (drawn before the figure)
        allv = np.concatenate([m["v"] for m in meshes])
        low = allv[allv[:, 2] < floor_z + 12.0]
        if len(low):
            c0 = np.array([low[:, 0].mean(), low[:, 1].mean(), floor_z])
            rx = max(10.0, (low[:, 0].max() - low[:, 0].min()) * 0.75)
            ry = max(10.0, (low[:, 1].max() - low[:, 1].min()) * 0.75)
            yy, xx = np.mgrid[0:H, 0:W]
            # screen pixel -> floor point: solve along the view direction onto z = floor_z
            sx = (xx + 0.5 - W / 2) / sc
            sy = -(yy + 0.5 - H / 2) / sc
            R, U, D = V
            if abs(D[2]) > 1e-3:
                # p = cen + sx R + sy U + t D, with p.z = floor_z
                t = (floor_z - cen[2] - sx * R[2] - sy * U[2]) / D[2]
                fx = cen[0] + sx * R[0] + sy * U[0] + t * D[0] - c0[0]
                fy = cen[1] + sx * R[1] + sy * U[1] + t * D[1] - c0[1]
                q = (fx / rx) ** 2 + (fy / ry) ** 2
                sh = np.clip(1 - q, 0, 1) ** 1.5 * 0.30
                img *= (1 - sh)[:, :, None]
    for m in meshes:
        v = m["v"] - cen
        px = (v @ V[0]) * sc + W / 2
        py = -(v @ V[1]) * sc + H / 2
        pz = -(v @ V[2])                              # smaller = nearer
        col = shade(m["n"], m["c"], m["ao"], m["mat"], V)
        _raster(px.astype(np.float64), py.astype(np.float64), pz.astype(np.float64), m["f"].astype(np.int64),
                col.astype(np.float64), W, H, zbuf, img)
    if ss > 1:
        img = img.reshape(H // ss, ss, W // ss, ss, 3).mean((1, 3))
    return img


def uv_sphere(c, r, col, mat=1, n=14, squash=(1, 1, 1), basis=None):
    th = np.linspace(0, np.pi, n)
    ph = np.linspace(0, 2 * np.pi, 2 * n)
    T, P = np.meshgrid(th, ph, indexing="ij")
    d = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], -1).reshape(-1, 3)
    v = d * r * np.asarray(squash, float)
    nn = d / np.asarray(squash, float)
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    if basis is not None:
        v = v @ basis
        nn = nn @ basis
    f = []
    for i in range(n - 1):
        for j in range(2 * n - 1):
            a = i * 2 * n + j
            f += [(a, a + 2 * n, a + 1), (a + 1, a + 2 * n, a + 2 * n + 1)]
    k = len(v)
    return dict(v=v + np.asarray(c, float), n=nn, c=np.tile(np.asarray(col, float), (k, 1)), ao=np.ones(k), mat=np.full(k, mat), f=np.array(f))


def lid_mesh(c, r, col, open_, basis, n=10):
    """The eyelid half shell as the game builds it: a dome over x >= 0 in the eye's frame (x = the way the eye
    looks, z = up), pitched up by open_ * 150 degrees."""
    rr = r * 1.075
    th = np.linspace(0, np.pi / 2, n)
    ph = np.linspace(0, 2 * np.pi, 3 * n)
    T, P = np.meshgrid(th, ph, indexing="ij")
    d = np.stack([np.cos(T), np.sin(T) * np.cos(P), np.sin(T) * np.sin(P)], -1).reshape(-1, 3)
    a = np.radians(open_ * 150.0)
    rot = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])     # pitch up: x -> +z
    d = d @ rot.T
    f = []
    m = 3 * n
    for i in range(n - 1):
        for j in range(m - 1):
            q = i * m + j
            f += [(q, q + m, q + 1), (q + 1, q + m, q + m + 1)]
    v = (d * rr) @ basis
    nn = d @ basis
    k = len(v)
    return dict(v=v + np.asarray(c, float), n=nn, c=np.tile(np.asarray(col, float), (k, 1)), ao=np.ones(k), mat=np.full(k, 4), f=np.array(f))


def eye_meshes(eyes, head_R=None, head_t=None, look=None):
    """The googly eyes as the game draws them (white ball, pupil, eyelid). eyes: [dict(pos, r, pupil, dir, lid,
    lid_col)] in the bind pose; head_R/head_t move them with the head bone."""
    out = []
    for e in eyes:
        c = np.asarray(e["pos"], float)
        d = np.asarray(e["dir"], float)
        d = d / np.linalg.norm(d)
        if head_R is not None:
            c = head_R @ c + head_t
            d = head_R @ d
        up = np.array([0, 0, 1.0]) if head_R is None else head_R @ np.array([0, 0, 1.0])
        y = np.cross(up, d)
        y /= np.linalg.norm(y)
        z = np.cross(d, y)
        basis = np.stack([d, y, z], 0)                 # rows: eye frame axes in mesh space
        g = d if look is None else np.asarray(look, float)
        out.append(uv_sphere(c, e["r"], (0.97, 0.97, 0.95), mat=1))
        pb = np.stack([g, np.cross(up, g) / np.linalg.norm(np.cross(up, g)), np.cross(g, np.cross(up, g) / np.linalg.norm(np.cross(up, g)))], 0)
        out.append(uv_sphere(c + g * e["r"] * 0.9, e["pupil"], (0.02, 0.02, 0.03), mat=1, n=10, squash=(0.5, 1, 1), basis=pb))
        if e.get("lid", -1) >= 0:
            out.append(lid_mesh(c, e["r"], e["lid_col"], e["lid"], basis))
    return out


def to_image(img):
    from PIL import Image
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
