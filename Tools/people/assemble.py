"""Blueprint -> finished person: meshes the body and the head, weights them to the skeleton, and can pose them with
the game's clips for offline checks.
"""
import time

import numpy as np

import skel
import weights as wt
from body import Body
from solid import Mesh


class Person:
    def __init__(self, bp, alien=False, quality=1.0, log=print):
        """bp: a resolved blueprint (blueprint.load). alien=True builds the true form (same body and outfit, the
        alien's head, hands and skin)."""
        self.bp = dict(bp)
        if alien:
            self.bp["alien_form"] = bp["alien"]
        self.name = bp["name"] + ("_Alien" if alien else "")
        self.sk = skel.Skeleton(bp["build"], bp["build"].get("bind_arm_raise", 24.0))
        self.quality = quality
        self.log = log
        self.eyes = []
        self._build()

    def _build(self):
        import heads
        t0 = time.time()
        bp, sk, q = self.bp, self.sk, self.quality
        body = Body(bp, sk)
        self.body = body
        head = heads.build(bp, sk, body)
        self.eyes = head.eyes
        self.height = head.top_z
        bs = body.solid()
        hs = head.solid
        # --- body: one surface, weighted through its inside
        bm = bs.mesh(voxel=0.44 / q ** 0.5, tris=int(23000 * q), occluder=hs.dist)
        bm.cut_layers(bs)
        names, W = wt.harmonic(bs.dist, body.bone_lines(), bm.v, voxel=0.9)
        W = wt.smooth_on_mesh(W, bm.f, len(bm.v), iters=2)
        # fingers: split the hand's share between the palm and the finger bones
        cols = {n: W[:, i].copy() for i, n in enumerate(names)}
        for sd in ("l", "r"):
            H = "hand_" + sd
            m = cols[H] > 0.02
            if not m.any():
                continue
            hn, HW = wt.harmonic(bs.dist, body.hand_lines(sd), bm.v[m], voxel=0.38)
            share = cols[H][m].copy()
            for i, n in enumerate(hn):
                c = cols.setdefault(n, np.zeros(len(bm.v)))
                if n == H:
                    c[m] = share * HW[:, i]
                else:
                    c[m] = c[m] + share * HW[:, i]
        # a skirt hangs from the hips: it follows the legs only part of the way (or its front would lift like a tray
        # with every step)
        skirt = np.isin(bm.lay, [i for i, L in enumerate(bs.layers) if L.name in ("skirt", "skirt_hem")])
        if skirt.any() and (~skirt).any():
            # ...fading in over a few cm from wherever the skirt meets something else (the jacket's hem, the legs
            # under it): vertices on a shared edge must keep identical weights, or the seam opens when she walks
            from scipy.spatial import cKDTree
            dist, _ = cKDTree(bm.v[~skirt]).query(bm.v[skirt])
            amount = np.clip(dist / 4.0, 0, 1) * 0.5
            for sd in ("l", "r"):
                for bone in ("thigh_" + sd, "calf_" + sd):
                    if bone in cols:
                        moved = cols[bone][skirt] * amount
                        cols[bone][skirt] -= moved
                        cols["pelvis"][skirt] += moved
        all_names = list(cols)
        Wall = np.stack([cols[n] for n in all_names], 1)
        # The two sides of every colour edge are separate vertices at the same spot (so the colours stay crisp).
        # They must carry exactly the same weights, or the edge opens into a hairline crack when the body moves:
        # weld by position and share the average.
        key = np.round(bm.v * 1000).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        cnt = np.bincount(inv)
        acc = np.zeros((len(cnt), Wall.shape[1]))
        np.add.at(acc, inv, Wall)
        Wall = (acc / cnt[:, None])[inv]
        top, w4 = wt.top4(all_names, Wall)
        bm.bones = np.array(all_names, dtype=object)[top]
        bm.w = w4
        bm.split_layers()
        # --- head: rigid on the head bone
        hm = hs.mesh(voxel=0.29 / q ** 0.5, tris=int(18000 * q), occluder=bs.dist, ao_scale=0.8)
        hm.cut_layers(hs)
        hm.bones = np.full((len(hm.v), 4), "head", dtype=object)
        hm.w = np.zeros((len(hm.v), 4))
        hm.w[:, 0] = 1.0
        hm.split_layers()
        self.parts = [bm, hm]
        self.mesh = Mesh.merge(self.parts)
        self.log("  %-18s body %5d tris, head %5d tris, %d verts, %.0f cm tall, %.1f s" % (
            self.name, len(bm.f), len(hm.f), len(self.mesh.v), self.height, time.time() - t0))

    # ------------------------------------------------------------------ posing (same maths as the game's CPU skin)
    def posed(self, clip=None, frame=0, arm_spread=None, look_yaw=0.0, dqs=False):
        """The mesh in a pose. clip None = the bind pose. Returns (dict mesh for render, head (R, t))."""
        m = self.mesh
        sk = self.sk
        if clip is None:
            pos, rot = sk.pos, sk.rot
        else:
            sp = self.bp["build"].get("arm_spread", 0.0) if arm_spread is None else arm_spread
            # the wider stance is for walking: standing, the idle clip already plants the feet apart
            ls = self.bp["build"].get("leg_spread", 0.0) if clip != "idle" else 0.0
            pos, rot = sk.pose(skel.clip(clip) if isinstance(clip, str) else clip, frame, sp, look_yaw, ls)
        bones = sorted(set(m.bones.ravel().tolist()))
        R, T = sk.skin_mats(pos, rot, bones)
        bi = {b: i for i, b in enumerate(bones)}
        idx = np.vectorize(bi.get)(m.bones)
        v = np.zeros_like(m.v)
        n = np.zeros_like(m.n)
        for k in range(4):
            w = m.w[:, k:k + 1]
            if not (w > 0).any():
                continue
            Rk = R[idx[:, k]]
            v += w * (np.einsum("nij,nj->ni", Rk, m.v) + T[idx[:, k]])
            n += w * np.einsum("nij,nj->ni", Rk, m.n)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        hk = bi["head"]
        return dict(v=v, n=n, c=m.c, ao=m.ao, mat=m.mat, f=m.f), (R[hk], T[hk])

    def render_meshes(self, clip=None, frame=0, look=None, **kw):
        import render
        mesh, (hR, hT) = self.posed(clip, frame, **kw)
        return [mesh] + render.eye_meshes(self.eyes, hR, hT, look)
