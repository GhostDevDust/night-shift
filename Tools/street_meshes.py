"""Night three street props (Main Street at 3 AM and the alley lot with the fake meteor), built with Tools/sdf.py.

gen_meshes.py merges STREET_BUILDERS into its BUILDERS, so the usual `python gen_meshes.py SM_CarTeal ...` makes them.
This module only imports sdf (not gen_meshes: gen_meshes imports this one, so importing it back would be circular when
gen_meshes runs as __main__ or in Pool workers on Windows); the few shared palette entries are repeated below.

Unreal coords: X forward, Y right, Z up, cm. Material slots: 0 matte, 1 gloss, 2 glow, 3 hazard stripes.
Small crisp details (letters, a price tag, a payphone keypad) are built as their own finer SDF models and merged
into the prop's mesh (see _merge), so the big prop can use a coarse voxel.
"""
import numpy as np

from sdf import Mesh, Model, capsule, cut, cyl, ellipsoid, fbm, hexcol, inter, noise, rbox, shell, sphere, torus, xform, _len

# palette (same values as gen_meshes)
STEEL = "#a9b4bd"
STEEL_D = "#6c7882"
CREAM = "#f4e6c6"
WOOD = "#c58a56"
WOOD_D = "#8f5d36"
INK = "#2a2a30"
# street
CHROME = "#d9e0e6"
GLASS = "#1d2433"       # dark blue-black windows
TYRE = "#2a2a2e"
POLE = "#46564f"        # dark green-grey street furniture
WARM = "#ffe7b0"        # warm lamp glass
TAIL = "#d8262a"
ASPHALT = "#45474c"
MAG_COLS = [hexcol(c) for c in ("#ff5a5a", "#ffc43d", "#4cc9f0", "#7ee07e", "#c08bff", "#ff9f43", "#ff6f94",
                                "#f4f1ea", "#3a7bd5", "#2fbf9f")]


# ----------------------------------------------------------------- helpers
def GRIME(amt=0.12, sc=6.0, seed=1.0):
    return lambda p, c: c * (1 - amt + amt * 2 * noise(p, sc, seed))[:, None]


def grain(scale=(1, 0.15, 1), amt=0.22, seed=1.0):
    """Wood grain running along the axis with the small scale factor."""
    s = np.asarray(scale, float)
    return lambda p, c: c * (1 - amt / 2 + amt * noise(p * s, 3, seed))[:, None]


def chain(*fs):
    def paint(p, c):
        for f in fs:
            c = f(p, c)
        return c
    return paint


def absy(f):
    """Mirror a shape built on the +Y side to both sides."""
    return lambda p: f(np.stack([p[:, 0], np.abs(p[:, 1]), p[:, 2]], -1))


def absx(f):
    return lambda p: f(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], -1))


def absxy(f):
    return lambda p: f(np.stack([np.abs(p[:, 0]), np.abs(p[:, 1]), p[:, 2]], -1))


def box(lo, hi):
    """Sharp axis-aligned box from corner lo to corner hi (for masks/regions)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return rbox((lo + hi) / 2, (hi - lo) / 2, 0.0)


def skin(f, out=0.8):
    """f grown by `out`: intersect with a region to lay a crisp-edged panel (glass, stripe) on f's surface."""
    return lambda p: f(p) - out


def smin(*fs, k=10.0):
    """Smooth union of plain SDFs (for building one surface to lay skins on)."""
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            di = g(p)
            h = np.clip(0.5 + 0.5 * (di - d) / k, 0, 1)
            d = di * (1 - h) + d * h - k * h * (1 - h)
        return d
    return f


def frustum(z0, z1, r0, r1, c=(0, 0)):
    """Cone frustum along Z: radius r0 at z0 to r1 at z1, centred on (cx, cy)."""
    cx, cy = c

    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        dr = np.sqrt((p[:, 0] - cx) ** 2 + (p[:, 1] - cy) ** 2) - (r0 + (r1 - r0) * t)
        return np.maximum(dr * 0.9, np.maximum(z0 - p[:, 2], p[:, 2] - z1))
    return f


def polyline(pts, r):
    """Union of capsules through pts (a bent rod)."""
    segs = [capsule(a, b, r) for a, b in zip(pts[:-1], pts[1:])]

    def f(p):
        d = segs[0](p)
        for s in segs[1:]:
            d = np.minimum(d, s(p))
        return d
    return f


def row(base, start, step, n, axis=1):
    """n copies of the shape `base` (built around the origin), the i-th centred at start + i*step along axis."""
    start = np.asarray(start, float)

    def f(p):
        q = p - start
        i = np.clip(np.round(q[:, axis] / step), 0, n - 1)
        q[:, axis] -= i * step
        return base(q)
    return f


def row_paint(start, step, n, axis=1, cols=MAG_COLS, seed=0):
    """Paint each copy of a row() its own colour."""
    order = np.random.default_rng(seed).permutation(len(cols))

    def paint(p, c):
        i = np.clip(np.round((p[:, axis] - start[axis]) / step), 0, n - 1).astype(int)
        return np.asarray(cols)[order[(i * 7 + seed) % len(cols)]]
    return paint


