"""Heads for the blueprint people: a big clay head (the skull shape, eye sockets with rims, brows, nose, mouth, ears),
hair, hats, facial hair and glasses, all from the blueprint's "head" block. The eyeballs themselves are not part of
the mesh: the game draws them (white ball, pupil, blinking lid) so they can look around; this module only records
where they sit.

Head space is the body's: +Y forward, +X the character's LEFT, +Z up, cm. The head is rigid on the head bone.
"""
import numpy as np

from solid import (Solid, smin, union, offset, sub, clip, half, plane, slab, rcone, limb, oriented, squircle, mottle,
                   sphere, ellipsoid, rbox, capsule, torus, hexcol, fbm, noise, MATTE, GLOSS, GLOW, SKIN, CLOTH)
from body import lerp, unit, shade

SHAPES = {          # exponent (2 round .. 5 boxy), crown width, jaw width (as fractions of the head's width)
    "bean": (3.0, 0.90, 1.00),
    "block": (4.6, 0.97, 1.00),
    "egg": (2.5, 0.78, 1.03),
    "bulb": (2.5, 1.04, 0.80),
    "pear": (2.7, 0.80, 1.10),
    "round": (2.1, 0.96, 0.95),
}


class Head:
    def __init__(self, bp, sk, body):
        self.bp, self.sk, self.body = bp, sk, body
        self.hd = bp["head"]
        self.J = sk.J("head")
        self.solid = Solid("head")
        self.eyes = []
        hd = self.hd
        self.W, self.H, self.D = float(hd["w"]), float(hd["h"]), float(hd["d"])
        self.chin = self.J[2] - hd.get("chin_drop", 2.0)
        self.C = np.array([0.0, self.J[1] + hd.get("fwd", 1.6), self.chin + self.H / 2])
        self.top_z = self.chin + self.H
        self.skin = bp["skin"]

    # ------------------------------------------------------------------ the skull and where its surface is
    def skull_fn(self):
        hd, W, H, D, C = self.hd, self.W, self.H, self.D, self.C
        n, crown, jaw = SHAPES.get(hd.get("shape", "bean"), SHAPES["bean"])
        n, crown, jaw = hd.get("n", n), hd.get("crown", crown), hd.get("jaw", jaw)
        up = squircle(tuple(C + (0, 0, H * 0.15)), (W / 2 * crown, D / 2, H * 0.35), n)
        lo = squircle(tuple(C + (0, D * 0.015, -H * 0.17)), (W / 2 * jaw, D / 2 * 0.98, H * 0.33), n)
        parts = [up, lo]
        if hd.get("jowls"):
            for sx in (1, -1):
                parts.append(sphere((sx * W * 0.30 * jaw, C[1] + D * 0.16, self.chin + H * 0.16), W * 0.17 * hd["jowls"]))
        if hd.get("chin"):
            parts.append(sphere((0, C[1] + D * 0.30, self.chin + H * 0.07), W * 0.15 * hd["chin"]))
        return union(*parts, k=H * 0.15)

    def _probe(self, fn, origin, direction, far=40.0):
        ts = np.linspace(0, far, 401)
        p = np.asarray(origin, float) + ts[:, None] * np.asarray(direction, float)
        ins = np.flatnonzero(fn(p) < 0)
        return ts[ins[-1]] if len(ins) else 0.0

    def front(self, x, z):
        """y of the face's surface at (x, z)."""
        return self.C[1] + self._probe(self.skull, (x, self.C[1], z), (0, 1, 0))

    def side(self, y, z):
        return self._probe(self.skull, (0, y, z), (1, 0, 0))

    def back(self, x, z):
        return self.C[1] - self._probe(self.skull, (x, self.C[1], z), (0, -1, 0))

    def top(self, x, y):
        return self.C[2] + self._probe(self.skull, (x, y, self.C[2]), (0, 0, 1))

    # ------------------------------------------------------------------ build
    def build(self):
        hd, S = self.hd, self.solid
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        skin = self.skin
        self.skull = self.skull_fn()
        ey = hd.get("eyes", {})
        r_e = ey.get("r", W * 0.2)
        ex = ey.get("x", W * 0.235)
        z_e = chin + H * ey.get("z", 0.57)
        self.r_e, self.ex, self.z_e = r_e, ex, z_e
        # blush on the cheeks, a little shine-free clay unevenness
        blush = hd.get("blush", 0.3)
        cheeks = [np.array([sx * ex * 1.18, self.front(sx * ex * 1.18, z_e - r_e * 1.25), z_e - r_e * 1.25]) for sx in (1, -1)]
        pink = hexcol(hd.get("blush_color", "#e0746e"))

        def skin_paint(p, base):
            out = base * (0.965 + 0.07 * fbm(p, 3.5, 2)[:, None])
            for c in cheeks:
                t = np.clip(1 - np.linalg.norm(p - c, axis=1) / (r_e * 0.85), 0, 1)[:, None] ** 1.5 * blush
                out = out * (1 - t) + pink * t
            if hd.get("stubble"):
                jz = np.clip((chin + H * 0.30 - p[:, 2]) / (H * 0.12), 0, 1) * np.clip((p[:, 1] - (C[1] - D * 0.1)) / (D * 0.25), 0, 1)
                t = (jz * hd["stubble"] * (0.6 + 0.4 * noise(p, 0.9, 6)))[:, None]
                out = out * (1 - t) + hexcol(hd.get("stubble_color", "#3b3230")) * t
            return out
        self.skin_paint = skin_paint
        S.add("skull", self.skull, skin, mat=SKIN, k=0.0, paint=skin_paint)

        # ---- ears
        er = hd.get("ears", {})
        if er is not None and er.get("size", 5.0) > 0:
            es, out = er.get("size", W * 0.17), er.get("out", 1.0)
            z_ear = z_e - es * 0.35
            y_ear = C[1] - D * 0.07
            xs = self.side(y_ear, z_ear)
            for sx in (1, -1):
                c = np.array([sx * (xs + 0.9 * out), y_ear, z_ear])
                ear = ellipsoid(tuple(c), (1.25 + 0.75 * out, es * 0.60, es))
                S.add("ear", ear, skin, mat=SKIN, k=1.4, paint=skin_paint, soft=0.8)
                S.carve("ear_in", ellipsoid(tuple(c + (sx * (1.5 + 0.8 * out), es * 0.28, 0.0)), (1.5 + 0.5 * out, es * 0.50, es * 0.66)),
                        col=shade(skin, 0.80), mat=SKIN, k=0.5)

        # ---- eyes: sockets, rims, and the record the game builds the eyeballs from
        lid = ey.get("lid", 0.88)
        rim_col = ey.get("rim") or shade(hexcol(skin) * np.array([1.0, 0.93, 0.92]), 0.95)
        for sx in (1, -1):
            c = np.array([sx * ex, 0.0, z_e])
            c[1] = self.front(c[0], c[2]) - r_e * ey.get("sink", 0.30)
            toe = ey.get("toe", 3.0) * sx                 # the eyes point a touch outward
            d = unit((np.sin(np.radians(toe)), np.cos(np.radians(toe)), 0.0))
            S.carve("socket", sphere(tuple(c), r_e + 0.12), col=shade(skin, 0.70), mat=SKIN, k=0.4)
            rho = np.sqrt(max(r_e ** 2 - (r_e * ey.get("sink", 0.30)) ** 2, 1.0))
            ring = torus(tuple(c + d * (r_e * ey.get("sink", 0.30) - 0.3)), rho + 0.35, ey.get("rim_r", 0.5), axis=1)
            S.add("rim", sub(ring, sphere(tuple(c), r_e + 0.1)), rim_col, mat=SKIN, k=1.3, soft=1.0)
            self.eyes.append(dict(pos=c, r=r_e, pupil=ey.get("pupil", r_e * 0.33), dir=d, lid=lid,
                                  lid_col=shade(hexcol(skin) * np.array([1.0, 0.94, 0.93]), 0.95)))

        # ---- brows
        br = hd.get("brows", {})
        if br is not None and br.get("thick", 1.3) > 0:
            bl, bt, ang = br.get("len", r_e * 1.25), br.get("thick", 1.3), br.get("angle", 0.0)
            z_b = z_e + r_e * 1.02 + br.get("lift", 1.2)
            for sx in (1, -1):
                tilt = np.tan(np.radians(ang)) * bl * 0.5          # + = stern (inner ends down)
                a = np.array([sx * (ex - bl * 0.5), 0, z_b - tilt])
                b = np.array([sx * (ex + bl * 0.5), 0, z_b + tilt * 0.6 - br.get("droop", 0.0)])
                a[1] = self.front(a[0], a[2]) + 0.35
                b[1] = self.front(b[0], b[2]) + 0.35
                m = (a + b) * 0.5 + np.array([0, 0, br.get("arch", 0.7)])
                m[1] = self.front(m[0], m[2]) + 0.35
                S.add("brow", limb([tuple(a), tuple(m), tuple(b)], [bt * 0.6, bt * 0.66, bt * 0.48], k=0.3), br.get("color", "#3b2618"), mat=MATTE, k=0.35, bias=0.3)

        # ---- nose
        no = hd.get("nose", {})
        ns = no.get("size", W * 0.165)
        z_n = z_e - r_e * no.get("drop", 0.62)
        yf = self.front(0, z_n)
        kind = no.get("type", "bulb")
        tip = np.array([0, yf + ns * 0.55, z_n])
        if kind == "bulb":
            nose = union(sphere(tuple(tip), ns), rcone((0, self.front(0, z_e + 1.0) - 0.5, z_e + 1.0), tuple(tip), ns * 0.42, ns * 0.7), k=1.5)
        elif kind == "potato":
            nose = union(ellipsoid(tuple(tip + (0, 0, -0.4)), (ns * 1.25, ns * 0.95, ns * 0.9)),
                         rcone((0, self.front(0, z_e + 1.0) - 0.5, z_e + 1.0), tuple(tip), ns * 0.45, ns * 0.7), k=1.5)
        elif kind == "pointy":
            nose = rcone((0, yf - 1.0, z_n + ns * 0.6), tuple(tip + (0, ns * 0.95, -ns * 0.25)), ns * 0.78, ns * 0.36)
        elif kind == "hook":
            nose = limb([(0, self.front(0, z_e + 1.5) - 0.6, z_e + 1.5), tuple(tip + (0, ns * 0.5, 0.3)), tuple(tip + (0, ns * 0.35, -ns * 1.0))],
                        [ns * 0.5, ns * 0.72, ns * 0.5], k=1.2)
        elif kind == "snub":
            nose = union(sphere(tuple(tip + (0, -ns * 0.15, 0)), ns * 0.82), sphere(tuple(tip + (0, ns * 0.15, ns * 0.35)), ns * 0.5), k=1.0)
        else:           # button
            nose = sphere(tuple(tip + (0, -ns * 0.2, 0)), ns * 0.75)
        ncol = shade(hexcol(skin) * np.array([1.0, 0.93, 0.92]), no.get("tone", 0.97))
        S.add("nose", nose, ncol, mat=SKIN, k=1.6, paint=skin_paint, soft=1.6)

        # ---- mouth
        mo = hd.get("mouth", {})
        mw, smile, opn = mo.get("w", W * 0.2), mo.get("smile", 0.3), mo.get("open", 0.0)
        z_m = chin + H * mo.get("z", 0.185)
        xs_ = np.linspace(-mw, mw, 7)
        curve = []
        for x in xs_:
            z = z_m + smile * (x / mw) ** 2 * 2.6
            curve.append(np.array([x, self.front(x, z), z]))
        lips = mo.get("lips")
        prof = [1 - abs(x / mw) ** 2 * 0.75 for x in xs_[1:-1]]             # fullest in the middle, thin at the corners
        if lips:
            # painted lips: a full lower lip and a thinner upper one
            lt = mo.get("lip", 0.72)
            lo = limb([tuple(q + (0, 0.05, -(0.45 + lt * 0.55 + opn * 0.8))) for q in curve[1:-1]], [lt * 0.95 * t for t in prof], k=0.4)
            up = limb([tuple(q + (0, 0.0, 0.40 + lt * 0.35 + opn * 0.5)) for q in curve[1:-1]], [lt * 0.66 * t for t in prof], k=0.4)
            S.add("lips", union(lo, up, k=0.2), lips, mat=SKIN, k=0.7, soft=0.0, bias=0.05)
        else:
            # no lipstick: just the swell of a lower lip in the face's own clay
            lt = mo.get("lip", 0.55)
            lo = limb([tuple(q + (0, -0.25, -(0.75 + opn * 0.8))) for q in curve[1:-1]], [lt * 1.25 * t for t in prof], k=0.4)
            S.add("lips", lo, shade(hexcol(skin) * np.array([1.0, 0.93, 0.92]), 0.97), mat=SKIN, k=1.4, paint=skin_paint, soft=1.2)
        # the mouth itself is cut after the lips, so it parts them
        slit = limb([tuple(q + (0, -0.35, 0)) for q in curve], [(0.44 + opn * 1.0) * (1 - abs(x / mw) ** 2 * 0.55) for x in xs_], k=0.3)
        S.carve("mouth", slit, col=mo.get("inside", "#4e1d22"), mat=MATTE, k=0.35)
        for sx in (1, -1):          # a dimple at each corner
            q = curve[0] if sx < 0 else curve[-1]
            S.carve("dimple", sphere(tuple(q + (sx * 0.3, 0.15, 0.05)), 0.30 if lips else 0.42), col=mo.get("inside", "#4e1d22"), mat=MATTE, k=0.6)
        teeth = mo.get("teeth")
        if teeth == "buck":
            for sx in (1, -1):
                S.add("teeth", rbox((sx * 0.72, self.front(0, z_m) + 0.05, z_m - 0.75 - opn * 0.4), (0.62, 0.42, 0.95), 0.3), "#f6f1e4", mat=GLOSS, k=0.15, bias=0.5)
        elif teeth == "grin":
            S.add("teeth", rbox((0, self.front(0, z_m) - 0.25, z_m + smile * 0.3), (mw * 0.72, 0.3, 0.3 + opn * 0.7), 0.25), "#f6f1e4", mat=GLOSS, k=0.1, bias=0.5)

        # ---- extras: bags under the eyes, a frown line
        if hd.get("bags"):
            for sx in (1, -1):
                a = np.array([sx * (ex - r_e * 0.7), 0, z_e - r_e * 1.12])
                b = np.array([sx * (ex + r_e * 0.7), 0, z_e - r_e * 1.05])
                a[1] = self.front(a[0], a[2]) - 0.2
                b[1] = self.front(b[0], b[2]) - 0.2
                S.add("bags", capsule(tuple(a), tuple(b), 0.75), shade(skin, 0.86), mat=SKIN, k=0.9, soft=0.6)

        from hair import add_hair, add_hat, add_facial, add_glasses
        add_hair(self)
        add_facial(self)
        add_glasses(self)
        add_hat(self)
        return self


def build(bp, sk, body):
    if bp.get("alien_form"):
        import aliens
        return aliens.build_head(bp, sk, body)
    return Head(bp, sk, body).build()
