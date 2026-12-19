"""Lvl_Lineup: every SDF mesh on a grey floor in daylight, for checking the look. Rebuild with
Tools/build-lineup.ps1, then screenshot with Tools/shot.ps1."""
import math
import unreal

eas = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()

MESH = "/Game/NightShift/Meshes/%s/%s"
MAP = "/Game/NightShift/Maps/Lvl_Lineup"


def mesh(name):
    return eas.load_asset(MESH % (name, name))


def put(name, loc, rot=(0, 0, 0), scale=1.0, folder="Lineup"):
    """rot = (pitch, yaw, roll)."""
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc),
                                      unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    a.static_mesh_component.set_static_mesh(mesh(name))
    if scale != 1.0:
        a.set_actor_scale3d(unreal.Vector(scale, scale, scale) if not isinstance(scale, tuple) else unreal.Vector(*scale))
    a.set_actor_label(name)
    a.set_folder_path(folder)
    return a


def flat_mi(name, rgb, grid=0.0):
    path = "/Game/NightShift/Materials/" + name
    if eas.does_asset_exist(path):
        eas.delete_asset(path)
    mi = tools.create_asset(name, "/Game/NightShift/Materials", unreal.MaterialInstanceConstant,
                            unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, eas.load_asset("/Game/NightShift/Materials/M_Flat"))
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*rgb, 1))
    mel.set_material_instance_vector_parameter_value(mi, "Grout", unreal.LinearColor(rgb[0] * 0.8, rgb[1] * 0.8, rgb[2] * 0.8, 1))
    mel.set_material_instance_scalar_parameter_value(mi, "GridCm", grid)
    eas.save_loaded_asset(mi)
    return mi


def cow(x, y, yaw=0.0, head_yaw=0.0, head_pitch=0.0):
    rad = math.radians(yaw)
    cs, sn = math.cos(rad), math.sin(rad)
    w = lambda lx, ly, lz: (x + lx * cs - ly * sn, y + lx * sn + ly * cs, lz)
    put("SM_CowBody", w(0, 0, 0), (0, yaw, 0), folder="Cows")
    for sx in (-55, 55):
        for sy in (-28, 28):
            put("SM_CowLeg", w(sx, sy, 65), (0, yaw, 0), folder="Cows")
    put("SM_CowHead", w(80, 0, 115), (head_pitch, yaw + head_yaw, 0), folder="Cows")
    put("SM_CowTail", w(-88, 0, 118), (0, yaw, 8), folder="Cows")


def decal(mi, loc, rot, size):
    """Deferred decal; it projects along its local X. rot = (pitch, yaw, roll); size = (depth, width, height)."""
    d = actors.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    d.decal.set_editor_property("decal_material", eas.load_asset("/Game/NightShift/Materials/" + mi))
    d.decal.set_editor_property("decal_size", unreal.Vector(*size))
    d.set_folder_path("Decals")
    return d


