"""Imports Art/sounds/*.wav into /Game/NightShift/Sounds (S_Hum, S_Rumble, S_Rattle, S_Song, S_Alarm and S_LiftMotor loop), and Art/music/*.wav (music-lab's loops)
as M_<Name> in the same folder, looping. Run via assets.ps1 sounds."""
import os
import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "Art", "sounds")
DEST = "/Game/NightShift/Sounds"
eas = unreal.EditorAssetLibrary


MUSIC = os.path.join(ROOT, "Art", "music")


def import_sounds():
    tasks = []
    files = [(os.path.join(SRC, f), f[:-4]) for f in sorted(os.listdir(SRC)) if f.endswith(".wav")]
    if os.path.isdir(MUSIC):  # nightshift-graveyard-shift.wav -> M_GraveyardShift
        files += [(os.path.join(MUSIC, f), "M_" + "".join(w.title() for w in f[:-4].replace("nightshift-", "").split("-"))) for f in sorted(os.listdir(MUSIC)) if f.endswith(".wav")]
    for path, name in files:
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", path)
        t.set_editor_property("destination_path", DEST)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        t.set_editor_property("destination_name", name)
        tasks.append((name, t))
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t for _, t in tasks])
    for name, _ in tasks:
        s = eas.load_asset(DEST + "/" + name)
        if s is None:
            unreal.log_error("sound import failed: " + name)
            continue
        if name in ("S_Hum", "S_Rumble", "S_Rattle", "S_Song", "S_Alarm", "S_LiftMotor") or name.startswith("M_"):
            s.set_editor_property("looping", True)
            eas.save_loaded_asset(s)
    unreal.log_warning("sounds built: %d" % len(tasks))