def _sparse_grid(m, lo, hi, voxel, B=8, slack=2.0):
    """The dense distance grid marching cubes needs, but only evaluated in 8^3-voxel blocks near the surface: each
    block's centre distance decides whether it can hold surface (with slack for SDFs that aren't exact); far blocks
    are filled with their centre's sign. Same result as the full grid, several times faster for big hollow props."""
    n = np.ceil((hi - lo) / voxel).astype(int) + 1
    nb = -(-n // B)
    c = [lo[i] + (np.arange(nb[i]) * B + (B - 1) / 2) * voxel for i in range(3)]
    C = np.stack(np.meshgrid(*c, indexing="ij"), -1).reshape(-1, 3)
    dc = np.concatenate([m.eval(C[i:i + 400000])[0] for i in range(0, len(C), 400000)])
    near = np.abs(dc) < slack * (B * voxel * 0.8660254 + voxel)
    full = np.empty(tuple(nb * B))
    far = np.where(dc > 0, B * voxel, -B * voxel).reshape(nb)
    full[:] = np.repeat(np.repeat(np.repeat(far, B, 0), B, 1), B, 2)
    idx = np.argwhere(near.reshape(nb))
    o = np.stack(np.meshgrid(*[np.arange(B)] * 3, indexing="ij"), -1).reshape(-1, 3)
    step = max(1, 400000 // len(o))
    for s in range(0, len(idx), step):
        bi = idx[s:s + step]
        cells = (bi[:, None, :] * B + o[None]).reshape(-1, 3)
        d = m.eval(lo + cells * voxel)[0]
        full[cells[:, 0], cells[:, 1], cells[:, 2]] = d
    return full[:n[0], :n[1], :n[2]]


def build(m, voxel=2.0, target_tris=None, ao=True, ao_scale=1.0, pad=6.0, agg=5.0):
    """Model.build with a gentler decimator. fast_simplification's default aggressiveness (7) wrecks tall thin props
    (a 4 m pole and a lamp box came out as a crumpled diamond); agg 5 keeps them clean. Up to three passes get close
    to target_tris."""
    from skimage import measure
    import fast_simplification
    lo, hi = m._bounds(pad)
    d = _sparse_grid(m, lo, hi, voxel)
    verts, faces, _, _ = measure.marching_cubes(d, 0.0, spacing=(voxel,) * 3)
    verts = verts + lo
    faces = faces[:, ::-1]
    for _ in range(3):
        if not target_tris or len(faces) <= target_tris * 1.1:
            break
        verts, faces = fast_simplification.simplify(verts.astype(np.float32), faces.astype(np.int64),
                                                    target_count=int(target_tris), agg=agg)
        verts = verts.astype(float)
    e = voxel * 0.5
    nrm = np.zeros_like(verts)
    for i in range(3):
        o = np.zeros(3)
        o[i] = e
        nrm[:, i] = m.eval(verts + o)[0] - m.eval(verts - o)[0]
    nrm /= np.maximum(_len(nrm)[:, None], 1e-9)
    _, col, mat = m.eval(verts, want_col=True)
    occ = np.ones(len(verts))
    if ao:
        s = tot = 0.0
        for i, step in enumerate([3 * ao_scale, 7 * ao_scale, 13 * ao_scale, 22 * ao_scale, 34 * ao_scale]):
            w = 0.6 ** i
            di = m.eval(verts + nrm * step)[0]
            s += w * np.clip(step - di, 0, None) / step
            tot += w
        occ = np.clip(1.0 - 1.1 * s / tot, 0.25, 1.0)
    return Mesh(m.name, verts, faces, nrm, col, occ, mat)


def _merge(name, *meshes):
    """Concatenate meshes (built at different voxel sizes) into one."""
    v, f, n, c, ao, mat, uv = [], [], [], [], [], [], []
    off = 0
    for m in meshes:
        v.append(m.v)
        f.append(m.f + off)
        n.append(m.n)
        c.append(m.c)
        ao.append(m.ao)
        mat.append(m.mat)
        uv.append(m.uv)
        off += len(m.v)
    return Mesh(name, np.concatenate(v), np.concatenate(f), np.concatenate(n), np.concatenate(c),
                np.concatenate(ao), np.concatenate(mat), np.concatenate(uv))


# ---------------------------------------------------------------- lettering (block capitals as capsule strokes)
# each glyph lives in a 7 wide x 12 tall box, (u right, v up)
_GLYPHS = {
    "P": [[(0, 0), (0, 12), (5, 12), (7, 10.3), (7, 7.7), (5, 6), (0, 6)]],
    "H": [[(0, 0), (0, 12)], [(7, 0), (7, 12)], [(0, 6), (7, 6)]],
    "O": [[(3.5 + 3.5 * np.sin(a), 6 + 6 * np.cos(a)) for a in np.linspace(0, 2 * np.pi, 15)]],
    "N": [[(0, 0), (0, 12), (7, 0), (7, 12)]],
    "E": [[(7, 12), (0, 12), (0, 0), (7, 0)], [(0, 6), (5.5, 6)]],
    "W": [[(0, 12), (1.75, 0), (3.5, 7), (5.25, 0), (7, 12)]],
    "S": [[(7, 10.3), (5.5, 12), (1.5, 12), (0, 10.3), (0, 7.7), (1.5, 6), (5.5, 6), (7, 4.3), (7, 1.7), (5.5, 0),
           (1.5, 0), (0, 1.7)]],
    "T": [[(0, 12), (7, 12)], [(3.5, 12), (3.5, 0)]],
    "V": [[(0, 12), (3.5, 0), (7, 12)]],
}


def text_strokes(text, centre, normal, height, r):
    """SDF of raised block letters standing on a face: centre of the text line on the face, normal points out of the
    face (horizontal). Reads left to right for someone facing the face. Strokes are capsules of radius r."""
    c = np.asarray(centre, float)
    n = np.asarray(normal, float)
    t = np.array([n[1], -n[0], 0.0])        # reading direction (viewer's right, Unreal is left-handed)
    up = np.array([0, 0, 1.0])
    s = height / 12.0
    width = (len(text) - 1) * 11 + 7
    segs = []
    for i, ch in enumerate(text):
        for line in _GLYPHS[ch]:
            pts = [c + n * r * 0.5 + t * ((u + i * 11 - width / 2) * s) + up * ((v - 6) * s) for u, v in line]
            segs += [capsule(a, b, r) for a, b in zip(pts[:-1], pts[1:])]

    def f(p):
        d = segs[0](p)
        for g in segs[1:]:
            d = np.minimum(d, g(p))
        return d
    return f


def _text_mesh(name, text, centre, normal, height, r, col, mat=0, voxel=0.4):
    m = Model(name)
    m.add(text_strokes(text, centre, normal, height, r), col, mat=mat)
    return build(m, voxel=voxel, target_tris=150 * len(text), ao=False)


# ======================================================================= cars
def car(name, body_hex, roof_hex="#f6efdf"):
    """Floor: pivot = floor centre under the car. A bubbly 1950s toy sedan facing +X: about 446 long (X -223..223 at
    the bumpers), 186 wide (Y +-93 at the fenders), 146 tall. Wheels r 34 at x +-135, y +-77 (bottom at z 0). Round
    headlights on the glow slot at (208, +-64, 76), red tail lights (gloss) at x -210. Two-tone roof. A rounded
    cabin (x -100..76, y +-76, top z 146) with dark glass panels (z 105..134): windscreen, two side windows each
    side, rear window. Doors are grooves at x 60, -11, -80."""
    m = Model(name)
    body = rbox((0, 0, 62), (208, 90, 34), 26)
    fender = absxy(ellipsoid((135, 72, 66), (66, 22, 34)))
    cabin = rbox((-12, 0, 110), (88, 76, 36), 30)
    shade = "#%02x%02x%02x" % tuple(int(v * 0.72 * 255) for v in hexcol(body_hex))
    m.add(body, body_hex, mat=1)
    m.add(fender, body_hex, mat=1, k=14)
    m.add(cabin, body_hex, mat=1, k=16)
    # door grooves (follow the body skin, 2 deep)
    for gx in (60, -11, -80):
        m.sub(lambda p, gx=gx: np.maximum.reduce([np.abs(p[:, 0] - gx) - 1.2, -(body(p) + 2.0), 36 - p[:, 2],
                                                 p[:, 2] - 101, 40 - np.abs(p[:, 1])]), k=0.6, col=shade)
    # wheel arches
    m.sub(absxy(cyl((135, 96, 34), 42, 28, axis=1)), k=3, col="#1b1c20")
    # cabin skins: two-tone roof and the windows
    m.add(inter(skin(cabin, 0.8), lambda p: 137 - p[:, 2]), roof_hex, mat=1, k=0.5)
    zb = lambda p: np.maximum(105 - p[:, 2], p[:, 2] - 134)
    win = [lambda p: np.maximum.reduce([zb(p), 56 - p[:, 0], np.abs(p[:, 1]) - 54]),                  # windscreen
           lambda p: np.maximum.reduce([zb(p), np.abs(p[:, 0] - 21) - 25, 40 - np.abs(p[:, 1])]),      # front sides
           lambda p: np.maximum.reduce([zb(p), np.abs(p[:, 0] + 40) - 26, 40 - np.abs(p[:, 1])]),      # rear sides
           lambda p: np.maximum.reduce([zb(p), p[:, 0] + 78, np.abs(p[:, 1]) - 54])]                   # rear window
    for w in win:
        m.add(inter(skin(cabin, 1.0), w), GLASS, mat=1, k=0.5)
    # chrome: side trim, handles, bumpers with bullet guards, grille
    m.add(absy(capsule((-192, 90.3, 66), (192, 90.3, 66), 1.8)), CHROME, mat=1, k=0.8)
    for hx in (44, -26):
        m.add(absy(capsule((hx, 87.6, 83), (hx + 9, 87.6, 83), 1.9)), CHROME, mat=1, k=0.6)
    for sx in (-1, 1):
        m.add(capsule((sx * 214, -74, 44), (sx * 214, 74, 44), 7.5), CHROME, mat=1, k=3)
        m.add(absy(capsule((sx * 214, 74, 44), (sx * 196, 91, 44), 7.5)), CHROME, mat=1, k=3)
    m.add(absy(ellipsoid((220, 38, 52), (8, 6.5, 10))), CHROME, mat=1, k=3)
    m.add(rbox((203, 0, 62), (8, 50, 13), 5), CHROME, mat=1, k=3)
    m.sub(rbox((212, 0, 62), (5, 45, 9), 3), k=1, col="#17181c")
    m.add(row(rbox((0, 0, 0), (3, 1.8, 9.5), 1.2), (207, -36, 62), 12, 7), CHROME, mat=1, k=0.6)
    # headlights (glow) in chrome rings, tail lights, plate
    m.add(absy(cyl((198, 64, 76), 15, 10, round_=5, axis=0)), body_hex, mat=1, k=6)
    m.add(absy(torus((207, 64, 76), 13, 2.6, axis=0)), CHROME, mat=1, k=1)
    m.add(absy(ellipsoid((206.5, 64, 76), (3.5, 11.5, 11.5))), "#fff6d2", mat=2, k=0.5)
    m.add(absy(capsule((-207, 70, 70), (-207, 70, 86), 6.5)), TAIL, mat=1, k=2)
    m.add(rbox((-213, 0, 60), (2, 17, 8), 1.5), "#f6f0dc", k=1,
          paint=lambda p, c: np.where((np.abs(p[:, 2] - 60) < 2.5)[:, None] & (np.abs(p[:, 1]) < 12)[:, None],
                                      hexcol("#2b4f86"), c))
    # wheels: fat tyre, cream whitewall, chrome hubcap
    m.add(absxy(cyl((135, 77, 34), 34, 14, round_=7, axis=1)), TYRE, k=1)
    m.add(absxy(torus((135, 90.4, 34), 24, 3.6, axis=1)), "#efe9da", k=1)
    m.add(absxy(ellipsoid((135, 90, 34), (17, 4.5, 17))), CHROME, mat=1, k=1)
    m.add(absxy(sphere((135, 94, 34), 4.5)), "#b7c0c8", mat=1, k=1)
    return build(m, voxel=1.6, target_tris=13000)


def car_teal():
    """See car(): teal sedan with a cream roof."""
    return car("SM_CarTeal", "#3aa5a0")


def car_red():
    """See car(): cherry-red sedan with a cream roof."""
    return car("SM_CarRed", "#d9473f")


def car_cream():
    """See car(): cream sedan with a mint roof."""
    return car("SM_CarCream", "#f1e2bd", roof_hex="#8fd3c0")


# ======================================================================= news van
def news_van():
    """Floor: pivot = floor centre under the van. Boxy white TV news van facing +X: ~565 long (X -285..281 incl. the
    ladder and bumpers), 212 wide (Y +-106, mirrors to +-118), roof at z 246; the dish mast puts the top near z 345.
    Red stripe all round (z 99..117), station 'eye' logo on both sides, satellite dish (~94 across) on a mast at
    (-120, 0) tilted up 35 deg toward +X, dark windows, wheels r 40 at x 180 / -170, y +-88, ladder up the back
    (-X) at x -285."""
    m = Model("SM_NewsVan")
    W = "#f4f3ee"
    boxf = rbox((-30, 0, 142), (250, 104, 104), 20)
    nose = rbox((240, 0, 92), (42, 100, 52), 22)
    m.add(boxf, W, mat=1)
    m.add(nose, W, mat=1, k=10)
    hull = smin(boxf, nose, k=10)
    # stripe round the body, not across the nose front
    m.add(inter(skin(hull, 1.2), lambda p: np.maximum.reduce([np.abs(p[:, 2] - 108) - 9, p[:, 0] - 268])),
          "#d63a35", mat=1, k=0.4)
    # station logo: a red disc, white eye, red pupil
    m.add(absy(cyl((-70, 104, 178), 34, 2.2, round_=1, axis=1)), "#d63a35", mat=1, k=0.5)
    m.add(absy(inter(ellipsoid((-70, 106, 178), (26, 3, 15)), lambda p: 103 - p[:, 1])), W, mat=1, k=0.3)
    m.add(absy(cyl((-70, 106.5, 178), 9, 1.6, round_=0.6, axis=1)), "#d63a35", mat=1, k=0.3)
    # wheel arches, then glass
    m.sub(absy(cyl((180, 108, 40), 47, 30, axis=1)), k=3, col="#1b1c20")
    m.sub(absy(cyl((-170, 108, 40), 47, 30, axis=1)), k=3, col="#1b1c20")
    m.add(rbox((221, 0, 190), (2, 82, 32), 10), GLASS, mat=1, k=1)                         # windscreen
    m.add(absy(rbox((190, 105, 188), (24, 1.6, 28), 8)), GLASS, mat=1, k=1)                # cab side windows
    m.add(absy(rbox((-281, 38, 196), (1.6, 26, 24), 7)), GLASS, mat=1, k=1)                # rear door windows
    # grooves: cab doors, sliding door, rear door split
    for gx in (160, 70, -40):
        m.sub(lambda p, gx=gx: np.maximum.reduce([np.abs(p[:, 0] - gx) - 1.3, -(hull(p) + 2.0), 46 - p[:, 2],
                                                 p[:, 2] - 232, 60 - np.abs(p[:, 1])]), k=0.6, col="#b9b8b2")
    m.sub(lambda p: np.maximum.reduce([np.abs(p[:, 1]) - 1.3, -(hull(p) + 2.0), 46 - p[:, 2], p[:, 2] - 232,
                                       p[:, 0] + 260]), k=0.6, col="#b9b8b2")
    # nose: grille, headlights (glow), bumpers, tail lights, mirrors
    m.add(rbox((281, 0, 92), (3, 46, 18), 4), "#2d3038", k=2,
          paint=lambda p, c: c * np.where(((p[:, 2] % 7) < 2.5)[:, None], 1.8, 1.0))
    m.add(absy(cyl((280, 72, 96), 13, 4, round_=2, axis=0)), CHROME, mat=1, k=1.5)
    m.add(absy(ellipsoid((284, 72, 96), (2.5, 10.5, 10.5))), "#fff6d2", mat=2, k=0.4)
    m.add(rbox((284, 0, 50), (8, 102, 9), 5), "#8f969c", mat=1, k=3)
    m.add(rbox((-282, 0, 50), (8, 100, 9), 5), "#8f969c", mat=1, k=3)
    m.add(absy(rbox((-280, 92, 92), (3, 7, 16), 3)), TAIL, mat=1, k=1)
    m.add(absy(capsule((226, 100, 176), (232, 113, 176), 2.2)), INK, k=1)
    m.add(absy(rbox((232, 116, 172), (4, 4, 12), 3)), INK, k=1)
    # wheels
    for wx in (180, -170):
        m.add(absy(cyl((wx, 88, 40), 40, 16, round_=8, axis=1)), TYRE, k=1)
        m.add(absy(ellipsoid((wx, 103, 40), (19, 4, 19))), "#c9cfd4", mat=1, k=1)
        m.add(absy(sphere((wx, 106, 40), 5)), "#8f969c", mat=1, k=1)
    # roof: mast base plate and a little roof rack
    m.add(rbox((-120, 0, 249), (26, 26, 4), 2), "#8f969c", mat=1, k=2)
    m.add(absy(rbox((40, 70, 249), (110, 3, 3), 1.5)), "#8f969c", mat=1, k=2)
    van = build(m, voxel=2.0, target_tris=9000)

    # dish + mast, finer
    d = Model("dish")
    c = np.array([-120.0, 0, 304])
    d.add(capsule((-120, 0, 250), (-120, 0, 298), 5.5), "#8f969c", mat=1)
    d.add(sphere(c, 7.5), "#6c7882", mat=1, k=2)
    tilt = lambda f: xform(f, rot_deg_y=35, about=c)
    bowl = inter(shell(sphere(c + np.array([0, 0, 60]), 60), 1.6), lambda p: p[:, 2] - (c[2] + 20.3))
    d.add(tilt(bowl), "#f1f1ec", mat=1, k=1)
    d.add(tilt(torus(c + np.array([0, 0, 20.3]), 45.2, 2.2)), "#dcdcd6", mat=1, k=1)
    d.add(tilt(capsule(c, c + np.array([0, 0, 4]), 6)), "#6c7882", mat=1, k=2)
    for a in (90, 210, 330):
        rim = c + np.array([44 * np.cos(np.radians(a)), 44 * np.sin(np.radians(a)), 20])
        d.add(tilt(capsule(rim, c + np.array([0, 0, 33]), 1.4)), "#8f969c", mat=1, k=1)
    d.add(tilt(cyl(c + np.array([0, 0, 35]), 4.5, 4, round_=1.5)), "#d63a35", mat=1, k=1)
    dish = build(d, voxel=0.9, target_tris=3000)

    # ladder up the back, finer
    L = Model("ladder")
    for y in (-22, 22):
        L.add(capsule((-287, y, 62), (-287, y, 244), 2.4), "#b9c0c6", mat=1)
        for z in (70, 160, 238):
            L.add(capsule((-287, y, z), (-280, y, z), 1.8), "#b9c0c6", mat=1, k=1)
    L.add(row(capsule((0, -22, 0), (0, 22, 0), 1.8), (-287, 0, 80), 25, 7, axis=2), "#b9c0c6", mat=1, k=1)
    ladder = build(L, voxel=0.7, target_tris=1500)
    return _merge("SM_NewsVan", van, dish, ladder)


# ======================================================================= street furniture
def street_lamp():
    """Floor: pivot = pole base centre. Cobra-head streetlight: flared base (r 22), pole up to z ~545, an arm curving
    out along +X to the head. Head ~105 long (x ~117..224, y +-25, z ~578..605) around (172, 0, 592). The glowing
    warm lens (glow slot) on the head's underside is an ellipsoid centred (172, 0, 584) with radii (36, 19, 6); its
    lowest point is (172, 0, 578): put the spot light there, pointing down."""
    m = Model("SM_StreetLamp")
    m.add(frustum(0, 44, 22, 9), POLE, mat=1)
    m.add(cyl((0, 0, 4), 24, 4, round_=2), POLE, mat=1, k=3)
    m.add(torus((0, 0, 44), 9, 2.2), "#3a4741", mat=1, k=1.5)
    m.add(capsule((0, 0, 40), (0, 0, 540), 8, 6), POLE, mat=1, k=3)
    m.add(rbox((10, 0, 110), (2.5, 6, 9), 1.5), "#3a4741", mat=1, k=1)                     # access hatch
    arc = inter(torus((50, 0, 540), 50, 5.5, axis=1), box((-10, -10, 540), (50, 10, 600)))
    m.add(arc, POLE, mat=1, k=2)
    m.add(capsule((50, 0, 590), (128, 0, 593), 5.5), POLE, mat=1, k=2)
    m.sub(lambda p: p[:, 2], k=0.3)
    pole = build(m, voxel=1.1, target_tris=2600)
    # cobra head (finer): a flattened teardrop, a seam band, the lens underneath
    h = Model("head")
    head = smin(ellipsoid((178, 0, 593), (46, 25, 13)), ellipsoid((136, 0, 593), (20, 12, 9)), k=14)
    h.add(capsule((118, 0, 593), (130, 0, 593), 5.5), POLE, mat=1)
    h.add(head, "#5c6b64", mat=1, k=3)
    h.add(ellipsoid((172, 0, 584), (36, 19, 6)), WARM, mat=2, k=1)
    h.add(inter(skin(head, 0.6), lambda p: np.abs(p[:, 2] - 588) - 1.2), "#3a4741", mat=1, k=0.4)
    h.add(sphere((150, 0, 604), 3), "#3a4741", mat=1, k=2)                                 # photocell
    return _merge("SM_StreetLamp", pole, build(h, voxel=0.55, target_tris=2400))


def hydrant():
    """Floor: pivot bottom centre. Red fire hydrant ~76 tall (r 13 barrel, base flange r 18), yellow dome cap and nut,
    side nozzles on +-Y and a bigger pumper nozzle on +X."""
    m = Model("SM_Hydrant")
    R = "#d93a32"
    Y = "#ffc935"
    m.add(cyl((0, 0, 3.5), 18, 3.5, round_=1.5), R, mat=1)
    m.add(cyl((0, 0, 31), 13, 26, round_=3), R, mat=1, k=3)
    m.add(cyl((0, 0, 56), 16, 3, round_=1.5), R, mat=1, k=1.5)
    for a in range(0, 360, 60):
        ca, sa = np.cos(np.radians(a + 30)), np.sin(np.radians(a + 30))
        m.add(sphere((15.5 * ca, 15.5 * sa, 7.5), 2.2), "#b52c27", mat=1, k=0.6)
    m.add(ellipsoid((0, 0, 59), (14, 14, 12)), Y, mat=1, k=2)
    m.add(cyl((0, 0, 72), 4.2, 3, round_=1), Y, mat=1, k=1.5)
    m.add(absy(cyl((0, 15, 40), 5.5, 5, round_=1.5, axis=1)), R, mat=1, k=2)
    m.add(absy(cyl((0, 20, 40), 6.5, 1.8, round_=0.8, axis=1)), Y, mat=1, k=0.6)
    m.add(cyl((15, 0, 36), 7.5, 5, round_=1.5, axis=0), R, mat=1, k=2)
    m.add(cyl((20.5, 0, 36), 8.5, 2, round_=0.9, axis=0), Y, mat=1, k=0.6)
    m.add(cyl((22.5, 0, 36), 3, 1, round_=0.5, axis=0), "#c79a1d", mat=1, k=0.5)
    return build(m, voxel=0.5, target_tris=3000)


def mailbox():
    """Floor: pivot bottom centre. Blue street mailbox 50 x 50 (body x/y +-25), 125 tall: body z 22..100, half-round
    dome top curving front to back (axis along Y) up to z 125, four short legs, the pull-down slot door on the +X
    face at z ~88 with a chrome pull."""
    m = Model("SM_Mailbox")
    B = "#2f5fa8"
    m.add(rbox((0, 0, 61), (25, 25, 39), 3), B, mat=1)
    m.add(cyl((0, 0, 100), 25, 25, round_=3, axis=1), B, mat=1, k=2)
    m.add(absxy(capsule((20, 20, 3), (20, 20, 24), 2.6)), "#24467d", mat=1, k=2)
    m.add(absxy(rbox((20, 20, 1), (4, 4, 1), 0.8)), "#24467d", mat=1, k=1)
    m.add(rbox((0, 0, 22), (26, 26, 2), 1.5), "#24467d", mat=1, k=1)
    # slot door: a raised panel, a dark mouth and a chrome pull
    m.add(rbox((25.5, 0, 87), (1.2, 18, 9), 2), "#3a6fbe", mat=1, k=0.6)
    m.sub(rbox((27, 0, 83), (1.6, 13, 1.8), 0.8), k=0.4, col="#121620")
    m.add(capsule((27.6, -6, 91), (27.6, 6, 91), 1.4), CHROME, mat=1, k=0.4)
    # white label on the front, US-style eagle-ish blob suggestion
    m.add(rbox((25.6, 0, 60), (0.8, 13, 9), 1), "#f4f1ea", k=0.4)
    m.add(rbox((26.2, 0, 60), (0.6, 11, 1.6), 0.4), "#d63a35", k=0.2)
    m.sub(lambda p: p[:, 2], k=0.3)
    return build(m, voxel=0.6, target_tris=3000)


def news_box():
    """Floor: pivot bottom centre. Yellow newspaper vending box 45 (X) x 50 (Y), 100 tall on a dark plinth; the +X
    front has a window frame with a folded paper standing inside, the coin box with its slot top right, a pull
    handle below the window, red lid (top z ~101), red 'NEWS' lettering on both sides."""
    m = Model("SM_NewsBox")
    Y = "#f2bd2c"
    m.add(rbox((0, 0, 5), (20, 23, 5), 2), "#3b3f45", mat=1)
    m.add(rbox((0, 0, 55), (22.5, 25, 45), 3), Y, mat=1, k=2)
    m.add(rbox((0, 0, 98), (23.5, 26, 3), 2), "#d63a35", mat=1, k=1.5)                         # red lid
    m.sub(rbox((24, -3, 66), (6, 17, 16), 1.5), k=0.6, col="#2b2f38")                            # window well
    m.add(xform(rbox((18.5, -3, 66), (0.6, 14, 13), 0.5), rot_deg_y=-6, about=(18.5, -3, 54)), "#f4f1e6", k=0.4,
          paint=lambda p, c: c * np.where(((p[:, 2] % 2.6) < 0.9)[:, None] & (np.abs(p[:, 1] + 3) < 11)[:, None]
                                          & (p[:, 2] < 74)[:, None], 0.55, 1.0))                # the paper
    m.add(rbox((18.6, -3, 76), (0.5, 12, 2.6), 0.3), "#1f1f24", k=0.2)                            # its headline
    m.add(cut(rbox((23.2, -3, 66), (1.2, 18.5, 17.5), 1), rbox((23.2, -3, 66), (3, 15.5, 14.5))), "#c99a1e",
          mat=1, k=0.5)                                                                           # window frame
    m.add(rbox((23.5, 17.5, 82), (2.5, 6, 9), 1.5), "#a9b4bd", mat=1, k=1)                        # coin box
    m.sub(rbox((26.2, 17.5, 85), (1, 1, 3.2), 0.4), k=0.3, col="#111114")                         # coin slot
    m.add(sphere((26, 17.5, 77), 1.6), "#d63a35", mat=1, k=0.3)                                   # return button
    m.add(rbox((24.5, -3, 44), (1.5, 9, 2), 1), "#8f969c", mat=1, k=0.8)                          # pull handle
    body = build(m, voxel=0.45, target_tris=3500)
    words = [_text_mesh("news%d" % i, "NEWS", (0, s * 25, 74), (0, s, 0), 9, 0.85, "#c8322e", voxel=0.25)
             for i, s in enumerate((-1, 1))]
    return _merge("SM_NewsBox", body, *words)


def kiosk():
    """Floor: pivot = floor centre. Green newsstand kiosk 300 wide (Y +-150) x ~190 deep (X -90..~95 with the
    awning) x 272 tall (roof sign top). Walls: back x -90..-82, sides |y| 142..150, both z 0..240; roof z 240..252.
    Open front above the counter: counter block x -8..56, top slab x -6..64 at z 101..106 (top z ~106). Inside floor
    (a 3 cm deck) is clear from x -82 to -8, y -142..142; magazine racks hang on the inside walls above z 118 only.
    Striped awning from the header (z 200) sloping to x ~98, z ~174 at the scallops. 'NEWS' sign on the roof facing
    +X. A back door (grooves only) on the -X wall at y 40..100."""
    m = Model("SM_Kiosk")
    G = "#3f8a5a"
    Gd = "#2f6b45"
    m.add(rbox((-86, 0, 120), (4, 150, 120), 2.5), G)                                       # back wall
    m.add(absy(rbox((-17, 146, 120), (73, 4, 120), 2.5)), G, k=2)                           # side walls
    m.add(rbox((-17, 0, 1.5), (73, 146, 1.5), 1), "#6d5a48", k=1)                           # inside deck
    m.add(rbox((24, 0, 51), (32, 143, 51), 2.5), G, k=2)                                     # counter block
    m.add(rbox((29, 0, 103.5), (35, 147, 2.6), 1.5), "#d9b27c", k=1, paint=grain())          # counter top
    m.add(rbox((54, 0, 222), (5, 150, 22), 2.5), G, k=2)                                    # header
    m.add(rbox((59.5, 0, 230), (0.8, 140, 6), 0.6), CREAM, k=0.4)                           # header trim
    m.add(rbox((-14, 0, 246), (82, 156, 6), 4), Gd, k=2)                                    # roof
    m.add(rbox((-14, 0, 236), (79, 153, 3), 2), Gd, k=2)                                    # roof fascia
    m.add(rbox((40, 0, 261), (3.5, 105, 11), 3), CREAM, k=2)                                # sign board
    for y in (-80, 80):
        m.add(rbox((36, y, 254), (3, 3, 6), 1), Gd, k=1)
    # kick panel and corner trims
    m.add(rbox((56.6, 0, 12), (0.8, 142, 8), 0.6), Gd, k=0.4)
    m.add(absy(rbox((56, 146, 120), (5, 5, 120), 2)), Gd, k=1)
    m.add(rbox((40, 0, 112), (8, 70, 6), 1), Gd, k=1)                                     # counter-top rack
    for z in (16, 45, 74):                                                                 # front rack rails
        m.add(capsule((61, -140, z), (61, 140, z), 1.4), STEEL_D, mat=1, k=0.6)
    # a back door for the vendor (grooves only, so the collision stays a plain wall)
    m.sub(lambda p: np.maximum.reduce([np.abs(np.abs(p[:, 1] - 70) - 30) - 1.2, p[:, 0] + 88, p[:, 2] - 205]),
          k=0.6, col="#24533a")
    m.sub(lambda p: np.maximum.reduce([np.abs(p[:, 2] - 205) - 1.2, np.abs(p[:, 1] - 70) - 31, p[:, 0] + 88]),
          k=0.6, col="#24533a")
    m.add(sphere((-91, 48, 105), 2.6), "#c9a227", mat=1, k=0.6)                            # door knob
    m.sub(lambda p: p[:, 2], k=0.3)
    k_mesh = build(m, voxel=1.5, target_tris=5500)

    # the awning (finer): puffy alternating stripes sloping down from the header, scalloped edge
    a = Model("awning")
    ang = np.degrees(np.arctan2(17, 36))
    for i in range(12):
        y = -137.5 + i * 25
        col = "#2f8a55" if i % 2 == 0 else "#f6efdc"
        a.add(xform(rbox((77, y, 192), (20.5, 12.3, 2.2), 2.0), rot_deg_y=ang, about=(58, y, 200)), col, k=0.4)
        a.add(ellipsoid((95.8, y, 182.5), (2.2, 12.2, 8.5)), col, k=0.5)
    awning = build(a, voxel=0.8, target_tris=2600)

    # merchandise (finer): magazines on the front rack, a stepped rack on the counter, paper stacks, inside racks
    g = Model("merch")
    mag_front = xform(rbox((0, 0, 0), (1.3, 9, 13), 0.8), rot_deg_y=-8)
    for j, z in enumerate((26, 55, 84)):
        st = (59, -126, z)
        g.add(row(mag_front, st, 21, 13), "#ffffff", k=0.2, paint=row_paint(st, 21, 13, seed=j))
    mag_top = xform(rbox((0, 0, 0), (1.3, 8, 11), 0.8), rot_deg_y=-14)
    st = (50, -60, 117)
    g.add(row(mag_top, st, 17.2, 8), "#ffffff", k=0.2, paint=row_paint(st, 17.2, 8, seed=5))
    st = (37, -63, 128)
    g.add(row(mag_top, st, 18, 8), "#ffffff", k=0.2, paint=row_paint(st, 18, 8, seed=9))
    m = g
    papers = lambda p, c: c * np.where(((p[:, 2] % 1.4) < 0.45)[:, None], 0.8, 1.0)
    for y, h, rot in ((-112, 13, 6), (-88, 9, -4), (92, 15, 3), (116, 7, -7)):
        m.add(xform(rbox((30, y, 106 + h / 2), (15, 10, h / 2), 1), rot_deg_z=rot, about=(30, y, 106)), "#efeadc",
              k=0.5, paint=papers)
        m.add(xform(rbox((30, y, 106 + h + 0.6), (13.5, 8.5, 1.0), 0.5), rot_deg_z=rot, about=(30, y, 106)),
              "#f6f2e6", k=0.3, paint=lambda p, c: np.where((np.mod(p[:, 0], 4.5) < 1.4)[:, None], hexcol("#3a3a40"), c))
    # inside: racks of magazines on the side walls and the back wall, above the vendor's head height zone edges
    side = rbox((0, 0, 0), (8, 1.3, 11), 0.8)
    for j, z in enumerate((140, 176)):
        for s in (-1, 1):
            st = (-70, s * 140.2, z)
            m.add(row(side, st, 17.5, 4, axis=0), "#ffffff", k=0.2, paint=row_paint(st, 17.5, 4, axis=0, seed=j + s + 3))
        st = (-80.4, -105, z)
        m.add(row(rbox((0, 0, 0), (1.3, 8, 11), 0.8), st, 17.5, 13), "#ffffff", k=0.2,
              paint=row_paint(st, 17.5, 13, seed=j + 11))
        m.add(rbox((-79.5, 0, z - 12), (2.5, 120, 1.2), 0.6), "#2f6b45", k=0.5)
    merch = build(m, voxel=0.7, target_tris=4000)
    sign = _text_mesh("news", "NEWS", (43.5, 0, 261), (1, 0, 0), 15, 1.6, "#2f6b45", voxel=0.5)
    return _merge("SM_Kiosk", k_mesh, awning, merch, sign)


def phone_booth():
    """Floor: pivot = floor centre. Cherry-red phone booth, 106 x 106 footprint (plinth), 240 tall (roof dome top).
    Corner posts at (+-47, +-47) leave an 82 x 82 clear floor inside (|x|,|y| < 41; the plinth top is z 8). The +X
    side is an open doorway (x 41..53) between the posts, under the header. Glass panes (z 62..186) with mullions on
    -X, +Y and -Y over kick panels; the payphone hangs inside on the back (-X) wall at about (-40, 0, 150), handset on
    its +Y side. A glowing 'PHONE' header (glow slot) on all four sides at z ~192..214."""
    m = Model("SM_PhoneBooth")
    R = "#d8433b"
    Rd = "#b33530"
    m.add(rbox((0, 0, 4), (53, 53, 4), 2), "#5b5f66", mat=1)
    m.add(absxy(rbox((47, 47, 112), (6, 6, 104), 1.5)), R, mat=1, k=1.5)
    m.add(rbox((0, 0, 222), (56, 56, 6), 4), R, mat=1, k=2)
    m.add(ellipsoid((0, 0, 226), (50, 50, 14)), R, mat=1, k=4)
    m.add(cyl((0, 0, 238), 6, 2.5, round_=1.5), Rd, mat=1, k=2)
    # header band on all four sides with a lit panel
    for n in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        hb = rbox((n[0] * 48, n[1] * 48, 203), (4.5 if n[0] else 42, 42 if n[0] else 4.5, 13), 2)
        m.add(hb, R, mat=1, k=1)
        m.add(rbox((n[0] * 52.3, n[1] * 52.3, 203), (0.8 if n[0] else 36, 36 if n[0] else 0.8, 8.5), 0.6),
              "#fff4d6", mat=2, k=0.3)
    # kick panels, glass, mullions on the three closed sides
    for n in ((-1, 0), (0, 1), (0, -1)):
        ax = 0 if n[0] else 1
        h = lambda a, b: (a, b) if ax == 0 else (b, a)
        c = lambda d, z: (n[0] * d, n[1] * d, z)
        m.add(rbox(c(48, 35), h(3, 42) + (27,), 2), R, mat=1, k=1)
        m.add(rbox(c(48, 124), h(1.2, 41) + (62,), 0.6), "#a9d6e0", mat=1, k=0.4)
        for z in (93, 124, 155, 186):
            m.add(rbox(c(48, z), h(2.6, 42) + (2.2,), 1), R, mat=1, k=0.6)
        for t in (-14, 14):
            off = (t, 0) if ax == 1 else (0, t)
            m.add(rbox((n[0] * 48 + off[0], n[1] * 48 + off[1], 124), h(2.4, 1.8) + (62,), 0.8), R, mat=1, k=0.6)
    m.add(rbox((-45, 0, 142), (1.6, 23, 40), 2), "#ece6d6", mat=1, k=0.6)                    # phone backboard
    m.sub(lambda p: p[:, 2], k=0.3)
    booth = build(m, voxel=1.0, target_tris=6000)

    # the payphone, finer
    p = Model("payphone")
    p.add(rbox((-39, 0, 150), (5, 12, 21), 3), "#b9c0c7", mat=1)
    p.add(rbox((-33.8, 0, 160), (0.6, 7, 5), 0.5), "#2e3c6e", k=0.3)                         # instruction card
    p.add(row(row(sphere((0, 0, 0), 1.1), (0, -3, 0), 3, 3, axis=1), (-33.6, 0, 138), 3, 4, axis=2),
          "#2a2a30", mat=1, k=0.2)                                                             # keypad
    p.add(rbox((-34.2, 0, 132), (1, 8, 4.5), 0.8), "#8f969c", mat=1, k=0.3)                  # keypad bezel
    p.sub(rbox((-33.6, 6, 168), (1, 0.6, 2.4), 0.3), k=0.2, col="#111114")                    # coin slot
    p.add(rbox((-33.8, 0, 134.5), (0.4, 5, 0.4), 0.2), "#2a2a30", k=0.1)
    p.add(rbox((-35, 0, 125), (3.5, 6, 2.5), 1), "#8f969c", mat=1, k=0.6)                    # coin return
    p.sub(rbox((-31.5, 0, 125), (1.5, 4, 1.4), 0.5), k=0.3, col="#111114")
    p.add(rbox((-36, 13, 152), (4, 2, 7), 1), "#8f969c", mat=1, k=0.6)                       # hook
    p.add(capsule((-32, 15, 162), (-32, 15, 140), 2.2), INK, mat=1, k=1)                     # handset
    p.add(ellipsoid((-31, 15, 164), (4, 4, 3.2)), INK, mat=1, k=1.5)
    p.add(ellipsoid((-31, 15, 138), (4, 4, 3.2)), INK, mat=1, k=1.5)
    p.add(polyline([(-32, 15, 137), (-31, 12, 126), (-34, 8, 118), (-38, 4, 125), (-37, 2, 129)], 0.9), INK, k=0.5)
    phone = build(p, voxel=0.35, target_tris=1800)

    words = [_text_mesh("phone%d" % i, "PHONE", (n[0] * 53.1, n[1] * 53.1, 203), (n[0], n[1], 0), 10, 1.15,
                        "#3a1a18", voxel=0.35) for i, n in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1)))]
    return _merge("SM_PhoneBooth", booth, phone, *words)


