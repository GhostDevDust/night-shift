"""The plant's two new wings (Dec 26), built by build_plant.build() with its own helpers (passed in as `H`):

- THE SEED OIL REFINERY, through a strip curtain in the hall's west wall. Nine steps round the room, seed to bottle:
  the north row is solids (eight seed bins -> bucket elevator -> flaker -> incline -> stack cooker -> screw press),
  the west end is the solvent (hexane tanks -> extractor -> desolventizer, press cake and meal back to the cows),
  the south row is liquids (crude tank -> degum separator -> bleach tank -> filter press -> deodorizer + its vacuum
  pump -> bottler). Pipes are colour coded by what's in them: crude brown, amber, bleached grey, gold. A gold pipe
  carries the finished oil out through the wall, across the hall and into the meat pipe over the filling line.
- THE NATURAL FLAVORS LAB, through a strip curtain in the hall's north wall by the flavour doser: the spray dryer
  (and its cyclone, whose pneumatic tube goes out through the wall to the doser on the line), a copper still, benches
  with a rotary evaporator and a centrifuge, the flavour library (shelves of NATURAL ___ FLAVOR jugs), and Natural
  Flavor #9 in its alcove. The Polaroid sees what #9 really is (Data/quests/flavor9.json).

The machines are NSMachine actors (their parts and motion: Data/machines/*.json from Tools/make_machines.py); this
file only places them, builds the rooms round them and runs the pipes between them.
"""
import math

# the refinery: X -2800..0 (the hall's west wall is its east wall), Y -560..1100, 10 m high
OX0, OX1, OY0, OY1, OZ = -2800, 0, -560, 1100, 1000
O_DOOR = (90, 390, 300)              # the opening in the hall's west wall: Y from, Y to, height
# the lab: X 2450..4400, Y 1400 (the hall's north wall) .. 2500, 8 m high
LX0, LX1, LY0, LY1, LZ = 2450, 4400, 1400, 2500, 800
L_DOOR = (3080, 3240, 240)           # the opening in the hall's north wall: X from, X to, height

# where the gold oil pipe comes into the hall and where the flavour tube goes out (build_plant draws nothing there)
OIL_Y, OIL_Z = 1050, 920
TUBE_X = 3412

CRUDE_P, AMBER_P, GREY_P, BLEACHED_P, GOLD_P = "#5a3a1e", "#9a6a2a", "#8f8a6a", "#c9bf88", "#f2c14e"
HEX_P, STEAM_P, MUSTARD = "#d8403a", "#e6e6e0", "#e0b43c"
LABBLUE = "#7fb8d6"


