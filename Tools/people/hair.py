"""Hair, hats, facial hair and glasses for blueprint heads. Each takes the Head being built (see heads.py) and adds
layers to its solid. Everything is placed from the skull's own surface, so any style fits any head shape.
"""
import numpy as np

from solid import (union, offset, sub, clip, half, plane, slab, rcone, limb, oriented, squircle, mottle,
                   sphere, ellipsoid, rbox, capsule, torus, hexcol, fbm, noise, MATTE, GLOSS, GLOW, SKIN, CLOTH)
from body import lerp, unit, shade


def _hairline(h, front_up=4.6, nape=0.20, side_drop=0.0, burns=3.0):
    """Where hair grows: over the top above the forehead line, and down the sides and back behind the temples to
    the nape, with a sideburn in front of each ear."""
    from solid import smin
    zf = h.z_e + h.r_e + front_up
    zn = h.chin + h.H * nape
    y_ear = h.C[1] - h.D * 0.07
    y1 = y_ear + 2.2 + side_drop

    def f(p):
        top = zf - p[:, 2]                                             # above the forehead line
        back = np.maximum(p[:, 1] - y1, zn - p[:, 2] + np.clip(p[:, 1] - (y_ear - h.D * 0.25), 0, None) * 0.35)
        d = smin(top, back, 2.2)
        if burns > 0:
            burn = np.maximum(np.maximum(p[:, 1] - (y1 + 2.4), (y1 - 1.0) - p[:, 1]), (h.z_e - burns) - p[:, 2])
            d = smin(d, burn, 1.0)
        return d
    return f


def hair_paint(col, seed=3.0, streak=None):
    c = hexcol(col) if isinstance(col, str) else np.asarray(col, float)
    st = streak if isinstance(streak, dict) else ({"color": streak} if streak else None)

    def paint(p, base):
        grain = 0.86 + 0.28 * fbm(p * np.array([1.0, 1.0, 2.2]), 2.2, seed)[:, None]
        out = base * grain
        if st:
            # streaks of another colour (a grey streak) combed front to back: soft bands across the head at each x
            # (cm from the middle, + = their left), their edges a little ragged along the comb
            hw = st.get("w", 3.0) * 0.5
            xs = st.get("x", 5.0)
            xs = xs if isinstance(xs, (list, tuple)) else [xs]
            x = p[:, 0] + (noise(p * np.array([1.0, 0.25, 1.0]), 1.4, seed + 7.0) - 0.5) * hw * 0.9
            t = np.zeros(len(p))
            for x0 in xs:
                t = np.maximum(t, np.clip(1.6 * (1 - np.abs(x - x0) / hw), 0, 1))
            t = (t * t * (3 - 2 * t))[:, None]
            out = out * (1 - t) + hexcol(st.get("color", "#c9c9cf")) * grain * t
        return out
    return paint


