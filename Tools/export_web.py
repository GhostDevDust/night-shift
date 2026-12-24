"""Exports the levels and the assets the web playtest build needs into web/ (no Unreal required).

  python Tools/export_web.py

The levels are NOT read from the .umaps: build_plant.py and build_bank.py (the scripts that build them inside Unreal)
are run here against a small stand-in for the `unreal` module that records every actor they place. The results are
web/level.json (the plant, night one), web/bank.json (the bank, night two) and web/street.json (Main Street, night three), with the same numbers as the real
levels: Unreal cm, Z up, yaw in degrees. Assets are copied to web/assets.
"""
import json
import math
import os
import shutil
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "Tools")
WEB = os.path.join(ROOT, "web")

ACTORS = []


# ------------------------------------------------------------------------------------------ a stand-in `unreal`
class Vector:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __mul__(self, k):
        return Vector(self.x * k, self.y * k, self.z * k)

    def cross(self, o):
        return Vector(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)

    def j(self):
        return [round(self.x, 4), round(self.y, 4), round(self.z, 4)]


class Rotator:
    def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
        self.roll, self.pitch, self.yaw = float(roll), float(pitch), float(yaw)
        self.axes = None

    def j(self):
        return [round(self.pitch, 4), round(self.yaw, 4), round(self.roll, 4)]


class LinearColor:
    def __init__(self, r=0, g=0, b=0, a=1):
        self.r, self.g, self.b, self.a = r, g, b, a

    def j(self):
        return [round(self.r, 5), round(self.g, 5), round(self.b, 5)]


class Color:
    def __init__(self, r=0, g=0, b=0, a=255):
        self.r, self.g, self.b, self.a = r, g, b, a

    def j(self):
        return [self.r / 255.0, self.g / 255.0, self.b / 255.0]


def jval(v):
    # actors first: a Thing answers any attribute (hasattr(v, "j") is always true for one)
    if isinstance(v, Thing):
        return v.label or v.name
    if hasattr(v, "j"):
        return v.j()
    if isinstance(v, (list, tuple)):
        return [jval(x) for x in v]
    if isinstance(v, (int, float, str, bool)) or v is None:
        return v
    return str(v)


class Thing:
    """Any asset, component or actor: remembers what is set on it."""

    def __init__(self, kind, name=""):
        self.kind, self.name, self.label = kind, name, ""
        self.props = {}
        self.params = {}
        self.parent = None

    def set_editor_property(self, k, v):
        self.props[k] = v

    def get_editor_property(self, k):
        if k == "static_materials":
            return [None]
        return self.props.get(k)

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        if k.startswith("set_"):
            return lambda *a, **kw: self.props.__setitem__(k[4:], a[0] if len(a) == 1 else a)
        if k in ("static_mesh_component", "light_component", "component", "decal", "settings"):
            c = Thing("component")
            self.__dict__[k] = c
            return c
        return lambda *a, **kw: None


class Actor(Thing):
    def __init__(self, cls, loc, rot):
        Thing.__init__(self, "actor", cls)
        self.loc, self.rot = loc, rot or Rotator()
        self.scale = Vector(1, 1, 1)
        self.folder = ""
        ACTORS.append(self)

    def set_actor_scale3d(self, v):
        self.scale = v

    def set_actor_label(self, s):
        self.label = s

    def set_folder_path(self, s):
        self.folder = s

    def set_actor_rotation(self, r, _tp=False):
        self.rot = r


class _Named:
    def __init__(self, n):
        self.n = n

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return self.n + "." + k

    def __call__(self, *a, **kw):
        return Thing(self.n)