def bench():
    """Floor: pivot = floor centre. City bench 180 long along Y (slats y +-90), seat faces +X, seat top at z 45
    (slats x -18..27), back leaning to z ~90 at x ~ -32. Black cast-iron ends at y +-80 with armrests."""
    m = Model("SM_Bench")
    I = "#2f3338"
    e = []
    e.append(capsule((27, 80, 4), (23, 80, 40), 4))
    e.append(capsule((-22, 80, 4), (-17, 80, 40), 4))
    e.append(capsule((-19, 80, 40), (27, 80, 40), 3.6))
    e.append(capsule((-17, 80, 40), (-30, 80, 90), 3.6))
    e.append(capsule((-24, 80, 64), (24, 80, 63), 3.4))
    e.append(capsule((24, 80, 63), (23, 80, 41), 3.4))
    ends = absy(smin(*e, k=4))
    m.add(ends, I, mat=1)
    m.add(absy(sphere((27, 80, 64), 4.6)), I, mat=1, k=2)
    m.add(absy(sphere((-30, 80, 91), 4.4)), I, mat=1, k=2)
    m.add(absxy(rbox((25, 80, 1.2), (6, 5, 1.2), 0.8)), I, mat=1, k=1.5)
    m.add(absy(rbox((-19.5, 80, 1.2), (6, 5, 1.2), 0.8)), I, mat=1, k=1.5)
    m.add(absy(torus((2, 80, 52), 6, 1.6, axis=1)), I, mat=1, k=1)                  # a little scroll
    for x in (21.5, 9.5, -2.5, -14):
        m.add(rbox((x, 0, 42.6), (5.2, 90, 2.4), 1.2), WOOD, k=0.6, paint=grain(seed=x))
    for z in (57, 70, 83):
        x = -17 - (z - 40) * 13 / 50 - 2.5
        m.add(xform(rbox((x, 0, z), (1.8, 90, 5), 1.2), rot_deg_y=-15, about=(x, 0, z)), WOOD, k=0.6,
              paint=grain(seed=z))
    for y in (-80, 80):                                                                # bolt heads
        for x in (21.5, 9.5, -2.5, -14):
            m.add(sphere((x, y, 45.2), 1.1), "#22252a", mat=1, k=0.3)
    m.sub(lambda p: p[:, 2], k=0.3)
    return build(m, voxel=0.7, target_tris=6000)


