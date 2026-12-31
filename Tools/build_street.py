"""Builds /Game/NightShift/Maps/Lvl_Street: Main Street at 3 AM, night three (The Tail). Run with Tools/street.ps1.

The job (docs/STREET.md, Data/jobs/tail.json): come up out of the sewer, tail Chet Sterling (Channel 6's anchor) from
the station past the newsstand and the shops to the lot behind the diner, and get tomorrow's "meteor strike" on film.

Layout (cm, X east, Y north; Main Street runs along X, Elm Street crosses it at X 4400-5400):

    Y 5200          +-------------------- the lot (CLOSED SET): crater, meteor, film lights, van --+
    Y 3000  ........+------------------------------+-alley-+--------------------------------------+
            Hotel | CHANNEL 6 | Suds-o-mat |  Elm  | Diner |   |  office ...
    Y 1000  ------ north sidewalk --(phone)-+  St  +-(kiosk)---+------ (lamps along both curbs) ----
    Y    0  ======================= MAIN STREET (parked cars both sides) =========================
    Y -1000 ------ south sidewalk (manhole) (bus stop) ----- (phone) ---- (pawn: TVs) ---------------
            Apartments | For Lease | Last Call |     | Pawn & TV | Bakery | Warehouse
           X -1300                          4000  5800                                         9900

The sewer is under the south sidewalk at the west end (floor at z -900): the Underground's grate, the ladder up to the
manhole at X 300. A second manhole in the alley comes down into the same sewer (it opens once you have the evidence).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["NS_BUILD"] = "street"
import importlib
import unreal
import build_plant as bp
importlib.reload(bp)

V = unreal.Vector
span, box, mesh, spawn, point, spot = bp.span, bp.box, bp.mesh, bp.spawn, bp.point, bp.spot
MAP = "/Game/NightShift/Maps/Lvl_Street"
rng = random.Random(6)

# ------------------------------------------------------------------------------------------- the plan
X0, X1 = -1300, 9900          # the street's ends (buildings across both)
ROAD = 500                    # Main Street: Y -500..500
WALK = 1000                   # sidewalks to Y +-1000 (the building fronts)
EX0, EX1 = 4400, 5400         # Elm Street's road
EW0, EW1 = 4000, 5800         # ...and its sidewalks
EY = 2600                     # Elm's ends (buildings across)
AX0, AX1 = 7100, 7600         # the alley
LX0, LX1, LY0, LY1 = 6200, 9200, 3000, 5200   # the lot
PUSH = 1400                   # (Dec 31) the end buildings stand this far past the gates across the street's ends
SW = 4.0                      # sidewalk top (people walk at z 0; a real 15 cm curb would float or bury them)

# the sewer
SX0, SX1, SY0, SY1, SZ, SZT = -600, 1100, -1000, -400, -900, -570
GRATES = [(-150, -500)]
LADDER = (300, -425)          # on the sewer's north wall
MANHOLE = (300, -720)         # up on the south sidewalk
ALLEY_HOLE = (7350, 2200)

ASPHALT, ASPHALT_L = "#2A2D35", "#353944"
CONCRETE, CONCRETE_L, CURB = "#86837F", "#6E6B67", "#A39E96"
LINE_Y, LINE_W = "#E2BE45", "#E6E3DA"
GLASS = "#1A2130"
INK = "#2B2B35"
SODIUM = (1.0, 0.72, 0.42)


_GLOW = {}


def has_tex(tex):
    return bp.eas.does_asset_exist(bp.MAT_DIR + "/MI_" + tex[2:])


def img(tex, center, yaw, w, h, glow=0.0, folder="Signs", label=None):
    if not has_tex(tex):
        bp.MISSING.append(tex)
        return None
    # one glow per texture: build_plant.image() keeps one MI_<tex>_Glow, and a second value would delete the first
    glow = _GLOW.setdefault(tex, glow)
    return bp.image(tex, center, yaw, w, h, glow=glow, folder=folder, label=label)


def cyl(c, d, h, col, folder="Props", label="Cyl", rot=(0, 0, 0), **kw):
    return box(c, (d, d, h), col, folder, label, shape="Cylinder", rot=rot, **kw)


# ------------------------------------------------------------------------------------------- facades
def front(side):
    """North side (+1): the building fronts are at y = 1000 and face -Y (yaw -90). South (-1): y = -1000, face +Y."""
    return side * WALK, (-90 if side > 0 else 90)


def windows(x0, x1, side, z0, z1, floors, lit=0.35, size=(110, 210), step=270, wall_y=None, glow=0.7):
    """Upper-floor windows on a street front: dark glass, some lit (curtains, a TV, a cat)."""
    yf, yaw = front(side)
    yf = wall_y if wall_y is not None else yf
    out = -side       # toward the street
    n = max(1, int((x1 - x0 - 80) // step))
    pad = (x1 - x0 - n * step) / 2 + step / 2
    fh = (z1 - z0) / floors
    for f in range(floors):
        zc = z0 + fh * (f + 0.5)
        for i in range(n):
            xc = x0 + pad + i * step
            span(xc - size[0] / 2 - 8, xc + size[0] / 2 + 8, yf + out * 2, yf + out * 10, zc - size[1] / 2 - 14, zc - size[1] / 2 - 4, CURB,
                 "Facades", "Sill", rough=0.8)
            if rng.random() < lit and has_tex("T_WindowLit1"):
                img("T_WindowLit%d" % rng.randint(1, 4), (xc, yf + out * 3, zc), yaw, size[0], size[1], glow=glow, folder="Facades", label="WindowLit")
            else:
                span(xc - size[0] / 2, xc + size[0] / 2, yf + out * 1, yf + out * 4, zc - size[1] / 2, zc + size[1] / 2, GLASS, "Facades", "Window",
                     rough=0.15, collide=False)


def side_windows(x, y0, y1, face, z0, z1, floors, lit=0.25, step=280):
    """Windows on a wall in the YZ plane at x, facing +X (face 1) or -X (-1)."""
    n = max(1, int((y1 - y0 - 80) // step))
    pad = (y1 - y0 - n * step) / 2 + step / 2
    fh = (z1 - z0) / floors
    yaw = 0 if face > 0 else 180
    for f in range(floors):
        zc = z0 + fh * (f + 0.5)
        for i in range(n):
            yc = y0 + pad + i * step
            if rng.random() < lit and has_tex("T_WindowLit1"):
                img("T_WindowLit%d" % rng.randint(1, 4), (x + face * 3, yc, zc), yaw, 90, 180, glow=0.6, folder="Facades", label="WindowLit")
            else:
                span(x + face * 1, x + face * 4, yc - 55, yc + 55, zc - 80, zc + 80, GLASS, "Facades", "Window", rough=0.15, collide=False)


def block(x0, x1, y0, y1, h, col, label, **kw):
    span(x0, x1, y0, y1, 0, h, col, "Buildings", label, rough=0.85, **kw)
    # a cornice round the top
    span(x0 - 12, x1 + 12, y0 - 12, y1 + 12, h - 30, h, CURB, "Buildings", label + "Cornice", rough=0.8, shadow=False)


def awning(x0, x1, side, z, depth, col_a, col_b, label="Awning"):
    """A striped shop awning sloping out over the sidewalk."""
    yf, _ = front(side)
    out = -side
    n = max(2, int((x1 - x0) // 45))
    w = (x1 - x0) / n
    for i in range(n):
        box((x0 + w * (i + 0.5), yf + out * depth / 2, z), (w + 0.5, depth, 6), col_a if i % 2 == 0 else col_b, "Shops", label,
            rot=(0, 0, side * 14), rough=0.7, collide=False)
    span(x0, x1, yf + out * (depth - 4), yf + out * (depth + 2), z - 34, z - 6, col_a, "Shops", label + "Valance", rough=0.7, collide=False)


def shopfront(x0, x1, side, glass=GLASS, door=None, glow_img=None, glow=0.6, light=None, h=300):
    """Ground floor: a window (a lit picture, or dark glass) and a door. door = (xa, xb)."""
    yf, yaw = front(side)
    out = -side
    if glow_img:
        img(glow_img, ((x0 + x1) / 2, yf + out * 3, 40 + (h - 40) / 2), yaw, x1 - x0, h - 40, glow=glow, folder="Shops", label=glow_img)
    else:
        span(x0, x1, yf + out * 1, yf + out * 4, 40, h, glass, "Shops", "ShopGlass", rough=0.12, collide=False)
    span(x0 - 10, x1 + 10, yf + out * 1, yf + out * 12, 0, 40, INK, "Shops", "ShopBase", rough=0.6)
    span(x0 - 10, x1 + 10, yf + out * 1, yf + out * 12, h, h + 18, INK, "Shops", "ShopHead", rough=0.6)
    if door:
        span(door[0], door[1], yf + out * 1, yf + out * 6, 0, 240, "#3A2A22", "Shops", "Door", rough=0.5)
        box(((door[0] + door[1]) / 2 + 30, yf + out * 8, 110), (6, 6, 6), "#C9A24A", "Shops", "Handle", shape="Sphere", rough=0.3)
    if light:
        # what the window spills onto the sidewalk
        point(((x0 + x1) / 2, yf + out * 160, 200), light[0], light[1], radius=light[2] if len(light) > 2 else 650, folder="Shops",
              label="ShopSpill", scatter=0.3)


def gate(a0, a1, at, along_x, label="Gate"):
    """(Dec 31, Dustin: "the streets run right into buildings... maybe just gates across the streets") A tall iron gate
    across a street end: stone posts, rails, thick bars (thick so they don't shimmer at a distance), and an invisible
    wall so nobody walks through. along_x: the gate runs along X (across Elm) else along Y (across Main)."""
    def piece(u0, u1, v0, v1, z0, z1, col, lab, **kw):
        if along_x:
            span(u0, u1, v0, v1, z0, z1, col, "Gates", lab, **kw)
        else:
            span(v0, v1, u0, u1, z0, z1, col, "Gates", lab, **kw)
    iron, stone = "#1F2228", "#6E6B67"
    n = max(1, int((a1 - a0) // 400))
    for i in range(n + 1):
        u = a0 + (a1 - a0) * i / n
        piece(u - 22, u + 22, at - 22, at + 22, 0, 330, stone, label + "Post", rough=0.85)
        piece(u - 28, u + 28, at - 28, at + 28, 330, 350, stone, label + "Cap", rough=0.8)
    for z0, z1 in ((20, 32), (150, 160), (282, 294)):
        piece(a0, a1, at - 4, at + 4, z0, z1, iron, label + "Rail", rough=0.45, collide=False)
    u = a0 + 20
    while u < a1 - 20:
        piece(u - 3, u + 3, at - 3, at + 3, 10, 310, iron, label + "Bar", rough=0.45, collide=False, shadow=False)
        u += 28
    blk = box(((a0 + a1) / 2, at, 300) if along_x else (at, (a0 + a1) / 2, 300),
              ((a1 - a0), 30, 600) if along_x else (30, (a1 - a0), 600), "#000000", "Gates", label + "Blocker", shadow=False)
    blk.set_actor_hidden_in_game(True)


def ends():
    """The street's ends and Elm's: an iron gate where the block ends, the road running on past it into the dark, and
    tall dark buildings further off (Dec 31: they used to stand right across the road)."""
    for (x, face) in ((X0, 1), (X1, -1)):
        gate(-WALK, WALK, x, False, "MainGate")
        far = x - face * PUSH
        span(far - face * 600, far, -WALK - 600, WALK + 600, 0, 2200, "#3E4452", "Buildings", "EndBuilding", rough=0.9)
        side_windows(far, -WALK, WALK, face, 450, 2100, 5, lit=0.3)
        span(far, far + face * 12, -WALK, WALK, 0, 320, INK, "Buildings", "EndBase", rough=0.6)
        # dark buildings either side of the stretch past the gate
        for side in (1, -1):
            span(min(far, x), max(far, x), side * WALK, side * (WALK + 600), 0, 1800, "#363B47", "Buildings", "EndFlank", rough=0.9)
        point(((x + far) / 2, 0, 600), 8, SODIUM, radius=1100, folder="Buildings", label="PastTheGate", scatter=0.2)
    for (y, face) in ((EY, -1), (-EY, 1)):
        gate(EW0, EW1, y, True, "ElmGate")
        far = y - face * PUSH
        span(EW0 - 600, EW1 + 600, far, far - face * 600, 0, 2000, "#454B5C", "Buildings", "ElmEnd", rough=0.9)
        for side_x in ((EW0 - 600, EW0), (EW1, EW1 + 600)):
            span(side_x[0], side_x[1], min(far, y), max(far, y), 0, 1600, "#363B47", "Buildings", "ElmFlank", rough=0.9)
        n = 5
        for i in range(n):
            for f in range(4):
                xc = EW0 + 300 + i * 300
                zc = 600 + f * 330
                if rng.random() < 0.3:
                    img("T_WindowLit%d" % rng.randint(1, 4), (xc, far + face * 3, zc), 90 if face > 0 else -90, 90, 180, glow=0.6, folder="Facades")
                else:
                    span(xc - 55, xc + 55, far + face * 1, far + face * 4, zc - 80, zc + 80, GLASS, "Facades", "Window", rough=0.15, collide=False)
        point((4900, (y + far) / 2, 600), 8, SODIUM, radius=1100, folder="Buildings", label="PastTheGate", scatter=0.2)


def streetlamp(x, side):
    """A cobra-head on the curb, its head over the road, a sodium pool under it."""
    yp = side * (ROAD + 60)
    yaw = -90 if side > 0 else 90           # the arm reaches out over the road
    m = mesh("SM_StreetLamp", (x, yp, SW), (0, yaw, 0), folder="Street")
    if m is None:
        cyl((x, yp, 300), 18, 600, "#3A4A48", "Street", "LampPole", rough=0.5)
        span(x - 25, x + 25, yp - side * 170, yp - side * 100, 575, 595, "#3A4A48", "Street", "LampHead", rough=0.5)
    lx, ly = x, yp - side * 170
    spot((lx, ly, 570), (-90, 0), float(os.environ.get("NS_LAMP_CD", "260")), SODIUM, radius=1700, outer=68, inner=30, shadows=False,
         folder="Street", label="StreetLight", scatter=0.55)


def car(name, x, side, yaw=None):
    """Parked along the curb, facing the way the traffic goes on that side."""
    y = side * (ROAD - 105)
    yaw = (180 if side > 0 else 0) if yaw is None else yaw
    if mesh(name, (x, y, 0), (0, yaw + rng.uniform(-2, 2), 0), folder="Cars") is None:
        span(x - 220, x + 220, y - 92, y + 92, 20, 110, "#4A8C8C", "Cars", "CarBox", rough=0.4)
        span(x - 120, x + 90, y - 85, y + 85, 110, 150, GLASS, "Cars", "CarTop", rough=0.2)


def build():
    if not bp.levels.new_level(MAP):
        raise RuntimeError("could not create " + MAP)

    # =========================================================================================== the ground
    # Main Street and Elm: asphalt, a dashed centre line, crosswalks at the corner
    span(X0 - PUSH - 600, X1 + PUSH + 600, -ROAD, ROAD, -30, 0, ASPHALT, "Street", "Road", rough=0.32)
    span(EX0, EX1, ROAD, EY + PUSH, -30, 0, ASPHALT, "Street", "ElmRoad", rough=0.32)
    span(EX0, EX1, -EY - PUSH, -ROAD, -30, 0, ASPHALT, "Street", "ElmRoad", rough=0.32)
    for x in range(X0 + 200, X1, 600):
        if EW0 - 200 < x < EW1 + 200:
            continue
        span(x, x + 300, -7, 7, 0, 0.6, LINE_Y, "Street", "CentreLine", rough=0.6, collide=False, shadow=False)
    for y in list(range(-EY + 300, -ROAD - 400, 600)) + list(range(ROAD + 400, EY - 300, 600)):
        span(EX0 + (EX1 - EX0) / 2 - 7, EX0 + (EX1 - EX0) / 2 + 7, y, y + 300, 0, 0.6, LINE_Y, "Street", "ElmLine", rough=0.6, collide=False, shadow=False)
    # crosswalks: across Elm on both sides of Main, and across Main on both sides of Elm
    for yc in (760, -760):
        for i in range(8):
            x = EX0 + 40 + i * 120
            span(x, x + 70, yc - 200, yc + 200, 0, 0.7, LINE_W, "Street", "Crosswalk", rough=0.6, collide=False, shadow=False)
    for xc in (EW0 + 200, EW1 - 200):
        for i in range(8):
            y = -ROAD + 40 + i * 122
            span(xc - 170, xc + 170, y, y + 70, 0, 0.7, LINE_W, "Street", "Crosswalk", rough=0.6, collide=False, shadow=False)
    # sidewalks: slabs with joints, a curb along the road, a gutter
    for side in (1, -1):
        y0, y1 = sorted((side * ROAD, side * WALK))
        for (a, b) in ((X0 - PUSH - 600, EW0), (EW1, X1 + PUSH + 600)):
            if side < 0 and a < SX1 + 50 and b > SX0:
                # (over the sewer the sidewalk's solid too: the sewer is far below)
                pass
            span(a, b, y0, y1, -30, SW, CONCRETE, "Street", "Sidewalk", rough=0.8, grid=150, grout=CONCRETE_L, line=1.5)
            cy = side * (ROAD + 12)
            span(a, b, cy - 12, cy + 12, 0, SW + 2, CURB, "Street", "Curb", rough=0.7)
        # the corner: Elm's sidewalks
    for (a, b) in ((EW0, EX0), (EX1, EW1)):
        for (y0, y1) in ((ROAD, EY + PUSH), (-EY - PUSH, -ROAD)):
            span(a, b, y0, y1, -30, SW, CONCRETE, "Street", "ElmSidewalk", rough=0.8, grid=150, grout=CONCRETE_L, line=1.5)
        for cx in (a, b):
            pass
    # the alley and the lot: cracked asphalt
    span(AX0, AX1, WALK, LY0, -30, SW, "#3B3D42", "Alley", "AlleyFloor", rough=0.6)
    span(LX0, LX1, LY0, LY1, -30, SW, "#34373D", "Lot", "LotFloor", rough=0.55, grid=400, grout="#2B2D32", line=3)

    # =========================================================================================== buildings
    # --- north side, west block: the Hotel Meridian, Channel 6, the Suds-o-Mat
    block(X0, 600, WALK, EY, 2400, "#7A4A3A", "Hotel", grid=0)
    windows(X0, 600, 1, 450, 2300, 6, lit=0.35)
    shopfront(-900, 300, 1, door=(-450, -300), light=(14, (1.0, 0.85, 0.6)))
    span(-560, -190, WALK - 260, WALK, 300, 316, "#7A1E2E", "Shops", "HotelCanopy", rough=0.6)
    for x in (-550, -200):
        cyl((x, WALK - 250, 150), 8, 300, "#C9A24A", "Shops", "CanopyPost", rough=0.3)
    img("T_SignHotel", (500, WALK - 70, 900), -90, 130, 520, glow=1.6, folder="Signs", label="HotelBlade")
    point((500, WALK - 160, 900), 25, (1.0, 0.35, 0.3), radius=900, folder="Signs", label="HotelNeon", scatter=0.6)

    block(600, 3200, WALK, EY, 1600, "#3D5A80", "Channel6")
    windows(600, 3200, 1, 450, 1500, 4, lit=0.45, glow=0.55)
    # the lobby: lit glass doors, the sign over them, posters
    shopfront(1450, 2350, 1, glow_img=None, door=None, light=(10, (0.7, 0.85, 1.0), 700))
    span(1500, 2300, WALK - 9, WALK - 7, 40, 300, "#BFD9FF", "Shops", "LobbyGlow", rough=0.3, glow=0.5, collide=False)
    for x in (1700, 1900, 2100):
        span(x - 4, x + 4, WALK - 10, WALK - 4, 40, 300, INK, "Shops", "LobbyMullion", rough=0.5, collide=False)
    img("T_SignChannel6", (1900, WALK - 14, 400), -90, 760, 190, glow=1.1, folder="Signs", label="Channel6Sign")
    img("T_PosterTrust", (1000, WALK - 3, 170), -90, 110, 160, glow=0.25, folder="Signs", label="PosterTrust")
    img("T_PosterTrust", (2800, WALK - 3, 170), -90, 110, 160, glow=0.25, folder="Signs", label="PosterTrust")
    span(1450, 2350, WALK - 180, WALK, 320, 336, INK, "Shops", "LobbyCanopy", rough=0.5)
    # an ON AIR light, the antenna mast and a dish on the roof
    span(2380, 2560, WALK - 10, WALK - 2, 250, 300, "#D8323C", "Signs", "OnAir", rough=0.4, glow=2.0, collide=False)
    cyl((1200, 1700, 2300), 26, 1400, "#B9C0C8", "Buildings", "Mast", rough=0.4)
    for z in (2000, 2500, 2900):
        box((1200, 1700, z), (90, 8, 8), "#B9C0C8", "Buildings", "MastBar", rough=0.4)
    box((1200, 1700, 3010), (24, 24, 24), "#FF3B3B", "Buildings", "MastLight", shape="Sphere", glow=3.0, collide=False)
    point((1200, 1700, 3010), 40, (1.0, 0.2, 0.2), radius=1200, folder="Buildings", label="MastBeacon", scatter=0.3)

    block(3200, EW0, WALK, EY, 1000, "#C9AE5E", "Laundromat")
    windows(3200, EW0, 1, 450, 950, 2, lit=0.3)
    shopfront(3260, 3900, 1, door=(3780, 3880), light=(10, (0.8, 0.95, 1.0)))
    span(3270, 3770, WALK - 9, WALK - 7, 45, 290, "#DDF3FF", "Shops", "LaundroGlow", rough=0.3, glow=0.35, collide=False)
    for x in range(3330, 3770, 110):
        box((x, WALK - 40, 70), (80, 60, 80), "#F4F4F0", "Shops", "Washer", rough=0.4)
        cyl((x, WALK - 72, 75), 46, 4, "#2E3A48", "Shops", "WasherDoor", rot=(0, 0, 90), rough=0.2, collide=False)
    img("T_SignLaundro", (3580, WALK - 14, 360), -90, 460, 115, glow=0.8, folder="Signs")
    side_windows(EW0, WALK, EY, 1, 450, 950, 2, lit=0.2)

    # --- north side, east block: the Moonlite Diner | the alley | the office building
    block(EW1, AX0, WALK, LY0, 900, "#E3DCC8", "Diner")
    span(EW1, AX0, WALK - 6, WALK, 300, 330, "#C8413B", "Shops", "DinerStripe", rough=0.5)
    windows(EW1, AX0, 1, 400, 870, 2, lit=0.4)
    shopfront(6550, 7050, 1, glow_img="T_DinerWindow" if has_tex("T_DinerWindow") else None, glow=0.9, light=(28, (1.0, 0.85, 0.55)))
    shopfront(5900, 6120, 1, door=(5930, 6090), light=None)
    img("T_SignDiner", (6450, WALK - 14, 400), -90, 420, 210, glow=1.3, folder="Signs")
    point((6450, WALK - 120, 400), 20, (0.6, 0.85, 1.0), radius=900, folder="Signs", label="DinerNeon", scatter=0.6)
    side_windows(EW1, WALK, EY, -1, 400, 870, 2, lit=0.2)
    side_windows(AX0, WALK, LY0, 1, 400, 870, 2, lit=0.1)

    block(AX1, X1, WALK, LY0, 2000, "#5E6B73", "Offices")
    windows(AX1, X1, 1, 450, 1900, 5, lit=0.25)
    shopfront(7800, 9600, 1, door=(8600, 8800), light=(8, (0.8, 0.9, 1.0)))
    side_windows(AX1, WALK, LY0, -1, 450, 1900, 5, lit=0.12)

    # --- south side, west block: apartments, For Lease, the Last Call
    block(X0, 1600, -EY, -WALK, 1500, "#9C5B45", "Apartments")
    windows(X0, 1600, -1, 450, 1450, 4, lit=0.45)
    for x in (-700, 700):
        span(x - 80, x + 80, -WALK, -WALK + 6, 0, 240, "#2F3E36", "Shops", "Stoop", rough=0.5)
        span(x - 110, x + 110, -WALK, -WALK + 60, 0, 18, CURB, "Shops", "Step", rough=0.8)
        point((x, -WALK + 60, 280), 6, (1.0, 0.8, 0.55), radius=450, folder="Shops", label="StoopLight", scatter=0.2)
    block(1600, 2800, -EY, -WALK, 1100, "#B7A99A", "ForLease")
    windows(1600, 2800, -1, 450, 1050, 2, lit=0.1)
    shopfront(1680, 2720, -1, door=(2500, 2640))
    block(2800, EW0, -EY, -WALK, 1000, "#4A3B4F", "Bar")
    windows(2800, EW0, -1, 450, 950, 2, lit=0.3)
    shopfront(2900, 3900, -1, glass="#3A1820", door=(3700, 3840), light=(14, (1.0, 0.35, 0.45)))
    span(2950, 3650, -WALK + 7, -WALK + 9, 45, 290, "#7A2232", "Shops", "BarGlow", rough=0.3, glow=0.6, collide=False)
    img("T_SignBar", (3400, -WALK + 14, 370), 90, 320, 160, glow=1.2, folder="Signs")
    side_windows(EW0, -EY, -WALK, 1, 450, 950, 2, lit=0.15)

    # --- south side, east block: Honest Ed's Pawn & TV (the window full of Sterling), the bakery, a warehouse
    block(EW1, 7200, -EY, -WALK, 1200, "#6E8B5E", "Pawn")
    windows(EW1, 7200, -1, 450, 1150, 3, lit=0.3)
    shopfront(6700, 7200, -1, glow_img="T_ShopTVs" if has_tex("T_ShopTVs") else None, glow=1.0, light=(35, (0.55, 0.75, 1.0), 800))
    shopfront(5900, 6600, -1, door=(6450, 6580))
    img("T_SignPawn", (6550, -WALK + 14, 380), 90, 620, 155, glow=0.9, folder="Signs")
    awning(5900, 6600, -1, 330, 150, "#2F5D3A", "#E9DFC9", "PawnAwning")
    side_windows(EW1, -EY, -WALK, -1, 450, 1150, 3, lit=0.2)
    block(7200, 8400, -EY, -WALK, 900, "#D9A99A", "Bakery")
    windows(7200, 8400, -1, 420, 870, 2, lit=0.2)
    shopfront(7300, 8300, -1, door=(8100, 8240))
    awning(7300, 8300, -1, 330, 150, "#C8413B", "#F4EDE0", "BakeryAwning")
    block(8400, X1, -EY, -WALK, 1300, "#55504A", "Warehouse")
    windows(8400, X1, -1, 500, 1250, 3, lit=0.05)
    span(8700, 9500, -WALK, -WALK + 8, 0, 400, "#6B6F75", "Shops", "RollUpDoor", rough=0.5, grid=25, grout="#55595E", line=2)
    img("T_Graffiti1", (9150, -WALK + 10, 220), 90, 400, 200, glow=0.0, folder="Signs", label="GraffitiLook")
    ends()

    # =========================================================================================== on the street
    # streetlamps along both curbs, sodium pools with dark between
    for x in (-700, 700, 2100, 3500, 6100, 7500, 8900):
        streetlamp(x, 1)
        streetlamp(x + 700 if x + 700 < EW0 or x + 700 > EW1 else x + 500, -1)
    for (x, y, yaw) in ((EW0 + 60, 1060 + 700, 0), (EW1 - 60, -1060 - 700, 180)):
        m = mesh("SM_StreetLamp", (x, y, SW), (0, yaw, 0), folder="Street")
        spot((x + (170 if yaw == 0 else -170), y, 570), (-90, 0), float(os.environ.get("NS_LAMP_CD", "260")), SODIUM, radius=1700,
             outer=68, inner=30, shadows=False, folder="Street", label="StreetLight", scatter=0.55)
    # traffic lights on the four corners of the crossing (always red: nobody's driving)
    for (x, y, yaw) in ((EW0 + 60, ROAD + 60, 0), (EW1 - 60, -ROAD - 60, 180), (EW1 - 60, ROAD + 60, -90), (EW0 + 60, -ROAD - 60, 90)):
        mesh("SM_TrafficLight", (x, y, SW), (0, yaw, 0), folder="Street")
    # parked cars
    for (name, x, side) in (("SM_CarTeal", -400, 1), ("SM_CarRed", 1000, -1), ("SM_CarCream", 2600, 1), ("SM_CarRed", 3300, 1),
                            ("SM_CarCream", 2300, -1), ("SM_CarTeal", 3500, -1), ("SM_CarCream", 6900, 1), ("SM_CarTeal", 8400, 1),
                            ("SM_CarRed", 7900, -1), ("SM_CarCream", 9100, -1), ("SM_CarTeal", -200, -1)):
        car(name, x, side)
    # street furniture
    for (m, x, y, yaw) in (("SM_Hydrant", 1450, 560, 0), ("SM_Hydrant", 6050, -560, 0), ("SM_Hydrant", 8200, 560, 0),
                           ("SM_Mailbox", 3050, 900, -90), ("SM_Mailbox", 5950, -900, 90),
                           ("SM_NewsBox", 2700, 890, -90), ("SM_NewsBox", 5950, 900, -90), ("SM_NewsBox", 1400, -890, 90),
                           ("SM_ParkingMeter", -100, 560, -90), ("SM_ParkingMeter", 600, 560, -90), ("SM_ParkingMeter", 2900, 560, -90),
                           ("SM_ParkingMeter", 6700, 560, -90), ("SM_ParkingMeter", 8000, -560, 90), ("SM_ParkingMeter", 2600, -560, 90),
                           ("SM_TrashBin", 3150, 940, 0), ("SM_TrashBin", 5850, -940, 0), ("SM_TrashBin", 200, 940, 0)):
        mesh(m, (x, y, SW), (0, yaw, 0), folder="Street")
    # the newsstand: Sal's kiosk on the corner in front of the diner (its front to the street)
    mesh("SM_Kiosk", (6300, 880, SW), (0, -90, 0), folder="Newsstand")
    img("T_Headline", (6420, 788, 112), -90, 44, 66, glow=0.15, folder="Newsstand", label="TomorrowsPaper")
    point((6300, 760, 240), 12, (1.0, 0.88, 0.6), radius=600, folder="Newsstand", label="KioskBulb", scatter=0.3)
    # street signs on the corner poles
    img("T_StreetMain", (EW0 + 60, ROAD + 60, 470), 0, 104, 26, glow=0.15, folder="Signs", label="SignMain")
    img("T_StreetElm", (EW0 + 60, ROAD + 60, 500), 90, 104, 26, glow=0.15, folder="Signs", label="SignElm")
    img("T_PosterUnityCity", (3990, 1600, 200), 0, 120, 180, glow=0.2, folder="Signs", label="PosterCity")
    img("T_PosterTrust", (5810, -1600, 200), 180, 110, 160, glow=0.2, folder="Signs", label="PosterTrust")

    # --- places to blend in (NSBlendSpot): +X is the way you face while you're there
    # the bus stop (south side, in front of the apartments): a shelter, a bench, a sign
    bx, by = 1000, -870
    mesh("SM_Bench", (bx, by, SW), (0, 90, 0), folder="BusStop")
    span(bx - 160, bx + 160, -WALK + 10, -WALK + 16, SW, 240, "#9FC4D8", "BusStop", "ShelterBack", rough=0.1, collide=False)
    span(bx - 170, bx + 170, -WALK + 5, -WALK + 150, 240, 250, "#3E5A66", "BusStop", "ShelterRoof", rough=0.4)
    for x in (bx - 165, bx + 165):
        cyl((x, -WALK + 140, 120), 8, 240, "#3E5A66", "BusStop", "ShelterPost", rough=0.4)
    img("T_BusStop", (bx + 250, -WALK + 120, 200), 90, 50, 100, glow=0.2, folder="BusStop")
    cyl((bx + 250, -WALK + 118, 120), 6, 240, "#3E5A66", "BusStop", "SignPost", rough=0.4)
    spawn("NSBlendSpot", (bx, by, SW), 90, "BlendBusStop", "Blend",
          {"prompt": "Sit and wait for the night bus", "doing": "Waiting for the night bus", "stand": V(0, 0, 0), "leave_at": V(85, 0, 0),
           "eye_drop": 42.0, "cover": 0.12, "reach": 170.0, "focus_at": V(0, 0, 50)})
    # phone booths: one on each side
    for (x, y, yaw, label) in ((3620, 885, -90, "BlendPhoneNorth"), (5950, -885, 90, "BlendPhoneSouth")):
        mesh("SM_PhoneBooth", (x, y, SW), (0, yaw, 0), folder="Phones")
        spawn("NSBlendSpot", (x, y, SW), yaw, label, "Blend",
              {"prompt": "Pretend to make a call", "doing": "On the phone (nobody's there)", "stand": V(-8, 0, 0), "leave_at": V(110, 0, 0),
               "cover": 0.08, "reach": 160.0, "focus_at": V(0, 0, 120)})
        point((x, y, 230), 6, (1.0, 0.92, 0.75), radius=350, folder="Phones", label="BoothLight", scatter=0.1)
    # shop windows to look in
    for (x, side, label, prompt) in ((3400, 1, "BlendLaundro", "Watch the washing go round"), (6800, 1, "BlendDiner", "Look in at the diner"),
                                    (2200, -1, "BlendForLease", "Read the FOR LEASE sign")):
        yf, _ = front(side)
        spawn("NSBlendSpot", (x, yf - side * 85, SW), 90 if side > 0 else -90, label, "Blend",
              {"prompt": prompt, "doing": "Window-shopping", "stand": V(0, 0, 0), "leave_at": V(-80, 0, 0), "cover": 0.2, "reach": 140.0,
               "focus_at": V(85, 0, 140)})
    # a bench on Elm, round the corner (looking up the street)
    mesh("SM_Bench", (EW1 - 120, 1500, SW), (0, 180, 0), folder="Street")
    spawn("NSBlendSpot", (EW1 - 120, 1500, SW), 180, "BlendElmBench", "Blend",
          {"prompt": "Sit and read the paper", "doing": "Reading yesterday's paper", "stand": V(0, 0, 0), "leave_at": V(85, 0, 0),
           "eye_drop": 42.0, "cover": 0.12, "reach": 170.0, "focus_at": V(0, 0, 50)})

    # =========================================================================================== the alley and the lot
    mesh("SM_Dumpster", (AX0 + 75, 1750, SW), (0, 0, 0), folder="Alley")
    mesh("SM_Dumpster", (AX1 - 75, 2650, SW), (0, 180, 0), folder="Alley")
    mesh("SM_Crate", (AX0 + 50, 2450, SW), (0, 12, 0), folder="Alley")
    mesh("SM_Crate", (AX0 + 50, 2450, SW + 60), (0, 40, 0), folder="Alley")
    mesh("SM_Barrel", (AX1 - 50, 1350, SW), (0, 0, 0), folder="Alley")
    mesh("SM_TrashBin", (AX1 - 45, 1950, SW), (0, 0, 0), folder="Alley")
    img("T_Graffiti2", (AX0 + 3, 2100, 220), 0, 400, 200, folder="Alley", label="GraffitiNews")
    box((AX0 + 20, 1500, 380), (30, 40, 30), "#3A3F44", "Alley", "WallLamp", rough=0.5)
    point((AX0 + 60, 1500, 360), 8, (1.0, 0.8, 0.5), radius=800, shadows=True, folder="Alley", label="AlleyLamp", scatter=0.4)
    mesh("SM_Manhole", (ALLEY_HOLE[0], ALLEY_HOLE[1], SW - 2.5), (0, 0, 0), folder="Alley", collide=False)
    # the lot's walls (the backs of everything round it) and the way in from the alley
    span(LX0 - 400, LX1 + 400, LY1, LY1 + 600, 0, 1400, "#4B4642", "Lot", "LotWallN", rough=0.9)
    span(LX0 - 400, LX0, LY0, LY1, 0, 1400, "#4B4642", "Lot", "LotWallW", rough=0.9)
    span(LX1, LX1 + 400, LY0, LY1, 0, 1400, "#4B4642", "Lot", "LotWallE", rough=0.9)
    side_windows(LX0, LY0, LY1, 1, 500, 1300, 3, lit=0.1)
    side_windows(LX1, LY0, LY1, -1, 500, 1300, 3, lit=0.1)
    # a sawhorse with the sign across half the way in (there's room to squeeze past, and to see past)
    img("T_SetSign", (AX0 + 130, LY0 + 120, 110), -90, 180, 90, glow=0.1, folder="Lot", label="ClosedSet")
    for x in (AX0 + 20, AX0 + 240):
        span(x - 6, x + 6, LY0 + 110, LY0 + 130, SW, 160, "#E8C547", "Lot", "SawhorseLeg", rough=0.6)
    span(AX0 + 10, AX0 + 250, LY0 + 112, LY0 + 128, 140, 160, "#E8C547", "Lot", "Sawhorse", rough=0.6, grid=0)
    # the set: the crater, the meteor waiting on its dolly, film lights, a camera, the van
    cx, cy = 7950, 4250
    mesh("SM_Crater", (cx, cy, SW - 1), (0, 0, 0), folder="Set", collide=False)
    met = mesh("SM_Meteor", (cx + 420, cy - 60, SW + 14), (0, 200, 0), folder="Set")
    span(cx + 330, cx + 510, cy - 160, cy + 40, SW, SW + 14, "#8F6A44", "Set", "Dolly", rough=0.7)
    if met is None:
        met = box((cx + 420, cy - 60, SW + 90), (170, 170, 140), "#2A2626", "Set", "MeteorStandIn", shape="Sphere", rough=0.8)
    met.set_editor_property("tags", ["photo:meteor"])      # the quest card's photo target (tail_meteor)
    for (lx, ly, yaw) in ((cx - 650, cy - 550, 40), (cx + 700, cy - 450, 140), (cx + 100, cy + 750, -95)):
        mesh("SM_FilmLight", (lx, ly, SW), (0, yaw, 0), folder="Set")
        hx_, hy_ = lx + math.cos(math.radians(yaw)) * 25, ly + math.sin(math.radians(yaw)) * 25
        spot((hx_, hy_, 193), (-15, yaw), float(os.environ.get("NS_FILM_CD", "450")), (1.0, 0.96, 0.9), radius=1800, outer=34, inner=16,
             shadows=yaw == 40, folder="Set", label="FilmLight", scatter=0.9)
    mesh("SM_TVCamera", (7350, 3950, SW), (0, 30, 0), folder="Set")
    mesh("SM_NewsVan", (6800, 4750, SW), (0, -15, 0), folder="Set")
    for (x, y) in ((6500, 3300), (8900, 3300)):
        mesh("SM_Dumpster", (x, y, SW), (0, 90, 0), folder="Lot")
    mesh("SM_Crate", (8800, 4900, SW), (0, 20, 0), folder="Lot")
    mesh("SM_Barrel", (6450, 4100, SW), (0, 0, 0), folder="Lot")
    point((cx, cy, 500), 10, (0.8, 0.85, 1.0), radius=2400, folder="Set", label="SetFill", scatter=0.2)
    spawn("NSZone", ((LX0 + LX1) / 2, (LY0 + LY1) / 2 + 90, 200), 0, "ClosedSetZone", "Lot",
          {"kind": unreal.NSZoneKind.RESTRICTED, "extent": V((LX1 - LX0) / 2, (LY1 - LY0) / 2 - 90, 260)})

    # =========================================================================================== the sewer
    BRICK, BRICK_G = "#4E5A50", "#3A443C"
    span(SX0, SX1, SY0, SY0 + 200, SZ - 20, SZ, "#5C665D", "Sewer", "WalkSouth", rough=0.7, grid=50, grout=BRICK_G)
    bp.floor_with_holes(SX0, SX1, SY1 - 200, SY1, SZ - 20, SZ, "#5C665D", GRATES, bp.HOLE, grid=50, grout=BRICK_G, rough=0.7)
    span(SX0, SX1, SY0 + 200, SY1 - 200, SZ - 70, SZ - 50, "#2F3A33", "Sewer", "ChannelBed", rough=0.6)
    span(SX0, SX1, SY0 + 200, SY1 - 200, SZ - 36, SZ - 35, "#2E5A4A", "Sewer", "Water", rough=0.05, glow=0.08, collide=False, shadow=False)
    for y in (SY0 + 200, SY1 - 200):
        span(SX0, SX1, y - 6, y + 6, SZ - 60, SZ, "#6B746A", "Sewer", "Ledge", rough=0.7)
    for (y, lab) in ((SY0 - 15, "SewerWallS"), (SY1 + 15, "SewerWallN")):
        span(SX0 - 30, SX1 + 30, y - 15, y + 15, SZ - 70, SZT + 20, BRICK, "Sewer", lab, rough=0.85, grid=30, grout=BRICK_G)
    for (x, lab) in ((SX0 - 15, "SewerEndW"), (SX1 + 15, "SewerEndE")):
        span(x - 15, x + 15, SY0, SY1, SZ - 70, SZT + 20, BRICK, "Sewer", lab, rough=0.85, grid=30, grout=BRICK_G)
    # the ceiling, with the shaft up to the manhole over the ladder
    lx, ly = LADDER
    span(SX0, lx - 70, SY0, SY1, SZT, SZT + 20, BRICK, "Sewer", "SewerCeiling", rough=0.9, grid=30, grout=BRICK_G)
    span(lx + 70, SX1, SY0, SY1, SZT, SZT + 20, BRICK, "Sewer", "SewerCeiling", rough=0.9, grid=30, grout=BRICK_G)
    span(lx - 70, lx + 70, SY0, ly - 130, SZT, SZT + 20, BRICK, "Sewer", "SewerCeiling", rough=0.9, grid=30, grout=BRICK_G)
    for (a, b, c, d) in ((lx - 85, lx - 70, ly - 130, SY1), (lx + 70, lx + 85, ly - 130, SY1), (lx - 85, lx + 85, ly - 145, ly - 130)):
        span(a, b, c, d, SZT, SZT + 420, "#2A302B", "Sewer", "Shaft", rough=0.9)
    span(lx - 85, lx + 85, ly - 145, SY1, SZT + 420, SZT + 430, "#101412", "Sewer", "ShaftTop", rough=0.9)
    point((lx, ly - 60, SZT + 300), 4, (0.75, 0.8, 1.0), radius=600, folder="Sewer", label="ShaftLight", scatter=0.8)
    mesh("SM_Ladder", (lx, ly, SZ), (0, -90, 0), folder="Sewer")
    if bp.eas.does_asset_exist("/Game/NightShift/Meshes/SM_Ladder/SM_Ladder") is False:
        for y in (ly - 25, ly + 25):
            pass
    # pipes along the ceiling, a few lamps, the Underground's tags
    for x in range(SX0 + 100, SX1, 200):
        mesh("SM_PipeStraight", (x, SY0 + 40, SZT - 40), (0, 0, 0), (1, 0.6, 0.6), folder="Sewer", collide=False)
    for (x, y) in ((-350, -700), (750, -700)):
        mesh("SM_Lamp", (x, y, SZT), (0, 0, 0), (0.6, 0.6, 0.6), folder="Sewer", collide=False)
        point((x, y, SZT - 60), 5, (0.75, 1.0, 0.7), radius=800, shadows=True, folder="Sewer", label="SewerLamp", scatter=0.5)
    img("T_Graffiti1", (200, SY0 + 2, SZ + 170), 90, 300, 150, folder="Sewer", label="SewerGraffiti")
    spawn("NSGrate", (GRATES[0][0], GRATES[0][1], SZ), 90, "StreetGrate", "Sewer",
          {"size": 100.0, "contact": "tailjob", "stop_id": "street_sewer", "stop_name": "Under Main Street: the sewer", "arrive_yaw": 0.0})

    # --- the ladders: up to the manhole on the south sidewalk, and the alley's (comes down the same shaft)
    mesh("SM_Manhole", (MANHOLE[0], MANHOLE[1], SW - 2.5), (0, 0, 0), folder="Street", collide=False)
    foot = (lx, ly - 95, SZ)
    spawn("NSLadder", foot, 90, "LadderUp", "Gameplay",
          {"top": V(MANHOLE[0], MANHOLE[1] + 150, SW), "top_yaw": 50.0, "bottom_yaw": 180.0, "reach": 120.0,
           "hole": V(MANHOLE[0], MANHOLE[1], SW)})
    spawn("NSLadder", foot, 90, "LadderAlley", "Gameplay",
          {"top": V(ALLEY_HOLE[0], ALLEY_HOLE[1] - 120, SW), "top_yaw": -90.0, "bottom_yaw": 180.0, "no_bottom": True, "reach": 150.0, "hole": V(ALLEY_HOLE[0], ALLEY_HOLE[1], SW),
           "locked_until_escape": True})

    # =========================================================================================== people
    def person(label, loc, yaw, body, name, path=(), speed=110.0, pmin=2.0, pmax=4.0, human=False, **extra):
        props = {"body": body, "alien": "" if human else body + "_Alien", "human": human, "boss": False, "guard": False,
                 "walk_speed": speed, "display_name": name, "pause_min": pmin, "pause_max": pmax}
        props.update(extra)
        p = spawn("NSSupervisor", loc, yaw, label, "People", props)
        p.set_editor_property("waypoints", [V(*w) for w in path])
        return p
    # the man you're following, on the phone outside the station
    person("Anchor", (1900, 820, 0), -90, "Anchor", "Chet Sterling", speed=118.0)
    # Sal, in his kiosk
    person("Vendor", (6300, 935, 0), -90, "Vendor", "Sal", pmin=999.0, pmax=999.0)
    # passers-by (somebody to stand next to)
    person("NightOwl", (0, -720, 0), 0, "NightOwl", "a night owl", [(0, -720, 0), (3800, -700, 0), (3900, -720, 0), (-100, -740, 0)],
           100.0, 1.5, 3.0, human=True)
    person("Drunk", (3300, 700, 0), 0, "Drunk", "a man in a loose tie", [(3300, 700, 0), (3850, 820, 0), (3500, 650, 0), (2900, 860, 0)],
           55.0, 3.0, 7.0, human=True)
    person("Waiting", (1180, -900, 0), 90, "WorkerA", "a man waiting for the bus", [], pmin=999.0, pmax=999.0)
    person("Diner", (6950, 680, 0), 90, "WorkerB", "a man by the diner", [(6950, 680, 0), (7050, 700, 0)], 60.0, 8.0, 14.0)
    # the set: the director, the two "witnesses", a security man with a torch
    person("Director", (7300, 4500, 0), -30, "Director", "the Director", [(7300, 4500, 0), (7700, 4600, 0)], 100.0, 4.0, 7.0)
    person("WitnessA", (7700, 3950, 0), 60, "WitnessA", "Doreen", [(7700, 3950, 0), (7850, 3900, 0)], 70.0, 4.0, 8.0, human=True,
           guard=True, sight_range=1000.0, sight_angle=44.0)
    person("WitnessB", (8250, 4500, 0), -120, "WitnessB", "Earl", [(8250, 4500, 0), (8100, 4600, 0)], 70.0, 5.0, 9.0,
           guard=True, sight_range=1000.0, sight_angle=44.0)
    person("SetSecurity", (6600, 3500, 0), 0, "GuardB", "Mack", [(6600, 3500, 0), (8800, 3500, 0), (8800, 4900, 0), (7600, 4950, 0), (6600, 4900, 0)],
           95.0, 2.5, 4.5, guard=True, torch=True)

    # the navmesh: the street, Elm, the alley and the lot
    bp.nav_bounds(X0, X1, -EY, LY1)

    # =========================================================================================== the job
    spawn("NSTailJob", foot, 0, "TheTail", "Gameplay",
          {"checkpoint": V(foot[0], foot[1], foot[2]), "checkpoint_yaw": 0.0, "exit_radius": 260.0, "title": "THE TAIL",
           "escape_chase": "street"})
    # the evidence is in the can... and the set's seen you: a chase down the alley to the manhole (Dec 27, docs/CHASES.md)
    c = spawn("NSChase", (7350, 2600, 0), 0, "ChaseStreet", "Gameplay", {
        "id": "street", "kind": unreal.NSChaseKind.CHASE, "chasers": ["Mack", "the Director", "a man by the diner"],
        "run_speed": 470.0, "lose_secs": 8.0, "safe_hold": 0.8, "safe_radius": 140.0, "safe_label": "Prying up the lid...",
        "start_who": "the Director", "start_line": "Who's THAT?! He's got a CAMERA! Get him!",
        "start_toast": "They've seen you! RUN!", "objective": "RUN! The manhole in the alley: get down it",
        "shout_lines": "Stop him!|The CAMERA! Get the camera!|Hey! You with the camera!|Closed set, pal! Get back here!",
        "done_toast": "...they've lost you. The manhole in the alley: go."})
    c.set_editor_property("safe_points", [V(ALLEY_HOLE[0], ALLEY_HOLE[1], SW)])

    # =========================================================================================== air and grade
    sky = bp.actors.spawn_actor_from_class(unreal.SkyLight, V(4000, 0, 1500))
    sky.set_actor_label("Ambient")
    sky.set_folder_path("Lighting")
    sc = sky.light_component
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", unreal.load_object(None, "/Engine/MapTemplates/Sky/SunsetAmbientCubemap.SunsetAmbientCubemap"))
    sc.set_editor_property("intensity", float(os.environ.get("NS_STREET_AMBIENT", "0.9")))
    sc.set_editor_property("light_color", unreal.Color(r=120, g=135, b=220, a=255))
    moon = bp.actors.spawn_actor_from_class(unreal.DirectionalLight, V(4000, 0, 3000), unreal.Rotator(roll=0, pitch=-38, yaw=-60))
    moon.set_actor_label("Moonlight")
    moon.set_folder_path("Lighting")
    mc = moon.light_component
    mc.set_editor_property("intensity", float(os.environ.get("NS_MOON_LUX", "0.6")))
    mc.set_editor_property("light_color", unreal.Color(r=150, g=170, b=255, a=255))
    mc.set_editor_property("cast_shadows", True)
    box((-9000, 22000, 13000), (2400, 2400, 2400), "#F4F0DC", "Lighting", "Moon", shape="Sphere", glow=2.5, collide=False, shadow=False)
    fog = bp.actors.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0))
    fog.set_actor_label("Haze")
    fog.set_folder_path("Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.018)
    fc.set_editor_property("fog_height_falloff", 0.25)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.03, 0.04, 0.08, 1))
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.6)
    fc.set_editor_property("volumetric_fog_distance", 5000.0)
    pp = bp.actors.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0))
    pp.set_actor_label("Grade")
    pp.set_folder_path("Lighting")
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (
        ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("auto_exposure_bias", float(os.environ.get("NS_STREET_EXPOSURE", "2.0"))),
        ("bloom_intensity", 0.8),
        ("bloom_threshold", 0.9),
        ("color_saturation", unreal.Vector4(1.1, 1.1, 1.15, 1)),
        ("vignette_intensity", 0.5),
        ("ambient_occlusion_intensity", 0.7),
        ("ambient_occlusion_radius", 90.0),
        ("film_toe", 0.5),
    ):
        try:
            s.set_editor_property("override_" + prop, True)
            s.set_editor_property(prop, val)
        except Exception as e:  # noqa
            unreal.log_warning("pp skip %s: %s" % (prop, e))
    if bp.eas.does_asset_exist(bp.MAT_DIR + "/MI_Outline"):
        wb = unreal.WeightedBlendables()
        wb.set_editor_property("array", [unreal.WeightedBlendable(weight=1.0, object=bp.eas.load_asset(bp.MAT_DIR + "/MI_Outline"))])
        s.set_editor_property("weighted_blendables", wb)
    pp.set_editor_property("settings", s)

    start = bp.actors.spawn_actor_from_class(unreal.PlayerStart, V(-450, -500, SZ + 100), unreal.Rotator(roll=0, pitch=0, yaw=0))
    start.set_actor_label("Player Start")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", unreal.load_class(None, "/Script/NightShift.NSGameMode"))
    bp.levels.save_current_level()
    unreal.log_warning("street built: %d actors, missing: %s" % (len(bp.actors.get_all_level_actors()), sorted(set(bp.MISSING))))


build()
