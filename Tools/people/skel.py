"""The skeleton side of the blueprint people: the mannequin's reference skeleton, the cartoon proportions laid over
it, and the game's locomotion clips, so a body can be posed here exactly as the game will pose it.

Everything is in the mannequin's mesh space: +Y forward, +X the character's LEFT, +Z up, centimetres, feet at z = 0.
Data comes from the game (console command ns.DumpAnim): Art/rig/manny_skeleton.json and anim_<clip>.json.

Transforms follow Unreal's convention: a child's component-space transform is  rot = parent.rot * local.rot,
pos = parent.pos + parent.rot.rotate(local.pos).
"""
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RIG = os.path.join(ROOT, "Art", "rig")

# The seven proportion factors (NSRig.h FNSBodyShape): each scales the local offsets of a group of bones.
FACTORS = ("leg", "spine", "neck", "arm", "hand", "hip", "shoulder", "foot")


def qmul(a, b):
    """Hamilton product of quaternions stored (x, y, z, w); works on arrays (..., 4)."""
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], -1)


def qinv(q):
    return q * np.array([-1.0, -1.0, -1.0, 1.0])


def qrot(q, v):
    """Rotate vectors v (..., 3) by quaternions q (..., 4)."""
    u = q[..., :3]
    w = q[..., 3:4]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def qaxis(axis, deg):
    a = np.radians(deg) * 0.5
    ax = np.asarray(axis, float)
    ax = ax / np.linalg.norm(ax)
    return np.array([ax[0] * np.sin(a), ax[1] * np.sin(a), ax[2] * np.sin(a), np.cos(a)])


def qmat(q):
    """3x3 rotation matrices (column-vector convention: v' = M @ v) from quaternions (..., 4)."""
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


class Skeleton:
    """The mannequin's reference skeleton with a body shape's proportions applied (same maths as NS::StyleLocal)."""

    def __init__(self, shape=None, bind_arm_raise=0.0):
        d = json.load(open(os.path.join(RIG, "manny_skeleton.json")))["bones"]
        self.names = [b["name"] for b in d]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.parent = np.array([b["parent"] for b in d])
        self.ref_loc = np.array([b["loc"] for b in d], float)
        self.ref_quat = np.array([b["quat"] for b in d], float)
        self.shape = dict(leg=1.0, spine=1.0, neck=1.0, arm=1.0, hand=1.0, hip=1.0, shoulder=1.0, foot=1.0)
        if shape:
            self.shape.update({k: float(shape[k]) for k in FACTORS if k in shape})
        self.loc, self.pelvis_f = self._style()
        # The bind pose: the mannequin's A-pose, with the arms lifted further from the sides by bind_arm_raise
        # degrees. Chunky arms and sleeves need the room: at 45 degrees a short sleeve's end touches the chest and
        # the two would be meshed (and weighted) as one piece. The game binds the mesh in this same pose.
        self.bind_arm_raise = float(bind_arm_raise)
        self.bind_quat = self.ref_quat.copy()
        if bind_arm_raise:
            _, rot0 = self.fk(self.loc, self.ref_quat)
            for sd, sign in (("l", -1.0), ("r", 1.0)):
                k = self.index["upperarm_" + sd]
                pr = rot0[self.parent[k]]
                self.bind_quat[k] = qmul(qmul(qmul(qinv(pr), qaxis((0, 1, 0), sign * bind_arm_raise)), pr), self.ref_quat[k])
        self.pos, self.rot = self.fk(self.loc, self.bind_quat)         # component space

    def _factor(self, n):
        s = self.shape
        if n.startswith("ik_") or n == "root":
            return 1.0
        if n.startswith("spine_0"):
            return 1.0 if "latissimus" in n else s["spine"]
        if n in ("neck_01", "neck_02", "head"):
            return s["neck"]
        if n in ("upperarm_l", "upperarm_r"):
            return s["shoulder"]
        if n.startswith(("upperarm_", "lowerarm_", "hand_")):
            return s["arm"]
        if "metacarpal" in n or n.startswith(("index_", "middle_", "ring_", "pinky_", "thumb_")):
            return s["hand"]
        if n in ("thigh_l", "thigh_r"):
            return s["hip"]
        if n.startswith(("thigh_", "calf_", "foot_")):
            return s["leg"]
        if n.startswith("ball_"):
            return s["foot"]
        return 1.0

    def _style(self):
        pos, _ = self.fk(self.ref_loc, self.ref_quat)
        s = self.shape
        i = self.index
        pz, tz, fz = pos[i["pelvis"], 2], pos[i["thigh_l"], 2], pos[i["foot_l"], 2]
        tz2 = fz + s["leg"] * (tz - fz)            # the ankles stay put; the hips come down with the shorter legs
        pz2 = tz2 + (pz - tz) * s["hip"]
        pelvis_f = pz2 / pz if pz > 1 else 1.0
        loc = self.ref_loc.copy()
        for k, n in enumerate(self.names):
            loc[k] = self.ref_loc[k] * (pelvis_f if n == "pelvis" else self._factor(n))
        return loc, pelvis_f

    def fk(self, loc, quat):
        """Local translations and rotations -> component-space positions and rotations (parents precede children)."""
        n = len(self.names)
        pos = np.zeros((n, 3))
        rot = np.zeros((n, 4))
        for k in range(n):
            p = self.parent[k]
            if p < 0:
                pos[k], rot[k] = loc[k], quat[k]
            else:
                rot[k] = qmul(rot[p], quat[k])
                pos[k] = pos[p] + qrot(rot[p], loc[k])
        return pos, rot

    def J(self, name):
        return self.pos[self.index[name]].copy()

    def pose(self, clip, frame, arm_spread=0.0, look_yaw=0.0, leg_spread=0.0):
        """Component-space joint positions and rotations for one frame of a clip, as the game's anim proxy builds
        them: the clip's rotations, this body's bone lengths, the pelvis height scaled, the root pinned."""
        f = clip["frames"][frame % len(clip["frames"])]
        quat = np.array(f["q"], float)
        loc = self.loc.copy()
        loc[self.index["pelvis"]] = np.array(f["pelvis"], float) * self.pelvis_f
        loc[0] = 0.0
        # arms and legs held a little out from the body, the feet turned back so the soles stay flat (the game's
        # anim proxy does the same, in this order)
        for bone, deg in (("upperarm", arm_spread), ("thigh", leg_spread), ("foot", -leg_spread)):
            if not deg:
                continue
            pos, rot = self.fk(loc, quat)
            for sd, sign in (("l", -1.0), ("r", 1.0)):
                k = self.index["%s_%s" % (bone, sd)]
                pr = rot[self.parent[k]]
                r_cs = qaxis((0, 1, 0), sign * deg)
                quat[k] = qmul(qmul(qmul(qinv(pr), r_cs), pr), quat[k])
        if look_yaw:
            for b, w in (("neck_02", 0.4), ("head", 0.6)):
                k = self.index[b]
                quat[k] = qmul(quat[k], qaxis((1, 0, 0), look_yaw * w))
        return self.fk(loc, quat)

    def skin_mats(self, pos, rot, bones):
        """Per listed bone: (R, t) taking a bind-pose point to the posed point."""
        out_r, out_t = [], []
        for b in bones:
            k = self.index[b]
            rb, rn = qmat(self.rot[k]), qmat(rot[k])
            r = rn @ rb.T
            out_r.append(r)
            out_t.append(pos[k] - r @ self.pos[k])
        return np.array(out_r), np.array(out_t)