def dumpster():
    """Floor: pivot = floor centre. Chunky green dumpster 200 (Y +-103 with side sleeves +-108) x 126 (X), 131 tall
    at the closed lid: body z 17..127, two black lids hinged at the back (x -62): the +Y lid closed, the -Y lid
    propped open ~20 deg (front edge up to z ~175) showing trash bags. Casters (bottom z 0), fork sleeves on the
    sides, a few dents in the +X front."""
    m = Model("SM_Dumpster")
    G = "#3f7d4f"
    gr = chain(GRIME(0.14, 9, 2), lambda p, c: np.where((noise(p, 14, 5) > 0.72)[:, None] & (p[:, 2] < 60)[:, None],
                                                         c * 0.6 + hexcol("#7a4a2b") * 0.4, c))
    m.add(rbox((0, 0, 72), (60, 100, 55), 6), G, paint=gr)
    m.add(rbox((0, 0, 124), (63, 103, 4), 2.5), "#356b43", k=1.5, paint=gr)
    m.add(rbox((0, 0, 20), (62, 102, 4), 2.5), "#356b43", k=1.5, paint=gr)
    for y in (-60, -20, 20, 60):
        m.add(rbox((61, y, 72), (2.5, 3.5, 50), 1.5), "#356b43", k=1.5, paint=gr)         # front ribs
    m.add(absy(rbox((0, 103, 78), (44, 5, 9), 2)), "#356b43", k=1.5, paint=gr)          # fork sleeves
    m.sub(absy(rbox((0, 106, 78), (46, 3, 6), 1)), k=0.8, col="#1b2a20")
    for c in ((60, 35, 62), (58.5, -55, 92), (60, -10, 40)):                            # dents
        m.sub(sphere((c[0] + 14, c[1], c[2]), 14.5), k=4)
    m.sub(rbox((0, 0, 85), (55, 95, 45), 4), k=1.5, col="#1d261f")                      # hollow inside
    # trash bags
    for (x, y, z, r) in ((-20, -45, 112, 22), (15, -70, 108, 18), (20, -25, 113, 19), (-25, -78, 104, 16),
                         (-15, 40, 110, 20)):
        m.add(ellipsoid((x, y, z), (r, r * 0.9, r * 0.8)), "#26282c", mat=1, k=4)
        m.add(sphere((x, y, z + r * 0.8), 3), "#26282c", mat=1, k=2)
    # lids
    m.add(rbox((1, 51, 130), (63, 49, 2.6), 2), "#24262a", mat=1, k=0.8)
    m.add(xform(rbox((1, -51, 130), (63, 49, 2.6), 2), rot_deg_y=-20, about=(-62, 0, 128)), "#24262a", mat=1, k=0.8)
    m.add(capsule((-64, -100, 128), (-64, 100, 128), 2.6), "#2a2d31", mat=1, k=1)      # hinge bar
    # casters
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.add(rbox((sx * 46, sy * 84, 15.5), (7, 7, 1.5), 1), STEEL_D, mat=1, k=1)
            m.add(rbox((sx * 46, sy * 84, 11), (3.5, 6, 4), 1.5), STEEL_D, mat=1, k=1)
            m.add(cyl((sx * 46, sy * 84, 7), 7, 3, round_=1.5, axis=1), "#2a2a2e", k=0.8)
    return build(m, voxel=1.1, target_tris=8000)


