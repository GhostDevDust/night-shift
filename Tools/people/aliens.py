"""The true forms: what a blueprint person is under the disguise. Same body, same outfit; an alien head, two-fingered
hands, glossy patterned skin. Each species is a head recipe driven by the blueprint's "alien" block (which starts from
Art/people/blueprints/species/<species>.json).

True forms are only ever seen in a Polaroid, so their eyes are part of the mesh (no blinking needed).
"""
import numpy as np

from solid import (Solid, smin, union, offset, sub, clip, half, plane, slab, rcone, limb, oriented, squircle, mottle,
                   sphere, ellipsoid, rbox, capsule, torus, hexcol, fbm, noise, MATTE, GLOSS, GLOW, SKIN, CLOTH)
from body import lerp, unit, shade
from heads import Head


def alien_paint(al, body=None, z0=30.0, z1=118.0):
    """Skin that runs from the belly colour at the feet to the skin colour at the crown, mottled, with darker spots."""
    a, b = hexcol(al["skin"]), hexcol(al.get("belly", al["skin"]))
    sp = al.get("spots", 0.16)
    size = al.get("spot_size", 2.2)

    def paint(p, base):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)[:, None]
        n = noise(p, 6.0, 5)[:, None]
        s = np.clip((noise(p, size, 9) - 0.60) / 0.12, 0, 1)
        spots = (s * s * (3 - 2 * s))[:, None] * sp                    # soft-edged freckles of darker skin
        return (b * (1 - t) + a * t) * (0.93 + 0.14 * n) * (1 - spots)
    return paint