def make_unreal():
    u = types.ModuleType("unreal")
    u.Vector, u.Rotator, u.LinearColor, u.Color = Vector, Rotator, LinearColor, Color
    u.Vector4 = lambda *a: list(a)

    class EAL:
        @staticmethod
        def load_asset(path):
            return Thing("asset", path.split("/")[-1].split(".")[-1])

        @staticmethod
        def does_asset_exist(path):
            n = path.split("/")[-1]
            if n.startswith("SM_"):
                return os.path.exists(os.path.join(ROOT, "Art", "meshes", n + ".glb"))
            if n.startswith("MI_Decal_"):
                return os.path.exists(os.path.join(ROOT, "Art", "textures", "T_Decal" + n[9:] + ".png"))
            if n.startswith("MI_Flat_") or n.endswith("_Glow"):
                return False
            return True

        delete_asset = staticmethod(lambda p: None)
        save_loaded_asset = staticmethod(lambda a: None)

    class MEL:
        @staticmethod
        def set_material_instance_parent(mi, parent):
            mi.parent = parent

        @staticmethod
        def set_material_instance_vector_parameter_value(mi, k, v):
            mi.params[k] = v

        @staticmethod
        def set_material_instance_scalar_parameter_value(mi, k, v):
            mi.params[k] = v

    class ActorSub:
        @staticmethod
        def spawn_actor_from_class(cls, loc=None, rot=None):
            return Actor(cls if isinstance(cls, str) else getattr(cls, "name", str(cls)), loc or Vector(), rot)

        get_all_level_actors = staticmethod(lambda: ACTORS)

    class LevelSub:
        new_level = staticmethod(lambda m: True)
        save_current_level = staticmethod(lambda: True)

    class Tools:
        @staticmethod
        def create_asset(name, folder, cls, factory):
            return Thing("asset", name)

    class MathLibrary:
        @staticmethod
        def make_rot_from_zx(z, x):
            r = Rotator()
            r.axes = {"z": z.j(), "x": x.j()}
            return r

    class World(Thing):
        def get_world_settings(self):
            return Thing("ws")

    class EdSub:
        get_editor_world = staticmethod(lambda: World("world"))

    subs = {"EditorActorSubsystem": ActorSub, "LevelEditorSubsystem": LevelSub, "UnrealEditorSubsystem": EdSub}
    u.EditorAssetLibrary = EAL
    u.MaterialEditingLibrary = MEL
    u.MathLibrary = MathLibrary
    u.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: Tools)
    u.get_editor_subsystem = lambda c: subs[c]
    for n in subs:
        setattr(u, n, n)
    for n in ("StaticMeshActor", "PointLight", "SpotLight", "DirectionalLight", "SkyLight", "ExponentialHeightFog",
              "PostProcessVolume", "PlayerStart", "DecalActor", "NavMeshBoundsVolume"):
        setattr(u, n, n)
    for n in ("MaterialInstanceConstant", "MaterialInstanceConstantFactoryNew", "WeightedBlendables", "WeightedBlendable"):
        setattr(u, n, _Named(n))
    for n in ("CollisionEnabled", "LightUnits", "SkyLightSourceType", "AutoExposureMethod", "NSZoneKind"):
        setattr(u, n, _Named(n))
    u.load_class = lambda outer, path: path.split(".")[-1]
    u.load_object = lambda outer, path: Thing("asset", path)
    u.log_warning = lambda s: print("  [plant]", s)
    u.log_error = u.log_warning
    return u


# ------------------------------------------------------------------------------------------ the level
def srgb_hex_from_key(name):
    return "#" + name.split("_")[2]


def record(script, build):
    """Runs a level-building script against the stand-in `unreal` (a fresh actor list each time) and returns what it
    placed. build_bank.py imports build_plant.py for its helpers; NS_BUILD tells build_plant not to build itself."""
    if getattr(sys.modules.get("unreal"), "__stand_in__", False) is not True:
        sys.modules["unreal"] = make_unreal()
        sys.modules["unreal"].__stand_in__ = True
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    os.environ["NS_OUTLINE"] = "0"
    was = os.environ.get("NS_BUILD")
    os.environ["NS_BUILD"] = build
    del ACTORS[:]
    path = os.path.join(TOOLS, script)
    src = open(path, encoding="utf-8").read()
    g = {"__name__": os.path.splitext(script)[0], "__file__": path}
    try:
        exec(compile(src, script, "exec"), g)
    finally:
        if was is None:
            os.environ.pop("NS_BUILD", None)
        else:
            os.environ["NS_BUILD"] = was
    return list(ACTORS)