def detail_wall():
    """A grimy wall section at x=-1600 (face +X) dressed with every wall detail, floor bits and decals."""
    wx = -1600
    wall = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wx - 15, 0, 200))
    wall.static_mesh_component.set_static_mesh(eas.load_asset("/Engine/BasicShapes/Cube"))
    mi = flat_mi("MI_LineupWall", (0.78, 0.72, 0.6), 0.0)
    mel.set_material_instance_scalar_parameter_value(mi, "Grime", 1.0)
    eas.save_loaded_asset(mi)
    wall.static_mesh_component.set_material(0, mi)
    wall.set_actor_scale3d(unreal.Vector(0.3, 17, 4))
    low = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(wx - 14, 0, 60))
    low.static_mesh_component.set_static_mesh(eas.load_asset("/Engine/BasicShapes/Cube"))
    mi2 = flat_mi("MI_LineupWallLow", (0.2, 0.5, 0.45), 40.0)
    mel.set_material_instance_scalar_parameter_value(mi2, "Grime", 1.0)
    eas.save_loaded_asset(mi2)
    low.static_mesh_component.set_material(0, mi2)
    low.set_actor_scale3d(unreal.Vector(0.3, 17, 1.2))
    W = lambda name, y, z, yaw=0, scale=1.0, roll=0: put(name, (wx + 1, y, z), (0, yaw, roll), scale, "Detail")
    W("SM_ElecBox", -650, 160)
    W("SM_Conduit", -650, 275, roll=90, scale=(1, 0.9, 1))
    W("SM_ConduitClamp", -650, 260)
    W("SM_JunctionBox", -500, 240)
    W("SM_Extinguisher", -370, 130)
    W("SM_FirstAid", -230, 160)
    W("SM_Bulletin", -40, 170)
    W("SM_Clock", -40, 310)
    W("SM_Outlet", 90, 40)
    W("SM_LightSwitch", 140, 120)
    W("SM_Vent", 260, 300)
    W("SM_HoseReel", 430, 150)
    W("SM_WallFan", 610, 300)
    W("SM_EyeWash", 740, 110)
    put("SM_PipeStraight", (wx + 26, -300, 360), (0, 90, 0), 1.0, "Detail")
    put("SM_PipeStraight", (wx + 26, -100, 360), (0, 90, 0), 1.0, "Detail")
    for y in (-360, -40):
        W("SM_PipeBracket", y, 360)
    for i in range(8):
        W("SM_Baseboard", -700 + i * 200, 0)
    # floor bits
    put("SM_VentCover", (wx + 70, 260, 1), (-90, 15, 0), 1.0, "Detail")
    put("SM_FloorDrain", (wx + 160, 300, 0), (0, 0, 0), 1.0, "Detail")
    put("SM_WetFloorSign", (wx + 150, -200, 0), (0, 30, 0), 1.0, "Detail")
    put("SM_TrashBin", (wx + 60, 520, 0), (0, 0, 0), 1.0, "Detail")
    put("SM_Pallet", (wx + 260, -620, 0), (0, 10, 0), 1.0, "Detail")
    # crafting props on a crate
    put("SM_Crate", (wx + 260, 100, 0), (0, 0, 0), 1.0, "Detail")
    for (n, dy, dz, yaw) in (("SM_Screwdriver", -20, 62, 20), ("SM_Flashlight", -5, 63, -30), ("SM_TapeLight", 10, 63, 60),
                             ("SM_DuctTape", 20, 63, 0), ("SM_PolaroidBusted", 2, 66, -10), ("SM_Memo", -18, 61, 40)):
        put(n, (wx + 250 + (dy % 3) * 6, 100 + dy, dz), (0, yaw, 0), 1.0, "Detail")
    # decals: wall (project -X), floor (project down)
    decal("MI_Decal_Grime", (wx, 0, 30), (0, 180, 90), (30, 30, 800))
    decal("MI_Decal_StainDrip", (wx, 260, 200), (0, 180, 90), (30, 90, 40))
    decal("MI_Decal_Scuff", (wx, -120, 25), (0, 180, 90), (30, 30, 120))
    decal("MI_Decal_Oil", (wx + 300, -350, 0), (-90, 0, 0), (30, 120, 120))
    decal("MI_Decal_StainSplotch", (wx + 200, 350, 0), (-90, 0, 0), (30, 140, 140))
    decal("MI_Decal_PinkSplat", (wx + 380, 250, 0), (-90, 0, 0), (30, 90, 90))
    decal("MI_Decal_Crack", (wx + 420, -150, 0), (-90, 0, 0), (30, 120, 120))
    decal("MI_Decal_Footprints", (wx + 450, 450, 0), (-90, 0, 0), (30, 200, 200))


