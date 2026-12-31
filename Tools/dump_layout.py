"""Dumps a level's top-down layout for the hand-drawn maps: every static mesh's bounds plus where the doors, lockers,
vents, grates and ladders are. Run headless by Tools/maps.ps1 (env NS_MAPS = comma-separated map names, default all).

Writes Data/maps/<Level>.layout.json; Tools/make_maps.py draws Art/maps/<Level>.png from it.
"""
import json
import os
import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Data", "maps")
os.makedirs(OUT, exist_ok=True)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

MARKERS = {"NSDoor": "door", "NSHideCloset": "locker", "NSDuctVent": "vent", "NSGrate": "grate", "NSLadder": "ladder",
           "NSLaptop": "laptop", "NSQuestBoard": "board", "NSStripCurtain": "curtain", "NSZone": "zone", "NSChase": "chase"}


NOT_THINGS = {"NSSupervisor", "NSCow", "NSPickup", "NSMission", "NSTailJob", "NSScene", "NSPoop", "NSClaw", "NSTapeLight",
              "NSVent", "NSBlendSpot", "NSProxSpot", "NSMachineSteam", "NSClue", "NSPromotion", "NSArena", "NSPlantWatch",
              "NSSpecimen"}


def dump(name):
    path = "/Game/NightShift/Maps/" + name
    if not levels.load_level(path):
        unreal.log_error("could not load " + path)
        return
    solids, marks = [], []
    for a in actors.get_all_level_actors():
        cls = a.get_class().get_name()
        loc = a.get_actor_location()
        yaw = a.get_actor_rotation().yaw
        if cls in MARKERS:
            m = {"kind": MARKERS[cls], "x": loc.x, "y": loc.y, "z": loc.z, "yaw": yaw, "label": a.get_actor_label()}
            if cls == "NSZone":
                e = a.get_editor_property("extent")
                m["ex"], m["ey"], m["ez"] = e.x, e.y, e.z
                m["duct"] = str(a.get_editor_property("kind")).endswith("DUCT")
            if cls == "NSDuctVent":
                m["window"] = bool(a.get_editor_property("window"))
            if cls == "NSDoor":
                m["w"] = a.get_editor_property("width")
            marks.append(m)
            continue
        if cls.startswith("NS") and cls not in NOT_THINGS:
            # the plant's machines, pens, grinder, mixer, line...: drawn as big hatched boxes
            o, e = a.get_actor_bounds(False)
            if e.x > 0 and e.y > 0 and e.x < 2500 and e.y < 2500:
                solids.append({"x0": o.x - e.x, "x1": o.x + e.x, "y0": o.y - e.y, "y1": o.y + e.y, "z0": o.z - e.z, "z1": o.z + e.z,
                               "folder": "NS/" + cls, "label": a.get_actor_label(), "machine": True})
            continue
        if cls != "StaticMeshActor":
            continue
        o, e = a.get_actor_bounds(False)
        if e.x <= 0 and e.y <= 0:
            continue
        solids.append({"x0": o.x - e.x, "x1": o.x + e.x, "y0": o.y - e.y, "y1": o.y + e.y, "z0": o.z - e.z, "z1": o.z + e.z,
                       "folder": str(a.get_folder_path()), "label": a.get_actor_label()})
    with open(os.path.join(OUT, name + ".layout.json"), "w") as f:
        json.dump({"level": name, "solids": solids, "marks": marks}, f)
    unreal.log_warning("layout built: %s %d solids %d marks" % (name, len(solids), len(marks)))


for n in (os.environ.get("NS_MAPS") or "Lvl_Plant,Lvl_Bank,Lvl_Street").split(","):
    dump(n.strip())
