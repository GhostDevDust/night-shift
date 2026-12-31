"""Lived-in detail for the plant: baseboards, conduit, panels, extinguishers, vents, fans, signs, grime and stain
decals, drains, footprints. Called from build_plant.build() after the shell and machines exist."""
import math
import random

import unreal

V = unreal.Vector
eas = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MAT_DIR = "/Game/NightShift/Materials"

HX0, HX1, HY0, HY1 = 0, 4400, -1800, 1400
# wall faces: (fixed coord, yaw that points OUT of the wall into the room, along-axis)
WALLS = {"N": (HY1 - 15, -90, "x"), "S": (HY0 + 15, 90, "x"), "W": (HX0 + 15, 0, "y"), "E": (HX1 - 15, 180, "y")}


def _wall_xy(wall, along, out=0.0):
    c, yaw, ax = WALLS[wall]
    dx, dy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    if ax == "x":
        return (along + dx * out, c + dy * out), yaw
    return (c + dx * out, along + dy * out), yaw


def _rot(r):
    return unreal.Rotator(roll=r[2], pitch=r[0], yaw=r[1])


def make(mesh_fn, image_fn):
    """mesh_fn(name, loc, rot, scale, folder, label, shadow, collide) and image_fn from build_plant."""
    random.seed(11)

    def on_wall(name, wall, along, z, out=0.0, scale=(1, 1, 1), collide=False):
        (x, y), yaw = _wall_xy(wall, along, out)
        return mesh_fn(name, (x, y, z), (0, yaw, 0), scale, folder="Dressing", collide=collide)

    def sign(tex, wall, along, z, w, h, glow=0.08):
        (x, y), yaw = _wall_xy(wall, along, 1.5)
        return image_fn(tex, (x, y, z), yaw, w, h, glow=glow, folder="Dressing/Signs")

    def decal(name, loc, rot, size, opacity=None):
        path = MAT_DIR + "/MI_Decal_" + name
        if not eas.does_asset_exist(path):
            return None
        d = actors.spawn_actor_from_class(unreal.DecalActor, V(*loc), _rot(rot))
        dc = d.decal
        dc.set_editor_property("decal_material", eas.load_asset(path))
        dc.set_editor_property("decal_size", V(*size))
        d.set_folder_path("Dressing/Decals")
        d.set_actor_label("Decal_" + name)
        return d

    def wall_decal(name, wall, along, z, w, h, depth=12, roll=0):
        (x, y), yaw = _wall_xy(wall, along, 0)
        # (the decal looks into the wall; roll 90 keeps the image upright: size = depth, half-height, half-width)
        return decal(name, (x, y, z), (0, yaw + 180, 90), (30, h / 2, w / 2))

    def floor_decal(name, x, y, w, h, yaw=0):
        return decal(name, (x, y, 2), (-90, yaw, 0), (30, w / 2, h / 2))

    # ---------------------------------------------------------------- baseboards + grime along every wall
    import build_wings
    # the closet door, the restroom door (build_plant RX_DOOR) and the flavour lab's doorway; the refinery's is in W
    doors = ((735, 865), (1590, 1720), build_wings.L_DOOR[:2], (1050, 1360))      # (the last: the freight lift)
    wdoor = build_wings.O_DOOR[:2]
    near_door = lambda a, m: any(d0 - m < a < d1 + m for (d0, d1) in doors)
    near_wdoor = lambda a, m: wdoor[0] - m < a < wdoor[1] + m
    for wall, (a0, a1) in (("N", (HX0, HX1)), ("S", (HX0, HX1)), ("W", (HY0, HY1)), ("E", (HY0, HY1))):
        a = a0 + 100
        while a < a1 - 50:
            if not (wall == "N" and near_door(a, 100)) and not (wall == "W" and near_wdoor(a, 100)):
                on_wall("SM_Baseboard", wall, a, 0)
            a += 200
        a = a0 + 200
        while a < a1 - 100:
            if not (wall == "N" and near_door(a, 150)) and not (wall == "E" and 560 < a < 1000) and                     not (wall == "W" and near_wdoor(a, 220)):   # (the conveyor port, the refinery's doorway)
                wall_decal("Grime", wall, a + random.uniform(-40, 40), 40 + random.uniform(-6, 10),
                           random.uniform(340, 460), random.uniform(70, 110), roll=0)
            a += random.uniform(330, 420)

    # ---------------------------------------------------------------- conduit runs with junction boxes and clamps
    for wall, (a0, a1), z in (("N", (150, 4250), 330), ("W", (-1650, 1250), 360), ("E", (-1650, 1250), 360)):
        a = a0
        while a < a1:
            on_wall("SM_Conduit", wall, a + 50, z, out=2.2, scale=(1, 1, 1))
            if int(a) % 400 == 0:
                on_wall("SM_ConduitClamp", wall, a, z, out=0)
            a += 100
        for jb in range(int(a0) + 300, int(a1), 900):
            on_wall("SM_JunctionBox", wall, jb, z, out=0)

    # ---------------------------------------------------------------- panels, switches, outlets, safety kit
    on_wall("SM_ElecBox", "N", 2350, 165)
    on_wall("SM_ElecBox", "N", 2420, 165)
    on_wall("SM_ElecBox", "W", -1100, 170)
    on_wall("SM_ElecBox", "E", 600, 170)
    for (wall, a) in (("N", 2350), ("N", 2420), ("W", -1100), ("E", 600)):      # conduit drop from the run to each panel
        (x, y), yaw = _wall_xy(wall, a, 2.2)
        mesh_fn("SM_Conduit", (x, y, 260), (0, yaw, 90), (1, 1, 1.3), folder="Dressing", collide=False)
    on_wall("SM_LightSwitch", "N", 905, 120)
    on_wall("SM_LightSwitch", "N", 935, 120)
    for (wall, a) in (("N", 400), ("N", 1850), ("N", 3000), ("W", -500), ("W", 900), ("E", -600), ("E", 1000)):
        on_wall("SM_Outlet", wall, a, 32)
    on_wall("SM_Extinguisher", "N", 990, 95)
    on_wall("SM_Extinguisher", "W", -300, 95)
    on_wall("SM_Extinguisher", "E", -1100, 95)
    on_wall("SM_Extinguisher", "S", 3700, 95)
    on_wall("SM_FirstAid", "N", 380, 150)
    on_wall("SM_EyeWash", "E", 200, 110)
    on_wall("SM_HoseReel", "E", -250, 150)
    on_wall("SM_Clock", "N", 800, 300)
    on_wall("SM_Bulletin", "W", 600, 165)
    sign("T_SignPersonnel", "W", 560, 170, 26, 34, glow=0.04)
    sign("T_SignExecTour", "W", 640, 180, 34, 24, glow=0.04)

    # ---------------------------------------------------------------- vents and fans up high
    for (wall, a, z) in (("N", 2000, 760), ("N", 3300, 760), ("W", -300, 700), ("E", -900, 700), ("S", 4200, 760)):
        on_wall("SM_Vent", wall, a, z)
    for (wall, a, z) in (("S", 980, 560), ("S", 2540, 560), ("E", 1100, 650)):
        on_wall("SM_WallFan", wall, a, z)

    # ---------------------------------------------------------------- signs
    sign("T_SignCustodian", "N", 800, 252, 42, 12, glow=0.05)
    sign("T_SignWashHands", "N", 600, 160, 34, 46)
    sign("T_SignHairnets", "N", 1500, 150, 40, 52)
    sign("T_SignNoSmoking", "N", 2850, 300, 40, 52)
    sign("T_SignQuota", "N", 3600, 330, 120, 50)
    sign("T_SignHappyViolations", "W", -700, 300, 90, 60)
    sign("T_SignMachinery", "S", 3250, 320, 110, 48)
    sign("T_SignEyeWash", "E", 200, 175, 30, 30)
    sign("T_SignEStop", "E", -750, 160, 44, 30)
    sign("T_SignWashHands", "W", 1150, 160, 34, 46)

    # ---------------------------------------------------------------- pipe brackets on the long wall pipes
    for a in range(300, 4300, 450):
        for z in (1050, 1110):
            on_wall("SM_PipeBracket", "N", a, z, out=19)

    # ---------------------------------------------------------------- stains, drips, scuffs
    for a in range(440, 4100, 520):                        # rusty drips under the high windows
        if random.random() < 0.75:
            wall_decal("StainDrip", "S", a + random.uniform(60, 300), 700, random.uniform(60, 100), random.uniform(160, 260))
    for a in (1300, 2450, 3550):                           # drips under the wall pipes
        wall_decal("StainDrip", "N", a, 960, 70, 200)
    for (wall, a, z) in (("N", 700, 90), ("N", 1000, 70), ("N", 2400, 60), ("W", 700, 80), ("E", 300, 70), ("S", 3500, 60)):
        wall_decal("Scuff", wall, a, z, 140, 60)
    wall_decal("StainSplotch", "E", -300, 120, 120, 120)

    # ---------------------------------------------------------------- the floor
    for (x, y) in ((3000, -480), (3600, 520), (1500, -80), (700, 600)):
        mesh_fn("SM_FloorDrain", (x, y, 0.3), (0, 0, 0), (1, 1, 1), folder="Dressing", collide=False)
        floor_decal("StainSplotch", x + 20, y - 10, 180, 160, random.uniform(0, 360))
    floor_decal("Oil", 3780, -1200, 260, 200, 30)
    floor_decal("Oil", 3400, 900, 160, 120, 80)
    for (x, y, s) in ((3250, -420, 120), (3290, -330, 80), (3380, 30, 140), (3150, 520, 90)):  # paste splats by spout + mixer
        floor_decal("PinkSplat", x, y, s, s, random.uniform(0, 360))
    for (x, y) in ((1200, -20), (2200, 150), (3700, 200), (600, 300), (2800, 640)):
        floor_decal("Crack", x, y, 160, 160, random.uniform(0, 360))
    # hoofprints wandering from the pens toward the mess
    for i in range(7):
        floor_decal("Footprints", 2420 + i * 90, -300 + math.sin(i * 0.9) * 50, 120, 120, -10 + i * 6)
    # boot prints from the closet door out onto the floor
    for i in range(6):
        floor_decal("Footprints", 800 + i * 60, 1300 - i * 120, 110, 110, -70)

    # ---------------------------------------------------------------- floor props
    mesh_fn("SM_WetFloorSign", (2680, -40, 0), (0, 35, 0), (1, 1, 1), folder="Dressing", collide=True)
    mesh_fn("SM_WetFloorSign", (930, 1250, 0), (0, 200, 0), (1, 1, 1), folder="Dressing", collide=True)
    for (x, y, yaw) in ((560, 1300, 10), (2950, 1290, 80), (3950, 1250, 0), (150, -1000, 40), (4250, -400, 10)):
        mesh_fn("SM_TrashBin", (x, y, 0), (0, yaw, 0), (1, 1, 1), folder="Dressing", collide=True)
    for (x, y, z, yaw) in ((4150, 1150, 0, 5), (4150, 1150, 14, 12), (4150, 1150, 28, 0), (4180, 950, 0, 85)):
        mesh_fn("SM_Pallet", (x, y, z), (0, yaw, 0), (1, 1, 1), folder="Dressing", collide=True)
    mesh_fn("SM_Crate", (4150, 1150, 42), (0, 20, 0), (1, 1, 1), folder="Dressing", collide=True)
    mesh_fn("SM_Barrel", (4250, 950, 14), (0, 0, 0), (1, 1, 1), folder="Dressing", collide=True)