def add_hair(h):
    hr = h.hd.get("hair") or {}
    style = hr.get("style") or "none"
    if style in ("none", "bald"):
        return
    S, W, H, D, C = h.solid, h.W, h.H, h.D, h.C
    col = hr.get("color", "#2b1d16")
    hp = hair_paint(col, streak=hr.get("streak"))
    vol = hr.get("volume", 1.0)
    add = lambda name, fn, k=0.6, bias=0.2, c=col: S.add(name, fn, c, mat=MATTE, k=k, paint=hp, bias=bias)
    line = _hairline(h)
    if style == "buzz":
        add("hair", clip(offset(h.skull, 0.32), line), k=0.2)
    elif style in ("short", "side_part", "bun", "pony", "slick", "quiff"):
        add("hair", clip(offset(h.skull, 1.0 * vol), line))
        topz = h.top(0, C[1])
        if style == "side_part":
            sx = hr.get("side", 1)
            add("swoop", ellipsoid((sx * W * 0.12, C[1] + D * 0.20, topz - 1.2), (W * 0.36, D * 0.30, 3.2 * vol)), k=2.0)
        if style == "quiff":
            add("quiff", ellipsoid((0, C[1] + D * 0.30, topz + 0.5), (W * 0.30, D * 0.22, 4.6 * vol)), k=2.2)
        if style == "slick":
            # combed straight back: a low sweep over the crown and a small widow's peak
            add("back", ellipsoid((0, C[1] - D * 0.16, topz - 2.6), (W * 0.40, D * 0.40, 3.4 * vol)), k=2.5)
            zf = h.z_e + h.r_e + 4.4
            add("peak", rcone((0, h.front(0, zf) + 0.1, zf + 0.6), (0, h.front(0, zf - 1.6) + 0.1, zf - 1.6), 1.6, 0.5), k=1.2)
        if style == "bun":
            add("bun", sphere((0, C[1] - D * 0.30, topz + 2.5), W * 0.19 * vol), k=1.5)
        if style == "pony":
            zb = h.chin + H * 0.62
            yb = h.back(0, zb)
            add("pony", limb([(0, yb + 1.0, zb), (0, yb - 5.0, zb - 2.5), (0, yb - 6.0, zb - 11.0)], [3.2, 3.6, 2.0], k=1.5), k=1.2)
    elif style in ("balding", "combover"):
        ring = clip(clip(offset(h.skull, 0.95 * vol), line), half(2, h.chin + H * 0.80, keep_above=False), 1.2)
        add("hair", ring)
        if style == "combover":
            zt = h.chin + H * 0.74
            for i in range(5):
                y = C[1] + D * (0.26 - i * 0.13)
                xa, xb = h.side(y, zt) + 0.6, -h.side(y, zt) * 0.55
                pts = []
                for t in np.linspace(0, 1, 6):
                    x = xa + (xb - xa) * t
                    pts.append((x, y, h.top(x, y) + 0.25))
                add("strand", limb(pts, [0.75] * 6, k=0.3), k=0.25, bias=0.3)
    elif style in ("bob", "long"):
        lo = _hairline(h, front_up=4.2, nape=0.02 if style == "long" else 0.10, side_drop=3.0, burns=0)
        shell = clip(offset(h.skull, 1.9 * vol), lo)
        # keep the face open: nothing in front of the ears below the fringe
        face = lambda p: np.maximum((C[1] + D * 0.04) - p[:, 1], p[:, 2] - (h.z_e + h.r_e + 5.2))
        add("hair", sub(shell, face), k=0.8)
        # fringe across the forehead
        zf = h.z_e + h.r_e + 4.9
        pts = [(x, h.front(x, zf) + 0.5, zf + 1.2 - abs(x) * 0.08) for x in np.linspace(-W * 0.40, W * 0.40, 7)]
        add("fringe", limb(pts, [2.0 * vol] * 7, k=0.6), k=1.2)
        if style == "long":
            for sx in (1, -1):
                add("lock", limb([(sx * (h.side(C[1] - 2, h.chin + H * 0.3) + 0.8), C[1] - 3.0, h.chin + H * 0.35), (sx * (W * 0.42), C[1] - 2.0, h.chin - 4.0)], [3.0, 2.0]), k=1.5)
    elif style in ("afro", "curly_top", "curls"):
        rng = np.random.default_rng(hr.get("seed", 7))
        pts = []
        n = 46 if style == "afro" else 30
        for i in range(n * 6):
            v = rng.normal(size=3)
            v /= np.linalg.norm(v)
            if v[2] < (0.05 if style == "afro" else 0.45):
                continue
            if v[1] > 0.55 and v[2] < 0.6:
                continue                      # leave the face clear
            pts.append(v)
            if len(pts) >= n:
                break
        rr = W * (0.150 if style == "afro" else 0.115) * vol
        lumps = []
        for v in pts:
            base = h._probe(h.skull, C + (0, 0, H * 0.12), v)
            c = C + (0, 0, H * 0.12) + v * (base + rr * (0.35 if style == "afro" else 0.15))
            lumps.append(sphere(tuple(c), rr * rng.uniform(0.85, 1.15)))
        add("hair", union(*lumps, k=1.0), k=1.2)
        if style != "curly_top":
            add("under", clip(offset(h.skull, 0.8), line), k=0.8)
    elif style == "mop":
        add("hair", clip(offset(h.skull, 2.4 * vol), _hairline(h, front_up=2.2, nape=0.16, burns=0)), k=1.0)