# ======================================================================= the fake meteor and its crater
def meteor():
    """Floor: pivot = bottom centre. The FAKE meteor: a lumpy charred rock ~185 (X) x 180 (Y) x 140 tall with
    glowing orange cracks (glow slot) over its front and top. The back (-X) is sawn open behind x ~ -58 (a ragged
    hole ~120 across): a 5 cm fibreglass shell, pale inside, held up by a plywood brace (upright at x -50, crosspiece
    at z 55), and a paper price tag hanging on a string from the brace top at about (-56, 31, 83)."""
    m = Model("SM_Meteor")
    c0 = np.array([0, 0, 55.0])
    base = smin(ellipsoid((0, 0, 60), (88, 86, 74)), sphere((30, -30, 80), 52), sphere((-20, 35, 72), 50),
                sphere((15, 40, 40), 45), sphere((40, 10, 105), 34), k=24)
    rock = lambda p: base(p) - 9 * (fbm(p, 32, 3) - 0.5) - 3 * (noise(p, 9, 6) - 0.5)
    char = lambda p, c: np.clip(c * (0.75 + 0.55 * fbm(p, 18, 2))[:, None] +
                                (np.clip(fbm(p, 40, 8) - 0.55, 0, 1) * 0.35)[:, None] * hexcol("#5a3324"), 0, 1)
    m.add(rock, "#2b2725", paint=char)
    # cracks: polylines on a sphere around c0 projected outwards, carved 3.5 deep into the skin, glowing
    rng = np.random.default_rng(11)
    segs = []
    for s in range(9):
        az = rng.uniform(-110, 110)
        el = rng.uniform(-5, 60)
        pts = []
        for i in range(6):
            a, e = np.radians(az), np.radians(el)
            pts.append(c0 + 100 * np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]))
            az += rng.uniform(-22, 22)
            el += rng.uniform(-12, 18)
            el = min(el, 85)
        segs += [capsule(a, b, 0.0) for a, b in zip(pts[:-1], pts[1:])]

    def crack(p):
        v = p - c0
        L = np.maximum(_len(v), 1e-6)
        q = c0 + v / L[:, None] * 100
        d = segs[0](q)
        for g in segs[1:]:
            d = np.minimum(d, g(q))
        w = 2.4 + 1.2 * noise(p, 12, 4)
        return np.maximum(d * L / 100 - w, -(rock(p) + 3.5))
    m.sub(crack, k=0.8, col="#ff7a1a", mat=2)
    # hollow: 5 cm shell, open behind x ~ -58 (ragged edge)
    m.sub(lambda p: rock(p) + 5.0, k=1.0, col="#e6d7a8")
    m.sub(lambda p: p[:, 0] + 58 + 8 * (noise(p, 20, 1) - 0.5), k=1.0, col="#e6d7a8")
    m.sub(lambda p: p[:, 2], k=0.5)                                                  # flat bottom at z 0
    # plywood brace
    ply = "#d9b27c"
    m.add(rbox((-50, 0, 56), (1.8, 9, 54), 0.6), ply, k=0.4, paint=grain((0.3, 1, 0.1), 0.25, 2))
    m.add(rbox((-47.5, 0, 55), (1.8, 60, 8), 0.6), ply, k=0.4, paint=grain((0.3, 0.1, 1), 0.25, 3))
    m.add(xform(rbox((-45, 0, 58), (1.8, 6, 50), 0.6), rot_deg_x=38, about=(-45, 0, 58)), ply, k=0.4,
          paint=grain((0.3, 1, 0.1), 0.25, 4))
    for y in (-60, 60):
        m.add(rbox((-44, y, 55), (5, 5, 7), 0.6), "#c49a63", k=0.6)                 # blocks glued to the shell
    rock_mesh = build(m, voxel=1.1, target_tris=9000)

    # the price tag, fine
    t = Model("tag")
    t.add(polyline([(-52, 6, 108), (-54.5, 18, 99), (-56, 30, 88)], 0.35), "#f4f1ea", k=0.3)
    tag = xform(rbox((-56, 31, 83), (0.35, 5.5, 3.6), 0.3), rot_deg_x=-12, about=(-56, 30, 88))
    t.add(tag, "#f3e2b5", k=0.2)
    t.add(torus((-56, 27.5, 86.4), 0.9, 0.3, axis=0), "#c9b58a", k=0.2)
    t.add(xform(rbox((-56.5, 32.5, 82.3), (0.2, 3, 0.7), 0.1), rot_deg_x=-12, about=(-56, 30, 88)), "#d63a35",
          k=0.1)
    tag_mesh = build(t, voxel=0.18, target_tris=900, ao=False)
    return _merge("SM_Meteor", rock_mesh, tag_mesh)


