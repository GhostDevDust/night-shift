"""The plant's other floors (Dec 30), built by build_plant.build() with its helpers (passed in as `H`). Dustin's ask:
"after the other guy's fed into the blender, a little later one of the managers approaches you and says congratulations
you've been promoted, and gives you a key ring, giving you access to other floors. It'd be cool to walk past a
bioweapon arena, maybe even clean it, and a tech area that you sneak into (that's where you find the special camera).
I'd like a flashlight, and some of these to be a 'go clean up this mess', and a little more sleuthing."

Stacked, all in Lvl_Plant (docs/FLOORS.md has the tour):

- THE FREIGHT LIFT (NSLift) in a shaft between the broom closet and the restroom, its door in the hall's north wall.
  It runs on a key (Gus's key ring). The car's front opens onto the plant floor and Sub-level B, its back onto Level 2.
- SUB-LEVEL B: CONTAINMENT, under the hall (floor z -1500): the lift lobby, a decontamination corridor with a misting
  arch, the observation gallery (consoles, the trial log on the whiteboard, the handlers) and through its long window,
  four metres down, ARENA 1: the pit, a big drain in the middle, the dummy winch, and the holding pen behind a lifting
  gate where Specimen H-7 paces. Stairs go down into the pit from the gallery's west end. The work order "arena".
- LEVEL 2: ADMINISTRATION, over the closet wing (floor z 1080): the lift lobby, a corridor (work order "corridor":
  the leaky water cooler), Ms. Hatch's office and Personnel, both with windows looking down on the kill floor, a
  custodial closet your keys open (a duct runs from it behind Imaging), and SIGNAL & IMAGING behind a badge door:
  Officer Kemp's post, Imaging (the badge camera, the board of new starters, the reject bin with the camera that
  "shows staff as-is") and the signal room (racks, the uplink mast, the screens). Dark, guarded, restricted.
"""
import math

ZB, Z1, Z2 = -1500.0, 0.0, 1080.0
# the shaft: walls 14 thick; inside X 1046..1354, Y 1415 (the hall wall's back) .. 1852 (the back wall)
LIFT_AT = (1200.0, 1633.5)
SX0, SX1 = 1032.0, 1368.0
SY0, SY1, SBACK = 1415.0, 1852.0, 1882.0
DX0, DX1, DH = 1090.0, 1310.0, 250.0          # the landing openings
SHAFT_BOT, SHAFT_TOP = ZB - 100.0, 1500.0
# Sub-level B
PIT_Z = ZB - 400.0                            # the arena floor, 4 m under the gallery
AX0, AX1, AY0, AY1 = 470.0, 2730.0, -1450.0, -30.0
ARENA_TOP = -760.0
GATE = (2745.0, -740.0)
WINCH = (1500.0, -760.0)
DRAIN = (1080.0, -520.0)
# Level 2
L2_TOP = Z2 + 300.0

CONCRETE, CONCRETE_D = "#8C8F94", "#6E7176"
B_FLOOR, B_GROUT = "#9EA3A0", "#858A87"
B_LOW, B_LOW_G, B_UP = "#4F6B66", "#3F5652", "#CFD6CF"
PIT_FLOOR, PIT_GROUT = "#B6A889", "#9C8E70"
O_FLOOR, O_GROUT = "#9C8A74", "#867460"           # Level 2 carpet tiles
O_LOW, O_UP, O_TRIM = "#6B7FA3", "#ECE3D0", "#C9A54A"
SI_FLOOR, SI_GROUT = "#3A4150", "#2C323D"         # Signal & Imaging: dark
SI_LOW, SI_UP = "#2F3A4F", "#465269"
HAZ = "#F2C94C"