def add_facial(h):
    fc = h.hd.get("facial") or {}
    style = fc.get("style")
    if not style:
        return
    S, W, H, D, C = h.solid, h.W, h.H, h.D, h.C
    col = fc.get("color", (h.hd.get("hair") or {}).get("color", "#3b2618"))
    hp = hair_paint(col, 5.0)
    mo = h.hd.get("mouth", {})
    z_m = h.chin + H * mo.get("z", 0.185)
    mw = mo.get("w", W * 0.2)
    size = fc.get("size", 1.0)
    if style in ("stache", "walrus", "handlebar"):
        z0 = z_m + 2.3
        for sx in (1, -1):
            a = np.array([sx * 0.4, h.front(0.4, z0) + 0.9, z0 + 0.5])
            xb = sx * (mw + (1.8 if style != "stache" else 1.0)) * size
            zb = z0 - (2.6 if style == "walrus" else 1.3) * size + (2.4 if style == "handlebar" else 0.0)
            b = np.array([xb, h.front(xb, zb) + 0.5, zb])
            S.add("stache", rcone(tuple(a), tuple(b), (1.7 if style == "walrus" else 1.35) * size, 0.75 * size), col, mat=MATTE, k=0.5, paint=hp, bias=0.4)
    if style in ("beard", "goatee", "chinstrap"):
        if style == "goatee":
            S.add("beard", ellipsoid((0, h.front(0, h.chin + 2.5) + 0.2, h.chin + 2.4), (3.4 * size, 2.2, 3.4 * size)), col, mat=MATTE, k=0.9, paint=hp, bias=0.3)
        else:
            top = h.chin + H * (0.30 if style == "beard" else 0.13)
            zone = lambda p: np.maximum(p[:, 2] - top, (C[1] - D * 0.16) - p[:, 1])
            shell = clip(offset(h.skull, 1.15 * size), zone)
            if style == "beard":
                shell = sub(shell, ellipsoid((0, h.front(0, z_m) + 0.5, z_m + 0.4), (mw + 1.2, 3.0, 2.2)))
            S.add("beard", shell, col, mat=MATTE, k=0.6, paint=hp, bias=0.3)
    if style == "soul":
        S.add("beard", sphere((0, h.front(0, z_m - 2.6) + 0.2, z_m - 2.6), 1.1 * size), col, mat=MATTE, k=0.5, paint=hp, bias=0.3)


def add_glasses(h):
    g = h.hd.get("glasses")
    if not g:
        return
    if isinstance(g, str):
        g = dict(style="round", color=g)
    S, W, D, C = h.solid, h.W, h.D, h.C
    col = g.get("color", "#2a2a30")
    r_e, ex, z_e = h.r_e, h.ex, h.z_e
    eye_y = max(e["pos"][1] for e in h.eyes) if h.eyes else h.front(ex, z_e)
    y = eye_y + r_e + 0.7
    rr = r_e * g.get("size", 1.06)
    t = g.get("thick", 0.48)
    for sx in (1, -1):
        c = (sx * ex, y, z_e)
        if g.get("style", "round") == "square":
            frame = sub(rbox(c, (rr + t, t, rr * 0.86 + t), 1.2), rbox(c, (rr - t * 0.4, t * 3, rr * 0.86 - t * 0.4), 0.9))
        else:
            frame = torus(c, rr, t, axis=1)
        S.add("glasses", frame, col, mat=GLOSS, k=0.15, bias=0.6)
        # temple arm back to the ear
        zt = z_e + rr * 0.35
        ys = C[1] - D * 0.07
        xs = h.side(ys, zt) + 0.5
        S.add("glasses", limb([(sx * (ex + rr), y, zt), (sx * xs, y - 2.5, zt), (sx * xs, ys - 1.0, zt - 0.6)], [t * 0.9] * 3, k=0.2), col, mat=GLOSS, k=0.15, bias=0.6)
    S.add("glasses", capsule((-(ex - rr), y, z_e + rr * 0.2), (ex - rr, y, z_e + rr * 0.2), t * 0.9), col, mat=GLOSS, k=0.15, bias=0.6)