def make(H):
    import unreal
    V = unreal.Vector

    def machine(kind, loc, yaw=0.0, label=None, folder="Machines", phase=0.0, tags=None):
        a = H.spawn("NSMachine", loc, yaw, label or kind.split("/")[1].title(), folder,
                    {"kind": kind, "phase_offset": float(phase)})
        if tags:
            a.set_editor_property("tags", tags)
        return a

    def rod(a, b, r, col, label="Rod", folder="Pipes", collide=False, rough=0.4):
        """A round bar/tube from a to b in any direction."""
        d = V(b[0] - a[0], b[1] - a[1], b[2] - a[2])
        L = d.length()
        act = H.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2), (2 * r, 2 * r, L), col, folder, label,
                    shape="Cylinder", rough=rough, collide=collide)
        act.set_actor_rotation(unreal.MathLibrary.make_rot_from_z(d), False)
        return act

    def run(pts, r, col, label, ceil, folder="Pipes", glass=None, glow_col=None):
        """An axis-aligned pipe through the points: a ball at each bend, hangers up to the ceiling on the high runs and
        a glowing sight glass on the longest vertical run (glass = its colour)."""
        best = None
        for a, b in zip(pts, pts[1:]):
            d = [b[i] - a[i] for i in range(3)]
            L = max(abs(x) for x in d)
            c = tuple((a[i] + b[i]) / 2.0 for i in range(3))
            rot = (0, 0, 0) if abs(d[2]) == L else (90, 0, 0) if abs(d[0]) == L else (90, 90, 0)
            H.box(c, (2 * r, 2 * r, L), col, folder, label, shape="Cylinder", rot=rot, rough=0.35, collide=min(a[2], b[2]) < 200)
            if abs(d[2]) == L and (best is None or L > best[0]):
                best = (L, c)
            if a[2] == b[2] and a[2] > ceil - 300:
                ax = 0 if a[0] != b[0] else 1
                lo, hi = sorted((a[ax], b[ax]))
                k = lo + 120
                while k < hi - 80:
                    h = [a[0], a[1], 0]
                    h[ax] = k
                    H.box((h[0], h[1], (a[2] + r + ceil) / 2), (3, 3, ceil - a[2] - r), H.INK, folder, "Hanger",
                          shape="Cylinder", shadow=False, collide=False)
                    k += 300
        for p in pts[1:-1]:
            H.box(p, (2 * r + 8, 2 * r + 8, 2 * r + 8), col, folder, label + "Bend", shape="Sphere", rough=0.35, collide=False)
        if glass and best and best[0] > 4 * r + 40:
            c = best[1]
            H.box(c, (2 * r + 6, 2 * r + 6, 34), "#6c7882", folder, "GlassFrame", shape="Cylinder", rough=0.3, collide=False)
            H.box(c, (2 * r + 7, 2 * r + 7, 24), glass, folder, "SightGlass", shape="Cylinder", rough=0.1, glow=0.6, collide=False)

    def placard(n, x, y, yaw, z=125, folder="Refinery/Signs"):
        """Process step n's placard (T_SignOil<n>) on a little stand, facing yaw."""
        fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        rx, ry = -fy, fx
        for s in (-1, 1):
            H.box((x + rx * 26 * s - fx * 3, y + ry * 26 * s - fy * 3, z / 2), (4, 4, z), "#3a3f46", folder, "PlacardLeg",
                  shape="Cylinder", shadow=False, collide=False)
        H.span(x - 3 - 34 * abs(rx), x + 3 + 34 * abs(rx), y - 3 - 34 * abs(ry), y + 3 + 34 * abs(ry), z - 19, z + 19, "#3a3f46",
               folder, "PlacardBack", collide=False)
        H.image("T_SignOil%d" % n, (x + fx * 3.5, y + fy * 3.5, z), yaw, 70, 35, glow=0.06, folder=folder)

    def wall(x0, x1, y0, y1, z1, low, grout, up, gaps=(), folder="Shell", grid=40):
        """A 30 cm wall box from z 0 to z1 (tiled to 240, painted above) with rectangular gaps [(a0, a1, z0, z1)]
        along its long axis."""
        along_x = (x1 - x0) >= (y1 - y0)
        a0, a1 = (x0, x1) if along_x else (y0, y1)
        pieces = [(a0, a1, 0, z1)]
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
                if gz1 < pz1:
                    nxt.append((max(pa, ga), min(pb, gb), gz1, pz1))
            pieces = nxt
        for (pa, pb, z0, zt) in pieces:
            for (b0, b1, col, kw) in ((z0, min(zt, 240), low, {"grid": grid, "grout": grout, "rough": 0.35, "grime": 1.0}),
                                      (max(z0, 240), zt, up, {"rough": 0.85, "grime": 1.0})):
                if b1 <= b0:
                    continue
                if along_x:
                    H.span(pa, pb, y0, y1, b0, b1, col, folder, "Wall", **kw)
                else:
                    H.span(x0, x1, pa, pb, b0, b1, col, folder, "Wall", **kw)

    def trim_x(x, y0, y1, col, gaps=(), folder="Shell"):
        """A trim strip at height 232..248 on a wall face at x, from y0 to y1 (skipping the door gaps)."""
        segs = [(y0, y1)]
        for (ga, gb) in gaps:
            segs = [s for (a, b) in segs for s in ((a, min(b, ga)), (max(a, gb), b)) if s[1] - s[0] > 1]
        for (a, b) in segs:
            H.span(x - 3, x + 3, a, b, 232, 248, col, folder, "Trim", rough=0.4)

    def trim_y(y, x0, x1, col, gaps=(), folder="Shell"):
        segs = [(x0, x1)]
        for (ga, gb) in gaps:
            segs = [s for (a, b) in segs for s in ((a, min(b, ga)), (max(a, gb), b)) if s[1] - s[0] > 1]
        for (a, b) in segs:
            H.span(a, b, y - 3, y + 3, 232, 248, col, folder, "Trim", rough=0.4)

    def lamp(x, y, z, ceil, cd, rgb, radius, shadows=False, folder="Lighting", scale=1.0):
        H.mesh("SM_Lamp", (x, y, z), (0, 0, 0), (scale, scale, scale), folder=folder, collide=False)
        H.box((x, y, (z + ceil) / 2), (3, 3, ceil - z), H.INK, folder, "LampCord", shape="Cylinder", shadow=False, collide=False)
        H.point((x, y, z - 60), cd, rgb, radius=radius, shadows=shadows, folder=folder, label="Lamp", scatter=0.35)

    # ============================================================================================ the refinery
    F = "Refinery"
    FLOOR_O, GROUT_O = "#BDB6A6", "#A39B89"
    LOW_O, LOW_GROUT_O, UP_O, TRIM_O = "#3E6E75", "#2F585E", "#E9DFC6", "#E8833A"
    H.floor_with_holes(OX0, -40, OY0, OY1, -20, 0, FLOOR_O, [], H.HOLE, grid=100, grout=GROUT_O, rough=0.6, line=1.5, grime=1.0)
    H.span(OX0 - 30, -15, OY0 - 30, OY1 + 30, OZ, OZ + 30, "#2E3A40", F, "Ceiling", rough=0.9)
    for x in range(-400, OX0, -700):
        H.span(x - 22, x + 22, OY0, OY1, OZ - 60, OZ, "#3E6E75", F, "Beam", rough=0.5)
    wall(OX0 - 30, -15, OY1, OY1 + 30, OZ, LOW_O, LOW_GROUT_O, UP_O, folder=F)                      # north
    wall(OX0 - 30, -15, OY0 - 30, OY0, OZ, LOW_O, LOW_GROUT_O, UP_O, folder=F)                      # south
    wall(OX0 - 30, OX0, OY0 - 30, OY1 + 30, OZ, LOW_O, LOW_GROUT_O, UP_O, folder=F)                 # west
    trim_y(OY1 - 18, OX0, -15, TRIM_O, folder=F)
    trim_y(OY0 + 18, OX0, -15, TRIM_O, folder=F)
    trim_x(OX0 + 18, OY0, OY1, TRIM_O, folder=F)
    trim_x(-18, OY0, OY1, TRIM_O, gaps=[(O_DOOR[0], O_DOOR[1])], folder=F)
    # the doorway: a strip curtain, hazard posts, a hazard threshold and the sign on the hall side
    d0, d1, dh = O_DOOR
    H.spawn("NSStripCurtain", (0, (d0 + d1) / 2, 0), 0, "RefineryCurtain", F,
            {"width": float(d1 - d0), "height": float(dh), "strip_width": 22.0,
             "color": unreal.LinearColor(0.62, 0.78, 0.82, 1)})
    for yy in (d0 - 12, d1 + 12):
        H.span(-20, 20, yy - 12, yy + 12, 0, dh + 10, "#F2C94C", F, "DoorPost", grid=24, grout=H.INK, line=8, rough=0.5)
    H.span(-20, 20, d0 - 24, d1 + 24, dh, dh + 14, "#F2C94C", F, "DoorHead", grid=24, grout=H.INK, line=8, rough=0.5)
    H.span(-40, 40, d0, d1, 0, 0.6, "#F2C94C", F, "Threshold", grid=30, grout=H.INK, line=8, rough=0.6, collide=False)
    H.image("T_SignRefinery", (21.5, (d0 + d1) / 2, dh + 75), 0, 300, 94, glow=0.12, folder=F)

    # ---- the north row: solids, east to west
    machine("oil/bins", (-500, 960, 0), 0, "SeedBins", F + "/1 Blend", phase=0.0)
    H.image("T_SignSeedBins", (-500, 916.5, 340), -90, 640, 64, glow=0.05, folder=F + "/1 Blend")
    H.image("T_SignBlend", (-500, OY1 - 16, 540), -90, 160, 100, glow=0.04, folder=F + "/1 Blend")
    placard(1, -120, 860, -90)
    machine("oil/elevator", (-980, 960, 0), 0, "BucketElevator", F + "/1 Blend", phase=1.3)
    rod((-1098, 960, 702), (-1312, 934, 452), 14, "#6c7882", "ElevatorSpout", F + "/2 Flake")
    machine("oil/flaker", (-1330, 930, 0), 0, "Flaker", F + "/2 Flake")
    placard(2, -1170, 815, -90)
    machine("oil/incline", (-1495, 930, 0), 180, "InclineConveyor", F + "/3 Cook")
    machine("oil/cooker", (-1980, 930, 0), 0, "Cooker", F + "/3 Cook", phase=2.0)
    placard(3, -1980, 790, -90)
    rod((-2104, 930, 122), (-2350, 770, 345), 13, MUSTARD, "CookerScrew", F + "/4 Press")
    machine("oil/press", (-2350, 640, 0), 90, "ScrewPress", F + "/4 Press")
    placard(4, -2215, 560, 0)
    H.image("T_SignCowFeed", (-2392, 300, 175), 0, 80, 32, glow=0.05, folder=F + "/4 Press")

    # ---- the west end: hexane
    machine("oil/extractor", (-2050, 230, 0), 90, "Extractor", F + "/5 Solvent")
    placard(5, -1840, 90, 0)
    rod((-2312, 350, 90), (-2112, 340, 470), 12, MUSTARD, "CakeScrew", F + "/5 Solvent")
    machine("oil/toaster", (-1760, 560, 0), 0, "Desolventizer", F + "/5 Solvent", phase=3.0)
    rod((-1960, 330, 470), (-1706, 560, 330), 12, MUSTARD, "MealScrew", F + "/5 Solvent")
    H.image("T_SignToaster", (-1760, 470, 150), -90, 70, 25, glow=0.05, folder=F + "/5 Solvent")
    for (x, y, z, yaw) in ((-1560, 560, 0, 0), (-1440, 600, 0, 8)):
        H.mesh("SM_Pallet", (x, y, z), (0, yaw, 0), folder=F + "/5 Solvent")
        H.mesh("SM_SackStack", (x, y, 14), (0, yaw, 0), folder=F + "/5 Solvent")
    H.image("T_SignCowFeed", (-1500, 495, 85), -90, 80, 32, glow=0.05, folder=F + "/5 Solvent")
    for x in (-2650, -2480):
        H.mesh("SM_HexaneTank", (x, -200, 0), (0, 90, 0), folder=F + "/5 Solvent", collide=True)
    H.image("T_SignHexane", (OX0 + 16, -200, 340), 0, 90, 105, glow=0.06, folder=F + "/5 Solvent")
    H.image("T_SignNoSparks", (-2300, OY0 + 16, 280), 90, 160, 48, glow=0.06, folder=F + "/5 Solvent")
    H.image("T_PosterOilSteps", (OX0 + 16, 300, 700), 0, 470, 275, glow=0.08, folder=F)

    # ---- the south row: liquids, west to east
    machine("oil/crude", (-2150, -320, 0), 180, "CrudeTank", F + "/6 Degum")
    machine("oil/degum", (-1850, -300, 0), 0, "Separator", F + "/6 Degum")
    placard(6, -1850, -140, 90)
    H.image("T_SignSoapstock", (-1975, OY0 + 16, 190), 90, 80, 32, glow=0.05, folder=F + "/6 Degum")
    machine("oil/bleach", (-1550, -320, 0), 180, "BleachTank", F + "/7 Bleach", phase=1.0)
    machine("oil/filterpress", (-1230, -300, 0), 0, "FilterPress", F + "/7 Bleach")
    placard(7, -1400, -150, 90)
    machine("oil/deodorizer", (-760, -330, 0), 180, "Deodorizer", F + "/8 Deodorize")
    machine("oil/vacpump", (-460, -420, 0), 180, "VacuumPump", F + "/8 Deodorize")
    placard(8, -900, -150, 90)
    H.mesh("SM_Barrel", (-650, -495, 0), (0, 20, 0), folder=F + "/8 Deodorize", collide=True)
    H.image("T_SignVitaminE", (-650, OY0 + 16, 190), 90, 80, 32, glow=0.05, folder=F + "/8 Deodorize")
    machine("oil/bottler", (-560, -100, 0), 0, "Bottler", F + "/9 Bottle")
    placard(9, -230, -10, 90)
    for (x, y, yaw) in ((-140, -300, 3), (-150, -440, -4), (-300, -490, 88)):
        H.mesh("SM_CaseStack", (x, y, 0), (0, yaw, 0), folder=F + "/9 Bottle", collide=True)
    H.image("T_PosterHeartSmart", (-16, -150, 230), 180, 96, 135, glow=0.08, folder=F)
    H.image("T_PosterCanola", (-16, 680, 230), 180, 96, 135, glow=0.08, folder=F)

    # ---- pipes (what's in them, by colour) and steam
    run([(-2292, 480, 50), (-2262, 480, 50), (-2262, 480, 720), (-2262, -320, 720), (-2110, -320, 720), (-2110, -320, 335)],
        9, CRUDE_P, "CrudePipe", OZ, glass="#3b2614")
    run([(-1950, 300, 470), (-1950, 300, 770), (-1950, -330, 770), (-2075, -330, 770), (-2075, -330, 335)],
        9, AMBER_P, "MisellaPipe", OZ, glass="#9a6a2a")
    run([(-2190, -320, 330), (-2190, -320, 480), (-1850, -320, 480), (-1850, -300, 480), (-1850, -300, 238)],
        8, CRUDE_P, "CrudeToSeparator", OZ, glass="#3b2614")
    run([(-1758, -300, 137), (-1720, -300, 137), (-1720, -300, 500), (-1550, -300, 500), (-1550, -300, 360)],
        8, AMBER_P, "DegummedPipe", OZ, glass="#9a6a2a")
    run([(-1515, -335, 360), (-1515, -335, 540), (-1050, -335, 540), (-1050, -300, 540), (-1050, -300, 225)],
        8, GREY_P, "BleachToFilter", OZ, glass="#8f8a6a")
    run([(-1020, -300, 225), (-1020, -300, 620), (-1020, -205, 620), (-760, -205, 620), (-760, -240, 620)],
        8, BLEACHED_P, "FilteredPipe", OZ, glass="#d6cc94")
    run([(-760, -243, 300), (-760, -200, 300), (-760, -200, 455), (-655, -200, 455), (-655, -100, 455), (-655, -100, 378)],
        8, GOLD_P, "GoldToFiller", OZ, glass="#f2c14e")
    run([(-655, -200, 455), (-655, -200, OIL_Z), (-655, OIL_Y, OIL_Z), (-16, OIL_Y, OIL_Z)], 9, GOLD_P, "GoldToHall", OZ)
    for x in (-2650, -2480):
        run([(x, -160, 190), (x, -160, 820), (x, 180, 820)] + ([(-2112, 180, 820), (-2112, 180, 480)] if x == -2650 else []),
            7, HEX_P, "HexanePipe", OZ)
    # steam: a header along each long wall, drops to the cooker, the desolventizer and the deodorizer
    run([(OX0 + 15, 1060, 880), (-600, 1060, 880)], 8, STEAM_P, "SteamHeader", OZ)
    run([(-1940, 1060, 880), (-1940, 990, 880), (-1940, 990, 372)], 6, STEAM_P, "SteamToCooker", OZ)
    run([(-1735, 1060, 880), (-1735, 610, 880), (-1735, 610, 290)], 6, STEAM_P, "SteamToToaster", OZ)
    run([(OX0 + 15, -540, 880), (-620, -540, 880), (-620, -400, 880), (-620, -400, 380), (-620, -340, 380)], 8, STEAM_P,
        "SteamToDeodorizer", OZ)
    for (x, y) in ((-1400, 1060), (-1200, -540)):
        machine("oil/leak", (x, y, 868), 0, "SteamLeak", F + "/Steam", phase=x * 0.003)
    H.image("T_SignSteam", (-2300, OY1 - 16, 820), -90, 90, 30, glow=0.05, folder=F + "/Steam")
    H.image("T_SignSteam", (-1500, OY0 + 16, 820), 90, 90, 30, glow=0.05, folder=F + "/Steam")

    # ---- the man who runs it
    sal = H.spawn("NSSupervisor", (-420, 300, 0), 180, "OilWorker", "Gameplay",
                  {"body": "OilWorker", "alien": "OilWorker_Alien", "boss": False, "walk_speed": 95.0,
                   "display_name": "Refinery operator", "pause_min": 4.0, "pause_max": 9.0})
    sal.set_editor_property("waypoints", [V(-420, 300, 0), V(-1250, 700, 0), V(-2050, 640, 0), V(-1700, 30, 0),
                                           V(-1050, -120, 0), V(-600, 60, 0)])

    # ---- light: hanging lamps, warm; two of them cast shadows
    for x in (-450, -1150, -1850, -2500):
        for y in (-260, 360, 880):
            lamp(x, y, OZ - 210, OZ, 200, (1.0, 0.82, 0.6), 1500, shadows=(y == 360 and x in (-1150, -1850)), folder=F + "/Lamps")
    H.point((-2050, 230, 420), 14, (1.0, 0.55, 0.3), radius=600, folder=F, label="ExtractorGlow", scatter=0.6)
    H.point((-760, -230, 160), 10, (1.0, 0.8, 0.35), radius=500, folder=F, label="DeodorizerGlow", scatter=0.4)
    H.nav_bounds(OX0, 0, OY0, OY1, label="NavRefinery")

    # ---- the gold pipe's run across the hall, into the meat pipe over the filling line
    # (it comes down beside the meat pipe's drop to the meat filler, MEAT_X 3930, and tees into its side)
    run([(16, OIL_Y, OIL_Z), (3990, OIL_Y, OIL_Z), (3990, 780, OIL_Z), (3990, 780, 620), (3942, 780, 620)], 9, GOLD_P,
        "OilToLine", H.HZ, folder="Plant/Pipes", glass="#f2c14e")
    H.image("T_SignOilToLine", (21.5, OIL_Y, OIL_Z - 70), 0, 70, 25, glow=0.08, folder="Plant/Pipes")
    H.image("T_SignOilToLine", (3990, 768, 700), -90, 56, 20, glow=0.08, folder="Plant/Pipes")

    # ============================================================================================ the lab
    F = "FlavorLab"
    FLOOR_L, GROUT_L = "#D5E3E6", "#B5C8CC"
    LOW_L, LOW_GROUT_L, UP_L, TRIM_L = "#EEF3F2", "#C8D2D2", "#F6F7F2", LABBLUE
    H.floor_with_holes(LX0, LX1, LY0 + 15, LY1, -20, 0.5, FLOOR_L, [], H.HOLE, grid=50, grout=GROUT_L, rough=0.35, line=1.0)
    H.span(LX0 - 30, LX1 + 30, LY0, LY1 + 30, LZ, LZ + 20, "#E4ECEE", F, "Ceiling", rough=0.9)
    wall(LX0 - 30, LX1 + 30, LY1, LY1 + 30, LZ, LOW_L, LOW_GROUT_L, UP_L, folder=F, grid=20)                    # north
    wall(LX0 - 30, LX0, LY0 + 15, LY1 + 30, LZ, LOW_L, LOW_GROUT_L, UP_L, folder=F, grid=20)                   # west
    wall(LX1, LX1 + 30, LY0 - 15, LY1 + 30, LZ, LOW_L, LOW_GROUT_L, UP_L, folder=F, grid=20)                   # east
    # the hall's north wall, lab side: white tile over it (round the door)
    g0, g1, gh = L_DOOR
    for (a, b, z0, z1) in ((LX0, g0, 0, LZ), (g1, LX1, 0, LZ), (g0, g1, gh, LZ)):
        for (b0, b1, col, kw) in ((z0, min(z1, 240), LOW_L, {"grid": 20, "grout": LOW_GROUT_L, "rough": 0.35}),
                                  (max(z0, 240), z1, UP_L, {"rough": 0.85})):
            if b1 > b0:
                H.span(a, b, LY0 + 15, LY0 + 18, b0, b1, col, F, "LabSkin", **kw)
    trim_y(LY0 + 21, LX0, LX1, TRIM_L, gaps=[(g0, g1)], folder=F)
    trim_y(LY1 - 3, LX0, LX1, TRIM_L, folder=F)
    trim_x(LX0 + 3, LY0 + 15, LY1, TRIM_L, folder=F)
    trim_x(LX1 - 3, LY0 + 15, LY1, TRIM_L, folder=F)
    H.spawn("NSStripCurtain", ((g0 + g1) / 2, LY0, 0), 90, "LabCurtain", F,
            {"width": float(g1 - g0), "height": float(gh), "strip_width": 20.0,
             "color": unreal.LinearColor(0.7, 0.84, 0.9, 1)})
    for xx in (g0 - 10, g1 + 10):
        H.span(xx - 10, xx + 10, LY0 - 22, LY0 + 22, 0, gh + 10, LABBLUE, F, "DoorPost", rough=0.4)
    H.span(g0 - 20, g1 + 20, LY0 - 22, LY0 + 22, gh, gh + 12, LABBLUE, F, "DoorHead", rough=0.4)
    H.image("T_SignFlavorLab", ((g0 + g1) / 2, LY0 - 23.5, gh + 52), -90, 200, 62, glow=0.12, folder=F)

    # the spray dryer and its cyclone; the pneumatic tube out to the line's flavour doser
    machine("lab/dryer", (3700, 1980, 0), 0, "SprayDryer", F)
    H.image("T_SignSprayDryer", (3880, 1745, 150), -90, 70, 25, glow=0.05, folder=F)
    run([(3920, 1980, 700), (3920, 1980, LZ)], 20, "#ff9f43", "HotAirDuct", LZ, folder=F)
    machine("lab/cyclone", (3400, 1720, 0), 0, "Cyclone", F, phase=1.0)
    run([(3510, 1980, 380), (3510, 1980, 450), (3510, 1720, 450), (3492, 1720, 450)], 15, "#f4f4ee", "DryerExhaust", LZ, folder=F)
    run([(TUBE_X, 1720, 196), (TUBE_X, 1650, 196), (TUBE_X, 1650, 600), (TUBE_X, 1300, 600), (3650, 1300, 600),
         (3650, 780, 600), (3650, 780, 446)], 7, LABBLUE, "FlavorTube", H.HZ, folder=F)
    machine("lab/tubeend", (3650, 780, 440), 0, "TubeEnd", F)
    H.image("T_SignToDoser", (3530, LY0 - 16, 520), -90, 70, 25, glow=0.08, folder=F)
    # the still, the benches, the hood, the shelves
    machine("lab/still", (2780, 2210, 0), 0, "Still", F)
    H.image("T_SignStill", (2640, 2000, 150), -90, 70, 25, glow=0.05, folder=F)
    for (x, y, yaw) in ((3050, 1880, 0), (3050, 2250, 180)):
        H.mesh("SM_LabBench", (x, y, 0), (0, yaw, 0), folder=F, collide=True)
    machine("lab/rotovap", (2960, 1870, 92.5), 0, "Rotovap", F)
    machine("lab/centrifuge", (3150, 1870, 92.5), 0, "Centrifuge", F, phase=2.5)
    for (m, x, y) in (("SM_Beaker", 3030, 1862), ("SM_Beaker", 3060, 1890), ("SM_Flask", 3220, 1895), ("SM_Beaker", 2900, 2250),
                      ("SM_Flask", 2960, 2240), ("SM_Beaker", 3130, 2262), ("SM_Flask", 3180, 2235)):
        H.mesh(m, (x, y, 92.5), (0, (x * 7) % 360, 0), folder=F, collide=False)
    H.mesh("SM_LabHood", (3560, 2448, 0), (0, 0, 0), folder=F, collide=True)
    H.mesh("SM_Beaker", (3540, 2440, 94.5), (0, 0, 0), folder=F, collide=False)
    labels = iter(range(1, 9))
    for y in (1690, 1930):
        H.mesh("SM_FlavorShelf", (LX0 + 30, y, 0), (0, 90, 0), folder=F, collide=True)
        for (dy, z) in ((-50, 36), (50, 36), (-50, 94), (50, 94)):
            H.image("T_FlavorLabel%d" % next(labels), (LX0 + 59, y + dy, z), 0, 40, 15, glow=0.05, folder=F + "/Labels")
    # Natural Flavor #9, in its alcove behind a yellow rail
    machine("lab/flavor9", (4150, 2250, 0), 0, "NaturalFlavor9", F + "/Flavor9", tags=["photo:flavor9"])
    for (x0, x1, y0, y1) in ((3960, 4340, 2040, 2046), (3960, 3966, 2046, 2480), (4334, 4340, 2046, 2480)):
        H.span(x0, x1, y0, y1, 95, 101, "#ffc935", F + "/Flavor9", "Rail", rough=0.4, collide=False)
    for (x, y) in ((3963, 2043), (4337, 2043), (3963, 2260), (4337, 2260), (3963, 2477), (4337, 2477), (4150, 2043)):
        H.box((x, y, 50), (6, 6, 100), "#ffc935", F + "/Flavor9", "RailPost", shape="Cylinder", rough=0.4)
    H.span(3950, 4350, 2030, 2490, 0, 1.0, "#ffc935", F + "/Flavor9", "Hazard", grid=30, grout=H.INK, line=8, rough=0.6,
           collide=False)
    H.span(3972, 4328, 2052, 2478, 0, 1.4, "#D5E3E6", F + "/Flavor9", "AlcoveFloor", grid=50, grout="#B5C8CC", line=1.0,
           rough=0.35, collide=False)
    H.image("T_SignFlavor9", (4330, LY1 - 16, 330), -90, 112, 80, glow=0.1, folder=F + "/Flavor9")
    H.image("T_PosterTaste", (LX1 - 16, 1820, 230), 180, 96, 135, glow=0.08, folder=F)
    H.image("T_PosterNatural", (2720, LY0 + 19.5, 230), 90, 96, 135, glow=0.08, folder=F)
    H.image("T_PosterMolecule", (3900, LY0 + 19.5, 250), 90, 135, 96, glow=0.08, folder=F)
    for (x, y, yaw) in ((4320, 1530, 10), (4250, 1585, 40), (4330, 1640, 75), (4255, 1520, 0)):
        H.mesh("SM_PlasticDrum", (x, y, 0), (0, yaw, 0), folder=F, collide=True)
    # the two techs (Data/quests/flavor9.json overhears them): Doreen sticks with Dr. Feld
    feld = H.spawn("NSSupervisor", (3000, 1780, 0), 90, "LabTechA", "Gameplay",
                   {"body": "LabTechA", "alien": "LabTechA_Alien", "boss": False, "walk_speed": 92.0,
                    "display_name": "Dr. Feld", "pause_min": 5.0, "pause_max": 9.0})
    feld.set_editor_property("waypoints", [V(3000, 1780, 0), V(2780, 2040, 0), V(3560, 1760, 0), V(3900, 1950, 0),
                                            V(3300, 2080, 0)])
    doreen = H.spawn("NSSupervisor", (2930, 1720, 0), 90, "LabTechB", "Gameplay",
                     {"body": "LabTechB", "alien": "LabTechB_Alien", "boss": False, "walk_speed": 110.0,
                      "display_name": "Doreen", "follow_offset": V(-40, 95, 0)})
    doreen.set_editor_property("follow_leader", feld)
    # light: cool and bright, panels in the ceiling
    for x in (2800, 3350, 3900):
        for y in (1750, 2200):
            H.span(x - 70, x + 70, y - 20, y + 20, LZ - 4, LZ, "#FFFFFF", F + "/Lights", "Panel", glow=2.5, rough=0.5,
                   collide=False)
        H.point((x, 1975, LZ - 60), 110, (0.86, 0.95, 1.0), radius=1300, folder=F + "/Lights", label="LabLight", scatter=0.2)
    H.point((4150, 2100, 420), 10, (0.78, 0.56, 0.9), radius=700, folder=F + "/Lights", label="Flavor9Light", scatter=0.4)
    # under the spray dryer's cone (the ceiling lights can't reach it): the sack, the scale and the valve
    H.point((3700, 1820, 130), 26, (1.0, 0.95, 0.86), radius=520, folder=F + "/Lights", label="DryerUnderLight", scatter=0.1)
    H.nav_bounds(LX0, LX1, LY0 - 40, LY1, label="NavLab")
