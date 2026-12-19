"""Lvl_Studio: an empty photo studio (seamless floor and backdrop, soft three-point light) for looking at the
blueprint people. Rebuild with Tools/build-studio.ps1. People are spawned at runtime by the console command
ns.Studio (see docs/PEOPLE.md), so the level itself holds no characters."""
import unreal

eas = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
MAP = "/Game/NightShift/Maps/Lvl_Studio"


def flat_mi(name, rgb, rough=0.9):
    path = "/Game/NightShift/Materials/" + name
    if eas.does_asset_exist(path):
        eas.delete_asset(path)
    mi = tools.create_asset(name, "/Game/NightShift/Materials", unreal.MaterialInstanceConstant,
                            unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, eas.load_asset("/Game/NightShift/Materials/M_Flat"))
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*rgb, 1))
    mel.set_material_instance_vector_parameter_value(mi, "Grout", unreal.LinearColor(*rgb, 1))
    mel.set_material_instance_scalar_parameter_value(mi, "GridCm", 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    eas.save_loaded_asset(mi)
    return mi


def slab(mesh, loc, scale, mat, rot=(0, 0, 0)):
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    a.static_mesh_component.set_static_mesh(eas.load_asset("/Engine/BasicShapes/" + mesh))
    a.static_mesh_component.set_material(0, mat)
    a.set_actor_scale3d(unreal.Vector(*scale))
    a.static_mesh_component.set_editor_property("cast_shadow", False)
    return a


def main():
    if not levels.new_level(MAP):
        raise RuntimeError("new_level failed")
    floor_mat = flat_mi("MI_StudioFloor", (0.52, 0.50, 0.47))
    wall_mat = flat_mi("MI_StudioWall", (0.56, 0.55, 0.53))
    slab("Plane", (0, 0, 0), (120, 120, 1), floor_mat)
    # backdrop walls well behind the row of people (the row faces +X, toward the player start)
    slab("Cube", (-900, 0, 600), (0.2, 120, 12), wall_mat)
    slab("Cube", (0, -2600, 600), (120, 0.2, 12), wall_mat)
    slab("Cube", (0, 2600, 600), (120, 0.2, 12), wall_mat)

    key = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(roll=0, pitch=-38, yaw=205))
    kc = key.light_component
    kc.set_editor_property("intensity", 4.6)
    kc.set_editor_property("light_color", unreal.Color(r=255, g=240, b=220, a=255))
    try:
        kc.set_editor_property("forward_shading_priority", 1)
    except Exception:
        pass
    fill = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(roll=0, pitch=-20, yaw=140))
    fill.light_component.set_editor_property("intensity", 1.5)
    fill.light_component.set_editor_property("light_color", unreal.Color(r=205, g=220, b=255, a=255))
    fill.light_component.set_editor_property("cast_shadows", False)
    back = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000), unreal.Rotator(roll=0, pitch=-35, yaw=20))
    back.light_component.set_editor_property("intensity", 1.8)
    back.light_component.set_editor_property("cast_shadows", False)
    sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    sc = sky.light_component
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", unreal.load_object(None, "/Engine/MapTemplates/Sky/SunsetAmbientCubemap.SunsetAmbientCubemap"))
    sc.set_editor_property("intensity", 2.4)
    sc.set_editor_property("light_color", unreal.Color(r=225, g=228, b=240, a=255))
    pp = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                      ("auto_exposure_bias", 0.0),
                      ("auto_exposure_apply_physical_camera_exposure", False),
                      ("bloom_intensity", 0.25),
                      ("vignette_intensity", 0.25),
                      ("ambient_occlusion_intensity", 0.6)):
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, val)
    pp.set_editor_property("settings", s)
    actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(420, 0, 100), unreal.Rotator(roll=0, pitch=0, yaw=180))
    levels.save_current_level()
    unreal.log_warning("studio built: %d actors" % len(actors.get_all_level_actors()))


main()