def export_level(script="build_plant.py", build="plant", out_name="level.json"):
    placed = record(script, build)
    out = {"units": "Unreal cm, Z up, left-handed; rot = [pitch, yaw, roll] degrees",
           "boxes": [], "meshes": [], "images": [], "decals": [], "lights": [], "actors": [], "start": None}
    for a in placed:
        c = a.name
        base = {"label": a.label, "folder": a.folder, "loc": a.loc.j(), "rot": a.rot.j()}
        if c == "StaticMeshActor":
            comp = a.static_mesh_component
            mesh = comp.props.get("static_mesh")
            mat = comp.props.get("material")
            mat = mat[1] if isinstance(mat, tuple) else mat
            shadow = bool(comp.props.get("cast_shadow", True))
            collide = "collision_enabled" not in comp.props
            base["scale"] = a.scale.j()
            flat_plane = mesh.name == "Plane" and mat is not None and mat.name.startswith("MI_Flat_")
            if mesh.name in ("Cube", "Cylinder", "Sphere") or flat_plane:
                p = mat.params
                base.update(shape=mesh.name, color=srgb_hex_from_key(mat.name), rough=p.get("Roughness", 0.75),
                            glow=p.get("Glow", 0.0), shadow=shadow, collide=collide)
                if p.get("GridCm"):
                    col = p["Grout"]
                    base.update(grid=p["GridCm"], line=p.get("LineCm", 1.2), grout=col.j())
                if p.get("Grime"):
                    base["grime"] = p["Grime"]
                out["boxes"].append(base)
            elif mesh.name == "Plane":
                tex = mat.parent.name if mat.parent is not None else mat.name
                base.update(tex="T_" + tex[3:], glow=mat.params.get("Glow", 0.0), axes=a.rot.axes)
                out["images"].append(base)
            else:
                base.update(mesh=mesh.name, shadow=shadow, collide=collide)
                if a.props.get("tags"):
                    base["tags"] = [str(t) for t in a.props["tags"]]
                out["meshes"].append(base)
        elif c == "DecalActor":
            d = a.decal
            base.update(tex="T_Decal" + d.props["decal_material"].name[9:], size=d.props["decal_size"].j())
            out["decals"].append(base)
        elif c in ("PointLight", "SpotLight", "DirectionalLight", "SkyLight"):
            lc = a.light_component
            base.update(type=c, **{k: jval(v) for k, v in lc.props.items() if k in (
                "intensity", "light_color", "attenuation_radius", "cast_shadows", "outer_cone_angle", "inner_cone_angle")})
            out["lights"].append(base)
        elif c == "PlayerStart":
            out["start"] = base
        elif c.startswith("NS"):
            base.update(cls=c, props={k: jval(v) for k, v in a.props.items()})
            out["actors"].append(base)
    os.makedirs(WEB, exist_ok=True)
    with open(os.path.join(WEB, out_name), "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("%s: %d boxes, %d meshes, %d images, %d decals, %d lights, %d gameplay actors" % (
        out_name, len(out["boxes"]), len(out["meshes"]), len(out["images"]), len(out["decals"]), len(out["lights"]), len(out["actors"])))
    return out


