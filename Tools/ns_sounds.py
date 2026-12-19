"""Imports Art/sounds/*.wav into /Game/NightShift/Sounds (S_Hum loops). Run via assets.ps1 sounds."""
import os
import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "Art", "sounds")
DEST = "/Game/NightShift/Sounds"
eas = unreal.EditorAssetLibrary


def import_sounds():
    tasks = []
    for f in sorted(os.listdir(SRC)):
        if not f.endswith(".wav"):
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(SRC, f))
        t.set_editor_property("destination_path", DEST)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        tasks.append((f[:-4], t))
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t for _, t in tasks])
    for name, _ in tasks:
        s = eas.load_asset(DEST + "/" + name)
        if s is None:
            unreal.log_error("sound import failed: " + name)
            continue
        if name == "S_Hum":
            s.set_editor_property("looping", True)
            eas.save_loaded_asset(s)
    unreal.log_warning("sounds built: %d" % len(tasks))