def main():
    if not levels.new_level(MAP):
        raise RuntimeError("new_level failed")
    floor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    floor.static_mesh_component.set_static_mesh(eas.load_asset("/Engine/BasicShapes/Plane"))
    floor.static_mesh_component.set_material(0, flat_mi("MI_LineupFloor", (0.32, 0.34, 0.36), 100.0))
    floor.set_actor_scale3d(unreal.Vector(80, 80, 1))

    sun = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000),
                                        unreal.Rotator(roll=0, pitch=-42, yaw=25))
    lc = sun.light_component
    lc.set_editor_property("intensity", 4.0)
    lc.set_editor_property("light_color", unreal.Color(r=255, g=236, b=210, a=255))
    fill = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2000),
                                         unreal.Rotator(roll=0, pitch=-30, yaw=-160))
    fill.light_component.set_editor_property("intensity", 1.6)
    fill.light_component.set_editor_property("cast_shadows", False)
    try:
        lc.set_editor_property("forward_shading_priority", 1)
    except Exception:
        pass
    sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    sc = sky.light_component
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", unreal.load_object(None, "/Engine/MapTemplates/Sky/SunsetAmbientCubemap.SunsetAmbientCubemap"))
    sc.set_editor_property("intensity", 2.6)
    sc.set_editor_property("light_color", unreal.Color(r=200, g=215, b=255, a=255))
    fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.component.set_editor_property("fog_density", 0.004)
    fog.component.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.65, 0.8, 1))
    pp = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                      ("auto_exposure_bias", 0.0),
                      ("auto_exposure_apply_physical_camera_exposure", False),
                      ("bloom_intensity", 0.4),
                      ("color_saturation", unreal.Vector4(1.08, 1.08, 1.08, 1)),
                      ("vignette_intensity", 0.3),
                      ("ambient_occlusion_intensity", 0.6)):
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, val)
    pp.set_editor_property("settings", s)

    # row 0: cows (y from -300 to 300)
    cow(0, -260, 0, 0, 0)
    cow(0, 0, 0, 18, -8)
    cow(0, 260, 20, -15, 5)
    put("SM_Poop", (150, -120, 0))
    put("SM_PoopSplat", (180, 120, 0))
    put("SM_Poop", (190, 130, 0), (0, 40, 0), 0.8)

    # row 1: machines (x 800)
    gx, gy = 900, -700
    put("SM_GrinderBody", (gx, gy, 0))
    put("SM_GrinderRoller", (gx - 60, gy, 430), (20, 0, 0))
    put("SM_GrinderRoller", (gx + 60, gy, 430), (-10, 0, 0))
    put("SM_MeatBlob", (gx, gy + 300, 110))
    mx, my = 900, 0
    put("SM_MixerTank", (mx, my, 0))
    put("SM_GooSurface", (mx, my, 250))
    put("SM_MixerPaddle", (mx, my, 360))
    put("SM_VatStand", (mx, my + 520, 0))
    put("SM_Vat", (mx, my + 520, 300), (-25, 0, 0))
    put("SM_GooStream", (mx + 140, my + 520, 380), scale=(1, 1, 1.6))
    # claw hanging from a pole
    cx, cy = 600, 650
    put("SM_ClawTrolley", (cx, cy, 520))
    hub_top = 470
    put("SM_ClawHub", (cx, cy, hub_top))
    for i in range(3):
        a = math.radians(i * 120)
        put("SM_ClawProng", (cx + 35 * math.cos(a), cy + 35 * math.sin(a), hub_top - 70), (-10, i * 120 + 180, 0))
    put("SM_ConveyorSeg", (500, -250, 0))
    for i in range(4):
        put("SM_Can", (430 + i * 40, -250, 90))
    put("SM_PenRail", (-300, -260, 0))
    put("SM_Trough", (-300, 0, 0))
    put("SM_PenRail", (-300, 260, 0))

    # row 2: props (x -700)
    px = -750
    props = ["SM_Shelf", "SM_Desk", "SM_Bucket", "SM_Crate", "SM_Barrel", "SM_Chair", "SM_Lamp", "SM_PipeElbow",
             "SM_PipeStraight", "SM_Corkboard"]
    y = -600
    for n in props:
        z = 220 if n == "SM_Lamp" else 60 if n == "SM_Corkboard" else 40 if n == "SM_PipeStraight" else 0
        put(n, (px, y, z), (0, 0, 0))
        y += 140
    put("SM_Laptop", (-750, -460, 76))
    put("SM_Radio", (-740, -420, 76))
    put("SM_Mop", (-700, 820, 55))
    put("SM_Glove", (-650, 900, 50), scale=3.0)
    # characters
    put("SM_Supervisor", (300, 500, 0))
    put("SM_AlienForm", (300, 700, 0))


    detail_wall()
    start = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(600, 0, 200),
                                          unreal.Rotator(roll=0, pitch=0, yaw=180))
    levels.save_current_level()
    unreal.log_warning("lineup built: %d actors" % len(actors.get_all_level_actors()))


main()