_clips = {}


def clip(name):
    if name not in _clips:
        _clips[name] = json.load(open(os.path.join(RIG, "anim_%s.json" % name)))
    return _clips[name]


if __name__ == "__main__":
    # self-check against the game's own dump of the stylized skeleton (ns.DumpRig)
    for shp, fac in (("std", dict(leg=0.62, spine=0.82, neck=0.45, arm=1.0, hand=1.35, hip=0.9, shoulder=0.85)),
                     ("stout", dict(leg=0.52, spine=0.78, neck=0.32, arm=0.96, hand=1.35, hip=1.0, shoulder=0.85)),
                     ("tall", dict(leg=0.74, spine=0.9, neck=0.6, arm=1.06, hand=1.35, hip=0.9, shoulder=0.8))):
        sk = Skeleton(fac)
        ref = {b["name"]: np.array(b["pos"]) for b in json.load(open(os.path.join(RIG, "rig_%s.json" % shp)))["bones"]}
        err = max(np.linalg.norm(sk.J(n) - ref[n]) for n in sk.names if n in ref)
        print("%-6s %d bones, worst joint difference from the game's dump: %.4f cm, pelvis factor %.4f" % (shp, len(sk.names), err, sk.pelvis_f))
    sk = Skeleton()
    for n in ("pelvis", "spine_05", "neck_01", "head", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "middle_01_l", "middle_03_l",
              "thigh_l", "calf_l", "foot_l", "ball_l"):
        print("  %-12s %s" % (n, np.round(sk.J(n), 1)))
    w = clip("walk")
    p, r = sk.pose(w, 0)
    print("walk: %d frames, %.3f s; frame 0 pelvis %s foot_l %s foot_r %s" % (len(w["frames"]), w["length"], np.round(p[sk.index["pelvis"]], 1),
          np.round(p[sk.index["foot_l"]], 1), np.round(p[sk.index["foot_r"]], 1)))