def make(H):
    import unreal
    V = unreal.Vector
    LOG = []

    # ------------------------------------------------------------------------------------------- helpers
    GLOWS = {}

    def img(tex, center, yaw, w, h, glow=0.0, folder="Floors/Signs", label=None):
        if not H.eas.does_asset_exist(H.MAT_DIR + "/MI_" + tex[2:]):
            H.MISSING.append(tex)
            return None
        # (image() keeps one MI_<tex>_Glow per texture: a second glow value would delete the first mid-build)
        glow = GLOWS.setdefault(tex, glow)
        return H.image(tex, center, yaw, w, h, glow=glow, folder=folder, label=label)

    def flat_img(tex, center, reader_yaw, w, h, folder="Floors/Signs", label=None):
        """A picture lying flat (a file on a desk), upright for someone facing reader_yaw."""
        if not H.eas.does_asset_exist(H.MAT_DIR + "/MI_" + tex[2:]):
            H.MISSING.append(tex)
            return None
        mi = H.eas.load_asset(H.MAT_DIR + "/MI_" + tex[2:])
        # plane: local Z = up (the face), local X = the reader's right (texture U), local Y = down the page (V)
        r = math.radians(reader_yaw + 90.0)
        a = H._sma(H.SHAPE["Plane"], center, (0, 0, 0), (w / 100, h / 100, 1), label or tex, folder, mi, False, False)
        a.set_actor_rotation(unreal.MathLibrary.make_rot_from_zx(V(0, 0, 1), V(math.cos(r), math.sin(r), 0)), False)
        return a

    def wall(x0, x1, y0, y1, z0, z1, low, up, gaps=(), folder="Floors/Shell", band=120.0, grout=None, label="Wall",
             low_grid=40):
        """A wall box (x0..x1, y0..y1) from z0 to z1: a tiled band to z0+band, painted above; gaps = [(a0, a1, gz0,
        gz1)] along its long axis, absolute z."""
        along_x = (x1 - x0) >= (y1 - y0)
        a0, a1 = (x0, x1) if along_x else (y0, y1)
        pieces = [(a0, a1, z0, z1)]
        for (ga, gb, gz0, gz1) in gaps:
            nxt = []
            for (pa, pb, pz0, pz1) in pieces:
                if gb <= pa or ga >= pb or gz1 <= pz0 or gz0 >= pz1:
                    nxt.append((pa, pb, pz0, pz1))
                    continue
                if ga > pa:
                    nxt.append((pa, ga, pz0, pz1))
                if gb < pb:
                    nxt.append((gb, pb, pz0, pz1))
                if gz0 > pz0:
                    nxt.append((max(pa, ga), min(pb, gb), pz0, gz0))
                if gz1 < pz1:
                    nxt.append((max(pa, ga), min(pb, gb), gz1, pz1))
            pieces = nxt
        for (pa, pb, pz0, pz1) in pieces:
            for (b0, b1, col, kw) in ((pz0, min(pz1, z0 + band), low, {"grid": low_grid, "grout": grout or low, "rough": 0.4, "grime": 0.8}),
                                      (max(pz0, z0 + band), pz1, up, {"rough": 0.85, "grime": 0.6})):
                if b1 <= b0:
                    continue
                if along_x:
                    H.span(pa, pb, y0, y1, b0, b1, col, folder, label, **kw)
                else:
                    H.span(x0, x1, pa, pb, b0, b1, col, folder, label, **kw)

    def slab(x0, x1, y0, y1, z, col, grout, grid=100, folder="Floors/Shell", **kw):
        H.floor_with_holes(x0, x1, y0, y1, z - 20, z, col, [], H.HOLE, grid=grid, grout=grout, line=1.2, **kw)

    def ceiling(x0, x1, y0, y1, z, col="#2E3440", folder="Floors/Shell"):
        H.span(x0, x1, y0, y1, z, z + 20, col, folder, "Ceiling", rough=0.9)

    def lamp(x, y, z_ceil, cd, rgb, radius, drop=60, shadows=False, folder="Floors/Lights", scale=0.7):
        H.mesh("SM_Lamp", (x, y, z_ceil - drop), (0, 0, 0), (scale, scale, scale), folder=folder, collide=False)
        H.box((x, y, z_ceil - drop / 2), (3, 3, drop), H.INK, folder, "LampCord", shape="Cylinder", shadow=False, collide=False)
        return H.point((x, y, z_ceil - drop - 50), cd, rgb, radius=radius, shadows=shadows, folder=folder, label="Lamp", scatter=0.25)

    def panel_light(x, y, z_ceil, cd, rgb, radius, w=120, d=40, folder="Floors/Lights"):
        H.span(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z_ceil - 4, z_ceil, "#FFFFFF", folder, "Panel", glow=2.2, rough=0.5,
               collide=False)
        return H.point((x, y, z_ceil - 50), cd, rgb, radius=radius, folder=folder, label="PanelLight", scatter=0.15)

    def person(label, loc, yaw, body, name, path, speed, pmin, pmax, **extra):
        props = {"body": body, "alien": body + "_Alien", "boss": False, "walk_speed": speed, "display_name": name,
                 "pause_min": pmin, "pause_max": pmax}
        props.update(extra)
        p = H.spawn("NSSupervisor", loc, yaw, label, "Floors/People", props)
        p.set_editor_property("waypoints", [V(*w) for w in path])
        return p

    def clue(cid, at, yaw, title, body, prompt, dark=False, reach=210.0):
        return H.spawn("NSClue", at, yaw, "Clue_" + cid, "Floors/Clues",
                       {"clue_id": cid, "title": title, "body": body, "prompt": prompt, "dark": dark, "reach": reach})

    def mess(kind, x, y, z, job, size=1.0, yaw=None):
        k = {"goo": unreal.NSMessKind.GOO, "stuffing": unreal.NSMessKind.STUFFING, "scorch": unreal.NSMessKind.SCORCH,
             "water": unreal.NSMessKind.WATER, "coffee": unreal.NSMessKind.COFFEE, "poop": unreal.NSMessKind.POOP}[kind]
        return H.spawn("NSPoop", (x, y, z), yaw if yaw is not None else (x * 7 + y * 3) % 360, "Mess_" + job, "Floors/Mess",
                       {"kind": k, "job": job, "size": float(size)})

    def door(at, yaw, sign, col, **extra):
        props = {"width": 110.0, "height": 222.0, "sign": sign, "color": unreal.LinearColor(*col, 1)}
        props.update(extra)
        return H.spawn("NSDoor", at, yaw, "Door_" + sign.replace(" ", ""), "Floors/Doors", props)

    def glass(x0, x1, y0, y1, z0, z1, folder="Floors/Shell"):
        """A window pane: see-through (M_Plastic), stops bodies but not eyes, flashes or cameras."""
        a = H.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), "#BFD9E3", folder, "Glass",
                  shadow=False)
        mi = GLASS[0]
        if mi:
            a.static_mesh_component.set_material(0, mi)
        c = a.static_mesh_component
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_IGNORE)
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
        return a

    GLASS = [None]
    if H.eas.does_asset_exist(H.MAT_DIR + "/M_Plastic"):
        path = H.MAT_DIR + "/MI_WindowGlass"
        if H.eas.does_asset_exist(path):
            H.eas.delete_asset(path)
        mi = H.tools.create_asset("MI_WindowGlass", H.MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        H.mel.set_material_instance_parent(mi, H.eas.load_asset(H.MAT_DIR + "/M_Plastic"))
        H.mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(0.72, 0.86, 0.9, 1))
        H.mel.set_material_instance_scalar_parameter_value(mi, "Opacity", 0.12)
        H.mel.set_material_instance_scalar_parameter_value(mi, "Roughness", 0.06)
        H.eas.save_loaded_asset(mi)
        GLASS[0] = mi

    def pp_volume(x0, x1, y0, y1, z0, z1, bias, label, blend=120.0):
        """A local grade: exposure down in here (the dark rooms read dark; the flashlight matters)."""
        a = H.actors.spawn_actor_from_class(unreal.PostProcessVolume, V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        a.set_actor_label(label)
        a.set_folder_path("Floors/Lighting")
        a.set_editor_property("unbound", False)
        a.set_editor_property("blend_radius", blend)
        a.set_actor_scale3d(V((x1 - x0) / 200.0, (y1 - y0) / 200.0, (z1 - z0) / 200.0))
        s = a.settings
        s.set_editor_property("override_auto_exposure_bias", True)
        s.set_editor_property("auto_exposure_bias", bias)
        a.set_editor_property("settings", s)
        return a

    # =========================================================================================== the freight lift
    F = "Floors/Lift"
    # the shaft's walls, floor to roof; painted where a room's on the other side
    for (x0, x1) in ((SX0, SX0 + 14), (SX1 - 14, SX1)):
        H.span(x0, x1, SY0, SBACK, SHAFT_BOT, ZB + 340, CONCRETE, F, "ShaftWall", rough=0.9, grime=1.0)
        H.span(x0, x1, SY0, SBACK, ZB + 340, Z2, CONCRETE_D, F, "ShaftWall", rough=0.9, grime=1.0)
        H.span(x0, x1, SY0, SBACK, Z2, SHAFT_TOP, O_UP, F, "ShaftWall", rough=0.85)
    # the back wall, with Level 2's landing in it
    wall(SX0, SX1, SY1, SBACK, SHAFT_BOT, SHAFT_TOP, CONCRETE_D, CONCRETE_D, gaps=[(DX0, DX1, Z2, Z2 + DH)], folder=F,
         band=0.0, label="ShaftBack")
    # the front below the plant floor (above it the hall's own wall is the front), with Sub-level B's landing
    wall(SX0, SX1, 1386.0, 1414.0, SHAFT_BOT, -20.0, CONCRETE_D, CONCRETE_D, gaps=[(DX0, DX1, ZB, ZB + DH)], folder=F,
         band=0.0, label="ShaftFront")
    H.span(SX0, SX1, SY0 - 30, SBACK, SHAFT_BOT - 20, SHAFT_BOT, "#24272C", F, "ShaftPit")
    H.span(SX0, SX1, SY0 - 30, SBACK, SHAFT_TOP, SHAFT_TOP + 20, "#24272C", F, "ShaftRoof")
    for (x, y) in ((1120, 1560), (1280, 1560), (1120, 1710), (1280, 1710)):     # buffers in the pit
        H.box((x, y, SHAFT_BOT + 30), (30, 30, 60), HAZ, F, "Buffer", shape="Cylinder", rough=0.5)
    # floor numbers stencilled inside the shaft (they slide past the gates as you ride), cage lamps between floors
    img("T_SignLevelB", (1200, SY1 - 1, ZB + 150), -90, 150, 50, glow=0.02, folder=F)
    img("T_SignLevel1", (1200, SY1 - 1, Z1 + 150), -90, 150, 50, glow=0.02, folder=F)
    img("T_SignLevel2", (1200, SY0 + 1, Z2 + 150), 90, 150, 50, glow=0.02, folder=F)
    for z in (ZB + 420, -800, -380, 440, 820):
        H.box((SX0 + 22, 1633, z), (14, 14, 14), "#FFE7B0", F, "ShaftBulb", shape="Sphere", glow=3.0, collide=False, shadow=False)
        H.point((SX0 + 40, 1633, z), 5, (1.0, 0.85, 0.6), radius=280, folder=F, label="ShaftLamp", scatter=0.1)
    # the car, its gates, the landings, the buttons: all NSLift
    lift = H.spawn("NSLift", (LIFT_AT[0], LIFT_AT[1], 0), -90, "FreightLift", F, {"start_floor": 2})
    # the plant floor's side: a hazard-striped frame round the door, FREIGHT LIFT over it
    for xx in (DX0 - 14, DX1 + 14):
        H.span(xx - 12, xx + 12, H.HY1 - 30, H.HY1 - 14, 0, DH + 12, HAZ, F, "LiftFrame", grid=24, grout=H.INK, line=8, rough=0.5)
    H.span(DX0 - 26, DX1 + 26, H.HY1 - 30, H.HY1 - 14, DH, DH + 22, HAZ, F, "LiftFrame", grid=24, grout=H.INK, line=8, rough=0.5)
    img("T_SignFreight", (1200, H.HY1 - 31, 396), -90, 100, 50, glow=0.05, folder=F)
    H.span(DX0, DX1, H.HY1 - 120, H.HY1 - 30, 0, 0.6, HAZ, F, "LiftThreshold", grid=30, grout=H.INK, line=8, rough=0.6, collide=False)

    # =========================================================================================== Sub-level B
    F = "Floors/B"
    BT = ZB + 330.0                               # its ceiling (the gallery, the lobby, the corridor)
    # ---- the lift lobby
    slab(820, 1580, 950, 1414, ZB, B_FLOOR, B_GROUT)
    ceiling(800, 1600, 930, 1414, BT)
    wall(790, 820, 930, 1414, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(1580, 1610, 930, 1414, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(820, SX0, 1386, 1414, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(SX1, 1580, 1386, 1414, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(790, 1610, 920, 950, ZB, BT, B_LOW, B_UP, gaps=[(1060, 1340, ZB, ZB + 240)], folder=F, grout=B_LOW_G)
    H.span(DX0, DX1, 1240, 1385, ZB, ZB + 0.6, HAZ, F, "LiftHazard", grid=30, grout=H.INK, line=8, rough=0.6, collide=False)
    img("T_SignLevelB", (822, 1170, ZB + 190), 0, 150, 50, glow=0.04, folder=F)
    img("T_SignContainment", (1460, 952, ZB + 170), 90, 120, 60, glow=0.06, folder=F)
    img("T_SignFreight", (1480, 1384, ZB + 200), -90, 70, 35, glow=0.05, folder=F)
    H.mesh("SM_Bench", (1500, 1150, ZB), (0, 180, 0), folder=F)
    H.mesh("SM_Extinguisher", (1576, 1300, ZB + 95), (0, 180, 0), folder=F, collide=False)
    H.mesh("SM_TrashBin", (860, 1000, ZB), (0, 20, 0), folder=F)
    lamp(1000, 1180, BT, 26, (0.78, 1.0, 0.86), 620, folder=F + "/Lights")
    lamp(1400, 1180, BT, 26, (0.78, 1.0, 0.86), 620, folder=F + "/Lights")
    # ---- the decontamination corridor (the arch mists you as you pass)
    slab(1050, 1350, 350, 950, ZB, B_FLOOR, B_GROUT)
    ceiling(1030, 1370, 380, 920, BT)
    wall(1020, 1050, 380, 920, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(1350, 1380, 380, 920, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    H.spawn("NSMachine", (1200, 640, ZB), 90, "DeconArch", F, {"kind": "floors/decon", "phase_offset": 0.0})
    for xx in (1083, 1317):                       # (the arch's legs: walk between them)
        H.span(xx - 22, xx + 22, 620, 660, ZB, ZB + 270, "#A9B4BD", F, "DeconLeg", rough=0.4).set_actor_hidden_in_game(True)
    img("T_SignDecon", (1052, 800, ZB + 175), 0, 100, 50, glow=0.06, folder=F)
    H.span(1050, 1350, 560, 720, ZB, ZB + 0.6, "#5F676E", F, "DeconGrate", grid=10, grout="#2B2B35", line=3, rough=0.4, collide=False)

    # ---- the observation gallery
    GY0, GY1 = 0.0, 350.0
    slab(AX0 - 20, AX1 + 20, GY0, GY1, ZB, B_FLOOR, B_GROUT)
    ceiling(AX0 - 30, AX1 + 30, GY0 - 30, GY1 + 30, BT, "#2A3036")
    wall(AX0 - 30, AX1 + 30, GY1, GY1 + 30, ZB, BT, B_LOW, B_UP, gaps=[(1060, 1340, ZB, ZB + 240)], folder=F, grout=B_LOW_G)
    wall(AX0 - 30, AX0, GY0, GY1 + 30, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    wall(AX1, AX1 + 30, GY0, GY1 + 30, ZB, BT, B_LOW, B_UP, folder=F, grout=B_LOW_G)
    # the window wall: a long low window over the pit; the stair door at its west end
    WIN = (650.0, 2550.0)
    # (almost to the floor: from a step back you look down into the pit over a handrail)
    wall(AX0 - 30, AX1 + 30, GY0 - 30, GY0, ZB, BT, B_LOW, B_UP, gaps=[(WIN[0], WIN[1], ZB + 30, ZB + 300), (480, 620, ZB, ZB + 225)],
         folder=F, grout=B_LOW_G, band=30.0)
    glass(WIN[0], WIN[1], GY0 - 17, GY0 - 13, ZB + 30, ZB + 300, folder=F)
    for x in range(int(WIN[0]), int(WIN[1]) + 1, 238):
        H.span(x - 5, x + 5, GY0 - 30, GY0, ZB + 30, ZB + 300, "#3E4A52", F, "Mullion", rough=0.4)
    H.span(WIN[0], WIN[1], GY0 - 30, GY0 + 6, ZB + 24, ZB + 31, "#3E4A52", F, "Sill", rough=0.4)
    H.box(((WIN[0] + WIN[1]) / 2, GY0 + 18, ZB + 100), (5, 5, WIN[1] - WIN[0]), HAZ, F, "Handrail", shape="Cylinder", rot=(90, 0, 0),
          rough=0.4, collide=False)
    for x in range(int(WIN[0]) + 119, int(WIN[1]), 476):
        H.box((x, GY0 + 18, ZB + 50), (4, 4, 100), HAZ, F, "HandrailPost", shape="Cylinder", rough=0.4, collide=False)
    door((550, GY0 - 15, ZB), 90, "ARENA", (0.75, 0.2, 0.18), width=138.0)
    # consoles at the window (the operators face it), chairs, the whiteboard, the coffee, the dummies
    for x in (1000, 2300):
        H.mesh("SM_Console", (x, 95, ZB), (0, 90, 0), folder=F, collide=True)
        H.mesh("SM_Chair", (x, 190, ZB), (0, -90, 0), folder=F)
    H.span(2210, 2390, GY1 - 6, GY1, ZB + 95, ZB + 230, "#F4F4EE", F, "Whiteboard", rough=0.3)
    img("T_TrialLog", (2300, GY1 - 7, ZB + 162), -90, 170, 128, glow=0.03, folder=F)
    clue("trial_log", (2300, GY1 - 20, ZB + 160), -90, "TRIAL LOG - ARENA 1 (the whiteboard)",
         "12   H-5 vs DUMMY (cow) ........................ 2:10   too slow\n"
         "13   H-6 vs DUMMY (office worker) .......... 1:05\n"
         "14   H-7 vs DUMMY (sewer worker) .......... 0:41   !!!\n"
         "15   H-7 vs DUMMY (sewer worker) .......... TONIGHT 3:40\n\n"
         "H-7 tracks SCENT through 2 floors of pipe!\n"
         "-> DEPLOY: SEWER SWEEP (spring)\n"
         "target: the UNBROADCAST",
         "Read the trial log")
    img("T_PosterLimbs", (900, GY1 - 7, ZB + 165), -90, 60, 80, glow=0.04, folder=F)
    img("T_SignArena", (1600, GY0 - 32, ZB + 315), -90, 150, 50, glow=0.06, folder=F)
    H.span(2560, 2700, 250, GY1, ZB, ZB + 92, "#5A6470", F, "Counter", rough=0.5)
    H.mesh("SM_CoffeeMachine", (2620, 300, ZB + 92), (0, -90, 0), folder=F, collide=False)
    H.mesh("SM_DummyRack", (AX1 - 45, 160, ZB), (0, 180, 0), folder=F, collide=True)
    img("T_SignDummies", (AX1 - 2, 160, ZB + 260), 180, 120, 40, glow=0.04, folder=F)
    H.mesh("SM_TrashBin", (700, 300, ZB), (0, 0, 0), folder=F)
    for x in (900, 1650, 2400):
        lamp(x, 230, BT, 30, (1.0, 0.86, 0.66), 640, folder=F + "/Lights")
    # the handlers: Dr. Voss at the consoles, Brick fetching dummies
    voss = person("ArenaDocVoss", (1250, 200, ZB), -90, "ArenaDoc", "Dr. Voss",
                  [(1250, 200, ZB), (1650, 150, ZB), (2050, 200, ZB), (2300, 250, ZB), (1650, 160, ZB)], 92.0, 4.0, 8.0,
                  pause_look_at=V(1600, -800, PIT_Z))
    brick = person("HandlerBrick", (2400, 220, ZB), 180, "Handler", "Brick", [], 95.0, 5.0, 9.0,
                   follow_offset=V(-60, 110, 0))
    brick.set_editor_property("follow_leader", voss)

    # ---- the arena pit
    F = "Floors/B/Arena"
    slab(AX0, AX1, AY0, AY1, PIT_Z, PIT_FLOOR, PIT_GROUT, grid=200, rough=0.7, grime=1.0)
    ceiling(AX0 - 30, AX1 + 30, AY0 - 30, GY0 - 30, ARENA_TOP, "#23282D")
    # walls: south, west, east (with the gate), and the north under the gallery / over its window
    wall(AX0 - 30, AX1 + 30, AY0 - 30, AY0, PIT_Z, ARENA_TOP, "#7A6A5A", CONCRETE, folder=F, band=150.0, grout="#5E5044")
    wall(AX0 - 30, AX0, AY0, AY1 + 30, PIT_Z, ARENA_TOP, "#7A6A5A", CONCRETE, folder=F, band=150.0, grout="#5E5044")
    wall(AX1, AX1 + 30, AY0, AY1 + 30, PIT_Z, ARENA_TOP, "#7A6A5A", CONCRETE, gaps=[(-950, -530, PIT_Z, PIT_Z + 320)],
         folder=F, band=150.0, grout="#5E5044")
    H.span(AX0 - 30, AX1 + 30, AY1, GY0, PIT_Z, ZB, "#7A6A5A", F, "PitWallNorth", grid=40, grout="#5E5044", rough=0.6, grime=1.0)
    H.span(AX0 - 30, AX1 + 30, GY0 - 30, GY0, BT, ARENA_TOP, CONCRETE, F, "ArenaUpperNorth", rough=0.9, grime=1.0)
    # padded bumpers round the bottom of the walls, the big drain, scorch, the ARENA 1 sign and the specimen's placard
    for x in range(int(AX0) + 220, int(AX1) - 100, 230):
        H.mesh("SM_ArenaBumper", (x, AY0, PIT_Z), (0, 90, 0), folder=F, collide=False)
    for y in range(int(AY0) + 200, int(AY1) - 60, 230):
        if not (-990 < y < -490):
            H.mesh("SM_ArenaBumper", (AX1, y, PIT_Z), (0, 180, 0), folder=F, collide=False)
        if y < -900:
            H.mesh("SM_ArenaBumper", (AX0, y, PIT_Z), (0, 0, 0), folder=F, collide=False)
    H.mesh("SM_DrainBig", (DRAIN[0], DRAIN[1], PIT_Z), (0, 0, 0), folder=F, collide=False)
    img("T_SignArena", (AX1 - 2, -740, PIT_Z + 420), 180, 150, 50, glow=0.08, folder=F)
    img("T_SignSpecimen", (AX1 - 2, -380, PIT_Z + 170), 180, 80, 60, glow=0.05, folder=F)
    H.span(AX1 - 190, AX1, -960, -520, PIT_Z, PIT_Z + 0.8, HAZ, F, "GateHazard", grid=30, grout=H.INK, line=8, rough=0.6, collide=False)
    # the stairs down from the gallery's door: a landing, a ramp (steps drawn on it), a rail
    H.span(470, 630, -140, GY0 - 30, ZB - 20, ZB, "#5F676E", F, "StairLanding", rough=0.5)
    run, drop = 700.0, ZB - PIT_Z
    ang = math.degrees(math.atan2(drop, run))
    L = math.hypot(run, drop)
    H.box((550, -140 - run / 2, (ZB + PIT_Z) / 2 - 8), (160, L, 16), "#5F676E", F, "StairRamp", rot=(0, 0, -ang), rough=0.5)   # (Dec 31: was +ang, which tilted it up toward the pit: you fell off it and couldn't climb back)
    for i in range(14):
        t = (i + 0.5) / 14.0
        y = -140 - run * t
        z = ZB - drop * t
        H.span(472, 628, y - 25, y + 25, z - 2, z + 4, "#8A949C", F, "StairStep", rough=0.45, collide=False)
    H.box((632, -140 - run / 2, (ZB + PIT_Z) / 2 + 92), (5, 5, L), HAZ, F, "StairRail", shape="Cylinder",
          collide=False).set_actor_rotation(unreal.MathLibrary.make_rot_from_z(V(0, -run, -drop)), False)
    for i in range(6):
        t = i / 5.0
        H.box((632, -140 - run * t, ZB - drop * t + 46), (5, 5, 92), HAZ, F, "StairPost", shape="Cylinder", collide=False)
    H.span(630, 640, -140, GY0 - 30, ZB, ZB + 100, HAZ, F, "LandingRail", rough=0.5)
    # floodlights high on the walls, aimed at the middle; red beacons for a trial (NSArena switches them)
    for (x, y, yaw) in ((AX0 + 2, -300, 0), (AX0 + 2, -1180, 0), (AX1 - 2, -260, 180), (AX1 - 2, -1220, 180)):
        H.mesh("SM_Floodlight", (x, y, ARENA_TOP - 140), (-30, yaw, 0), folder=F, collide=False)
    for (x, y, sh) in ((AX0 + 90, -300, True), (AX1 - 90, -1220, True), (AX0 + 90, -1180, False), (AX1 - 90, -260, False)):
        tgt = (1600, -740, PIT_Z)
        dx, dy, dz = tgt[0] - x, tgt[1] - y, tgt[2] - (ARENA_TOP - 150)
        pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        yaw = math.degrees(math.atan2(dy, dx))
        H.spot((x, y, ARENA_TOP - 150), (pitch, yaw), 900, (1.0, 0.95, 0.86), radius=2600, outer=44, inner=26, shadows=sh,
               folder=F, label="Floodlight", scatter=0.5)
    # a soft fill over the middle (low and short: it mustn't reach the plant floor overhead)
    H.point((1600, -740, PIT_Z + 450), 70, (0.9, 0.92, 1.0), radius=1100, folder=F, label="PitFill", scatter=0.2)
    for (x, y) in ((AX0 + 60, AY1 - 60), (AX1 - 60, AY0 + 60), (AX1 - 60, AY1 - 60)):
        H.box((x, y, ARENA_TOP - 300), (24, 24, 24), "#FF3B30", F, "BeaconLamp", shape="Sphere", glow=1.5, collide=False)
        b = H.point((x, y, ARENA_TOP - 330), 160, (1.0, 0.12, 0.08), radius=1000, folder=F, label="ArenaBeacon", scatter=1.2)
        b.set_editor_property("tags", ["ArenaBeacon"])
    # the winch over the middle (the cable and the dummy are NSArena's)
    H.span(WINCH[0] - 60, WINCH[0] + 60, WINCH[1] - 40, WINCH[1] + 40, ARENA_TOP - 50, ARENA_TOP, "#3E4A52", F, "Winch", rough=0.4)
    H.box((WINCH[0], WINCH[1], ARENA_TOP - 62), (40, 40, 60), HAZ, F, "WinchDrum", shape="Cylinder", rot=(90, 0, 0), rough=0.5, collide=False)
    # the holding pen behind the gate
    PX0, PX1, PY0, PY1 = AX1 + 30, 3360.0, -1150.0, -330.0
    slab(PX0 - 30, PX1, PY0, PY1, PIT_Z, "#6B5E50", "#574C40", grid=100, rough=0.8, grime=1.0)
    ceiling(PX0 - 30, PX1 + 30, PY0 - 30, PY1 + 30, PIT_Z + 420, "#1C1F22")
    wall(PX0, PX1, PY0 - 30, PY0, PIT_Z, PIT_Z + 420, "#4A4038", "#5A5048", folder=F, band=150.0)
    wall(PX0, PX1, PY1, PY1 + 30, PIT_Z, PIT_Z + 420, "#4A4038", "#5A5048", folder=F, band=150.0)
    wall(PX1, PX1 + 30, PY0 - 30, PY1 + 30, PIT_Z, PIT_Z + 420, "#4A4038", "#5A5048", folder=F, band=150.0)
    H.point((3200, -740, PIT_Z + 330), 22, (1.0, 0.3, 0.22), radius=700, folder=F, label="PenLamp", scatter=0.8)
    # a lamp over the gate on the arena side: whatever comes at the bars is lit
    H.box((GATE[0] - 30, GATE[1], PIT_Z + 360), (18, 18, 18), "#FFE7B0", F, "GateBulb", shape="Sphere", glow=3.0, collide=False, shadow=False)
    H.point((GATE[0] - 120, GATE[1], PIT_Z + 300), 40, (1.0, 0.9, 0.75), radius=520, folder=F, label="GateLamp", scatter=0.3)
    H.mesh("SM_Trough", (PX1 - 60, -740, PIT_Z), (0, 90, 0), folder=F)
    spec = H.spawn("NSSpecimen", (3120, -820, PIT_Z), 180, "SpecimenH7", F,
                   {"pen_a": V(3120, -980, PIT_Z), "pen_b": V(3120, -520, PIT_Z), "gate_in": V(GATE[0] + 150, GATE[1], PIT_Z),
                    "gate_out": V(GATE[0] - 170, GATE[1], PIT_Z), "scale": 0.92})
    arena = H.spawn("NSArena", (1600, -740, PIT_Z), 0, "Arena1", F,
                    {"pit_centre": V(1600, -740, PIT_Z + 100), "pit_extent": V((AX1 - AX0) / 2, (AY1 - AY0) / 2, 160),
                     "gallery": V(1600, 220, ZB), "gallery_yaw": -90.0,
                     "gate_at": V(GATE[0], GATE[1], PIT_Z), "gate_yaw": 180.0,
                     "winch_at": V(WINCH[0], WINCH[1], PIT_Z), "winch_height": ARENA_TOP - PIT_Z - 60,
                     "drain_at": V(DRAIN[0], DRAIN[1], PIT_Z), "countdown": 30.0})
    arena.set_editor_property("specimen", spec)
    # tonight's mess: work order "arena" (Data/jobs/orders.json)
    for (kind, x, y, s) in (("goo", 900, -380, 1.1), ("stuffing", 1320, -1120, 1.0), ("scorch", 1780, -560, 1.2),
                            ("goo", 2230, -1020, 0.9), ("stuffing", 2420, -360, 0.9), ("goo", 1560, -260, 0.8)):
        mess(kind, x, y, PIT_Z, "arena", s)
    H.mesh("SM_DummyHead", (1380, -1060, PIT_Z), (0, 40, 0), folder=F, collide=False)
    H.mesh("SM_ScorchBits", (2600, -1300, PIT_Z), (0, 10, 0), folder=F, collide=False)
    H.nav_bounds(AX0 - 40, AX1 + 40, GY0 - 10, 1420, ZB - 60, ZB + 260, label="NavB")

    # =========================================================================================== Level 2
    F = "Floors/2"
    # the floor slab over the closet wing, and the hall's north wall above it gets windows (build_plant cuts them)
    slab(80, SX0, SY0, 3420, Z2, O_FLOOR, O_GROUT, grid=50, rough=0.85)
    slab(SX0, SX1, SY1, 3420, Z2, O_FLOOR, O_GROUT, grid=50, rough=0.85)
    slab(SX1, 2440, SY0, 3420, Z2, O_FLOOR, O_GROUT, grid=50, rough=0.85)
    # ---- the lift lobby (north of the shaft), the corridor
    ceiling(SX0, SX1, SBACK, 2250, L2_TOP)
    img("T_SignLevel2", (SX0 + 1, 2060, Z2 + 190), 0, 150, 50, glow=0.03, folder=F)
    ceiling(80, 2440, 2250, 2520, L2_TOP)
    panel_light(1200, 2060, L2_TOP, 40, (1.0, 0.92, 0.8), 600, folder=F + "/Lights")
    for x in (500, 1200, 1900):
        panel_light(x, 2385, L2_TOP, 48, (1.0, 0.92, 0.8), 720, folder=F + "/Lights")
    wall(80, 110, 2250, 2520, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    wall(2410, 2440, 2250, 2520, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    img("T_SignDirectory2", (1200, 2518, Z2 + 175), -90, 120, 60, glow=0.05, folder=F)
    img("T_PosterPromotion", (1650, 2252, Z2 + 170), 90, 60, 80, glow=0.05, folder=F)
    H.mesh("SM_WaterCooler", (1300, 2480, Z2), (0, -90, 0), folder=F, collide=True)
    H.mesh("SM_PottedPlant", (180, 2330, Z2), (0, 0, 0), folder=F, collide=True)
    H.mesh("SM_PottedPlant", (2350, 2440, Z2), (0, 40, 0), folder=F, collide=True)
    # work order "corridor": the leaky water cooler, somebody's coffee
    mess("water", 1290, 2400, Z2, "corridor", 1.0)
    mess("water", 1450, 2350, Z2, "corridor", 0.8)
    mess("coffee", 1800, 2300, Z2, "corridor", 1.0)
    # ---- the south side: Ms. Hatch's office (west) and Personnel (east), windows down onto the kill floor
    # (their south wall is the hall's own; build_plant leaves the window holes: L2_WINDOWS)
    wall(1016, SX0, SY0, 2250, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    wall(SX1, 1384, SY0, 2250, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    wall(80, 1016, 2220, 2250, Z2, L2_TOP, O_LOW, O_UP, gaps=[(820, 930, Z2, Z2 + 222)], folder=F, band=100.0)
    wall(1384, 2440, 2220, 2250, Z2, L2_TOP, O_LOW, O_UP, gaps=[(1500, 1610, Z2, Z2 + 222)], folder=F, band=100.0)
    wall(80, 110, SY0, 2220, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    wall(2410, 2440, SY0, 2220, Z2, L2_TOP, O_LOW, O_UP, folder=F, band=100.0)
    ceiling(80, 1032, SY0, 2250, L2_TOP)
    ceiling(1368, 2440, SY0, 2250, L2_TOP)
    for (x0, x1) in L2_WINDOWS:
        glass(x0, x1, H.HY1 - 2, H.HY1 + 2, Z2 + 70, Z2 + 290, folder=F)
        for x in range(int(x0), int(x1) + 1, 175):
            H.span(x - 4, x + 4, H.HY1 - 15, H.HY1 + 15, Z2 + 70, Z2 + 290, "#3E4A52", F, "Mullion", rough=0.4)
        H.span(x0, x1, H.HY1 + 2, H.HY1 + 26, Z2 + 62, Z2 + 70, O_TRIM, F, "Sill", rough=0.4)
    door((875, 2235, Z2), 90, "FACILITIES", (0.55, 0.35, 0.6))
    img("T_SignHatch", (875, 2250 + 2, Z2 + 245), 90, 60, 20, glow=0.05, folder=F)
    door((1555, 2235, Z2), 90, "PERSONNEL", (0.4, 0.5, 0.6))
    img("T_SignPersonnel2", (1555, 2250 + 2, Z2 + 245), 90, 60, 20, glow=0.05, folder=F)
    # Hatch's office: her desk facing the door, the window behind, cabinets, a plant, the promotion poster
    H.mesh("SM_Desk", (560, 1830, Z2), (0, 90, 0), folder=F)
    H.mesh("SM_Chair", (560, 1720, Z2), (0, 90, 0), folder=F)
    H.mesh("SM_DeskPhone", (470, 1840, Z2 + 77), (0, 70, 0), folder=F, collide=False)
    for y in (1600, 1700, 1800):
        H.mesh("SM_FilingCabinet", (140, y, Z2), (0, 0, 0), folder=F, collide=True)
    H.mesh("SM_PottedPlant", (950, 1500, Z2), (0, 0, 0), folder=F, collide=True)
    img("T_PosterTransfer", (112, 2000, Z2 + 165), 0, 60, 80, glow=0.04, folder=F)
    lamp(560, 1700, L2_TOP, 34, (1.0, 0.88, 0.7), 640, folder=F + "/Lights")
    H.spawn("NSSupervisor", (560, 1650, Z2), -90, "MsHatch", "Floors/People",
            {"body": "Hatch", "alien": "Hatch_Alien", "boss": False, "walk_speed": 105.0, "display_name": "Ms. Hatch",
             "pause_min": 6.0, "pause_max": 12.0, "pause_look_at": V(560, 1000, Z1)}).set_editor_property(
        "waypoints", [V(560, 1650, Z2), V(700, 1520, Z2), V(400, 1540, Z2)])
    # Personnel: a desk with a file open under a lamp (yours), cabinets
    H.mesh("SM_Desk", (1900, 1900, Z2), (0, 90, 0), folder=F)
    H.mesh("SM_Chair", (1900, 1790, Z2), (0, 90, 0), folder=F)
    flat_img("T_PersonnelFile", (1880, 1905, Z2 + 78.5), 90, 36, 48, folder=F)
    clue("personnel_file", (1880, 1905, Z2 + 80), 90, "PERSONNEL FILE - CUSTODIAL (open on the desk)",
         "Position: HEAD OF CUSTODIAL (promoted tonight)\n"
         "Previous holder: GUS - TRANSFERRED (LINE 3)\n"
         "Before him: RAY - TRANSFERRED (LINE 3)\n"
         "Before him: DOT - TRANSFERRED (LINE 3)\n\n"
         "Status: TEMPORARY\n"
         "Transfer date: FRIDAY\n\n"
         "APPROVED - G.H.",
         "Read the open file", reach=170.0)
    for x in (2380, 2300):
        for y in (1550, 1650, 1750):
            if x == 2380:
                H.mesh("SM_FilingCabinet", (x, y, Z2), (0, 180, 0), folder=F, collide=True)
    H.point((1900, 1950, Z2 + 140), 10, (1.0, 0.85, 0.6), radius=420, folder=F + "/Lights", label="DeskLamp", scatter=0.1)
    lamp(1900, 1700, L2_TOP, 14, (1.0, 0.88, 0.7), 560, folder=F + "/Lights")

    # ---- the custodial closet (your keys), and the duct out of it behind Imaging
    wall(80, 500, 2520, 2550, Z2, L2_TOP, O_LOW, O_UP, gaps=[(200, 310, Z2, Z2 + 222)], folder=F, band=100.0)
    wall(80, 110, 2550, 2940, Z2, L2_TOP, "#7E6BA3", "#B9A9D9", folder=F, band=100.0)
    wall(80, 500, 2910, 2940, Z2, L2_TOP, "#7E6BA3", "#B9A9D9", gaps=[(260, 340, Z2, Z2 + 75)], folder=F, band=100.0)
    ceiling(80, 500, 2520, 2940, L2_TOP)
    door((255, 2535, Z2), 90, "CUSTODIAL", (0.95, 0.55, 0.25), need_item="KeyRing",
         locked_text="Custodial closet. Locked (a janitor's key would do it).")
    img("T_SignCustodial2", (255, 2518, Z2 + 245), -90, 60, 20, glow=0.05, folder=F)
    H.mesh("SM_Shelf", (140, 2700, Z2), (0, 0, 0), folder=F)
    H.mesh("SM_Bucket", (420, 2620, Z2), (0, 30, 0), folder=F)
    H.mesh("SM_Crate", (430, 2860, Z2), (0, 10, 0), folder=F)
    H.point((300, 2730, Z2 + 230), 6, (1.0, 0.78, 0.5), radius=420, folder=F + "/Lights", label="ClosetLamp2", scatter=0.1)
    H.spawn("NSDuctVent", (300, 2910, Z2), -90, "VentCloset2", F, {"width": 80.0, "height": 75.0})

    def duct(x0, x1, y0, y1, label, h=80):
        H.span(x0, x1, y0, y1, Z2 + h, Z2 + h + 15, "#8A949C", F, label + "Lid", rough=0.5)
        H.span(x0, x1, y0, y1, Z2, Z2 + 0.6, "#5F676E", F, label + "Floor", rough=0.4, collide=False)
    # north out of the closet, then east behind Imaging (a grille looks down into it, a vent drops into it) to the
    # signal room
    duct(260, 340, 2940, 3200, "DuctC1")
    duct(340, 1130, 3120, 3200, "DuctC2")
    H.span(240, 260, 2940, 3220, Z2, Z2 + 95, "#8A949C", F, "DuctWall", rough=0.5)
    H.span(240, 1130, 3200, 3220, Z2, Z2 + 95, "#8A949C", F, "DuctWall", rough=0.5)
    H.span(340, 360, 2940, 3120, Z2, Z2 + 95, "#8A949C", F, "DuctWall", rough=0.5)
    H.span(360, 500, 3100, 3120, Z2, Z2 + 95, "#8A949C", F, "DuctWall", rough=0.5)
    H.spawn("NSZone", (300, 3070, Z2 + 40), 0, "DuctCZone1", F, {"kind": unreal.NSZoneKind.DUCT, "extent": V(42, 132, 50)})
    H.spawn("NSZone", (750, 3160, Z2 + 40), 0, "DuctCZone2", F, {"kind": unreal.NSZoneKind.DUCT, "extent": V(412, 42, 50)})
    H.point((300, 3050, Z2 + 60), 2.2, (0.55, 0.9, 0.7), radius=260, folder=F + "/Lights", label="DuctGlow", scatter=0.0)
    H.point((750, 3160, Z2 + 60), 2.2, (0.55, 0.9, 0.7), radius=300, folder=F + "/Lights", label="DuctGlow", scatter=0.0)

    # ---- SIGNAL & IMAGING (restricted, dark, guarded)
    F = "Floors/2/SignalImaging"
    SI_X0, SI_X1, SI_Y0, SI_Y1 = 500.0, 2440.0, 2520.0, 3420.0
    ceiling(SI_X0, SI_X1, SI_Y0, SI_Y1, L2_TOP, "#1E232C")
    # the corridor's north wall: the badge door into the guard post
    wall(500, 2440, 2520, 2550, Z2, L2_TOP, SI_LOW, O_UP, gaps=[(1995, 2105, Z2, Z2 + 222)], folder=F, band=100.0)
    door((2050, 2535, Z2), -90, "S & I", (0.25, 0.3, 0.42), staff_only=True,
         locked_text="SIGNAL & IMAGING: badge access only.")
    img("T_SignSI", (1840, 2518, Z2 + 170), -90, 120, 60, glow=0.08, folder=F)
    # outer walls (north, east) and the inner ones: Imaging (west), the guard post (south), the signal room (north)
    wall(500, 2440, SI_Y1, SI_Y1 + 30, Z2, L2_TOP, SI_LOW, SI_UP, folder=F, band=100.0)
    wall(2410, 2440, 2550, SI_Y1, Z2, L2_TOP, SI_LOW, SI_UP, folder=F, band=100.0)
    wall(1130, 1150, 2550, 3100, Z2, L2_TOP, SI_LOW, SI_UP, gaps=[(2640, 2750, Z2, Z2 + 222)], folder=F, band=100.0)   # Imaging | the post
    wall(500, 1130, 3100, 3120, Z2, L2_TOP, SI_LOW, SI_UP, gaps=[(760, 840, Z2 + 8, Z2 + 118), (980, 1060, Z2, Z2 + 75)],
         folder=F, band=100.0)                                                                                       # Imaging | the duct
    wall(1130, 1150, 3100, SI_Y1, Z2, L2_TOP, SI_LOW, SI_UP, gaps=[(3120, 3200, Z2, Z2 + 75)], folder=F, band=100.0)  # the duct's end
    wall(500, 520, 2550, 3100, Z2, L2_TOP, SI_LOW, SI_UP, folder=F, band=100.0)
    wall(1150, 2410, 2830, 2850, Z2, L2_TOP, SI_LOW, SI_UP, gaps=[(1640, 1820, Z2, Z2 + 235)], folder=F, band=100.0)  # post | signal room
    door((1130 + 10, 2695, Z2), 0, "IMAGING", (0.3, 0.35, 0.45))
    H.spawn("NSDuctVent", (800, 3110, Z2 + 8), -90, "GrilleImaging", F, {"width": 80.0, "height": 110.0, "window": True})
    H.spawn("NSDuctVent", (1020, 3110, Z2), -90, "VentImaging", F, {"width": 80.0, "height": 75.0})
    H.spawn("NSDuctVent", (1140, 3160, Z2), 0, "VentSignal", F, {"width": 80.0, "height": 75.0})
    # Imaging: the backdrop and stool, the badge camera on its tripod, the desk, the new starters, the reject bin
    H.mesh("SM_Backdrop", (600, 2880, Z2), (0, 0, 0), folder=F, collide=True)
    H.mesh("SM_Stool", (760, 2880, Z2), (0, 0, 0), folder=F)
    H.mesh("SM_BadgeCam", (990, 2880, Z2), (0, 180, 0), folder=F, collide=True)
    H.mesh("SM_Desk", (700, 2610, Z2), (0, -90, 0), folder=F)
    H.mesh("SM_Monitor", (700, 2600, Z2 + 77), (0, 90, 0), folder=F, collide=False)
    img("T_ScreenStatic", (700, 2611, Z2 + 101), 90, 38, 24, glow=1.5, folder=F)
    img("T_BadgeBoard", (700, 2552, Z2 + 165), 90, 120, 90, glow=0.02, folder=F)
    # (well clear of the doorway: the guard's way between Imaging and his post goes past it)
    H.mesh("SM_RejectBin", (960, 2610, Z2), (0, 180, 0), folder=F, collide=True)
    img("T_SignReject", (933, 2610, Z2 + 48), 180, 44, 22, glow=0.02, folder=F)
    img("T_RejectBadges", (960, 2552, Z2 + 152), 90, 96, 72, glow=0.02, folder=F)
    H.spawn("NSPickup", (962, 2610, Z2 + 74), 200, "Camera", F,
            {"item": "BustedPolaroid", "mesh_name": "SM_PolaroidBusted", "mesh_scale": V(1.6, 1.6, 1.6)})
    clue("reject_badges", (960, 2560, Z2 + 152), 90, "REJECTED STAFF ID (a tray of them, pinned over the bin)",
         "HAPPY ACRES MEAT CO. - STAFF ID\n\n"
         "PLIMPTON, B. - FLOOR SUPERVISOR ........ REJECT\n"
         "GRELL - EXECUTIVE ........ REJECT\n"
         "VONN - EXECUTIVE ........ REJECT\n"
         "FELD - FLAVOR LAB ........ REJECT\n"
         "HATCH, G. - FACILITIES ........ REJECT\n\n"
         "(None of the faces in these photos are faces.)",
         "Look at the rejected badges", dark=True, reach=190.0)
    H.point((720, 2700, Z2 + 250), 4, (1.0, 0.16, 0.12), radius=520, folder=F + "/Lights", label="Safelight", scatter=0.3)
    # the guard post: Kemp's desk and his monitors
    H.mesh("SM_Desk", (2250, 2700, Z2), (0, 180, 0), folder=F)
    H.mesh("SM_Chair", (2340, 2700, Z2), (0, 180, 0), folder=F)
    for (y, tex) in ((2640, "T_ScreenArena"), (2760, "T_ScreenHerd")):
        H.mesh("SM_Monitor", (2215, y, Z2 + 77), (0, 0, 0), folder=F, collide=False)
        img(tex, (2226, y, Z2 + 101), 0, 38, 24, glow=1.5, folder=F)
    H.point((2250, 2700, Z2 + 180), 5, (0.55, 0.75, 1.0), radius=420, folder=F + "/Lights", label="MonitorGlow", scatter=0.1)
    # (an exit sign's worth of light down the middle of the post: dark, but you can see where the walls are)
    H.point((1650, 2690, Z2 + 260), 6, (0.6, 0.85, 0.7), radius=700, folder=F + "/Lights", label="PostNightLight", scatter=0.2)
    # the signal room: two rows of racks, the uplink mast, the main console and its screens
    for x in range(1300, 2300, 75):
        if 1640 < x < 1830:
            continue
        H.mesh("SM_ServerRack", (x, 2950, Z2), (0, 90, 0), folder=F, collide=True)
        H.mesh("SM_ServerRack", (x, 3330, Z2), (0, -90, 0), folder=F, collide=True)
    H.spawn("NSMachine", (2240, 3140, Z2), 0, "UplinkMast", F, {"kind": "floors/uplink"})
    H.span(1300, 1600, 3130, 3200, Z2, Z2 + 90, "#2B3140", F, "Console", rough=0.5)
    for (x, tex) in ((1340, "T_ScreenHerd"), (1450, "T_ScreenUplink"), (1560, "T_ScreenCh6")):
        H.mesh("SM_Monitor", (x, 3170, Z2 + 90), (0, -90, 0), folder=F, collide=False)
        img(tex, (x, 3159, Z2 + 114), -90, 38, 24, glow=1.5, folder=F)
    clue("uplink", (1450, 3150, Z2 + 114), -90, "THE UPLINK (the middle screen)",
         "UPLINK  * LIVE\n\n"
         "SOURCE: HERD UNIT 221 (BOVINE RELAY)\n"
         "-> RELAY TOWER -> CHANNEL 6 -> ALL HOMES ........ 98.7%\n\n"
         "UNBROADCAST: 1.3%  (SEWERS?)",
         "Read the screen", reach=200.0)
    for (x, y) in ((1500, 3050), (2100, 3240)):
        H.point((x, y, Z2 + 250), 5, (0.45, 0.6, 1.0), radius=600, folder=F + "/Lights", label="NightLight", scatter=0.2)
    H.point((1450, 3100, Z2 + 140), 4, (0.5, 1.0, 0.6), radius=360, folder=F + "/Lights", label="ScreenGlow", scatter=0.1)
    # who's in: Officer Kemp walks the wing with his flashlight; Wes minds the screens
    person("SecKemp", (2120, 2620, Z2), 180, "SecGuard", "Officer Kemp",
           [(2120, 2620, Z2), (1300, 2700, Z2), (900, 2800, Z2), (1300, 2700, Z2), (1730, 3080, Z2), (2100, 3060, Z2),
            (1730, 3080, Z2), (2000, 2700, Z2)],
           100.0, 3.0, 6.0, guard=True, torch=True)
    person("TechWes", (1450, 3080, Z2), 90, "SignalTech", "Wes",
           [(1450, 3080, Z2), (1950, 3060, Z2), (1450, 3080, Z2), (1350, 3240, Z2)], 85.0, 6.0, 12.0,
           guard=True, torch=False, sight_range=900.0, pause_face_dir=V(0, 1, 0))
    H.spawn("NSZone", ((SI_X0 + SI_X1) / 2, (2550 + SI_Y1) / 2, Z2 + 150), 0, "SignalImaging", F,
            {"kind": unreal.NSZoneKind.RESTRICTED, "extent": V((SI_X1 - SI_X0) / 2, (SI_Y1 - 2550) / 2, 160)})
    H.spawn("NSPlantWatch", (1200, 2380, Z2), 0, "PlantSecurity", F,
            {"checkpoint": V(1200, 2380, Z2), "checkpoint_yaw": -90.0, "camera_home": V(962, 2610, Z2 + 74)})
    pp_volume(SI_X0, SI_X1, 2550, SI_Y1, Z2 - 20, L2_TOP + 20, -0.9, "DarkSignalImaging")
    pp_volume(260, 1160, 2940, 3220, Z2 - 20, Z2 + 120, -0.8, "DarkDuct", blend=60.0)
    H.nav_bounds(80, 2440, SBACK - 10, SI_Y1, Z2 - 60, Z2 + 260, label="Nav2")
    H.nav_bounds(80, 2440, SY0, 2250, Z2 - 60, Z2 + 260, label="Nav2Offices")

    # =========================================================================================== the promotion
    promo = H.spawn("NSPromotion", (1200, 1250, 0), 0, "Promotion", "Floors/Story",
                    {"manager": "Hatch", "office_path": [V(1200, 2380, Z2), V(875, 2380, Z2), V(875, 2150, Z2), V(560, 1650, Z2)],
                     "office_look": V(560, 1000, Z1)})
    promo.set_editor_property("lift", lift)
    return LOG


# the windows in the hall's north wall into the Level 2 offices (build_plant cuts them out of the wall)
L2_WINDOWS = [(200.0, 900.0), (1480.0, 2320.0)]
