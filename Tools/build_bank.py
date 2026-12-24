"""Builds /Game/NightShift/Maps/Lvl_Bank: Unity Savings & Loan after hours, night two. Run with Tools/bank.ps1.

The job: photograph the Chairman without being caught in the STAFF ONLY wing (docs/BANK.md).

Layout (cm, X east, Y north, the building is 32 x 24 m, ceilings at 3.6 m):

    Y 2400 +----------+-----------+----------+--+-------------+
           | Security |   VAULT   |  Supply  |dB| Chairman's  |
           |  office  |           |  (vent)  |  |   office    |
    Y 1500 +--door----+-(vault)---+--door----+--+---door------+
           |mech| <-dA  corridor: lockers, guards, pools of light |
    Y 1100 +-dA-+--------------------- STAFF ONLY door ---------+
           |closet|                                             |
           |(start)|  LOBBY: counter, columns, ropes (public)   |
    Y 0    +-------+-------------------- entrance --------------+
           X 0    700                                        3200

dA = duct A (closet -> corridor, through the mechanical space), dB = duct B (supply room -> past two grilles that look
into the Chairman's office -> a vent out into the office). Lockers are NSHideCloset; vents NSDuctVent.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["NS_BUILD"] = "bank"
import importlib
import unreal
import build_plant as bp
importlib.reload(bp)

V = unreal.Vector
span, box, mesh, image, spawn, point, spot = bp.span, bp.box, bp.mesh, bp.image, bp.spawn, bp.point, bp.spot
MAP = "/Game/NightShift/Maps/Lvl_Bank"

BX1, BY1, BZ = 3200, 2400, 360
T = 30.0
MARBLE, MARBLE_GROUT = "#EAE2D2", "#C9BCA4"
CARPET = "#2E4A3C"
WOOD, WOOD_D = "#6B4428", "#3E2A1E"
CREAM, SAGE = "#E9DFC9", "#B9C2AE"
GOLD, BRASS = "#D4A72C", "#B5862F"
STEEL = "#8A949C"
INK = "#2B2B35"

# the floor grate in the janitor's closet (the Underground's briefing)
GRATES = [(350, 750)]


def wall(axis, at, a0, a1, gaps=(), style="lobby", z1=BZ, label="Wall"):
    """A wall centred on x = at (axis "x") or y = at, from a0 to a1, with gaps [(a, b, z0, z1)]: dark wood panelling
    to 110 cm, painted above, a gold rail between."""
    pieces = [(a0, a1, 0.0, z1)]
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
    low, up = (WOOD, CREAM) if style == "lobby" else (WOOD_D, SAGE)
    for (pa, pb, z0, z1_) in pieces:
        for (bz0, bz1, col, kw) in ((z0, min(z1_, 110), low, {"rough": 0.45}), (max(z0, 110), z1_, up, {"rough": 0.85})):
            if bz1 <= bz0:
                continue
            if axis == "x":
                span(at - T / 2, at + T / 2, pa, pb, bz0, bz1, col, "Shell", label, **kw)
            else:
                span(pa, pb, at - T / 2, at + T / 2, bz0, bz1, col, "Shell", label, **kw)
        if z0 < 110 < z1_:
            if axis == "x":
                span(at - T / 2 - 2, at + T / 2 + 2, pa, pb, 106, 114, GOLD, "Shell", "Rail", rough=0.3)
            else:
                span(pa, pb, at - T / 2 - 2, at + T / 2 + 2, 106, 114, GOLD, "Shell", "Rail", rough=0.3)


def cyl(c, d, h, col, folder="Props", label="Cyl", rot=(0, 0, 0), **kw):
    return box(c, (d, d, h), col, folder, label, shape="Cylinder", rot=rot, **kw)


def plant_pot(x, y, folder="Props"):
    cyl((x, y, 30), 60, 60, "#B5653A", folder, "Pot", rough=0.7)
    for (dx, dy, z, r) in ((0, 0, 105, 70), (18, -10, 140, 50), (-15, 12, 130, 46)):
        box((x + dx, y + dy, z), (r, r, r), "#3E8A4A", folder, "Leaves", shape="Sphere", rough=0.8, collide=False)


def build():
    if not bp.levels.new_level(MAP):
        raise RuntimeError("could not create " + MAP)

    # ------------------------------------------------------------------------------------------- shell
    # marble in the public half (the closet's grate is a real hole), green carpet in the staff wing
    bp.floor_with_holes(-15, BX1 + 15, -15, 1100, -20, 0, MARBLE, GRATES, bp.HOLE, grid=100, grout=MARBLE_GROUT, rough=0.22, line=1.0)
    span(-15, BX1 + 15, 1100, BY1 + 15, -20, 0, CARPET, "Shell", "Carpet", rough=0.95)
    span(-15, BX1 + 15, -15, BY1 + 15, BZ, BZ + 20, "#CFC6B2", "Shell", "Ceiling", rough=0.9)
    # outer walls
    wall("y", 0, -15, BX1 + 15, label="WallSouth")
    wall("y", BY1, -15, BX1 + 15, style="wing", label="WallNorth")
    wall("x", 0, 0, BY1, label="WallWest")
    wall("x", BX1, 0, BY1, label="WallEast")
    # the closet (and the restrooms nobody uses, behind it)
    wall("y", 400, 0, 700, label="ClosetSouth")
    wall("x", 700, 0, 1100, gaps=[(640, 760, 0, 225)], label="ClosetEast")
    # lobby | staff wing: the STAFF ONLY door, and the closet's vent into duct A
    wall("y", 1100, 0, BX1, gaps=[(1840, 1960, 0, 225), (310, 390, 0, 75)], label="WingSouth")
    # the mechanical space west of the corridor (duct A runs through it), exit vent into the corridor
    wall("x", 700, 1100, 1500, gaps=[(1280, 1360, 0, 75)], style="wing", label="MechEast")
    # corridor | rooms
    wall("y", 1500, 0, BX1, gaps=[(960, 1080, 0, 225), (2110, 2230, 0, 225), (2730, 2850, 0, 225)], style="wing", label="Rooms")
    wall("x", 1350, 1500, BY1, style="wing", label="SecurityVault")
    wall("x", 2000, 1500, BY1, style="wing", label="VaultSupply")
    wall("x", 2350, 1500, BY1, gaps=[(2250, 2330, 0, 75)], style="wing", label="SupplyDuct")
    wall("x", 2470, 1500, BY1, gaps=[(1950, 2030, 8, 118), (2200, 2280, 8, 118), (1640, 1720, 0, 75)], style="wing", label="DuctOffice")

    # ------------------------------------------------------------------------------------------- ducts
    def duct(x0, x1, y0, y1, label, h=80):
        span(x0, x1, y0, y1, h, h + 15, STEEL, "Ducts", label + "Lid", rough=0.5)
        span(x0, x1, y0, y1, 0, 0.6, "#5F676E", "Ducts", label + "Floor", rough=0.4, collide=False)
    # duct A: north out of the closet, then east to the corridor
    duct(310, 390, 1115, 1360, "DuctA1")
    duct(390, 685, 1280, 1360, "DuctA2")
    span(290, 310, 1115, 1380, 0, 95, STEEL, "Ducts", "DuctAWall", rough=0.5)
    span(290, 685, 1360, 1380, 0, 95, STEEL, "Ducts", "DuctAWall", rough=0.5)
    span(390, 410, 1115, 1280, 0, 95, STEEL, "Ducts", "DuctAWall", rough=0.5)
    span(410, 685, 1260, 1280, 0, 95, STEEL, "Ducts", "DuctAWall", rough=0.5)
    spawn("NSZone", (350, 1240, 40), 0, "DuctAZone1", "Ducts", {"kind": unreal.NSZoneKind.DUCT, "extent": V(42, 128, 50)})
    spawn("NSZone", (545, 1320, 40), 0, "DuctAZone2", "Ducts", {"kind": unreal.NSZoneKind.DUCT, "extent": V(145, 42, 50)})
    # duct B: inside the wall between the supply room and the office; a taller crawlway (still no standing up) so
    # its grilles show the whole of whoever's in the office
    duct(2365, 2455, 1515, 2385, "DuctB", h=125)
    spawn("NSZone", (2410, 1950, 60), 0, "DuctBZone", "Ducts", {"kind": unreal.NSZoneKind.DUCT, "extent": V(46, 436, 70)})
    point((560, 1320, 60), 3, (0.55, 0.9, 0.7), radius=300, label="DuctAGlow", scatter=0.0)
    point((350, 1250, 60), 2.5, (0.55, 0.9, 0.7), radius=260, label="DuctAGlow", scatter=0.0)
    point((2410, 1560, 60), 1.8, (0.55, 0.9, 0.7), radius=260, label="DuctBGlow", scatter=0.0)
    point((2410, 2370, 60), 1.8, (0.55, 0.9, 0.7), radius=260, label="DuctBGlow", scatter=0.0)
    # the vents (covers you open, crouch through) and the two grilles that look into the office
    spawn("NSDuctVent", (350, 1100 - T / 2, 0), -90, "VentCloset", "Ducts", {"width": 80.0, "height": 75.0})
    spawn("NSDuctVent", (700 + T / 2, 1320, 0), 0, "VentCorridor", "Ducts", {"width": 80.0, "height": 75.0})
    spawn("NSDuctVent", (2350 - T / 2, 2290, 0), 180, "VentSupply", "Ducts", {"width": 80.0, "height": 75.0})
    spawn("NSDuctVent", (2470 + T / 2, 1680, 0), 0, "VentOffice", "Ducts", {"width": 80.0, "height": 75.0})
    spawn("NSDuctVent", (2470 + T / 2, 1990, 8), 0, "GrilleOffice1", "Ducts", {"width": 80.0, "height": 110.0, "window": True})
    spawn("NSDuctVent", (2470 + T / 2, 2240, 8), 0, "GrilleOffice2", "Ducts", {"width": 80.0, "height": 110.0, "window": True})

    # ------------------------------------------------------------------------------------------- doors
    spawn("NSDoor", (700, 700, 0), 0, "ClosetDoor", "Doors", {"width": 120.0, "height": 222.0, "sign": "CUSTODIAN"})
    spawn("NSDoor", (1900, 1100, 0), 90, "StaffDoor", "Doors", {"width": 120.0, "height": 222.0, "sign": "STAFF ONLY",
                                                                "color": unreal.LinearColor(0.55, 0.12, 0.12, 1)})
    for (x, sign) in ((1020, "SECURITY"), (2170, "SUPPLY"), (2790, "CHAIRMAN")):
        spawn("NSDoor", (x, 1500, 0), 90, sign.title() + "Door", "Doors", {"width": 120.0, "height": 222.0, "sign": sign,
                                                                          "color": unreal.LinearColor(0.32, 0.2, 0.12, 1)})

    # ------------------------------------------------------------------------------------------- the closet (start)
    # turned so its slats run the way you look at it from the door: you can see down between them
    spawn("NSGrate", (GRATES[0][0], GRATES[0][1], 0), 90, "BankGrate", "Closet",
          {"size": 100.0, "contact": "bankjob", "stop_id": "bank_closet", "stop_name": "Unity Savings & Loan: the janitor's closet",
           "arrive_yaw": -90.0})
    mesh("SM_Shelf", (50, 950, 0), (0, 0, 0), folder="Closet")
    mesh("SM_Shelf", (50, 560, 0), (0, 0, 0), folder="Closet")
    mesh("SM_Bucket", (560, 480, 0), (0, 30, 0), folder="Closet")
    mesh("SM_Crate", (600, 1030, 0), (0, 10, 0), folder="Closet")
    mesh("SM_WetFloorSign", (480, 1000, 0), (0, 140, 0), folder="Closet")
    # the cleaning cart
    box((560, 860, 40), (110, 60, 6), "#F2C94C", "Closet", "Cart", rough=0.5)
    box((560, 860, 75), (110, 60, 6), "#F2C94C", "Closet", "Cart", rough=0.5)
    for dx in (-50, 50):
        for dy in (-25, 25):
            cyl((560 + dx, 860 + dy, 40), 4, 80, INK, "Closet", "CartLeg", rough=0.4)
    mesh("SM_Bucket", (540, 860, 79), (0, 0, 0), folder="Closet", collide=False)
    mesh("SM_Lamp", (350, 650, BZ), (0, 0, 0), (0.8, 0.8, 0.8), folder="Closet", collide=False)
    point((350, 650, 300), 10, (1.0, 0.8, 0.55), radius=700, shadows=True, folder="Closet", label="ClosetLamp", scatter=0.2)
    image("T_SignCustodian", (717, 820, 175), 0, 70, 40, folder="Closet") if bp.eas.does_asset_exist(bp.MAT_DIR + "/MI_SignCustodian") else None

    # ------------------------------------------------------------------------------------------- lobby (public)
    # the teller counter: panelled wood, a marble top, brass posts and a rail
    span(1100, 2700, 760, 840, 0, 104, WOOD, "Lobby", "Counter", rough=0.45)
    span(1090, 2710, 750, 850, 104, 112, MARBLE, "Lobby", "CounterTop", rough=0.2)
    for x in range(1100, 2701, 400):
        cyl((x, 800, 172), 6, 120, BRASS, "Lobby", "TellerPost", rough=0.25)
    span(1100, 2700, 797, 803, 228, 236, BRASS, "Lobby", "TellerRail", rough=0.25)
    # columns
    for x in (1000, 1700, 2400, 3000):
        cyl((x, 420, BZ / 2), 70, BZ, CREAM, "Lobby", "Column", rough=0.35)
        cyl((x, 420, 12), 90, 24, GOLD, "Lobby", "ColumnFoot", rough=0.3)
        cyl((x, 420, BZ - 12), 90, 24, GOLD, "Lobby", "ColumnTop", rough=0.3)
    # the queue: brass posts and red ropes
    posts = [(x, 620) for x in range(1300, 2501, 300)]
    for (x, y) in posts:
        cyl((x, y, 47), 7, 94, BRASS, "Lobby", "RopePost", rough=0.25)
        box((x, y, 97), (12, 12, 12), BRASS, "Lobby", "RopeKnob", shape="Sphere", rough=0.25)
        cyl((x, y, 2), 30, 4, BRASS, "Lobby", "RopeFoot", rough=0.25)
    for (a, b) in zip(posts, posts[1:]):
        box(((a[0] + b[0]) / 2, 620, 84), (4, 4, 300), "#9E1B2E", "Lobby", "Rope", shape="Cylinder", rot=(90, 0, 0), rough=0.8, collide=False)
    # a red runner from the doors to the counter, benches, plants
    span(1850, 2050, 20, 740, 0, 0.8, "#8E2B3A", "Lobby", "Runner", rough=0.9, collide=False)
    for (x0, x1) in ((1050, 1500), (2350, 2800)):
        span(x0, x1, 30, 80, 0, 45, WOOD, "Lobby", "Bench", rough=0.5)
        span(x0, x1, 15, 30, 45, 95, WOOD, "Lobby", "BenchBack", rough=0.5)
    for (x, y) in ((800, 120), (3110, 120), (800, 1010), (3110, 1010)):
        plant_pot(x, y, "Lobby")
    # the doors (locked for the night) and signs
    for x in (1900, 2000):
        span(x - 48, x + 48, 15, 22, 0, 260, WOOD_D, "Lobby", "FrontDoor", rough=0.4)
        box((x + (-38 if x < 1950 else 38), 26, 110), (8, 8, 8), BRASS, "Lobby", "Handle", shape="Sphere", rough=0.25)
    image("T_SignBank", (1950, 17, 305), 90, 520, 137, glow=0.15, folder="Lobby")
    image("T_SignClosed", (1950, 24, 150), 90, 110, 66, glow=0.05, folder="Lobby")
    image("T_SignStaff", (1900, 1100 - T / 2 - 2, 262), -90, 150, 56, glow=0.1, folder="Lobby")
    image("T_PosterSafe", (1350, 1100 - T / 2 - 2, 175), -90, 90, 126, glow=0.05, folder="Lobby")
    image("T_PosterUnity", (2500, 1100 - T / 2 - 2, 175), -90, 90, 126, glow=0.05, folder="Lobby")
    image("T_PosterUnity", (700 + T / 2 + 2, 300, 175), 0, 90, 126, glow=0.05, folder="Lobby")
    image("T_DepositBoxes", (2950, 1100 - T / 2 - 2, 180), -90, 360, 270, glow=0.0, folder="Lobby")
    mesh("SM_Clock", (1900, 1100 - T / 2 - 4, 300), (0, -90, 0), folder="Lobby", collide=False)
    # night lighting: a few warm pools, the rest dark
    for (x, y) in ((1200, 450), (1950, 450), (2700, 450), (1450, 950), (2450, 950)):
        mesh("SM_Lamp", (x, y, BZ), (0, 0, 0), folder="Lobby", collide=False)
        spot((x, y, BZ - 30), (-90, 0), 55, (1.0, 0.82, 0.6), radius=900, outer=62, inner=30, shadows=False, folder="Lobby", label="LobbyLight", scatter=0.25)
    point((1950, 790, 150), 3, (1.0, 0.85, 0.6), radius=450, folder="Lobby", label="CounterLamp", scatter=0.0)

    # ------------------------------------------------------------------------------------------- staff wing
    spawn("NSZone", (BX1 / 2, 1750, 180), 0, "StaffWing", "Wing", {"kind": unreal.NSZoneKind.RESTRICTED, "extent": V(BX1 / 2 + 2, 652, 220)})
    # the vault door, set in the corridor's north wall
    vx, vy, vz = 1675, 1500 - T / 2, 165
    cyl((vx, vy - 14, vz), 280, 30, STEEL, "Wing", "VaultDoor", rot=(0, 0, 90), rough=0.35)
    cyl((vx, vy - 30, vz), 230, 6, "#6E777F", "Wing", "VaultRing", rot=(0, 0, 90), rough=0.35)
    cyl((vx, vy - 38, vz), 70, 20, GOLD, "Wing", "VaultHub", rot=(0, 0, 90), rough=0.25)
    for a in (0, 60, 120):
        box((vx, vy - 44, vz), (190, 8, 10), GOLD, "Wing", "VaultSpoke", rot=(a, 0, 0), rough=0.25)
    image("T_SignVault", (vx, 1500 - T / 2 - 2, 330), -90, 120, 36, glow=0.05, folder="Wing")
    image("T_SignSecurity", (1150, 1500 - T / 2 - 2, 190), -90, 70, 21, glow=0.05, folder="Wing")
    image("T_SignSupply", (2300, 1500 - T / 2 - 2, 190), -90, 70, 21, glow=0.05, folder="Wing")
    image("T_SignChairman", (2930, 1500 - T / 2 - 2, 190), -90, 90, 27, glow=0.05, folder="Wing")
    image("T_PosterSafe", (1450, 1100 + T / 2 + 2, 175), 90, 80, 112, glow=0.03, folder="Wing")
    # hiding places: janitor's lockers along the corridor, and one in the supply room
    for (x, y, yaw) in ((1220, 1500 - T / 2 - 48, -90), (2560, 1500 - T / 2 - 48, -90), (1250, 1100 + T / 2 + 48, 90),
                        (2600, 1100 + T / 2 + 48, 90), (3100, 1100 + T / 2 + 48, 90)):
        spawn("NSHideCloset", (x, y, 0), yaw, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    spawn("NSHideCloset", (2175, BY1 - T / 2 - 48, 0), -90, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    for x in (900, 2000, 3080):
        plant_pot(x, 1150, "Wing")
    # pools of light down the corridor with dark between (where you want to be)
    for x in (1000, 1700, 2400, 3000):
        mesh("SM_Lamp", (x, 1300, BZ), (0, 0, 0), (0.7, 0.7, 0.7), folder="Wing", collide=False)
        spot((x, 1300, BZ - 25), (-90, 0), 55, (1.0, 0.86, 0.66), radius=700, outer=58, inner=26, shadows=False, folder="Wing", label="CorridorLight", scatter=0.25)

    # security office: a wall of monitors and a desk
    mesh("SM_Desk", (1020, BY1 - 90, 0), (0, 90, 0), folder="Security")
    mesh("SM_Chair", (1020, BY1 - 190, 0), (0, 90, 0), folder="Security")
    for i in range(3):
        for j in range(2):
            x = 880 + i * 140
            box((x, BY1 - T / 2 - 12, 160 + j * 85), (120, 10, 75), INK, "Security", "Monitor", rough=0.4)
            box((x, BY1 - T / 2 - 18, 160 + j * 85), (106, 2, 62), "#8EE3FF", "Security", "Screen", glow=0.7, collide=False)
    mesh("SM_Shelf", (740, 1800, 0), (0, 0, 0), folder="Security")
    point((1020, BY1 - 200, 200), 7, (0.55, 0.85, 1.0), radius=700, shadows=True, folder="Security", label="MonitorGlow", scatter=0.0)
    # supply room
    for y in (1650, 1900):
        mesh("SM_Shelf", (2050, y, 0), (0, 0, 0), folder="Supply")
    mesh("SM_Crate", (2280, 1600, 0), (0, 15, 0), folder="Supply")
    mesh("SM_Crate", (2280, 1600, 60), (0, 40, 0), folder="Supply")
    mesh("SM_Bucket", (2260, 2100, 0), (0, 0, 0), folder="Supply")
    point((2175, 1950, 300), 5, (1.0, 0.85, 0.6), radius=650, shadows=True, folder="Supply", label="SupplyBulb", scatter=0.2)
    # the Chairman's office: a big desk, a lamp, books, a rug, the night outside
    span(2760, 2960, 2010, 2100, 0, 76, WOOD_D, "Office", "Desk", rough=0.35)
    span(2750, 2970, 2000, 2110, 76, 82, WOOD, "Office", "DeskTop", rough=0.3)
    cyl((2700 + 120, 2050, 88), 18, 10, "#1E5C3A", "Office", "LampBase", rough=0.3)
    box((2820, 2050, 104), (30, 14, 12), "#1E7A4A", "Office", "LampShade", rough=0.2, glow=0.4, collide=False)
    point((2820, 2050, 110), 6, (1.0, 0.85, 0.55), radius=600, shadows=True, folder="Office", label="DeskLamp", scatter=0.2)
    mesh("SM_Chair", (2860, 2170, 0), (0, -90, 0), folder="Office")
    span(2600, 3100, 1800, 2250, 0, 0.8, "#7A1E2E", "Office", "Rug", rough=0.9, collide=False)
    for y in (1750, 2150):
        mesh("SM_Shelf", (3150, y, 0), (0, 180, 0), folder="Office")
    cyl((2600, 1600, 40), 8, 80, BRASS, "Office", "GlobeStand", rough=0.25)
    box((2600, 1600, 100), (55, 55, 55), "#4A8FC2", "Office", "Globe", shape="Sphere", rough=0.4)
    image("T_NightSky", (2830, BY1 - T / 2 - 2, 210), -90, 420, 190, glow=0.9, folder="Office", label="OfficeWindow")
    span(2615, 3045, BY1 - T / 2 - 6, BY1 - T / 2, 110, 310, WOOD_D, "Office", "WindowFrame", rough=0.4)
    image("T_PosterUnity", (3200 - T / 2 - 2, 1950, 180), 180, 90, 126, glow=0.05, folder="Office")
    plant_pot(3100, 2320, "Office")
    spot((2830, 1950, BZ - 25), (-90, 0), 50, (1.0, 0.86, 0.66), radius=750, outer=62, inner=28, shadows=True, folder="Office", label="OfficeLight", scatter=0.2)
    # a wall-washer over the grilles' side of the room: whoever stands there is lit from the front, seen from the duct
    spot((2560, 2100, BZ - 25), (-62, 0), 45, (1.0, 0.88, 0.7), radius=900, outer=55, inner=24, shadows=False, folder="Office", label="OfficeWash", scatter=0.1)

    # ------------------------------------------------------------------------------------------- people
    def person(label, loc, yaw, body, name, path, speed, pmin, pmax, **extra):
        props = {"body": body, "alien": body + "_Alien", "boss": False, "guard": True, "walk_speed": speed,
                 "display_name": name, "pause_min": pmin, "pause_max": pmax}
        props.update(extra)
        p = spawn("NSSupervisor", loc, yaw, label, "People", props)
        p.set_editor_property("waypoints", [V(*w) for w in path])
        return p
    # Dobbs walks the corridor end to end
    person("GuardDobbs", (820, 1300, 0), 0, "GuardA", "Dobbs", [(820, 1300, 0), (3080, 1300, 0)], 105.0, 2.5, 4.5, torch=True)
    # Pruitt minds the monitors, and now and then steps out to look down the corridor
    person("GuardPruitt", (1020, 2140, 0), 90, "GuardB", "Pruitt", [(1020, 2140, 0), (1020, 1650, 0), (1020, 1330, 0), (1020, 1650, 0)],
           100.0, 3.0, 7.0, torch=True)
    # a third guard (same uniform) loops the supply room and the Chairman's door
    person("GuardMoss", (2170, 1300, 0), 0, "GuardA", "Moss", [(2170, 1300, 0), (2170, 1900, 0), (2170, 1300, 0), (2790, 1330, 0)],
           95.0, 3.0, 5.0, torch=True, body_scale=0.96)
    # the Chairman: desk, the window, past the grilles, the shelves
    person("Chairman", (2860, 2170, 0), -90, "Chairman", "the Chairman", [(2860, 2170, 0), (2650, 2240, 0), (2620, 1900, 0), (3020, 1850, 0), (3050, 2180, 0)],
           85.0, 5.0, 9.0, boss=True, sight_range=950.0, sight_angle=46.0)

    # the navmesh: the whole building (the guards and the Chairman path round the furniture)
    bp.nav_bounds(-15, BX1 + 15, -15, BY1 + 15)

    # ------------------------------------------------------------------------------------------- the job
    spawn("NSMission", (350, 600, 0), 0, "BankJob", "Gameplay", {"checkpoint": V(350, 560, 0), "checkpoint_yaw": 90.0,
                                                     "next_map": "/Game/NightShift/Maps/Lvl_Street"})

    # ------------------------------------------------------------------------------------------- air and grade
    sky = bp.actors.spawn_actor_from_class(unreal.SkyLight, V(1600, 1200, 300))
    sky.set_actor_label("Ambient")
    sky.set_folder_path("Lighting")
    sc = sky.light_component
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", unreal.load_object(None, "/Engine/MapTemplates/Sky/SunsetAmbientCubemap.SunsetAmbientCubemap"))
    sc.set_editor_property("intensity", float(os.environ.get("NS_BANK_AMBIENT", "1.6")))
    sc.set_editor_property("light_color", unreal.Color(r=170, g=175, b=235, a=255))
    fog = bp.actors.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0))
    fog.set_actor_label("Haze")
    fog.set_folder_path("Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.01)
    fc.set_editor_property("fog_height_falloff", 0.2)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.05, 0.05, 0.09, 1))
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.5)
    fc.set_editor_property("volumetric_fog_distance", 4000.0)
    pp = bp.actors.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0))
    pp.set_actor_label("Grade")
    pp.set_folder_path("Lighting")
    pp.set_editor_property("unbound", True)
    s = pp.settings
    for prop, val in (
        ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("auto_exposure_bias", float(os.environ.get("NS_BANK_EXPOSURE", "1.6"))),
        ("bloom_intensity", 0.6),
        ("bloom_threshold", 1.0),
        ("color_saturation", unreal.Vector4(1.1, 1.1, 1.1, 1)),
        ("vignette_intensity", 0.45),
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

    start = bp.actors.spawn_actor_from_class(unreal.PlayerStart, V(350, 520, 100), unreal.Rotator(roll=0, pitch=0, yaw=90))
    start.set_actor_label("Player Start")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", unreal.load_class(None, "/Script/NightShift.NSGameMode"))
    bp.levels.save_current_level()
    unreal.log_warning("bank built: %d actors, missing meshes: %s" % (len(bp.actors.get_all_level_actors()), sorted(set(bp.MISSING))))


build()