def seams(span_fn):
    """Upper-wall cladding: thin vertical seams every 3 m and a horizontal seam at 8 m, so the big cream walls read
    as panels."""
    col = "#D9CBB0"
    import build_floors
    wins = build_floors.L2_WINDOWS
    for x in range(300, HX1, 300):
        for (y0, y1) in ((HY1 - 16.5, HY1 - 14.5), (HY0 + 14.5, HY0 + 16.5)):
            # (round Level 2's windows in the north wall, and not down the lift's door frame)
            z0 = 300 if (y0 > 0 and build_floors.DX0 - 40 < x < build_floors.DX1 + 40) else 248
            if y0 > 0 and any(a - 10 < x < b + 10 for (a, b) in wins):
                span_fn(x - 1.5, x + 1.5, y0, y1, z0, build_floors.Z2 + 60, col, "Dressing/Seams", "Seam", rough=0.9)
                span_fn(x - 1.5, x + 1.5, y0, y1, build_floors.Z2 + 300, 1500, col, "Dressing/Seams", "Seam", rough=0.9)
            else:
                span_fn(x - 1.5, x + 1.5, y0, y1, z0, 1500, col, "Dressing/Seams", "Seam", rough=0.9)
    import build_wings
    d0, d1, dh = build_wings.O_DOOR
    for y in range(HY0 + 300, HY1, 300):
        for (x0, x1) in ((HX0 + 14.5, HX0 + 16.5), (HX1 - 16.5, HX1 - 14.5)):
            z0 = dh + 80 if (x0 < HX0 + 20 and d0 - 40 < y < d1 + 40) else 248     # (over the refinery's doorway)
            span_fn(x0, x1, y - 1.5, y + 1.5, z0, 1500, col, "Dressing/Seams", "Seam", rough=0.9)
    span_fn(HX0, HX1, HY1 - 17, HY1 - 14, 798, 803, col, "Dressing/Seams", "Seam", rough=0.9)
    span_fn(HX0 + 14, HX0 + 17, HY0, HY1, 798, 803, col, "Dressing/Seams", "Seam", rough=0.9)
    span_fn(HX1 - 17, HX1 - 14, HY0, HY1, 798, 803, col, "Dressing/Seams", "Seam", rough=0.9)