class AlienHead(Head):
    def __init__(self, bp, sk, body):
        al = bp["alien_form"]
        fake = dict(bp)
        fake["head"] = al.get("head", {"w": 28.0, "h": 40.0, "d": 27.0})
        super().__init__(fake, sk, body)
        self.al = al
        self.skin = al["skin"]
        self.paint = alien_paint(al, body)

    # ---- shared pieces
    def eye(self, c, r, d=(0, 1, 0), pupil=0.38, iris=None, slit=False, lid=0.0):
        """A baked eyeball looking along d: white, an iris cap, a pupil (round or a cat's slit), an optional heavy lid."""
        S = self.solid
        c = np.asarray(c, float)
        d = unit(d)
        S.add("eye", sphere(tuple(c), r), "#f7f5ee", mat=GLOSS, k=0.25, bias=0.6)
        if iris:
            S.add("iris", clip(sphere(tuple(c), r + 0.06), sphere(tuple(c + d * r), r * pupil * 1.9)), iris, mat=GLOSS, k=0.02, bias=0.8)
        if slit:
            pf = oriented(ellipsoid((0, 0, 0), (r * 0.5, r * pupil * 0.42, r * pupil * 1.5)), tuple(c + d * r), d)
        else:
            pf = sphere(tuple(c + d * r), r * pupil)
        S.add("pupil", clip(sphere(tuple(c), r + 0.12), pf), "#0b0b10", mat=GLOSS, k=0.02, bias=1.0)
        if lid > 0:
            S.add("lid", clip(sphere(tuple(c), r + 0.45), half(2, c[2] + r * (1 - 2 * lid))), shade(self.skin, 0.85), mat=GLOSS, k=0.4, paint=self.paint, bias=1.2)

    def socket(self, c, r, d=(0, 1, 0)):
        """A soft raised rim for an eyeball to sit in."""
        ring = torus(tuple(np.asarray(c, float) + unit(d) * r * 0.18), r * 0.97 + 0.3, 0.9, axis=1)
        self.solid.add("rim", ring, shade(self.skin, 0.9), mat=GLOSS, k=1.6, paint=self.paint, soft=1.2)

    def antenna(self, base, tip, r=1.0, bulb=2.3, bend=(0, 0, 0)):
        S, al = self.solid, self.al
        mid = lerp(base, tip, 0.55) + np.asarray(bend, float)
        S.add("stalk", limb([tuple(base), tuple(mid), tuple(tip)], [r * 1.25, r, r * 0.8], k=0.8), shade(self.skin, 0.9), mat=GLOSS, k=1.4, paint=self.paint)
        if bulb > 0:
            S.add("bulb", sphere(tuple(tip), bulb), al.get("glow", "#ffe14d"), mat=GLOW, k=0.25, bias=0.5)

    def mouth(self, z, w, smile=0.6, teeth="none", depth=0.55):
        S = self.solid
        xs = np.linspace(-w, w, 9)
        curve = [np.array([x, self.front(x, z + smile * (x / w) ** 2 * 3.0), z + smile * (x / w) ** 2 * 3.0]) for x in xs]
        S.carve("mouth", limb([tuple(q + (0, -0.4, 0)) for q in curve], [depth * (1 - abs(x / w) ** 2 * 0.6) for x in xs], k=0.3),
                col=self.al.get("mouth", "#3b1030"), mat=MATTE, k=0.4)
        if teeth == "fangs":
            for x in (-w * 0.55, w * 0.55):
                zt = z + smile * (x / w) ** 2 * 3.0
                S.add("teeth", rcone((x, self.front(x, zt) + 0.1, zt + 0.2), (x, self.front(x, zt) + 0.3, zt + 2.6), 0.75, 0.2), "#f6f1e4", mat=GLOSS, k=0.1, bias=0.6)
        elif teeth == "pegs":
            for x in np.linspace(-w * 0.7, w * 0.7, 5):
                zt = z + smile * (x / w) ** 2 * 3.0
                S.add("teeth", rbox((x, self.front(x, zt) + 0.0, zt - 0.5), (0.62, 0.42, 0.72), 0.3), "#f6f1e4", mat=GLOSS, k=0.15, bias=0.6)
        elif teeth == "under":
            for x in (-w * 0.35, w * 0.35):
                zt = z + smile * (x / w) ** 2 * 3.0
                S.add("teeth", rbox((x, self.front(x, zt) + 0.15, zt + 0.7), (0.6, 0.42, 0.85), 0.28), "#f6f1e4", mat=GLOSS, k=0.1, bias=0.6)

    # ---- species
    def build(self):
        al, S = self.al, self.solid
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        sp = al.get("species", "cyclops")
        hd = al.get("head", {})
        getattr(self, "_" + sp)(hd)
        return self

    def _base(self, fn):
        self.skull = fn
        self.solid.add("skull", fn, self.skin, mat=GLOSS, k=0.0, paint=self.paint)

    def _cyclops(self, hd):
        """One great eye, a tall egg of a head, two antennae with glowing tips, an underbite."""
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        up = squircle(tuple(C + (0, 0, H * 0.14)), (W / 2 * 0.86, D / 2, H * 0.36), 2.4)
        lo = squircle(tuple(C + (0, D * 0.02, -H * 0.17)), (W / 2, D / 2 * 0.98, H * 0.33), 2.6)
        self._base(union(up, lo, k=H * 0.16))
        r = hd.get("eye_r", W * 0.29)
        z = chin + H * 0.60
        c = np.array([0, self.front(0, z) - r * 0.42, z])
        self.socket(c, r)
        self.eye(c, r, pupil=0.36, iris=self.al.get("iris", "#f2b632"), lid=hd.get("lid", 0.14))
        self.mouth(chin + H * 0.19, W * 0.30, smile=hd.get("smile", 0.5), teeth=hd.get("teeth", "under"))
        top = self.top(0, C[1])
        for sx in (1, -1):
            b = np.array([sx * W * 0.22, C[1] - 1.0, self.top(sx * W * 0.22, C[1] - 1.0) - 1.0])
            self.antenna(b, b + np.array([sx * 5.5, -1.0, 11.0]), bend=(sx * 1.5, 0, 1.0))
        for sx in (1, -1):         # little ear fins
            y, zz = C[1] - D * 0.05, chin + H * 0.5
            x = self.side(y, zz)
            self.solid.add("fin", ellipsoid((sx * (x + 0.8), y, zz), (2.2, 2.8, 5.0)), shade(self.skin, 0.86), mat=GLOSS, k=1.5, paint=self.paint)

    def _stalker(self, hd):
        """A low wide head with its two eyes up on stalks, and a broad lipless grin."""
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        hh = H * 0.66
        cc = np.array([0, C[1], chin + hh / 2])
        self._base(squircle(tuple(cc), (W / 2 * 1.06, D / 2, hh / 2), 2.6))
        self.top_z = chin + hh
        r = hd.get("eye_r", W * 0.17)
        for sx in (1, -1):
            b = np.array([sx * W * 0.22, cc[1] + 1.0, self.top(sx * W * 0.22, cc[1] + 1.0) - 1.5])
            tip = b + np.array([sx * 3.2, 1.6, hd.get("stalk", 10.5)])
            self.solid.add("stalk", limb([tuple(b), tuple(lerp(b, tip, 0.5) + (sx * 1.2, 0, 0)), tuple(tip)], [2.7, 2.2, 2.3], k=0.8),
                           self.skin, mat=GLOSS, k=1.6, paint=self.paint)
            c = tip + np.array([0, 0.8, r * 0.55])
            d = unit((sx * 0.10, 1.0, -0.08))
            self.solid.add("cup", clip(sphere(tuple(c), r + 0.6), plane(c + d * r * 0.05, d), 0.5), self.skin, mat=GLOSS, k=1.0, paint=self.paint)
            self.eye(c, r, d=d, pupil=0.40, iris=self.al.get("iris", "#7fd957"), slit=True, lid=hd.get("lid", 0.0))
            self.top_z = max(self.top_z, c[2] + r)
        self.mouth(chin + hh * 0.34, W * 0.40, smile=hd.get("smile", 0.9), teeth=hd.get("teeth", "pegs"), depth=0.7)
        for sx in (1, -1):         # nostril pits
            self.solid.carve("nostril", sphere((sx * 1.3, self.front(sx * 1.3, chin + hh * 0.58) + 0.1, chin + hh * 0.58), 0.6),
                             col=shade(self.skin, 0.5), mat=GLOSS, k=0.3)

    def _tri(self, hd):
        """A big-brained bulb with three eyes and an angler's lure."""
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        up = squircle(tuple(C + (0, -D * 0.02, H * 0.16)), (W / 2 * 1.06, D / 2 * 1.05, H * 0.35), 2.2)
        lo = squircle(tuple(C + (0, D * 0.04, -H * 0.20)), (W / 2 * 0.74, D / 2 * 0.86, H * 0.30), 2.4)
        self._base(union(up, lo, k=H * 0.18))
        r = hd.get("eye_r", W * 0.155)
        spots = [(-W * 0.215, chin + H * 0.50, r), (W * 0.215, chin + H * 0.50, r), (0.0, chin + H * 0.685, r * 1.08)]
        for x, z, rr in spots:
            c = np.array([x, self.front(x, z) - rr * 0.38, z])
            self.socket(c, rr)
            self.eye(c, rr, d=unit((np.sign(x) * 0.08, 1, 0)), pupil=0.42, iris=self.al.get("iris", "#ff7ab8"), lid=hd.get("lid", 0.10))
        self.mouth(chin + H * 0.17, W * 0.17, smile=hd.get("smile", -0.25), teeth=hd.get("teeth", "none"), depth=0.5)
        zb = chin + H * 0.86
        b = np.array([0, self.front(0, zb) - 0.8, zb])
        self.antenna(b, b + np.array([0, 8.0, 4.5]), r=1.25, bulb=2.3, bend=(0, 1.0, 3.5))
        # brain ridges across the crown
        for i in range(3):
            y = C[1] + D * (0.18 - i * 0.2)
            pts = [(x, y, self.top(x, y) + 0.2) for x in np.linspace(-W * 0.36, W * 0.36, 7)]
            self.solid.add("ridge", limb(pts, [1.05] * 7, k=0.3), shade(self.skin, 0.9), mat=GLOSS, k=1.2, paint=self.paint)

    def _squid(self, hd):
        """A tall mantle of a head, wide-set eyes, and feelers hanging over the mouth."""
        W, H, D, C, chin = self.W, self.H, self.D, self.C, self.chin
        up = squircle(tuple(C + (0, -D * 0.10, H * 0.22)), (W / 2 * 0.92, D / 2 * 1.12, H * 0.40), 2.3)
        lo = squircle(tuple(C + (0, D * 0.02, -H * 0.18)), (W / 2 * 0.96, D / 2 * 0.95, H * 0.32), 2.5)
        self._base(union(up, lo, k=H * 0.16))
        self.top_z = C[2] + H * 0.62
        r = hd.get("eye_r", W * 0.17)
        z = chin + H * 0.50
        for sx in (1, -1):
            x = sx * W * 0.30
            c = np.array([x, self.front(x, z) - r * 0.40, z])
            d = unit((sx * 0.35, 1, 0))
            self.socket(c, r, d)
            self.eye(c, r, d=d, pupil=0.34, iris=self.al.get("iris", "#ffd23f"), slit=True, lid=hd.get("lid", 0.12))
        n = int(hd.get("feelers", 4))
        zf = chin + H * 0.30
        for i in range(n):
            x = (i - (n - 1) / 2) * (W * 0.52 / max(n - 1, 1))
            a = np.array([x, self.front(x, zf) - 0.6, zf])
            ln = hd.get("feeler_len", 11.0) * (1.0 if abs(x) < W * 0.2 else 0.8)
            pts = [tuple(a), tuple(a + (0, 2.6, -ln * 0.45)), tuple(a + (x * 0.10, 1.6, -ln * 0.85)), tuple(a + (x * 0.2, 2.8, -ln))]
            self.solid.add("feeler", limb(pts, [1.9, 1.6, 1.25, 0.9], k=0.6), shade(self.skin, 0.92), mat=GLOSS, k=1.4, paint=self.paint)
        for sx in (1, -1):         # mantle fins
            y, zz = C[1] - D * 0.18, chin + H * 0.95
            x = self.side(y, zz)
            self.solid.add("fin", ellipsoid((sx * (x + 1.5), y, zz), (3.6, 1.6, 6.0)), shade(self.skin, 0.88), mat=GLOSS, k=2.0, paint=self.paint)


def build_head(bp, sk, body):
    return AlienHead(bp, sk, body).build()
