"""Builds /Game/NightShift/Maps/Lvl_Plant: the Happy Acres meat plant, night shift. Run with Tools/plant.ps1.

Layout (cm, X along the hall): pens X 300-2400 behind the aisle (-Y), the claw's rails over them, the grinder at
X 3250 Y -750, the mixer + three tipping vats at X 3300 Y 250, the filling line along Y 780 from the can hopper at
X 1500 out through the east wall, and the broom closet off the +Y wall at X 800 (the player starts there).
Through the west wall (Y 90..390) the seed oil refinery; through the +Y wall at X 3080..3240 the Natural Flavors lab
(Tools/build_wings.py). Between the closet and the restroom, the freight lift down to Sub-level B (the arena) and up to
Level 2 (offices, Signal & Imaging), whose windows look down from high in the +Y wall (Tools/build_floors.py).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import build_wings   # the refinery and the flavour lab (its doorways are gaps in the hall's walls below)
import build_floors  # the freight lift, Sub-level B and Level 2 (Dec 30): the lift's door and Level 2's windows are gaps too

eas = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()

MAP = "/Game/NightShift/Maps/Lvl_Plant"
MAT_DIR = "/Game/NightShift/Materials"
FLAT_DIR = MAT_DIR + "/Flat"
SHAPE = {n: eas.load_asset("/Engine/BasicShapes/%s.%s" % (n, n)) for n in ("Cube", "Cylinder", "Sphere", "Plane")}
FLAT = eas.load_asset(MAT_DIR + "/M_Flat")
V = unreal.Vector


def hx(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]


_mats = {}


def flat(col, rough=0.75, grid=0.0, grout=None, glow=0.0, line=1.2, grime=0.0):
    key = "%s_%s_%d_%s_%s_%d" % (col.strip("#"), int(rough * 100), int(grid), (grout or "x").strip("#"), int(glow * 100), int(grime * 100))
    if key in _mats:
        return _mats[key]
    name = "MI_Flat_" + key
    path = FLAT_DIR + "/" + name
    if eas.does_asset_exist(path):
        eas.delete_asset(path)
    mi = tools.create_asset(name, FLAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, FLAT)
    mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*hx(col), 1))
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    mel.set_material_instance_scalar_parameter_value(mi, "Glow", glow)
    if grime:
        mel.set_material_instance_scalar_parameter_value(mi, "Grime", grime)
    if grid:
        mel.set_material_instance_scalar_parameter_value(mi, "GridCm", grid)
        mel.set_material_instance_scalar_parameter_value(mi, "LineCm", line)
        mel.set_material_instance_vector_parameter_value(mi, "Grout", unreal.LinearColor(*hx(grout or "#888888"), 1))
    eas.save_loaded_asset(mi)
    _mats[key] = mi
    return mi


def _sma(mesh, loc, rot, scale, label, folder, mat=None, shadow=True, collide=True):
    a = actors.spawn_actor_from_class(unreal.StaticMeshActor, V(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
    c = a.static_mesh_component
    c.set_static_mesh(mesh)
    if mat is not None:
        for i in range(max(1, len(mesh.get_editor_property("static_materials")))):
            c.set_material(i, mat)
    c.set_cast_shadow(shadow)
    if not collide:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(V(*scale))
    a.set_actor_label(label)
    a.set_folder_path(folder)
    return a


def box(center, size, col, folder="Shell", label="Box", shape="Cube", rot=(0, 0, 0), shadow=True, collide=True, **kw):
    return _sma(SHAPE[shape], center, rot, (size[0] / 100, size[1] / 100, size[2] / 100), label, folder,
                flat(col, **kw), shadow, collide)


def span(x0, x1, y0, y1, z0, z1, col, folder="Shell", label="Box", **kw):
    return box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), col, folder, label, **kw)


MISSING = []
IMG_V = float(os.environ.get("NS_IMG_V", "1"))


def mesh(name, loc, rot=(0, 0, 0), scale=(1, 1, 1), folder="Props", label=None, shadow=True, collide=True):
    path = "/Game/NightShift/Meshes/%s/%s" % (name, name)
    if not eas.does_asset_exist(path):
        MISSING.append(name)
        return None
    return _sma(eas.load_asset(path), loc, rot, scale, label or name[3:], folder, None, shadow, collide)


_glow_mis = {}


def image(tex, center, facing_yaw, w, h, glow=0.0, folder="Signs", label=None):
    """A picture on a flat card facing facing_yaw (0 = +X). Engine Plane is 100x100 facing +Z."""
    mi = eas.load_asset(MAT_DIR + "/MI_" + tex[2:])
    if glow and (tex, glow) in _glow_mis:
        mi = _glow_mis[(tex, glow)]
    elif glow:
        path = MAT_DIR + "/MI_" + tex[2:] + "_Glow"
        if eas.does_asset_exist(path):
            eas.delete_asset(path)
        g = tools.create_asset("MI_" + tex[2:] + "_Glow", MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(g, mi)
        mel.set_material_instance_scalar_parameter_value(g, "Glow", glow)
        eas.save_loaded_asset(g)
        mi = g
        _glow_mis[(tex, glow)] = g
    # plane local Z = facing, local X = the viewer's right (texture U), local Y = down (texture V)
    import math
    f = V(math.cos(math.radians(facing_yaw)), math.sin(math.radians(facing_yaw)), 0)
    right = V(0, 0, 1).cross(f * -1.0)
    r = unreal.MathLibrary.make_rot_from_zx(f, right)
    a = _sma(SHAPE["Plane"], center, (0, 0, 0), (w / 100, h / 100 * IMG_V, 1), label or tex, folder, mi, False, False)
    a.set_actor_rotation(r, False)
    return a


def spawn(cls, loc, yaw=0, label=None, folder="Gameplay", props=None):
    c = unreal.load_class(None, "/Script/NightShift." + cls)
    a = actors.spawn_actor_from_class(c, V(*loc), unreal.Rotator(roll=0, pitch=0, yaw=yaw))
    for k, v in (props or {}).items():
        a.set_editor_property(k, v)
    if label:
        a.set_actor_label(label)
    a.set_folder_path(folder)
    return a


def point(loc, cd, rgb, radius=1200, shadows=False, folder="Lighting", label="Lamp", scatter=0.6, source=8):
    a = actors.spawn_actor_from_class(unreal.PointLight, V(*loc))
    lc = a.light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lc.set_editor_property("intensity", cd)
    lc.set_editor_property("light_color", unreal.Color(r=int(rgb[0] * 255), g=int(rgb[1] * 255), b=int(rgb[2] * 255), a=255))
    lc.set_editor_property("attenuation_radius", radius)
    lc.set_editor_property("cast_shadows", shadows)
    lc.set_editor_property("volumetric_scattering_intensity", scatter)
    lc.set_editor_property("source_radius", source)
    lc.set_editor_property("soft_source_radius", source * 2)
    a.set_actor_label(label)
    a.set_folder_path(folder)
    return a


def spot(loc, rot, cd, rgb, radius=1600, outer=50, inner=20, shadows=True, folder="Lighting", label="Spot", scatter=1.0):
    a = actors.spawn_actor_from_class(unreal.SpotLight, V(*loc), unreal.Rotator(roll=0, pitch=rot[0], yaw=rot[1]))
    lc = a.light_component
    lc.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    lc.set_editor_property("intensity", cd)
    lc.set_editor_property("light_color", unreal.Color(r=int(rgb[0] * 255), g=int(rgb[1] * 255), b=int(rgb[2] * 255), a=255))
    lc.set_editor_property("attenuation_radius", radius)
    lc.set_editor_property("outer_cone_angle", outer)
    lc.set_editor_property("inner_cone_angle", inner)
    lc.set_editor_property("cast_shadows", shadows)
    lc.set_editor_property("volumetric_scattering_intensity", scatter)
    lc.set_editor_property("source_radius", 10)
    a.set_actor_label(label)
    a.set_folder_path(folder)
    return a


def nav_bounds(x0, x1, y0, y1, z0=-60, z1=250, label="NavBounds"):
    """A NavMeshBoundsVolume over the floor: the people (NSSupervisor) path round the equipment on the navmesh in it.
    Nothing is built or saved here: the navmesh is generated when the level starts (DefaultEngine.ini,
    RuntimeGeneration=Dynamic). The volume's brush is a 200 cm cube, so it's scaled to size."""
    a = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    a.set_actor_scale3d(V((x1 - x0) / 200.0, (y1 - y0) / 200.0, (z1 - z0) / 200.0))
    a.set_actor_label(label)
    a.set_folder_path("Navigation")
    return a


# =================================================================================================== palette
FLOOR = "#D9E6DD"
GROUT = "#AFC4BA"
WALL_LOW = "#4FA79A"
WALL_LOW_GROUT = "#3C8A7E"
WALL_UP = "#F2E6CF"
TRIM = "#F7C531"
INK = "#2B2B35"
STEEL = "#3E6E75"
CEIL = "#33505A"

HX0, HX1, HY0, HY1, HZ = 0, 4400, -1800, 1400, 1500


def wall_x(x, y0, y1, gaps=(), face=1, label="Wall"):
    """A wall in the YZ plane at x, from y0 to y1; gaps = [(ya, yb, za, zb)] openings."""
    _wall("x", x, y0, y1, gaps, face, label)


def wall_y(y, x0, x1, gaps=(), face=1, label="Wall"):
    _wall("y", y, x0, x1, gaps, face, label)


def _wall(axis, at, a0, a1, gaps, face, label):
    T = 30.0
    pieces = [(a0, a1, 0, HZ)]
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
    for (pa, pb, z0, z1) in pieces:
        # lower tiled band + cream upper wall + a yellow trim line between them
        for (bz0, bz1, col, kw) in ((z0, min(z1, 240), WALL_LOW, {"grid": 40, "grout": WALL_LOW_GROUT, "rough": 0.35, "grime": 1.0}),
                                    (max(z0, 240), z1, WALL_UP, {"rough": 0.85, "grime": 1.0})):
            if bz1 <= bz0:
                continue
            if axis == "x":
                span(at - T / 2, at + T / 2, pa, pb, bz0, bz1, col, "Shell", label, **kw)
            else:
                span(pa, pb, at - T / 2, at + T / 2, bz0, bz1, col, "Shell", label, **kw)
        if z0 < 240 < z1:
            if axis == "x":
                span(at - face * 18 - 3, at - face * 18 + 3, pa, pb, 232, 248, TRIM, "Shell", "Trim", rough=0.4)
            else:
                span(pa, pb, at - face * 18 - 3, at - face * 18 + 3, 232, 248, TRIM, "Shell", "Trim", rough=0.4)


# the sewer grate (NSGrate): one, in the broom closet floor just inside the door, in the middle of a 1 m tile with an
# 80 x 80 hole cut under it. The Underground's eyes watch from the pit; nothing of theirs is out on the plant floor.
GRATES = []
CLOSET_GRATE = (880, 1490)
# ...and a stop on the Underground's tunnels (fast travel): id, the name on the list, which way you come up
GRATE_STOPS = [("plant_closet", "Happy Acres: your broom closet", 90.0)]
HOLE = 40
TILE = 50


def floor_with_holes(x0, x1, y0, y1, z0, z1, col, holes, half, **kw):
    """The floor slab as rectangles around the grates' tiles, each tile as four strips round its hole. Long seams run
    only along tile edges, where the grout line hides them (the grid is world-space, so nothing else shows)."""
    rects = [(x0, x1, y0, y1)]
    for (hx, hy) in holes:
        a0, a1, b0, b1 = hx - TILE, hx + TILE, hy - TILE, hy + TILE
        out = []
        for (rx0, rx1, ry0, ry1) in rects:
            if a1 <= rx0 or a0 >= rx1 or b1 <= ry0 or b0 >= ry1:
                out.append((rx0, rx1, ry0, ry1))
                continue
            if rx0 < a0:
                out.append((rx0, a0, ry0, ry1))
            if a1 < rx1:
                out.append((a1, rx1, ry0, ry1))
            cx0, cx1 = max(rx0, a0), min(rx1, a1)
            if ry0 < b0:
                out.append((cx0, cx1, ry0, b0))
            if b1 < ry1:
                out.append((cx0, cx1, b1, ry1))
        rects = out
        # the tile itself, round the hole
        rects += [(hx - TILE, hx - half, hy - TILE, hy + TILE), (hx + half, hx + TILE, hy - TILE, hy + TILE),
                  (hx - half, hx + half, hy - TILE, hy - half), (hx - half, hx + half, hy + half, hy + TILE)]
    # Separate boxes never meet exactly: the renderer leaves hairline cracks along the seams, and where boxes overlap
    # instead, their side faces' top edges flicker through the surface; the ink outline turns either into a dotted
    # line. So the boxes (the slab and its collision) stop half a centimetre short of the top, and the walkable
    # surface is a skin of flat planes (no side faces) that overlap each other by a centimetre. The material is
    # world-space, so the overlaps can't be seen.
    pad = 1.0
    mi = flat(col, **kw)
    for (a, b, c, d) in rects:
        span(a, b, c, d, z0, z1 - 0.5, col, "Shell", "Floor", **kw)
        ax, bx, cy, dy = max(x0, a - pad), min(x1, b + pad), max(y0, c - pad), min(y1, d + pad)
        _sma(SHAPE["Plane"], ((ax + bx) / 2, (cy + dy) / 2, z1), (0, 0, 0), ((bx - ax) / 100, (dy - cy) / 100, 1),
             "FloorTop", "Shell", mi, False, False)


# the restroom: off the +Y wall east of the closet, through a blue door. Sinks and a mirror on its west wall, three
# stalls along the back. The Underground leave the busted Polaroid behind the toilet in the end stall.
RX_DOOR = 1655
RX0, RX1, RY0, RY1, RZ = 1400, 2300, HY1 + 15, 1850, 280


# the filling line (NSCanLine): empty cans slide out of the hopper onto the belt, then at each stop: the chemical
# (pumped up out of the mixer), flavour powder, a dab of meat (pumped from the grinder), the lid; then out through a
# strip curtain in the east wall. The belt indexes one can (70 cm) at a time; NSCanLine moves the cans and doses them,
# this lays out the machines. Stops are 70 apart counting from the chemical filler.
LINE_Y = 780
LINE_X0 = 1700                     # start of the belt: the hopper's chute lands here
LINE_SEGS = 14                     # 200 each, through the east wall into a short dark tunnel
CHEM_X, POWDER_X, MEAT_X, LID_X = 3300, 3650, 3930, 4210
HOLE_Y0, HOLE_Y1, HOLE_Z0, HOLE_Z1 = LINE_Y - 65, LINE_Y + 65, 74, 185
PIPE_CHEM = "#6FA84A"              # pipes are colour coded: green chemical, red meat
PIPE_MEAT = "#C8566B"


def pipe(a, b, r, col, label):
    """An axis-aligned pipe from a to b (only the low ones collide)."""
    d = [b[i] - a[i] for i in range(3)]
    L = max(abs(v) for v in d)
    c = tuple((a[i] + b[i]) / 2.0 for i in range(3))
    rot = (0, 0, 0) if abs(d[2]) == L else (90, 0, 0) if abs(d[0]) == L else (90, 90, 0)
    box(c, (2 * r, 2 * r, L), col, "Plant/Pipes", label, shape="Cylinder", rot=rot, rough=0.35,
        collide=min(a[2], b[2]) < 200)


def pipe_path(pts, r, col, label):
    """Pipe through the points, a ball at each bend, hangers up to the ceiling along the overhead runs."""
    for a, b in zip(pts, pts[1:]):
        pipe(a, b, r, col, label)
        if a[2] == b[2] and a[2] > 500:
            ax = 0 if a[0] != b[0] else 1
            lo, hi = sorted((a[ax], b[ax]))
            k = lo + 150
            while k < hi - 100:
                h = [a[0], a[1], 0]
                h[ax] = k
                box((h[0], h[1], (a[2] + r + HZ) / 2), (3, 3, HZ - a[2] - r), INK, "Plant/Pipes", "Hanger",
                    shape="Cylinder", shadow=False, collide=False)
                box((h[0], h[1], a[2]), (2 * r + 6, 2 * r + 6, 8), STEEL, "Plant/Pipes", "Clamp", shape="Cylinder",
                    rot=(90, 0, 0) if ax == 0 else (90, 90, 0), rough=0.4, collide=False)
                k += 350
    for p in pts[1:-1]:
        box(p, (2 * r + 8, 2 * r + 8, 2 * r + 8), col, "Plant/Pipes", label + "Bend", shape="Sphere", rough=0.35,
            collide=False)


def filling_line():
    seg = 200
    spawn("NSCanLine", (LINE_X0, LINE_Y, 0), 0, "CanLine", "Plant",
          {"segments": LINE_SEGS, "chem_x": float(CHEM_X - LINE_X0), "powder_x": float(POWDER_X - LINE_X0),
           "meat_x": float(MEAT_X - LINE_X0), "lid_x": float(LID_X - LINE_X0), "exit_x": float(HX1 - 15 - LINE_X0)})
    assert LINE_X0 + LINE_SEGS * seg > HX1 + 60
    # where the empties come from: the hopper (its chute lands on the belt's first edge) and pallets of cans
    mesh("SM_CanHopper", (LINE_X0 - 200, LINE_Y, 0), folder="Plant/Line")
    image("T_SignCans", (LINE_X0 - 220, LINE_Y - 66, 262), -90, 62, 31, folder="Plant/Line")
    for (x, y, z, yaw) in ((1730, 985, 0, 0), (1865, 995, 0, 4), (1730, 985, 123.6, -3)):     # (clear of the freight lift's door)
        mesh("SM_Pallet", (x, y, z), (0, yaw, 0), folder="Plant/Line")
        mesh("SM_CanStack", (x, y, z + 14), (0, yaw, 0), folder="Plant/Line")
    # the stations
    for (m, x, tex) in (("SM_ChemFiller", CHEM_X, "T_SignStep1"), ("SM_PowderDoser", POWDER_X, "T_SignStep2"),
                        ("SM_MeatFiller", MEAT_X, "T_SignStep3"), ("SM_Seamer", LID_X, "T_SignStep4")):
        mesh(m, (x, LINE_Y, 0), folder="Plant/Line")
        image(tex, (x, LINE_Y - 71, 182), -90, 40, 30, folder="Plant/Line")
    for (x, y, yaw) in ((3655, 1010, 0), (3800, 1020, 7)):                       # flavour powder, by the doser
        mesh("SM_Pallet", (x, y, 0), (0, yaw, 0), folder="Plant/Line")
        mesh("SM_SackStack", (x, y, 14), (0, yaw, 0), folder="Plant/Line")
    # chemical: a pump on the mixer's motor, up over the vats, down into the filler
    box((3300, 250, 525), (60, 60, 40), STEEL, "Plant/Pipes", "MixerPump", shape="Cylinder", rough=0.35, collide=False)
    pipe_path([(3300, 250, 545), (3300, 250, 760), (3300, LINE_Y, 760), (3300, LINE_Y, 336)], 11, PIPE_CHEM, "ChemPipe")
    # meat: the grinder's chute drops into a pump; up, across the hall, down into the meat filler
    mesh("SM_MeatPump", (3250, -360, 0), folder="Plant/Line")
    pipe_path([(3222, -365, 128), (3222, -365, 820), (MEAT_X, -365, 820), (MEAT_X, LINE_Y, 820), (MEAT_X, LINE_Y, 336)],
              12, PIPE_MEAT, "MeatPipe")
    # the port in the east wall: a frame, the strip curtain is NSCanLine's, a dark tunnel behind
    fx0, fx1 = HX1 - 23, HX1 - 13
    span(fx0, fx1, HOLE_Y0 - 12, HOLE_Y1 + 12, HOLE_Z1, HOLE_Z1 + 12, TRIM, "Plant/Line", "PortFrame", rough=0.4)
    for (y0, y1) in ((HOLE_Y0 - 12, HOLE_Y0), (HOLE_Y1, HOLE_Y1 + 12)):
        span(fx0, fx1, y0, y1, HOLE_Z0 - 8, HOLE_Z1, TRIM, "Plant/Line", "PortFrame", rough=0.4)
    span(fx0, fx1, HOLE_Y0 - 12, HOLE_Y1 + 12, HOLE_Z0 - 8, HOLE_Z0, INK, "Plant/Line", "PortSill", rough=0.5)
    image("T_SignShipping", (HX1 - 16, LINE_Y, 214), 180, 110, 30, folder="Plant/Line")
    dark = "#16161C"
    t0, t1 = HX1 + 15, HX1 + 140
    span(t0, t1, HOLE_Y0 - 10, HOLE_Y1 + 10, HOLE_Z0 - 40, HOLE_Z0 - 30, dark, "Plant/Line", "Tunnel", collide=False)
    span(t0, t1, HOLE_Y0 - 10, HOLE_Y1 + 10, HOLE_Z1, HOLE_Z1 + 10, dark, "Plant/Line", "Tunnel", collide=False)
    for (y0, y1) in ((HOLE_Y0 - 10, HOLE_Y0), (HOLE_Y1, HOLE_Y1 + 10)):
        span(t0, t1, y0, y1, HOLE_Z0 - 40, HOLE_Z1 + 10, dark, "Plant/Line", "Tunnel", collide=False)
    span(t1, t1 + 10, HOLE_Y0 - 10, HOLE_Y1 + 10, HOLE_Z0 - 40, HOLE_Z1 + 10, dark, "Plant/Line", "Tunnel", collide=False)
    # a lamp over the stations (the hall's lamps stop at X 3400)
    mesh("SM_Lamp", (3950, 600, 1000), folder="Lamps", collide=False)
    box((3950, 600, (1000 + HZ) / 2), (3, 3, HZ - 1000), INK, "Lamps", "LampCord", shape="Cylinder", shadow=False, collide=False)
    point((3950, 600, 940), 200, (1.0, 0.84, 0.64), radius=1500, label="LineLight", scatter=0.35)


def restroom():
    F = "Restroom"
    floor_with_holes(RX0, RX1, RY0, RY1, -20, 0, "#E4ECEE", [], HOLE, grid=20, grout="#B4C2C6", rough=0.4, line=1.0)
    span(RX0 - 30, RX1 + 30, RY0, RY1 + 30, RZ, RZ + 20, "#DDE6E6", F, "RestroomCeiling", rough=0.9)
    for (x0, x1, y0, y1) in ((RX0 - 30, RX0, RY0, RY1 + 30), (RX1, RX1 + 30, RY0, RY1 + 30), (RX0, RX1, RY1, RY1 + 30)):
        span(x0, x1, y0, y1, 0, 130, "#8FBFD0", F, "RestroomTile", grid=20, grout="#6E9FB2", rough=0.35)
        span(x0, x1, y0, y1, 130, RZ, "#EEF2EC", F, "RestroomWall", rough=0.85)
    spawn("NSDoor", (RX_DOOR, HY1, 0), -90, "RestroomDoor", F,
          {"width": 110.0, "height": 222.0, "color": unreal.LinearColor(0.32, 0.55, 0.72, 1), "sign": "RESTROOM"})
    # sinks under a mirror on the west wall
    for y in (1560, 1700):
        mesh("SM_Sink", (RX0 + 21, y, 0), (0, 0, 0), folder=F)
    span(RX0, RX0 + 2.5, 1490, 1770, 118, 205, "#BFD9E3", F, "Mirror", rough=0.05)
    span(RX0, RX0 + 4, 1484, 1776, 114, 118, "#C8CCD4", F, "MirrorFrame", rough=0.3)
    image("T_SignWashHands", (RX0 + 4, 1630, 230), 0, 60, 60, glow=0.05, folder=F)
    # three stalls along the back wall: partitions off the floor, a front panel each side of a door, the doors ajar
    SW, SD, sx0 = 120, 160, RX1 - 3 * 120
    fy = RY1 - SD
    for i in range(4):
        x = sx0 + i * SW
        if i < 3:
            span(x - 2.5, x + 2.5, fy, RY1, 15, 195, "#7FA7B8", F, "StallWall", rough=0.4)
    for i in range(3):
        x0 = sx0 + i * SW
        span(x0 + 2.5, x0 + 22, fy - 2.5, fy + 2.5, 15, 195, "#7FA7B8", F, "StallFront", rough=0.4)
        span(x0 + SW - 22, x0 + SW - 2.5, fy - 2.5, fy + 2.5, 15, 195, "#7FA7B8", F, "StallFront", rough=0.4)
        # the door: hinged at the panel's west edge, swung into the stall
        hx, ang = x0 + 22, (55, 20, 75)[i]
        import math
        a = math.radians(ang)
        dw = SW - 44
        cx, cy = hx + math.cos(a) * dw / 2, fy + math.sin(a) * dw / 2
        box((cx, cy, 105), (dw, 3, 180), "#6E97AA", F, "StallDoor", rot=(0, ang, 0), rough=0.4)
        mesh("SM_Toilet", (x0 + SW / 2, RY1 - 37, 0), (0, -90, 0), folder=F)
    # (Dec 30: the camera's upstairs now, in Signal & Imaging's reject bin.) In the end stall, Gus left words on the
    # partition: a readable clue (Data/quests/promotion.json)
    gx = sx0 + 2 * SW + 2.6
    if eas.does_asset_exist(MAT_DIR + "/MI_GusGraffiti"):
        image("T_GusGraffiti", (gx, RY1 - 75, 140), 0, 96, 48, folder=F)
    spawn("NSClue", (gx + 1, RY1 - 75, 140), 0, "Clue_gus_graffiti", F,
          {"clue_id": "gus_graffiti", "title": "Marker on the end stall's wall",
           "body": "GUS WAS HERE\n\n2nd FLOOR THREW OUT A CAMERA THAT SEES 'EM AS-IS\n\nDON'T TRUST HATCH\n\n(tally marks: a lot of nights)",
           "prompt": "Read the writing on the wall", "reach": 150.0})
    mesh("SM_Lamp", (1850, 1630, RZ), (0, 0, 0), (0.8, 0.8, 0.8), folder=F, collide=False)
    # (no shadows: the stall walls would leave the stalls black, and the camera has to be findable)
    point((1850, 1630, 230), 16, (0.9, 1.0, 0.96), radius=900, shadows=False, folder=F, label="RestroomLamp", scatter=0.1)


def build():
    if not levels.new_level(MAP):
        raise RuntimeError("could not create " + MAP)

    # ------------------------------------------------------------------------------------------- shell
    for (fx0, fx1, fy1) in ((HX0 - 40, build_floors.SX0, HY1 + 40), (build_floors.SX0, build_floors.SX1, HY1 + 14),
                            (build_floors.SX1, HX1 + 40, HY1 + 40)):
        floor_with_holes(fx0, fx1, HY0 - 40, fy1, -20, 0, FLOOR, GRATES, HOLE, grid=100, grout=GROUT, rough=0.55, line=1.5, grime=0.8)
    span(HX0 - 40, HX1 + 40, HY0 - 40, HY1 + 40, HZ, HZ + 30, CEIL, "Shell", "Ceiling", rough=0.9)
    # ceiling beams
    for x in range(400, HX1, 800):
        span(x - 25, x + 25, HY0, HY1, HZ - 70, HZ, STEEL, "Shell", "Beam", rough=0.5)
    # -Y wall: high windows the moon shines through
    wins = [(x, x + 360, 820, 1260) for x in range(220, HX1 - 300, 520)]
    wall_y(HY0, HX0, HX1, wins, face=-1, label="WallBack")
    for (a, b, z0, z1) in wins:
        span(a, b, HY0 - 15, HY0 + 15, z0 - 12, z0, TRIM, "Shell", "Sill", rough=0.4)
        span((a + b) / 2 - 6, (a + b) / 2 + 6, HY0 - 4, HY0 + 4, z0, z1, STEEL, "Shell", "Mullion", rough=0.4)
    image("T_NightSky", (HX1 / 2, HY0 - 900, 1000), 90, 6000, 1600, glow=1.2, folder="Shell", label="NightSky")
    # +Y wall with the closet door
    wall_y(HY1, HX0, HX1, [(745, 855, 0, 225), (RX_DOOR - 55, RX_DOOR + 55, 0, 225),
                           (build_wings.L_DOOR[0], build_wings.L_DOOR[1], 0, build_wings.L_DOOR[2]),
                           (build_floors.DX0, build_floors.DX1, 0, build_floors.DH)] +
           [(a, b, build_floors.Z2 + 70, build_floors.Z2 + 290) for (a, b) in build_floors.L2_WINDOWS], face=1, label="WallFront")
    for (dx, col) in ((800, "#E07A3F"), (RX_DOOR, "#5A8FB0")):
        span(dx - 65, dx - 55, HY1 - 20, HY1 + 20, 0, 235, col, "Shell", "DoorFrame", rough=0.5)
        span(dx + 55, dx + 65, HY1 - 20, HY1 + 20, 0, 235, col, "Shell", "DoorFrame", rough=0.5)
        span(dx - 65, dx + 65, HY1 - 20, HY1 + 20, 225, 237, col, "Shell", "DoorFrame", rough=0.5)
    wall_x(HX0, HY0, HY1, gaps=[(build_wings.O_DOOR[0], build_wings.O_DOOR[1], 0, build_wings.O_DOOR[2])], face=-1,
           label="WallWest")
    wall_x(HX1, HY0, HY1, gaps=[(HOLE_Y0, HOLE_Y1, HOLE_Z0, HOLE_Z1)], face=1, label="WallEast")

    # floor markings: the walkway
    for y in (-230, 620):
        span(0, 2950, y - 6, y + 6, 0, 0.6, TRIM, "Floor", "Line", rough=0.5, collide=False)
    # hazard zone around the grinder
    span(2950, 3560, -1060, -440, 0, 0.5, "#F2C94C", "Floor", "Hazard", grid=40, grout=INK, line=10, rough=0.6, collide=False)

    # ------------------------------------------------------------------------------------------- machines
    pens = spawn("NSCowPens", (300, -350, 0), 0, "Pens", "Plant", {"rows": 3, "cols": 14})
    grinder = spawn("NSGrinder", (3250, -750, 0), 0, "Grinder", "Plant")
    mixer = spawn("NSMixer", (3300, 250, 0), 0, "Mixer", "Plant")
    claw = spawn("NSClaw", (300, -1500, 0), 0, "Claw", "Plant",
                 {"rail_length": 3400.0, "span": 1500.0, "rail_z": 1250.0, "claw_scale": 1.5})
    claw.set_editor_property("pens", pens)
    claw.set_editor_property("grinder", grinder)
    # rail columns
    for x in (300, 1430, 2560, 3700):
        for y in (-1500, 0):
            span(x - 22, x + 22, y - 22, y + 22, 0, 1220, STEEL, "Plant", "Column", rough=0.45)
            span(x - 28, x + 28, y - 28, y + 28, 0, 70, TRIM, "Plant", "ColumnFoot", rough=0.4)
    import math
    for i, ang in enumerate((0, 90, 180)):
        a = math.radians(ang)
        v = spawn("NSVat", (3300 + 300 * math.cos(a), 250 + 300 * math.sin(a), 0), ang + 180, "Vat%d" % i, "Plant",
                  {"phase_offset": i * 3.7, "period": 11.0})
        v.set_editor_property("mixer", mixer)
    filling_line()
    # mixer motor gantry
    span(3300 - 270, 3300 + 270, 250 - 18, 250 + 18, 420, 450, TRIM, "Plant", "MixerBeam", rough=0.4)
    box((3300, 250, 470), (90, 90, 70), STEEL, "Plant", "MixerMotor", shape="Cylinder", rough=0.35)
    for x in (3300 - 270, 3300 + 270):
        span(x - 15, x + 15, 250 - 15, 250 + 15, 0, 450, STEEL, "Plant", "MixerLeg", rough=0.45)

    # ------------------------------------------------------------------------------------------- the mess
    spawn("NSPoop", (2620, -330, 0), 20, "Mess1", "Mess", {"size": 1.0})
    spawn("NSPoop", (2780, -120, 0), 75, "Mess2", "Mess", {"size": 0.85})
    spawn("NSPoop", (2900, -420, 0), 140, "Mess3", "Mess", {"size": 1.1})
    loose = spawn("NSCow", (2750, -220, 0), 200, "LooseCow", "Mess", {"loose": True, "wander_radius": 180.0})

    # ------------------------------------------------------------------------------------------- the boss
    boss = spawn("NSSupervisor", (1100, 300, 0), 0, "MrPlimpton", "Gameplay")
    boss.set_editor_property("waypoints", [V(1100, 300, 0), V(2650, 300, 0), V(2650, 60, 0), V(1800, 60, 0)])
    # (heights come from the blueprints now: body_scale stays 1; short legs want an unhurried pace)
    boss.set_editor_property("pause_min", 3.0)
    boss.set_editor_property("pause_max", 5.0)
    boss.set_editor_property("walk_speed", 100.0)
    # the executives on their inspection tour, a step behind Plimpton
    for (label, body, off, scale) in (("ExecGrell", "ExecA", (-110, 95, 0), 1.03), ("ExecVonn", "ExecB", (-120, -95, 0), 0.94)):
        e = spawn("NSSupervisor", (1100 + off[0], 300 + off[1], 0), 0, label, "Gameplay",
                  {"body": body, "alien": body + "_Alien", "boss": False, "walk_speed": 115.0,
                   "follow_offset": V(*off), "display_name": label.replace("Exec", "Exec ")})
        e.set_editor_property("follow_leader", boss)
    # Gus, the other janitor, waiting in the closet
    gus = spawn("NSSupervisor", (920, 1690, 0), -125, "Gus", "Gameplay",
                {"body": "Gus", "alien": "", "human": True, "gus": True, "boss": False, "walk_speed": 190.0,
                 "display_name": "Gus", "pause_min": 9999.0, "pause_max": 9999.0})
    gus.set_editor_property("waypoints", [V(920, 1690, 0)])
    scene = spawn("NSScene", (0, 0, 0), 0, "OpeningScene", "Gameplay", {"stall_row": 0, "stall_col": 8})
    for k, v in (("gus", gus), ("cow", loose), ("claw", claw), ("pens", pens), ("grinder", grinder), ("boss", boss)):
        scene.set_editor_property(k, v)
    # line workers: walk a stretch of the filling line, stop and watch the cans (A the empties, B the stations)
    for (label, body, x0, x1, scale) in (("WorkerA", "WorkerA", 1900, 2800, 1.0), ("WorkerB", "WorkerB", 3520, 4150, 0.93)):
        w = spawn("NSSupervisor", (x0, LINE_Y - 110, 0), 0, label, "Gameplay",
                  {"body": body, "alien": body + "_Alien", "boss": False, "walk_speed": 105.0, "display_name": "Line worker",
                   "pause_min": 4.0, "pause_max": 8.0, "pause_face_dir": V(0, 1, 0)})
        w.set_editor_property("waypoints", [V(x0, LINE_Y - 110, 0), V(x1, LINE_Y - 110, 0)])

    # ------------------------------------------------------------------------------------------- dressing
    for x in range(600, 3700, 700):
        for y in (-650, -1250, 250):
            mesh("SM_Lamp", (x, y, 1000), folder="Lamps", collide=False)
            box((x, y, (1000 + HZ) / 2), (3, 3, HZ - 1000), INK, "Lamps", "LampCord", shape="Cylinder", shadow=False, collide=False)
            point((x, y, 940), 260, (1.0, 0.84, 0.64), radius=1900, label="LampLight", scatter=0.35, shadows=(y == -650))
    for (x, y) in ((3700, -1200), (3820, -1080), (3760, -1350), (2500, 1000), (2580, 1100)):
        mesh("SM_Barrel", (x, y, 0), (0, x % 90, 0), folder="Props")
    for (x, y, z) in ((150, 1200, 0), (150, 1200, 60), (230, 1150, 0), (4250, 1250, 0)):
        mesh("SM_Crate", (x, y, z), (0, (x + y) % 30, 0), folder="Props")
    # wall pipes
    for (z, col) in ((1050, STEEL), (1110, "#E86A92")):
        box((HX1 / 2, HY1 - 60, z), (36, 36, HX1), col, "Props", "WallPipe", shape="Cylinder", rot=(90, 0, 0), rough=0.35)
    # signs and posters
    image("T_ScreenHappy", (HX1 - 34, -250, 820), 180, 1100, 620, glow=1.6, label="BigScreen")
    span(HX1 - 30, HX1 - 22, -250 - 580, -250 + 580, 820 - 340, 820 + 340, INK, "Signs", "ScreenBezel", rough=0.3)
    image("T_SignDays", (2000, HY1 - 20, 520), -90, 500, 205, glow=0.2)
    image("T_PosterSmile", (1450, HY1 - 20, 330), -90, 160, 225, glow=0.1)
    image("T_PosterCow", (2650, HY1 - 20, 330), -90, 160, 225, glow=0.1)
    image("T_PosterCow", (HX0 + 20, -400, 330), 0, 160, 225, glow=0.1)
    image("T_SignGrinder", (2960, -750, 760), 180, 420, 148, glow=0.3)
    box((2970, -750, 1000), (3, 3, 480), INK, "Signs", "SignCord", shape="Cylinder", shadow=False, collide=False)
    image("T_SignExit", (HX0 + 20, -420, 300), 0, 120, 47, glow=2.0)   # (south of the refinery's doorway)

    # ------------------------------------------------------------------------------------------- broom closet
    CX0, CX1, CY0, CY1, CZ = 600, 1000, HY1 + 15, 1780, 270
    # the closet floor, with the Underground's grate cut into it just inside the door
    floor_with_holes(CX0, CX1, CY0, CY1, -20, 0.5, "#C8955E", [CLOSET_GRATE], HOLE, grid=22, grout="#A8763F", rough=0.6, line=1.0)
    sid, sname, ayaw = GRATE_STOPS[0]
    spawn("NSGrate", (CLOSET_GRATE[0], CLOSET_GRATE[1], 0.5), 0, "SewerGrate0", "Underground",
          {"size": 100.0, "stop_id": sid, "stop_name": sname, "arrive_yaw": ayaw})
    span(CX0 - 30, CX1 + 30, CY0, CY1 + 30, CZ, CZ + 20, "#8A7BA8", "Closet", "ClosetCeiling", rough=0.9)
    for (x0, x1, y0, y1) in ((CX0 - 30, CX0, CY0, CY1 + 30), (CX1, CX1 + 30, CY0, CY1 + 30), (CX0, CX1, CY1, CY1 + 30)):
        span(x0, x1, y0, y1, 0, 110, "#7E6BA3", "Closet", "ClosetWainscot", grid=0, rough=0.7)
        span(x0, x1, y0, y1, 110, CZ, "#B9A9D9", "Closet", "ClosetWall", rough=0.85)
    for (x0, x1, y0, y1) in ((CX0 - 3, CX0 + 3, CY0, CY1), (CX1 - 3, CX1 + 3, CY0, CY1), (CX0, CX1, CY1 - 3, CY1 + 3)):
        pass
    door = spawn("NSDoor", (800, HY1, 0), -90, "ClosetDoor", "Closet", {"width": 110.0, "height": 222.0})
    mesh("SM_Desk", (800, 1720, 0), (0, 90, 0), folder="Closet")
    spawn("NSLaptop", (800, 1712, 77), -90, "Laptop", "Closet")
    mesh("SM_Chair", (790, 1610, 0), (0, 80, 0), folder="Closet")
    mesh("SM_Shelf", (975, 1560, 0), (0, 180, 0), folder="Closet")
    mesh("SM_Radio", (972, 1520, 101), (0, 200, 0), folder="Closet", collide=False)
    mesh("SM_Bucket", (680, 1510, 0), (0, 30, 0), folder="Closet")
    mesh("SM_Crate", (650, 1720, 0), (0, 10, 0), folder="Closet")
    # the quest board: a painting over the desk that revolves into a cork board (NSQuestBoard)
    spawn("NSQuestBoard", (800, CY1, 176), -90, "QuestBoard", "Closet", {"width": 128.0, "height": 96.0})
    image("T_PosterEmployee", (CX0 + 4, 1450, 190), 0, 72, 97, glow=0.05, folder="Closet")
    # a janitor's locker: somewhere to hide when they come for you (ANSChase "plimpton")
    spawn("NSHideCloset", (CX0 + 50, 1600, 0), 0, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    spawn("NSPickup", (640, 1450, 57), 15, "Mop", "Closet", {"item": "Mop", "mesh_name": "SM_Mop"}).set_actor_rotation(unreal.Rotator(roll=10, pitch=0, yaw=15), False)
    def has_mesh(n):
        return eas.does_asset_exist("/Game/NightShift/Meshes/%s/%s" % (n, n))
    tape = {"item": "DuctTape", "count": 3}
    tape.update({"mesh_name": "SM_DuctTape", "mesh_scale": V(1.3, 1.3, 1.3)} if has_mesh("SM_DuctTape") else
                {"color": unreal.LinearColor(0.55, 0.58, 0.62, 1), "shape_scale": V(0.1, 0.1, 0.05)})
    spawn("NSPickup", (845, 1705, 80), 30, "DuctTape", "Closet", tape)
    driver = {"item": "Screwdriver"}
    driver.update({"mesh_name": "SM_Screwdriver", "mesh_scale": V(1.3, 1.3, 1.3)} if has_mesh("SM_Screwdriver") else
                  {"color": unreal.LinearColor(0.95, 0.75, 0.1, 1), "shape_scale": V(0.2, 0.04, 0.04)})
    spawn("NSPickup", (655, 1715, 64), 70, "Screwdriver", "Closet", driver)
    # a vent high on the plant wall by the closet: only the Mop-Driver reaches it
    spawn("NSVent", (470, HY1 - 16, 430), -90, "HighVent", "Crafting")
    spawn("NSPickup", (972, 1600, 101), 0, "Foil", "Closet",
          {"item": "Foil", "color": unreal.LinearColor(0.8, 0.82, 0.86, 1), "shape_scale": V(0.25, 0.06, 0.06)})
    mesh("SM_Lamp", (800, 1590, CZ), (0, 0, 0), (0.8, 0.8, 0.8), folder="Closet", collide=False)
    point((800, 1590, 215), 9, (1.0, 0.78, 0.5), radius=600, shadows=True, folder="Closet", label="ClosetLamp", scatter=0.2)
    point((800, 1680, 110), 2.5, (0.5, 0.85, 1.0), radius=260, folder="Closet", label="LaptopGlow", scatter=0.0)

    restroom()
    # more lockers round the plant (hiding places for the chase after you photograph Plimpton)
    for (x, y, yaw) in ((2252, 1490, 180), (2250, HY1 - 15 - 48, -90), (2700, HY0 + 15 + 48, 90), (-2737, 900, 0), (2560, 2437, -90)):
        spawn("NSHideCloset", (x, y, 0), yaw, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    # the chase: photograph Mr. Plimpton and his executives come for the camera (Dec 27, docs/CHASES.md)
    spawn("NSChase", (1100, 300, 0), 0, "ChasePlimpton", "Gameplay", {
        "id": "plimpton", "kind": unreal.NSChaseKind.CHASE, "chasers": ["Exec Grell", "Exec Vonn"], "run_speed": 430.0,
        "lose_secs": 7.0, "search_secs": 6.0, "start_who": "Mr. Plimpton",
        "start_line": "Was that a CAMERA? ...Gentlemen. Fetch me that janitor.",
        "start_toast": "RUN! They saw the flash.",
        "objective": "RUN! Break their line of sight, then hide in a locker",
        "shout_lines": "Custodian! Hand over that camera!|Back to WORK! ...after we have the camera.|Mr. Plimpton wants a WORD, janitor!|Stop that mop boy!",
        "done_toast": "...they've given up. Now get that photo online (laptop: Post)."})
    # the two new wings: the seed oil refinery (west) and the Natural Flavors lab (north), with their machines
    import types
    importlib_reload = __import__("importlib").reload
    importlib_reload(build_wings)
    build_wings.make(types.SimpleNamespace(**globals()))
    importlib_reload(build_floors)
    build_floors.make(types.SimpleNamespace(**globals()))
    # the navmesh: the whole floor, the closet and the restroom
    nav_bounds(HX0 - 40, HX1 + 40, HY0 - 40, RY1 + 30)

    # ------------------------------------------------------------------------------------------- lived-in detail
    import importlib
    import dress_plant
    importlib.reload(dress_plant)
    dress_plant.make(lambda name, loc, rot, scale, folder="Dressing", collide=False, label=None, shadow=True:
                     mesh(name, loc, rot, scale, folder=folder, label=label, shadow=shadow, collide=collide), image)
    dress_plant.seams(lambda x0, x1, y0, y1, z0, z1, col, folder, label, **kw: span(x0, x1, y0, y1, z0, z1, col, folder, label, collide=False, **kw))

    # ------------------------------------------------------------------------------------------- light, air, grade
    moon = actors.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 3000), unreal.Rotator(roll=0, pitch=-38, yaw=80))
    moon.set_actor_label("Moon")
    moon.set_folder_path("Lighting")
    lc = moon.light_component
    lc.set_editor_property("intensity", 5.0)
    lc.set_editor_property("light_color", unreal.Color(r=150, g=175, b=255, a=255))
    lc.set_editor_property("volumetric_scattering_intensity", 4.0)
    lc.set_editor_property("dynamic_shadow_distance_movable_light", 6000.0)

    sky = actors.spawn_actor_from_class(unreal.SkyLight, V(2000, 0, 800))
    sky.set_actor_label("Ambient")
    sky.set_folder_path("Lighting")
    sc = sky.light_component
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", unreal.load_object(None, "/Engine/MapTemplates/Sky/SunsetAmbientCubemap.SunsetAmbientCubemap"))
    sc.set_editor_property("intensity", 2.2)
    sc.set_editor_property("light_color", unreal.Color(r=190, g=185, b=235, a=255))

    point((3300, 250, 520), 30, (0.55, 1.0, 0.3), radius=1100, label="GooGlow", scatter=1.2)
    point((3250, -1050, 650), 12, (1.0, 0.25, 0.2), radius=800, label="GrinderWarn", scatter=1.0)
    point((HX1 - 300, -250, 820), 25, (1.0, 0.7, 0.8), radius=1400, label="ScreenSpill", scatter=0.3)
    spot((3250, -750, 1450), (-90, 0), 120, (1.0, 0.9, 0.75), radius=2000, outer=38, inner=22, label="GrinderSpot")
    spot((2750, -250, 1450), (-90, 0), 70, (1.0, 0.88, 0.7), radius=2000, outer=40, inner=20, label="MessSpot")

    fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0))
    fog.set_actor_label("Haze")
    fog.set_folder_path("Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.012)
    fc.set_editor_property("fog_height_falloff", 0.05)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.10, 0.10, 0.18, 1))
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.4)
    fc.set_editor_property("volumetric_fog_extinction_scale", 0.6)
    fc.set_editor_property("volumetric_fog_distance", 6000.0)

    pp = actors.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0))
    pp.set_actor_label("Grade")
    pp.set_folder_path("Lighting")
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (
        ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("auto_exposure_bias", 0.35),
        ("bloom_intensity", 0.55),
        ("bloom_threshold", 1.0),
        ("color_saturation", unreal.Vector4(1.12, 1.12, 1.12, 1)),
        ("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1)),
        ("vignette_intensity", 0.3),
        ("ambient_occlusion_intensity", 0.65),
        ("ambient_occlusion_radius", 110.0),
        ("film_toe", 0.5),
    ):
        try:
            s.set_editor_property("override_" + prop, True)
            s.set_editor_property(prop, val)
        except Exception as e:  # noqa
            unreal.log_warning("pp skip %s: %s" % (prop, e))
    if os.environ.get("NS_OUTLINE", "1") == "1" and eas.does_asset_exist(MAT_DIR + "/MI_Outline"):
        wb = unreal.WeightedBlendables()
        wb.set_editor_property("array", [unreal.WeightedBlendable(weight=1.0, object=eas.load_asset(MAT_DIR + "/MI_Outline"))])
        s.set_editor_property("weighted_blendables", wb)
    pp.set_editor_property("settings", s)

    # looking down at the laptop on the desk: the first thing to do
    start = actors.spawn_actor_from_class(unreal.PlayerStart, V(800, 1520, 100), unreal.Rotator(roll=0, pitch=-24, yaw=90))
    start.set_actor_label("Player Start")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", unreal.load_class(None, "/Script/NightShift.NSGameMode"))
    levels.save_current_level()
    unreal.log_warning("plant built: %d actors, missing meshes: %s" % (len(actors.get_all_level_actors()), sorted(set(MISSING))))


# build_bank.py imports this file for its helpers (NS_BUILD=bank); run on its own it builds the plant
if os.environ.get("NS_BUILD", "plant") == "plant":
    build()