def add_hat(h):
    ht = h.hd.get("hat") or {}
    style = ht.get("style")
    if not style:
        return
    S, W, H, D, C = h.solid, h.W, h.H, h.D, h.C
    col = ht.get("color", "#d64545")
    zb = h.z_e + h.r_e + ht.get("sit", 3.4)             # where the hat's edge sits on the forehead
    cp = mottle(0.04, 4.0, 11)
    if style == "hardhat":
        dome = clip(ellipsoid((0, C[1], zb - 1.0), (W / 2 + 2.6, D / 2 + 2.8, h.top_z - zb + 4.2)), half(2, zb))
        S.add("hat", dome, col, mat=GLOSS, k=0.4, paint=mottle(0.02, 5, 12), bias=0.5)
        brim = clip(ellipsoid((0, C[1] + 1.6, zb + 0.4), (W / 2 + 4.6, D / 2 + 6.2, 1.5)), slab(2, zb - 0.6, zb + 1.3))
        S.add("hat_brim", brim, col, mat=GLOSS, k=0.5, bias=0.5)
        S.add("hat_ridge", clip(ellipsoid((0, C[1], zb - 1.0), (2.2, D / 2 + 3.2, h.top_z - zb + 5.0)), half(2, zb + 1.5)), shade(col, 0.95), mat=GLOSS, k=0.6, bias=0.55)
    elif style == "cap":
        dome = clip(offset(h.skull, 1.25), half(2, zb))
        S.add("hat", dome, col, mat=CLOTH, k=0.3, paint=cp, bias=0.5)
        yf = h.front(0, zb)
        visor = clip(ellipsoid((0, yf + 1.5, zb + 0.5), (W * 0.42, 8.5, 1.05)), half(1, yf - 2.0))
        S.add("hat_brim", visor, shade(col, 0.88), mat=CLOTH, k=0.5, paint=cp, bias=0.5)
        S.add("hat_button", sphere((0, C[1], h.top(0, C[1]) + 1.35), 1.1), shade(col, 0.85), mat=CLOTH, k=0.3, bias=0.6)
        S.add("hat_band", clip(offset(h.skull, 1.6), slab(2, zb, zb + 1.5)), shade(col, 0.9), mat=CLOTH, k=0.3, paint=cp, bias=0.55)
    elif style == "hairnet":
        line = _hairline(h, front_up=ht.get("sit", 3.4) + 0.6, nape=0.26, burns=0)
        puff = ellipsoid((0, C[1] - D * 0.04, h.top_z - H * 0.20), (W / 2 + 2.2, D / 2 + 2.6, H * 0.27))
        S.add("hat", clip(union(offset(h.skull, 1.5), puff, k=3.0), line), col, mat=CLOTH, k=0.4, paint=mottle(0.07, 1.6, 13), bias=0.5)
        band = clip(offset(h.skull, 2.0), lambda p: np.maximum(line(p), -line(p) - 1.6))
        S.add("hat_band", band, shade(col, 0.86), mat=CLOTH, k=0.4, bias=0.55)
    elif style == "beanie":
        S.add("hat", clip(offset(h.skull, 1.5), half(2, zb)), col, mat=CLOTH, k=0.3, paint=mottle(0.08, 1.3, 14), bias=0.5)
        S.add("hat_band", clip(offset(h.skull, 2.3), slab(2, zb, zb + 3.2)), shade(col, 0.88), mat=CLOTH, k=0.4, paint=mottle(0.08, 1.3, 14), bias=0.55)
        if ht.get("pom", True):
            S.add("hat_pom", sphere((0, C[1], h.top(0, C[1]) + 3.2), 3.0), ht.get("pom_color", "#f4f1ea"), mat=CLOTH, k=0.6, paint=mottle(0.1, 0.9, 15), bias=0.6)
    elif style == "toque":
        S.add("hat_band", clip(offset(h.skull, 1.4), slab(2, zb, zb + 5.0)), col, mat=CLOTH, k=0.3, paint=cp, bias=0.5)
        S.add("hat", ellipsoid((0, C[1], h.top_z + 4.0), (W / 2 + 1.5, D / 2 + 1.5, 8.5)), col, mat=CLOTH, k=1.5, paint=cp, bias=0.5)