# ------------------------------------------------------------------------------------------ the assets
RUNTIME_MESHES = ["SM_CowBody", "SM_CowHead", "SM_CowLeg", "SM_CowTail", "SM_PenRail", "SM_Trough", "SM_ClawTrolley",
                  "SM_ClawHub", "SM_ClawProng", "SM_GrinderBody", "SM_GrinderRoller", "SM_MeatBlob", "SM_MixerTank",
                  "SM_MixerPaddle", "SM_GooSurface", "SM_VatStand", "SM_Vat", "SM_GooStream", "SM_ConveyorSeg", "SM_CanOpen",
                  "SM_CanLid", "SM_SeamerHead",
                  "SM_Poop", "SM_PoopSplat", "SM_Laptop", "SM_Mop", "SM_Glove", "SM_DuctTape", "SM_Screwdriver",
                  "SM_PolaroidBusted", "SM_PolaroidHeld", "SM_Vent", "SM_VentCover", "SM_Flashlight", "SM_Memo", "SM_TapeLight"]
PEOPLE = ["Plimpton", "Plimpton_Alien", "Gus", "WorkerA", "WorkerA_Alien", "WorkerB", "WorkerB_Alien",
          "ExecA", "ExecA_Alien", "ExecB", "ExecB_Alien",
          # night two, the bank: the guards and the Chairman (docs/BANK.md)
          "GuardA", "GuardA_Alien", "GuardB", "GuardB_Alien", "Chairman", "Chairman_Alien",
          # night three, the street: the anchor, the set, the passers-by (docs/STREET.md)
          "Anchor", "Anchor_Alien", "Director", "Director_Alien", "Vendor", "Vendor_Alien", "WitnessA", "WitnessB", "WitnessB_Alien",
          "NightOwl", "Drunk"]


