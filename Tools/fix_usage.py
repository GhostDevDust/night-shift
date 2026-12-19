import unreal
eas = unreal.EditorAssetLibrary
for p in ("/Game/NightShift/Materials/M_VC", "/Game/NightShift/Materials/M_Flat", "/Game/NightShift/Materials/M_Image"):
    m = eas.load_asset(p)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.MaterialEditingLibrary.recompile_material(m)
    eas.save_loaded_asset(m)
    unreal.log_warning("usage fixed " + p)