def crater():
    """Floor: pivot = centre at ground level. Impact crater for asphalt: rim ring ~525 across (outer foot r ~262),
    crest r ~225 at z ~40, scorched black floor at z ~2 inside r ~120, broken asphalt slabs tipped up round the rim
    (up to z ~80). Base runs down to z -3 so it can sit slightly sunk."""
    m = Model("SM_Crater")

    def h(p):
        r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2)
        s = lambda a, b: np.clip((r - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((r - a) / (b - a), 0, 1) * 1.0)
        up = s(110, 222)
        down = s(228, 266)
        hh = 2 + 38 * up - 46 * down
        return hh + (noise(p * np.array([1, 1, 0]), 30, 2) - 0.5) * 10 * up * (1 - down)

    ground = lambda p: np.maximum.reduce([(p[:, 2] - h(p)) * 0.55, -(p[:, 2] + 3),
                                          np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2) - 268])

    def scorch(p, c):
        r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2)
        t1 = np.clip((r - 60) / 140, 0, 1)[:, None]
        t2 = np.clip((r - 215) / 45, 0, 1)[:, None]
        inner = hexcol("#161413") * (1 - t1) + hexcol("#4a3e36") * t1
        out = inner * (1 - t2) + hexcol(ASPHALT) * t2
        return out * (0.8 + 0.4 * noise(p, 7, 3))[:, None]
    m.add(ground, "#3a3530", paint=scorch)
    rng = np.random.default_rng(4)
    for i in range(16):
        a = i * 22.5 + rng.uniform(-6, 6)
        r = rng.uniform(208, 238)
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
        c = np.array([r * ca, r * sa, rng.uniform(36, 46)])
        half = (rng.uniform(22, 34), rng.uniform(18, 30), 6)
        line = i in (3, 11)
        paint = chain(GRIME(0.18, 5, i), (lambda p, col, c=c, a=a: np.where(
            (np.abs((p[:, 0] - c[0]) * -np.sin(np.radians(a)) + (p[:, 1] - c[1]) * np.cos(np.radians(a))) < 4)[:, None],
            hexcol("#e8c23a"), col)) if line else (lambda p, col: col))
        slab = xform(rbox(c, half, 2.5), rot_deg_z=a, rot_deg_y=rng.uniform(35, 65), about=c)
        m.add(slab, ASPHALT, k=2.5, paint=paint)
    for i in range(10):                                                                   # rubble
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(140, 200)
        m.add(xform(rbox((r * np.cos(a), r * np.sin(a), 20), (6, 5, 4), 1.5), rng.uniform(0, 90), rng.uniform(-30, 30),
                    about=(r * np.cos(a), r * np.sin(a), 20)), ASPHALT, k=2, paint=GRIME(0.2, 4, i))
    m.sub(lambda p: p[:, 2] + 3, k=0.5)
    return build(m, voxel=2.0, target_tris=8000)