def pack_person(src, dst):
    """Art/rig/<Name>.nsm (the game's format, see Tools/people/nsm.py) -> a half-size .nsw for the web: a JSON header
    (bones, sections, the EXT2 block) then per section float32 positions, int8 normals, the colour bytes, uint8 bone
    indices, uint8 weights and uint16/32 indices."""
    import struct
    import numpy as np
    b = open(src, "rb").read()
    assert b[:4] == b"NSM1"
    off = [4]

    def i32():
        v = struct.unpack_from("<i", b, off[0])[0]; off[0] += 4; return v

    def f32(n=1):
        v = struct.unpack_from("<%df" % n, b, off[0]); off[0] += 4 * n; return [float(x) for x in v]

    def text():
        n = i32(); v = b[off[0]:off[0] + n].decode(); off[0] += n; return v

    def arr(dtype, n):
        a = np.frombuffer(b, dtype, n, off[0]); off[0] += a.nbytes; return a

    bones = [text() for _ in range(i32())]
    head = {"bones": bones, "sections": []}
    blobs = []
    for _ in range(i32()):
        mat, nv, ni = i32(), i32(), i32()
        pos = arr("<f4", nv * 3)
        nrm = arr("<f4", nv * 3).reshape(-1, 3)
        col = arr("u1", nv * 4)
        arr("<f4", nv * 2)
        bi = arr("u1", nv * 4)
        w = arr("<f4", nv * 4).reshape(-1, 4)
        idx = arr("<u4", ni)
        n8 = np.zeros((nv, 4), np.int8)
        n8[:, :3] = np.clip(np.round(nrm * 127), -127, 127)
        w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
        w8 = np.round(w * 255).astype(np.int32)
        w8[:, 0] += 255 - w8.sum(1)                       # the four weights add up to exactly 255
        small = nv < 65536
        ib = idx.astype("<u2" if small else "<u4").tobytes()
        ib += bytes((-len(ib)) % 4)
        head["sections"].append({"mat": mat & 0xFF, "rigid": bool(mat & 0x100), "nv": nv, "ni": ni, "idx16": small})
        blobs += [pos.tobytes(), n8.tobytes(), col.tobytes(), bi.tobytes(), w8.astype(np.uint8).tobytes(), ib]
    if b[off[0]:off[0] + 4] == b"EXT2":
        off[0] += 4
        ext = {"profile": text()}
        ext["shape"] = dict(zip(("leg", "spine", "neck", "arm", "hand", "hip", "shoulder", "foot"), f32(8)))
        ext["scale"], ext["armSpread"], ext["height"], ext["bindArmRaise"], ext["legSpread"] = f32(5)
        ext["eyes"] = []
        for _ in range(i32()):
            v = f32(12)
            ext["eyes"].append({"pos": v[0:3], "r": v[3], "pupil": v[4], "dir": v[5:8], "lid": v[8], "lidCol": v[9:12]})
        head["ext"] = ext
    js = json.dumps(head, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    with open(dst, "wb") as fh:
        fh.write(b"NSW1" + struct.pack("<I", len(js)) + js + b"".join(blobs))


def copy_assets(*levels):
    A = os.path.join(WEB, "assets")
    for sub in ("meshes", "rig", "sounds", "textures"):
        os.makedirs(os.path.join(A, sub), exist_ok=True)
    meshes = sorted(set(RUNTIME_MESHES).union(*(set(m["mesh"] for m in lv["meshes"]) for lv in levels)))
    for n in meshes:
        shutil.copyfile(os.path.join(ROOT, "Art", "meshes", n + ".glb"), os.path.join(A, "meshes", n + ".glb"))
    for n in PEOPLE:
        pack_person(os.path.join(ROOT, "Art", "rig", n + ".nsm"), os.path.join(A, "rig", n + ".nsw"))
    for n in ("manny_skeleton", "anim_idle", "anim_walk", "anim_jog"):
        shutil.copyfile(os.path.join(ROOT, "Art", "rig", n + ".json"), os.path.join(A, "rig", n + ".json"))
    for sub in ("sounds", "textures"):
        src = os.path.join(ROOT, "Art", sub)
        for f in os.listdir(src):
            if f.endswith((".wav", ".png")):
                shutil.copyfile(os.path.join(src, f), os.path.join(A, sub, f))
    sounds = sorted(f[:-4] for f in os.listdir(os.path.join(A, "sounds")) if f.endswith(".wav"))
    textures = sorted(f[:-4] for f in os.listdir(os.path.join(A, "textures")) if f.endswith(".png"))
    used = set(im["tex"] for lv in levels for im in lv["images"]) | set(d["tex"] for lv in levels for d in lv["decals"])
    missing = sorted(t for t in used if t not in textures)
    if missing:
        print("  missing textures:", missing)
    # the questlines, conversations and contacts (Data/quests, docs/QUESTS.md) are read as-is
    QD = os.path.join(WEB, "data", "quests")
    os.makedirs(QD, exist_ok=True)
    quests = sorted(f for f in os.listdir(os.path.join(ROOT, "Data", "quests")) if f.endswith(".json"))
    for f in quests:
        shutil.copyfile(os.path.join(ROOT, "Data", "quests", f), os.path.join(QD, f))
    # the tail's route (Data/jobs, docs/STREET.md), also as-is
    JD = os.path.join(WEB, "data", "jobs")
    os.makedirs(JD, exist_ok=True)
    jobs = sorted(f for f in os.listdir(os.path.join(ROOT, "Data", "jobs")) if f.endswith(".json"))
    for f in jobs:
        shutil.copyfile(os.path.join(ROOT, "Data", "jobs", f), os.path.join(JD, f))
    with open(os.path.join(A, "manifest.json"), "w") as fh:
        json.dump({"meshes": meshes, "people": PEOPLE, "sounds": sounds, "textures": textures,
                   "quests": ["data/quests/" + f for f in quests], "jobs": ["data/jobs/" + f for f in jobs]}, fh)
    print("assets: %d meshes, %d people" % (len(meshes), len(PEOPLE)))


if __name__ == "__main__":
    plant = export_level("build_plant.py", "plant", "level.json")
    bank = export_level("build_bank.py", "bank", "bank.json")
    street = export_level("build_street.py", "street", "street.json")
    copy_assets(plant, bank, street)
