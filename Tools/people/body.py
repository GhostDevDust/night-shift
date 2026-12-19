"""The body of a blueprint person: one continuous clay figure (torso, shoulders, arms, hands, legs) with the outfit
as cloth shells grown over it, built around the cartoon skeleton.

Clothes are offsets of the body itself (a shirt is the body's surface pushed out a centimetre, kept only where the
shirt is), so they follow any belly or build, and they are smooth-unioned with the skin into one surface.
"""
import numpy as np

from solid import (Solid, smin, union, offset, half, plane, slab, rcone, limb, oriented, squircle, mottle,
                   sphere, ellipsoid, rbox, capsule, torus, hexcol, fbm, noise, MATTE, GLOSS, GLOW, SKIN, CLOTH)
import solid as _solid

EDGE = 0.6      # how far a cloth edge is rounded over (cm): cut edges are soft clay lips, not cliffs


def clip(f, g, k=EDGE):
    return _solid.clip(f, g, k)


def sub(f, g, k=EDGE):
    return _solid.sub(f, g, k)


def lerp(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def shade(col, f):
    """A colour made darker (f < 1) or lighter (f > 1)."""
    c = hexcol(col) if isinstance(col, str) else np.asarray(col, float)
    return np.clip(c * f if f <= 1 else 1 - (1 - c) / f, 0, 1)


class Body:
    """Builds the body solid for a blueprint (dict) on its skeleton."""

    def __init__(self, bp, sk):
        self.bp, self.sk = bp, sk
        self.b = bp["build"]
        self.J = {n: sk.J(n) for n in sk.names}
        self.alien = bp.get("alien_form")            # set when building the true form
        self.skin_col = self.alien["skin"] if self.alien else bp["skin"]
        self.fingers = self._fingers()
        self.base = self._skin()                     # the bare body's distance function (no hands, no shoes)

    # ------------------------------------------------------------------ sizes
    def r(self, x):
        return x * self.b.get("limb", 1.0)

    def _fingers(self):
        """Three chunky fingers spread across the palm (index line, between middle and ring, pinky line) and a
        thumb. Each is a chain of points and the bones that move it. Aliens have two fingers and a thumb."""
        J = self.J
        out = {}
        for sd in ("l", "r"):
            def chain(a, b=None, t=0.0):
                pts = []
                for k in ("01", "02", "03"):
                    p = J["%s_%s_%s" % (a, k, sd)]
                    if b:
                        p = lerp(p, J["%s_%s_%s" % (b, k, sd)], t)
                    pts.append(p)
                pts.append(pts[2] + (pts[2] - pts[1]) * 0.55)
                return pts
            if self.alien:
                fs = [("index", chain("index", "middle", 0.35)), ("ring", chain("ring", "pinky", 0.55))]
            else:
                fs = [("index", chain("index")), ("middle", chain("middle", "ring", 0.5)), ("pinky", chain("pinky"))]
            th = [J["thumb_01_" + sd], J["thumb_02_" + sd], J["thumb_03_" + sd]]
            th.append(th[2] + (th[2] - th[1]) * 0.5)
            out[sd] = dict(fingers=fs, thumb=th)
        return out

    # ------------------------------------------------------------------ the bare body
    def _skin(self):
        J, b = self.J, self.b
        belly, chest, hips = b.get("belly", 1.0), b.get("chest", 1.0), b.get("hips", 1.0)
        sh = J["upperarm_l"]
        hipx = J["thigh_l"][0]
        self.hip_w = hipx + 6.8 * hips
        parts = []
        self.arm_fn = {}
        # torso: a soft pear. chest between the shoulders, a belly, hips a little wider
        parts.append((ellipsoid(tuple(J["spine_04"] + (0, 0.8, 1.5)), (sh[0] + 0.4, 8.6 * chest, 10.0)), 5.0))
        parts.append((ellipsoid(tuple(J["spine_02"] + (0, 1.4 + 2.0 * (belly - 1), -0.5)), (self.hip_w * (0.92 + 0.12 * belly), 9.3 * belly, 9.8 + 1.5 * (belly - 1))), 5.0))
        parts.append((ellipsoid(tuple(J["pelvis"] + (0, 0.3, -2.2)), (self.hip_w, 9.0 * (0.6 + 0.4 * belly), 7.8)), 5.0))
        # neck: thick, rising into the head
        self.neck_r = b.get("neck_r", 6.4)
        parts.append((rcone(tuple(J["spine_05"] + (0, 0.4, -2.0)), tuple(J["head"] + (0, 0.8, 7.0)), self.neck_r + 0.6, self.neck_r), 3.5))
        for sd in ("l", "r"):
            s, e, w = J["upperarm_" + sd], J["lowerarm_" + sd], J["hand_" + sd]
            # sloped shoulder into a noodle arm
            parts.append((rcone(tuple(J["neck_01"] + (0, 0, -1.5)), tuple(s), 4.2, self.r(3.7)), 4.5))
            parts.append((sphere(tuple(s + (0, 0, -0.3)), self.r(4.0)), 3.5))
            self.arm_fn[sd] = limb([tuple(s), tuple(e), tuple(lerp(e, w, 1.02))], [self.r(3.5), self.r(3.05), self.r(2.75)], k=1.2)
            parts.append((self.arm_fn[sd], 3.0))
            h, kn, a = J["thigh_" + sd], J["calf_" + sd], J["foot_" + sd]
            parts.append((limb([tuple(h + (0, 0, 1.0)), tuple(kn), tuple(a + (0, 0, 1.5))], [self.r(6.4), self.r(5.3), self.r(4.4)], k=1.5), 4.0))

        def f(p):
            d = parts[0][0](p)
            for fn, k in parts[1:]:
                d = smin(d, fn(p), k)
            return d
        return f

    def hand(self, sd):
        J = self.J
        w = J["hand_" + sd]
        kn = [c[1][0] for c in self.fingers[sd]["fingers"]]
        mid = np.mean(kn, 0)
        along = unit(mid - w)
        across = unit(kn[0] - kn[-1])
        nrm = unit(np.cross(along, across))
        L = np.linalg.norm(mid - w)
        hs = self.b["hand"] / 0.8
        wide = np.linalg.norm(kn[0] - kn[-1]) * 0.5 + 1.35 * hs
        palm = oriented(rbox((0, 0, 0), (L * 0.60, wide + 0.3 * hs, 2.05 * hs), 1.8 * hs), tuple(w + along * L * 0.52), along, up=nrm)
        fr = (1.95 if self.alien else 1.72) * hs
        parts = [palm, rcone(tuple(w - along * 1.2), tuple(w + along * 1.5), self.r(2.75), 2.2 * hs)]
        for _, pts in self.fingers[sd]["fingers"]:
            parts.append(limb([tuple(q) for q in pts], [fr, fr * 0.98, fr * 0.95, fr * 0.9], k=0.6))
        th = self.fingers[sd]["thumb"]
        parts.append(limb([tuple(lerp(w, th[0], 0.6))] + [tuple(q) for q in th], [1.8 * hs, 1.9 * hs, 1.85 * hs, 1.78 * hs, 1.68 * hs], k=0.8))
        return union(*parts, k=1.0)

    def shoe(self, sd):
        J = self.J
        a, ba = J["foot_" + sd], J["ball_" + sd]
        heel = np.array([a[0], a[1] - 4.3, 0.0])
        toe = np.array([ba[0], ba[1] + 4.4, 0.0])
        mid = lerp(heel, toe, 0.5)
        L = np.linalg.norm(toe - heel) * 0.5
        fwd = unit(toe - heel)
        upper = oriented(ellipsoid((0, 0, 0), (L * 1.02, 4.8, 4.7)), tuple(mid + (0, 0, 2.7)), fwd)
        toe_box = oriented(ellipsoid((0, 0, 0), (L * 0.52, 5.1, 4.0)), tuple(lerp(mid, toe, 0.48) + (0, 0, 2.6)), fwd)
        collar = rcone(tuple(a + (0, -0.6, -3.5)), tuple(a + (0, -0.5, 0.6)), 5.0, 4.6)
        body = clip(union(upper, toe_box, collar, k=2.0), half(2, 0.0))
        return body, heel, toe

    # ------------------------------------------------------------------ garment zones
    def arm_zone(self, sd, s_end, r=7.0):
        """Everything around one arm from the shoulder down to s_end (0..1 along the upper arm, 1..2 along the
        forearm), cut square to the arm."""
        J = self.J
        s, e, w = J["upperarm_" + sd], J["lowerarm_" + sd], J["hand_" + sd]
        if s_end <= 1.0:
            end = lerp(s, e, s_end)
            z = capsule(tuple(s), tuple(end + unit(e - s) * 3), r)
            return clip(z, plane(end, unit(e - s)), 0.0), end, unit(e - s)
        end = lerp(e, w, s_end - 1.0)
        z = union(capsule(tuple(s), tuple(e), r), capsule(tuple(e), tuple(end + unit(w - e) * 3), r))
        return clip(z, plane(end, unit(w - e)), 0.0), end, unit(w - e)

    def torso_zone(self, z_lo, z_hi, xw=None):
        """The trunk between two heights: shoulder-wide at the top (the arms belong to the sleeves), as wide as it
        needs to be below the armpits."""
        top = (self.J["upperarm_l"][0] + 0.8) if xw is None else xw
        wide = self.hip_w + 7.0
        pit = self.J["upperarm_l"][2] - 6.5

        def f(p):
            t = np.clip((pit - p[:, 2]) / 2.5, 0, 1)
            return np.maximum(np.maximum(z_lo - p[:, 2], p[:, 2] - z_hi), np.abs(p[:, 0]) - (top + (wide - top) * t))
        return f

    def legs_zone(self, z_lo, z_hi):
        xw = self.hip_w + 4.0
        return lambda p: np.maximum(np.maximum(z_lo - p[:, 2], p[:, 2] - z_hi), np.abs(p[:, 0]) - xw)

    # ------------------------------------------------------------------ the solid
    def solid(self):
        J, bp = self.J, self.bp
        o = bp["outfit"]
        S = Solid("body")
        al = self.alien
        if al:
            from aliens import alien_paint
            skin_paint, skin_mat = alien_paint(al, self), GLOSS
        else:
            skin_paint, skin_mat = mottle(0.035, 3.5, 2), SKIN
        S.add("skin", self.base, self.skin_col, mat=skin_mat, k=0.0, paint=skin_paint)
        self.eyes = []
        waist = J["pelvis"][2] + 3.2
        ankle = J["foot_l"][2]
        knee = J["calf_l"][2]

        # ---- bottoms
        bt = o.get("bottoms") or {}
        kind = bt.get("type", "pants")
        if (o.get("top") or {}).get("type") in ("coveralls", "dress"):
            kind = "none"                    # one-piece outfits bring their own legs
        bcol = bt.get("color", "#4f5d6a")
        bpaint = mottle(0.06, 4.5, 5)
        if kind in ("pants", "shorts"):
            z_lo = ankle + 2.0 if kind == "pants" else knee + 3.0
            S.add("bottoms", clip(offset(self.base, 0.8), self.legs_zone(z_lo, waist)), bcol, mat=CLOTH, k=0.3, paint=bpaint, bias=0.2)
            # a rolled cuff at each leg end
            cuff = clip(offset(self.base, 1.25), self.legs_zone(z_lo, z_lo + 1.9))
            S.add("cuffs", cuff, shade(bcol, 0.9), mat=CLOTH, k=0.3, paint=bpaint, bias=0.25)
            if bt.get("pockets"):
                for sx in (1, -1):
                    th, kn = J["thigh_l"] * (sx, 1, 1), J["calf_l"] * (sx, 1, 1)
                    pc = lerp(th, kn, 0.55) + np.array([sx * self.r(6.0), 0.4, 0])
                    S.add("pocket", rbox(tuple(pc), (1.3, 3.4, 3.6), 0.9), shade(bcol, 0.93), mat=CLOTH, k=0.5, paint=bpaint, bias=0.3)
                    S.add("pocket", rbox(tuple(pc + (sx * 0.5, 0, 3.3)), (1.4, 3.6, 0.9), 0.5), shade(bcol, 0.86), mat=CLOTH, k=0.3, paint=bpaint, bias=0.35)
        elif kind == "skirt":
            hem = knee + bt.get("length", 2.5)
            top = J["pelvis"] + (0, 0.3, 2.5)
            cone = rcone((0.0, top[1], top[2] - 4.5), (0.0, top[1] + 0.6, hem - 4.0), self.hip_w - 0.2, self.hip_w + 4.4)
            hug = clip(offset(self.base, 0.85), self.legs_zone(top[2] - 7.5, waist), 0.0)
            S.add("skirt", clip(union(hug, cone, k=3.0), slab(2, hem, waist)), bcol, mat=CLOTH, k=0.6, paint=bpaint, bias=0.2)
            S.add("skirt_hem", clip(offset(cone, 0.45), slab(2, hem, hem + 1.6)), shade(bcol, 0.88), mat=CLOTH, k=0.3, paint=bpaint, bias=0.25)

        # ---- top
        tp = o.get("top") or {}
        tkind = tp.get("type", "tee")
        tcol = tp.get("color", "#4f6d8f")
        tpaint = mottle(0.055, 5.0, 1)
        sleeves = tp.get("sleeves", "short")
        hem = J["pelvis"][2] - tp.get("drop", 2.0)
        neck_c = J["spine_05"] + np.array([0, 0.6, 4.6])
        if tkind in ("tee", "polo", "tank", "jacket", "coveralls", "dress"):
            t = 1.05
            if tkind == "coveralls":
                hem = ankle + 2.0
            if tkind == "dress":
                hem = knee + tp.get("length", 3.0)
            collar_z = J["spine_05"][2] + 5.4
            zone = self.torso_zone(hem, collar_z + (0.3 if tkind != "tank" else 3.6), None if tkind != "tank" else J["upperarm_l"][0] - 2.6)
            ends = []
            if tkind == "coveralls":
                zone = union(zone, self.legs_zone(hem, waist + 2))
            if tkind == "dress":
                top = J["pelvis"] + (0, 0.3, 4.0)
                cone = rcone(tuple(top), (0.0, top[1] + 0.6, hem - 4.0), self.hip_w + 1.2, self.hip_w + 5.2)
                S.add("skirt", clip(cone, slab(2, hem, top[2] + 2)), tcol, mat=CLOTH, k=1.5, paint=tpaint, bias=0.22)
                S.add("skirt_hem", clip(offset(cone, 0.45), slab(2, hem, hem + 1.6)), shade(tcol, 0.88), mat=CLOTH, k=0.3, paint=tpaint, bias=0.27)
                zone = self.torso_zone(J["pelvis"][2] + 1.0, J["spine_05"][2] + 9.0)
            if tkind != "tank" and sleeves in ("short", "long"):
                for sd in ("l", "r"):
                    z, end, dr = self.arm_zone(sd, 0.62 if sleeves == "short" else 1.96)
                    zone = union(zone, z)
                    ends.append((end, dr, sd))
            if tkind == "tank":
                for sd in ("l", "r"):
                    zone = sub(zone, sphere(tuple(J["upperarm_" + sd] + (0, 0, -1.0)), 6.0))
            shell = clip(offset(self.base, t), zone)
            # neckline
            if tkind == "tank":
                shell = sub(shell, ellipsoid(tuple(neck_c + (0, 3.0, -2.5)), (6.3, 8.5, 6.5)))
            elif tkind == "jacket":
                pass
            elif tkind in ("tee", "dress"):
                S.add("collar", torus((0.0, J["spine_05"][1] + 0.55, collar_z), self.neck_r + 0.75, 0.95), shade(tcol, 0.9), mat=CLOTH, k=0.5, paint=tpaint, bias=0.45)
            if tkind == "jacket":
                # The jacket stays whole. The shirt front is a wedge laid just proud of it, and the lapels run down the
                # wedge's two edges and hide them (cutting a V out of the jacket left a ragged cliff of an edge).
                scol = tp.get("shirt", "#f4f1ea")
                zb = J["spine_02"][2] + tp.get("v_bottom", 0.0)
                yc = J["spine_03"][1]
                vee = lambda p, zb=zb, yc=yc: np.maximum(np.maximum(np.abs(p[:, 0]) - (p[:, 2] - zb) * 0.46, yc - p[:, 1]), p[:, 2] - (collar_z + 0.4))
                S.add("shirt", clip(offset(self.base, t + 0.16), vee, 0.3), scol, mat=CLOTH, k=0.2, paint=mottle(0.03, 4, 7), bias=0.45)
                # collar of the shirt
                S.add("collar", torus((0.0, J["spine_05"][1] + 0.55, collar_z + 0.2), self.neck_r + 0.8, 1.1), scol, mat=CLOTH, k=0.5, bias=0.3)
            S.add("top", shell, tcol, mat=CLOTH, k=0.3, paint=tpaint, bias=0.3)
            # hems: a slightly thicker band at the bottom and at each sleeve end
            if tkind not in ("coveralls", "dress"):
                band = clip(offset(self.base, t + 0.4), self.torso_zone(hem, hem + 1.7, self.hip_w + 6))
                S.add("hem", band, shade(tcol, 0.9), mat=CLOTH, k=0.3, paint=tpaint, bias=0.35)
            if tkind == "coveralls":
                cuff = clip(offset(self.base, t + 0.45), self.legs_zone(hem, hem + 1.9))
                S.add("cuffs", cuff, shade(tcol, 0.88), mat=CLOTH, k=0.3, paint=tpaint, bias=0.35)
            for end, dr, sd in ends:
                # the cuff is grown from the arm alone, so it cannot spill onto the side of the chest
                ring = clip(offset(self.arm_fn[sd], t + 0.42), lambda p, e=end, d=dr: np.abs((p - e) @ d + 0.9) - 0.9)
                S.add("cuff", ring, shade(tcol, 0.93), mat=CLOTH, k=0.3, paint=tpaint, bias=0.35)
            if tkind == "polo":
                S.add("collar", clip(torus(tuple(neck_c + (0, 0.8, 0.1)), self.neck_r + 1.5, 1.25), half(1, neck_c[1] - 4.5)), shade(tcol, 0.86), mat=CLOTH, k=0.5, paint=tpaint, bias=0.4)
            if tkind == "coveralls":
                S.add("collar", torus(tuple(neck_c + (0, 0.5, 0.0)), self.neck_r + 1.6, 1.45), shade(tcol, 0.9), mat=CLOTH, k=0.6, paint=tpaint, bias=0.4)
                fy = lambda z: self.front_y(0.0, z)
                za, zb2 = J["spine_05"][2] + 2.0, J["pelvis"][2] + 1.0
                S.add("zip", capsule((0, fy(za) + t, za), (0, fy(zb2) + t, zb2), 0.55), "#27323f", mat=GLOSS, k=0.2, bias=0.5)
            if tkind == "jacket":
                # lapels along the V, two buttons below it
                top_z = J["spine_05"][2] + 4.0
                for sx in (1, -1):
                    a = np.array([sx * (top_z - zb) * 0.46, 0, top_z])
                    a[1] = self.front_y(a[0], a[2]) + t
                    bq = np.array([sx * 0.9, 0, zb + 1.2])
                    bq[1] = self.front_y(bq[0], bq[2]) + t
                    S.add("lapel", rcone(tuple(a + (sx * 0.7, 0, 0)), tuple(bq + (sx * 0.5, 0, 0)), 1.75, 1.25), shade(tcol, 1.12), mat=CLOTH, k=0.6, paint=tpaint, bias=0.6)
                for i in range(2):
                    zz = zb - 1.6 - i * 4.2
                    S.add("button", sphere((0.6, self.front_y(0.6, zz) + t + 0.2, zz), 0.85), shade(tcol, 0.45), mat=GLOSS, k=0.15, bias=0.6)
        # ---- extras on the chest
        ex = o.get("extras") or {}
        if ex.get("tie"):
            za, zb3 = J["spine_05"][2] + 3.2, J["spine_02"][2] + 3.6
            S.add("tie", rcone((0, self.front_y(0, za) + 0.9, za), (0, self.front_y(0, zb3) + 1.3, zb3), 1.2, 2.2), ex["tie"], mat=CLOTH, k=0.5, bias=0.7)
            S.add("tie", sphere((0, self.front_y(0, za) + 1.0, za + 0.5), 1.6), shade(ex["tie"], 0.85), mat=CLOTH, k=0.5, bias=0.7)
        if ex.get("patch"):
            z = J["spine_04"][2] + 1.5
            x = -(J["upperarm_l"][0] * 0.5)
            S.add("patch", rbox((x, self.front_y(x, z) + 1.25, z), (2.7, 0.55, 1.3), 0.4), ex["patch"], mat=CLOTH, k=0.2, bias=0.7)
        if ex.get("badge"):
            z = J["spine_04"][2] + 0.5
            x = J["upperarm_l"][0] * 0.5
            S.add("badge", rbox((x, self.front_y(x, z) + 1.3, z), (1.9, 0.5, 2.5), 0.4), "#f4f1ea", mat=GLOSS, k=0.2, bias=0.7)
            S.add("badge", rbox((x, self.front_y(x, z + 0.9) + 1.65, z + 0.9), (1.2, 0.35, 0.9), 0.3), ex["badge"], mat=GLOSS, k=0.1, bias=0.75)
        if ex.get("pearls"):
            for i in range(11):
                a = np.radians(-75 + i * 15)
                q = neck_c + np.array([np.sin(a) * (self.neck_r + 2.6), np.cos(a) * (self.neck_r + 2.4) + 0.4, -1.6 - np.cos(a) * 2.6])
                S.add("pearls", sphere(tuple(q), 0.95), ex["pearls"] if isinstance(ex["pearls"], str) else "#fbf6ec", mat=GLOSS, k=0.1, bias=0.8)
        if o.get("apron"):
            acol = o["apron"]
            za, zb4 = J["spine_04"][2] + 3.0, knee + 6.5
            zone = lambda p: np.maximum(np.maximum(zb4 - p[:, 2], p[:, 2] - za), np.maximum(np.abs(p[:, 0]) - (self.hip_w - 2.2), J["spine_02"][1] + 1.0 - p[:, 1]))
            # below the hips it hangs straight instead of hugging the legs
            hang = rbox((0, J["pelvis"][1] + 7.2 * (0.6 + 0.4 * self.b.get("belly", 1.0)), (zb4 + J["pelvis"][2] - 2) / 2), (self.hip_w - 2.2, 0.9, (J["pelvis"][2] - 2 - zb4) / 2), 0.8)
            S.add("apron", union(clip(offset(self.base, 1.75), zone), hang, k=1.0), acol, mat=CLOTH, k=0.3, paint=mottle(0.04, 4, 9), bias=0.55)
            S.add("apron", clip(torus(tuple(neck_c + (0, 0.5, -0.5)), self.neck_r + 2.1, 0.7), half(2, neck_c[2] - 2.5)), acol, mat=CLOTH, k=0.3, bias=0.55)
            for sx in (1, -1):
                S.add("apron", capsule((sx * (self.hip_w - 2.4), self.front_y(sx * (self.hip_w - 2.4), za - 0.5) + 1.6, za - 0.5),
                                       (sx * 3.6, neck_c[1] + self.neck_r + 1.6, neck_c[2] - 1.5), 0.62), acol, mat=CLOTH, k=0.3, bias=0.55)
            S.add("apron_pocket", rbox((0, self.front_y(0, J["pelvis"][2] + 3.5) + 2.3, J["pelvis"][2] + 3.5), (5.2, 0.5, 2.9), 0.5), shade(acol, 0.92), mat=CLOTH, k=0.3, bias=0.6)

        # ---- hands (skin, or gloves with a cuff)
        gl = o.get("gloves") if not al else None
        for sd in ("l", "r"):
            hcol = gl or self.skin_col
            S.add("hand_" + sd, self.hand(sd), hcol, mat=CLOTH if gl else skin_mat, k=0.5,
                  paint=mottle(0.04, 3, 4) if gl else skin_paint, bias=0.05)
            if gl:
                w, e = J["hand_" + sd], J["lowerarm_" + sd]
                d = unit(w - e)
                S.add("glove_cuff", clip(sphere(tuple(w - d * 1.2), self.r(2.75) + 1.5), lambda p, c=w - d * 1.2, d=d: np.abs((p - c) @ d) - 1.5),
                      shade(gl, 0.88), mat=CLOTH, k=0.4, bias=0.4)

        # ---- shoes
        sh = o.get("shoes") or {}
        scol = sh.get("color", "#2b2b35")
        for sd in ("l", "r"):
            body, heel, toe = self.shoe(sd)
            if al and al.get("feet") == "bare":
                S.add("shoe_" + sd, body, self.skin_col, mat=GLOSS, k=0.8, paint=skin_paint, bias=0.4)
                continue
            S.add("shoe_" + sd, body, scol, mat=GLOSS if sh.get("shiny", True) else MATTE, k=0.6, paint=mottle(0.03, 3, 8), bias=0.4)
            sole = clip(offset(body, 0.45), slab(2, -0.1, 1.45))
            S.add("sole_" + sd, sole, sh.get("sole", "#efe6d8"), mat=MATTE, k=0.2, bias=0.5)
        return S

    def front_y(self, x, z):
        """Where the front of the bare body is at (x, z): for placing things on the chest."""
        ys = np.linspace(-2.0, 30.0, 161)
        p = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], 1)
        d = self.base(p)
        ins = np.flatnonzero(d < 0)
        return float(ys[ins[-1]]) if len(ins) else 8.0

    # ------------------------------------------------------------------ bones
    def bone_lines(self):
        """The lines that pin each bone's weight (see weights.harmonic). Hands count as one bone here; their fingers
        are split up afterwards (hand_lines)."""
        J = self.J
        L = []
        L += [("pelvis", J["pelvis"], J["spine_01"]), ("pelvis", J["pelvis"], J["thigh_l"]), ("pelvis", J["pelvis"], J["thigh_r"])]
        for a, b in (("spine_01", "spine_02"), ("spine_02", "spine_03"), ("spine_03", "spine_04"), ("spine_04", "spine_05"),
                     ("spine_05", "neck_01"), ("neck_01", "neck_02"), ("neck_02", "head")):
            L.append((a, J[a], J[b]))
        L += [("spine_05", J["spine_05"], J["clavicle_l"]), ("spine_05", J["spine_05"], J["clavicle_r"])]
        L.append(("head", J["head"], J["head"] + (0, 0.8, 9.0)))
        for sd in ("l", "r"):
            L += [("clavicle_" + sd, J["clavicle_" + sd], J["upperarm_" + sd]),
                  ("upperarm_" + sd, J["upperarm_" + sd], J["lowerarm_" + sd]),
                  ("lowerarm_" + sd, J["lowerarm_" + sd], J["hand_" + sd]),
                  ("thigh_" + sd, J["thigh_" + sd], J["calf_" + sd]),
                  ("calf_" + sd, J["calf_" + sd], J["foot_" + sd]),
                  ("foot_" + sd, J["foot_" + sd], J["ball_" + sd]),
                  ("foot_" + sd, J["foot_" + sd], J["foot_" + sd] + (0, -3.5, -5.0)),
                  ("ball_" + sd, J["ball_" + sd], J["ball_" + sd] + (0, 4.0, -0.8))]
            for _, pts in self.fingers[sd]["fingers"]:
                L.append(("hand_" + sd, J["hand_" + sd], pts[0]))
                for i in range(3):
                    L.append(("hand_" + sd, pts[i], pts[i + 1]))
            th = self.fingers[sd]["thumb"]
            L.append(("hand_" + sd, J["hand_" + sd], th[0]))
            for i in range(3):
                L.append(("hand_" + sd, th[i], th[i + 1]))
        return [(n, np.asarray(a, float), np.asarray(b, float)) for n, a, b in L]

    def hand_lines(self, sd):
        """Inside one hand: the palm, and each finger joint's own bone. The forearm counts as palm here."""
        J = self.J
        H = "hand_" + sd
        L = [(H, J["lowerarm_" + sd], J["hand_" + sd])]
        for name, pts in self.fingers[sd]["fingers"]:
            L.append((H, J["hand_" + sd], pts[0]))
            for i, k in enumerate(("01", "02", "03")):
                L.append(("%s_%s_%s" % (name, k, sd), pts[i], pts[i + 1]))
        th = self.fingers[sd]["thumb"]
        L.append((H, J["hand_" + sd], th[0]))
        for i, k in enumerate(("01", "02", "03")):
            L.append(("thumb_%s_%s" % (k, sd), th[i], th[i + 1]))
        return [(n, np.asarray(a, float), np.asarray(b, float)) for n, a, b in L]