# ======================================================================= news crew gear
def film_light():
    """Floor: pivot = floor centre between the tripod feet (feet at r ~62). Film light on a black stand, ~225 tall at
    the handle top. The lamp head (box ~44 x 38 x 36 with four barn doors opened outward) points along +X and is
    tilted down 15 deg about its yoke pivot (0, 0, 200). Lens (glow slot) front centre at (25.4, 0, 193.2); the light
    points along (0.966, 0, -0.259). A sandbag sits on the +Y leg; a cable runs from the head to the floor."""
    m = Model("SM_FilmLight")
    K = "#2b2c30"
    piv = np.array([0, 0, 200.0])
    for a in (0, 120, 240):
        ca, sa = np.cos(np.radians(a + 90)), np.sin(np.radians(a + 90))
        m.add(capsule((ca * 8, sa * 8, 92), (ca * 62, sa * 62, 2), 2.2), K, mat=1, k=2)
        m.add(capsule((ca * 5, sa * 5, 60), (ca * 33, sa * 33, 47), 1.4), K, mat=1, k=1)   # braces
        m.add(sphere((ca * 62, sa * 62, 2), 2.8), "#1d1e21", k=1)
    m.add(cyl((0, 0, 96), 6, 8, round_=2), K, mat=1, k=2)
    m.add(capsule((0, 0, 50), (0, 0, 96), 3.2), K, mat=1, k=2)
    m.add(capsule((0, 0, 100), (0, 0, 172), 2.6), "#c9cfd4", mat=1, k=1.5)               # riser
    m.add(cyl((0, 0, 140), 4.5, 3, round_=1), K, mat=1, k=1)
    m.add(capsule((4, 0, 140), (11, 0, 140), 1.4), "#c9a227", mat=1, k=0.5)               # knob
    m.add(cyl((0, 0, 174), 4.5, 3, round_=1), K, mat=1, k=1)
    # yoke
    m.add(capsule((0, 0, 176), (0, 0, 180), 3), K, mat=1, k=1)
    m.add(rbox((0, 0, 180), (3, 24, 2), 1), K, mat=1, k=1)
    m.add(absy(rbox((0, 23, 191), (3, 2, 11), 1)), K, mat=1, k=1)
    m.add(absy(cyl((0, 25.5, 200), 5, 1.5, round_=0.6, axis=1)), "#c9a227", mat=1, k=0.5)
    # head, tilted about the yoke pivot
    tilt = lambda f: xform(f, rot_deg_y=15, about=piv)
    m.add(tilt(rbox(piv + np.array([0, 0, 0]), (22, 19, 18), 4)), "#36383d", mat=1, k=1)
    m.add(tilt(rbox(piv + np.array([-16, 0, 0]), (8, 16, 15), 3)), K, mat=1, k=2)
    for z in (-8, -3, 2, 7):                                                              # cooling fins on top
        m.add(tilt(rbox(piv + np.array([z, 0, 18.5]), (1, 15, 2), 0.6)), K, mat=1, k=0.5)
    m.add(tilt(capsule(piv + np.array([-10, 0, 21]), piv + np.array([10, 0, 21]), 1.6)), K, mat=1, k=0.6)
    m.add(tilt(capsule(piv + np.array([-10, 0, 18]), piv + np.array([-10, 0, 21]), 1.4)), K, mat=1, k=0.5)
    m.add(tilt(capsule(piv + np.array([10, 0, 18]), piv + np.array([10, 0, 21]), 1.4)), K, mat=1, k=0.5)
    m.add(tilt(cyl(piv + np.array([22.5, 0, 0]), 15, 1.2, round_=0.6, axis=0)), "#5a5d63", mat=1, k=0.4)
    m.add(tilt(ellipsoid(piv + np.array([24.5, 0, 0]), (1.8, 13.5, 13.5))), "#fff2cf", mat=2, k=0.4)
    # barn doors: top/bottom wide, sides narrow, hinged at the front edges, opened out ~30 deg
    hf = piv + np.array([23, 0, 0])
    for s in (-1, 1):
        d = rbox(hf + np.array([9, 0, s * 18.5]), (9, 18, 1.1), 0.6)
        m.add(tilt(xform(d, rot_deg_y=-s * 30, about=hf + np.array([0, 0, s * 18]))), K, mat=1, k=0.4)
        d = rbox(hf + np.array([7, s * 19.5, 0]), (7, 1.1, 16), 0.6)
        m.add(tilt(xform(d, rot_deg_z=s * 28, about=hf + np.array([0, s * 19, 0]))), K, mat=1, k=0.4)
    # cable and sandbag
    m.add(polyline([(-18, 0, 196), (-26, -4, 170), (-22, -8, 120), (-14, -10, 60), (-20, -14, 12), (-40, -30, 2),
                    (-70, -28, 2)], 1.5), "#1d1e21", k=1.5)
    m.add(ellipsoid((0, 46, 20), (14, 10, 6.5)), "#c2a46a", k=2, paint=GRIME(0.15, 3, 2))
    m.add(capsule((-12, 46, 22), (12, 46, 22), 1.5), "#8a744b", k=1)
    m.sub(lambda p: p[:, 2], k=0.3)
    return build(m, voxel=0.7, target_tris=6000)


def tv_camera():
    """Floor: pivot = floor centre between the tripod feet (r ~52). TV studio camera ~170 tall (viewfinder top;
    the body top is z ~152): pan head at z ~112,
    camera body x -32..30, z 116..152, lens barrel out to x ~72 (lens glass faces +X at x ~71, z 132), viewfinder on
    the back left, two pan handles reaching back (-X), red tally light (glow) on top at (22, 0, 157)."""
    m = Model("SM_TVCamera")
    K = "#2b2c30"
    BODY = "#5d6878"
    for a in (0, 120, 240):
        ca, sa = np.cos(np.radians(a + 60)), np.sin(np.radians(a + 60))
        m.add(capsule((ca * 7, sa * 7, 100), (ca * 52, sa * 52, 3), 2.4), K, mat=1, k=2)
        m.add(capsule((ca * 4, sa * 4, 55), (ca * 28, sa * 28, 45), 1.5), K, mat=1, k=1)
        m.add(cyl((ca * 52, sa * 52, 3), 4, 3, round_=1.2), "#1d1e21", k=1)
    m.add(capsule((0, 0, 40), (0, 0, 104), 3.6), "#9aa3ab", mat=1, k=2)
    m.add(cyl((0, 0, 108), 9, 4, round_=2), K, mat=1, k=2)                                 # pan head
    m.add(rbox((0, 0, 114), (16, 11, 3), 1.5), K, mat=1, k=1.5)
    # body
    m.add(rbox((-1, 0, 134), (31, 15, 18), 6), BODY, mat=1, k=2)
    m.add(rbox((-1, 0, 134), (31.6, 15.6, 3), 1.5), "#d63a35", mat=1, k=0.6)              # red station band
    m.add(rbox((-33, 0, 136), (2, 11, 12), 2), K, mat=1, k=1)                              # back panel
    m.add(cyl((38, 0, 132), 12, 9, round_=2, axis=0), K, mat=1, k=2)                       # lens barrel
    m.add(cyl((52, 0, 132), 11, 6, round_=2, axis=0), "#3a3c42", mat=1, k=1)
    for x in (44, 50, 56):
        m.add(cyl((x, 0, 132), 11.6, 0.9, round_=0.4, axis=0), "#1d1e21", mat=1, k=0.4)    # focus rings
    m.add(cyl((65, 0, 132), 14.5, 7, round_=2, axis=0), K, mat=1, k=1.5)                   # hood
    m.sub(cyl((70, 0, 132), 12.5, 5, axis=0), k=0.6, col="#141518")
    m.add(ellipsoid((65.5, 0, 132), (2, 10, 10)), "#3b5f86", mat=1, k=0.5)                 # glass
    m.add(sphere((63, -4, 136), 2), "#cfe3f5", mat=2, k=0.3)                               # glint
    # viewfinder (back, -Y side), top handle, tally
    m.add(rbox((-22, -10, 162), (12, 10, 8), 3), K, mat=1, k=1.5)
    m.add(capsule((-22, -10, 152), (-22, -10, 156), 2.5), K, mat=1, k=1)
    m.add(rbox((-34.5, -10, 162), (1, 8, 6), 1), "#2a3c55", mat=2, k=0.4)                  # its little screen
    m.add(capsule((-5, 4, 156), (14, 4, 156), 2.2), K, mat=1, k=1)
    m.add(capsule((-5, 4, 152), (-5, 4, 156), 1.8), K, mat=1, k=0.6)
    m.add(capsule((14, 4, 152), (14, 4, 156), 1.8), K, mat=1, k=0.6)
    m.add(rbox((22, 0, 154), (3, 3, 2.5), 1), K, mat=1, k=0.8)
    m.add(sphere((22, 0, 157.5), 3.2), "#ff3b30", mat=2, k=0.6)
    # pan handles
    m.add(absy(capsule((-12, 11, 114), (-62, 22, 98), 2.2)), "#9aa3ab", mat=1, k=1.5)
    m.add(absy(capsule((-62, 22, 98), (-74, 24, 95), 3)), "#1d1e21", k=0.8)
    # cable out of the back
    m.add(polyline([(-34, 6, 126), (-42, 10, 100), (-40, 14, 50), (-50, 20, 4), (-80, 26, 3)], 1.6), "#1d1e21", k=1.5)
    m.sub(lambda p: p[:, 2], k=0.3)
    return build(m, voxel=0.7, target_tris=6000)


def traffic_light():
    """Floor: pivot = pole base centre. Corner traffic light: pole (r ~8) up to z 330 with a mustard 3-lamp box on
    top (x -11..23, y +-17), backplate front at x 25, z 329..421 (box top 422; visors reach x ~37). Lamp lenses
    centred at (25, 0, z) for z 398
    (red, lit, glow slot), 375 (amber, dark), 352 (green, dark). A push-button box on the pole at z ~110 facing +X."""
    m = Model("SM_TrafficLight")
    Y = "#e2b13c"
    m.add(frustum(0, 30, 17, 8), POLE, mat=1)
    m.add(cyl((0, 0, 3), 19, 3, round_=1.5), POLE, mat=1, k=2)
    m.add(capsule((0, 0, 25), (0, 0, 336), 7.5, 6.5), POLE, mat=1, k=2)
    m.add(cyl((0, 0, 330), 12, 3, round_=1.5), POLE, mat=1, k=2)
    # push-button box
    m.add(rbox((10, 0, 110), (4, 7, 10), 2), Y, mat=1, k=1.5)
    m.add(cyl((14.5, 0, 112), 2.6, 1, round_=0.5, axis=0), "#c9cfd4", mat=1, k=0.4)
    m.add(rbox((14.4, 0, 104), (0.4, 5, 2.4), 0.3), "#f4f1ea", k=0.2)
    m.sub(lambda p: p[:, 2], k=0.3)
    pole = build(m, voxel=0.9, target_tris=2500)
    # the lamp box, finer
    b = Model("box")
    b.add(rbox((6, 0, 375), (17, 17, 45), 5), Y, mat=1)
    b.add(rbox((24, 0, 375), (1.2, 19, 46), 2.5), "#1d1e21", k=0.5)                       # backplate front
    for z, col, mt in ((398, "#ff3b30", 2), (375, "#6b5520", 1), (352, "#1e4a35", 1)):
        b.add(ellipsoid((25, 0, z), (3, 9.5, 9.5)), col, mat=mt, k=0.5)
        hood = inter(cut(cyl((31, 0, z), 12.6, 6.5, axis=0), cyl((31, 0, z), 10.2, 12, axis=0)),
                     lambda p, z=z: (z - 2) - p[:, 2])
        b.add(hood, "#1d1e21", mat=1, k=0.6)
    b.add(cyl((6, 0, 421), 8, 1.5, round_=0.8), Y, mat=1, k=1)
    return _merge("SM_TrafficLight", pole, build(b, voxel=0.45, target_tris=3200))


def parking_meter():
    """Floor: pivot = bottom centre. Parking meter ~130 tall: pipe post to z ~95, grey head (z 95..130) with a dark
    glass dome window on +X showing a red EXPIRED flag, coin slot and a twist knob below the window."""
    m = Model("SM_ParkingMeter")
    G = "#9aa3ab"
    m.add(cyl((0, 0, 2), 8, 2, round_=1), "#6c7882", mat=1)
    m.add(capsule((0, 0, 5), (0, 0, 96), 3.6), "#6c7882", mat=1, k=1.5)
    m.add(rbox((0, 0, 98), (8, 9, 6), 2.5), G, mat=1, k=2)
    m.add(ellipsoid((0, 0, 115), (11, 12, 15)), G, mat=1, k=3)
    m.add(ellipsoid((8, 0, 118), (5, 9.5, 10)), "#28303d", mat=1, k=0.8)                   # window
    win = ellipsoid((8.3, 0, 118), (5, 9.5, 10))
    flag = lambda p: np.minimum(rbox((10, 2, 116), (4, 5, 2.4), 0.6)(p), rbox((10, -3.5, 120), (4, 1, 5), 0.4)(p))
    m.add(inter(flag, win), "#e0413f", k=0.3)                                             # EXPIRED flag
    m.add(rbox((10, 0, 101.5), (1.4, 4, 1.4), 0.6), "#b8bec4", mat=1, k=0.4)
    m.sub(rbox((11.2, 0, 101.5), (0.8, 2.2, 0.4), 0.2), k=0.2, col="#111114")              # coin slot
    m.add(cyl((10.5, 0, 96), 3, 1.2, round_=0.5, axis=0), "#b8bec4", mat=1, k=0.5)
    m.add(rbox((12, 0, 96), (0.6, 3.2, 0.9), 0.3), "#b8bec4", mat=1, k=0.3)                # knob grip
    m.add(cyl((0, 0, 129), 5, 1.5, round_=0.7), "#6c7882", mat=1, k=1)
    m.sub(lambda p: p[:, 2], k=0.3)
    return build(m, voxel=0.4, target_tris=2500)


def manhole():
    """Floor: pivot = centre of the bottom face (z 0). Cast-iron manhole cover, 72 across, 3 thick: a disc to z 2.5
    with a raised square grid and a centre ring, and a small rim; top z 3."""
    m = Model("SM_Manhole")
    Ir = "#4b4d52"
    m.add(cyl((0, 0, 1.25), 36, 1.25, round_=0.6), Ir, mat=1, paint=GRIME(0.15, 5, 3))

    def grid(p):
        gx = np.abs(np.mod(p[:, 0] + 3.5, 7) - 3.5) - 0.8
        gy = np.abs(np.mod(p[:, 1] + 3.5, 7) - 3.5) - 0.8
        g = np.minimum(gx, gy)
        r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2)
        inside = np.maximum(r - 30, 12 - r)
        return np.maximum.reduce([g, inside, np.abs(p[:, 2] - 2.5) - 0.5])
    m.add(grid, Ir, mat=1, k=0.2, paint=GRIME(0.15, 5, 3))
    m.add(torus((0, 0, 2.5), 10, 0.5), Ir, mat=1, k=0.2)
    m.add(torus((0, 0, 2.5), 31, 0.5), Ir, mat=1, k=0.2)
    m.add(torus((0, 0, 2.5), 35, 0.5), "#3e4045", mat=1, k=0.2)
    m.add(cyl((0, 0, 2.5), 5, 0.5, round_=0.3), Ir, mat=1, k=0.2)
    for a in (0, 180):                                                                   # pry notches
        m.sub(sphere((34 * np.cos(np.radians(a)), 34 * np.sin(np.radians(a)), 3), 1.6), k=0.2, col="#232428")
    return build(m, voxel=0.25, target_tris=6000, ao_scale=0.15)


def ladder():
    """Wall: pivot = bottom centre between the rails, ground level. Galvanised wall ladder: two rails at y +-25
    (x 0, about 6 x 3 flat bar) from z 0 to 480, round rungs every 30 (z 30..450), wall brackets back to the wall
    plane x = -12 at z 60, 180, 300, 420 (flanges are on that plane)."""
    m = Model("SM_Ladder")
    G = "#a9b0b5"
    gp = GRIME(0.12, 7, 2)
    m.add(absy(rbox((0, 25, 240), (3, 1.6, 240), 1.2)), G, mat=1, paint=gp)
    m.add(row(capsule((0, -25, 0), (0, 25, 0), 1.7), (0, 0, 30), 30, 15, axis=2), "#b9c0c4", mat=1, k=0.6, paint=gp)
    for z in (60, 180, 300, 420):
        m.add(absy(rbox((-6, 25, z), (6, 1.4, 2.5), 0.8)), G, mat=1, k=0.6, paint=gp)
        m.add(absy(rbox((-11, 25, z), (1, 4.5, 6), 0.6)), G, mat=1, k=0.6, paint=gp)
        m.add(absy(sphere((-10, 25, z + 3.5), 1)), "#8d949a", mat=1, k=0.3)
        m.add(absy(sphere((-10, 25, z - 3.5), 1)), "#8d949a", mat=1, k=0.3)
    return build(m, voxel=0.6, target_tris=6500, ao_scale=0.4)


STREET_BUILDERS = {
    "SM_CarTeal": car_teal, "SM_CarRed": car_red, "SM_CarCream": car_cream, "SM_NewsVan": news_van,
    "SM_StreetLamp": street_lamp, "SM_Hydrant": hydrant, "SM_Mailbox": mailbox, "SM_NewsBox": news_box,
    "SM_Kiosk": kiosk, "SM_PhoneBooth": phone_booth, "SM_Bench": bench, "SM_Dumpster": dumpster,
    "SM_Meteor": meteor, "SM_Crater": crater, "SM_FilmLight": film_light, "SM_TVCamera": tv_camera,
    "SM_TrafficLight": traffic_light, "SM_ParkingMeter": parking_meter, "SM_Manhole": manhole, "SM_Ladder": ladder,
}
