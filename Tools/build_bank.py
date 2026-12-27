"""Builds /Game/NightShift/Maps/Lvl_Bank: Unity Savings & Loan after hours, night two. Run with Tools/bank.ps1.

The job: photograph the Chairman without being caught in the STAFF ONLY wing (docs/BANK.md).

Layout (cm, X east, Y north, the building is 48 x 24 m, ceilings at 3.6 m):

    Y 2400 +----------+-----------+----------+--+-------------+------------+---------+
           | Security |   VAULT   |  Supply  |dB| Chairman's  |  Counting  |  Break  |
           |  office  |           |  (vent)  |  |   office    | room: press|  room   |
    Y 1500 +--door----+-(vault)---+--door----+--+---door------+---door-----+--door---+
           |mech| <-dA  corridor: lockers, guards, pools of light  ->  (east corridor)    |
    Y 1100 +-dA-+--------------------- STAFF ONLY door ---------+--------door-----------+
           |closet|                                             | LOADING DOCK: armored  |
           |(start)|  LOBBY: counter, columns, ropes (public)   | truck, roll-up door,   |
    Y 0    +-------+-------------------- entrance --------------+ the Underground's drain|
           X 0    700                                        3200                     4800

The east wing (Dec 27, Dustin: "build out the bank level a bit more"): the counting room (a money press: the lens shows
what's printed on the bills; walking in starts a "HIDE!" moment: Hale comes in for the night count), the guards' break
room (Hale), and the loading dock with a second drain. The photo sets off a LOCKDOWN (ANSChase "lockdown"): the alarm,
red lights, the STAFF ONLY door locks, every guard sweeps the wing and runs at you on sight; get out through duct A to
the closet, or down the dock's drain.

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
BX2 = 4800              # the east wing (counting room, break room, loading dock)
DOCK_GRATE = (4550, 950)
CONCRETE, CONCRETE_L = "#8C8A85", "#77756F"
CASH = "#5E8C5A"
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


def east_wing():
    """The counting room, the break room, the loading dock, the east corridor, and the alarm."""
    F = "EastWing"
    # --- the east corridor: lamps, a locker, a plant
    for x in (3600, 4350):
        mesh("SM_Lamp", (x, 1300, BZ), (0, 0, 0), (0.7, 0.7, 0.7), folder=F, collide=False)
        spot((x, 1300, BZ - 25), (-90, 0), 55, (1.0, 0.86, 0.66), radius=700, outer=58, inner=26, shadows=False, folder=F, label="CorridorLight", scatter=0.25)
    spawn("NSHideCloset", (3780, 1100 + T / 2 + 48, 0), 90, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    plant_pot(4720, 1180, F)
    image("T_PosterTrust", (BX2 - T / 2 - 2, 1300, 175), 180, 90, 126, glow=0.03, folder=F)
    span(BX1 - T / 2 - 4, BX1 + T / 2 + 4, 1140, 1160, 0, 255, WOOD_D, F, "DoorFrame", rough=0.4)
    span(BX1 - T / 2 - 4, BX1 + T / 2 + 4, 1440, 1460, 0, 255, WOOD_D, F, "DoorFrame", rough=0.4)
    span(BX1 - T / 2 - 4, BX1 + T / 2 + 4, 1140, 1460, 245, 262, WOOD_D, F, "DoorFrame", rough=0.4)

    # --- the counting room (X 3215..4085, Y 1515..2385): tables of cash, counting machines, carts, and the press
    C = "CountingRoom"
    span(3330, 3770, 1860, 2040, 0, 82, WOOD_D, C, "CountTable", rough=0.4)
    span(3320, 3780, 1850, 2050, 82, 88, "#D9D2BF", C, "CountTableTop", rough=0.5)
    for x in (3420, 3680):
        box((x, 1950, 104), (44, 34, 30), STEEL, C, "CountingMachine", rough=0.35)
        box((x, 1932, 112), (30, 2, 10), "#7CFFB0", C, "CountDisplay", glow=1.2, collide=False)
        for k in range(4):
            box((x + 40 + (k % 2) * 18, 1990 - (k // 2) * 24, 92 + 4 * (k % 3)), (16, 7, 8 + 4 * (k % 3)), CASH, C, "Cash", rough=0.8, collide=False)
    for (cx, cy) in ((3310, 2280), (3960, 1640)):
        span(cx - 55, cx + 55, cy - 35, cy + 35, 35, 40, STEEL, C, "Cart", rough=0.4)
        for dx in (-45, 45):
            for dy in (-25, 25):
                cyl((cx + dx, cy + dy, 18), 4, 36, INK, C, "CartLeg", rough=0.4)
        for i in range(12):
            box((cx - 36 + (i % 4) * 24, cy - 18 + ((i // 4) % 2) * 36, 46 + (i // 8) * 10), (22, 32, 10), CASH, C, "CashBrick", rough=0.8)
    # the press: rollers, a glowing slot, sheets of fresh bills feeding out. The lens sees what's printed on them.
    px, py = 3880, 2230
    press = span(px - 110, px + 110, py - 70, py + 70, 0, 150, "#3A4048", C, "MoneyPress", rough=0.35)
    press.set_editor_property("tags", ["photo:press"])
    parts = [cyl((px, py, dz), d, 200, STEEL, C, "PressRoller", rot=(90, 0, 0), rough=0.3) for (dz, d) in ((158, 40), (196, 34))]
    parts.append(box((px, py - 72, 120), (150, 3, 14), "#9CFFB8", C, "PressSlot", glow=0.8, collide=False))
    parts.append(span(px - 70, px + 70, py - 160, py - 72, 96, 98, "#CFE8C8", C, "FreshSheets", rough=0.6, collide=False))
    # what the lens sees on the fresh bills: their writing in a ring and a face with too many eyes (scene captures only)
    lens = [span(px - 66, px + 66, py - 156, py - 76, 98.5, 99.5, "#7A2BD6", C, "LensBills", glow=1.2, collide=False)]
    for (ex, ey, r) in ((0, -116, 14), (-22, -104, 8), (22, -104, 8), (-14, -132, 6), (14, -132, 6), (-40, -118, 5), (40, -118, 5)):
        lens.append(box((px + ex, py + ey, 101), (r * 2, r * 2, r), "#F4F0FF", C, "LensEye", shape="Sphere", glow=0.4, collide=False))
        lens.append(box((px + ex, py + ey - r * 0.2, 101 + r * 0.45), (r * 0.9, r * 0.9, r * 0.5), "#16101E", C, "LensPupil", shape="Sphere", collide=False))
    for a in lens:
        a.static_mesh_component.set_editor_property("visible_in_scene_capture_only", True)
        a.static_mesh_component.set_cast_shadow(False)
    parts += lens
    for a in parts:    # (any of it in the picture counts: the slot and the sheets stand in front of the body)
        a.set_editor_property("tags", ["photo:press"])
    point((px, py - 130, 130), 1.5, (0.6, 1.0, 0.7), radius=380, folder=C, label="PressGlow", scatter=0.0)
    image("T_PosterUnityCity", (BX1 + T / 2 + 2, 1950, 190), 0, 120, 168, glow=0.05, folder=C)
    mesh("SM_Clock", (3650, BY1 - T / 2 - 4, 290), (0, 90, 0), folder=C, collide=False)
    spawn("NSHideCloset", (BX1 + T / 2 + 48, 1700, 0), 0, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    spawn("NSHideCloset", (4085 - 48, 1980, 0), 180, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    for x in (3450, 3750):
        mesh("SM_Lamp", (x, 1950, BZ), (0, 0, 0), (0.7, 0.7, 0.7), folder=C, collide=False)
    point((3600, 1950, 300), 9, (0.85, 0.95, 1.0), radius=750, shadows=True, folder=C, label="CountLight", scatter=0.1)

    # --- the break room (X 4115..4785, Y 1515..2385): a table, a vending machine, coffee, a TV, Hale on his break
    B = "BreakRoom"
    cyl((4450, 1900, 37), 120, 74, WOOD, B, "BreakTable", rough=0.5)
    cyl((4450, 1900, 76), 128, 4, "#E9DFC9", B, "BreakTableTop", rough=0.5)
    mesh("SM_Chair", (4450, 1780, 0), (0, 90, 0), folder=B)
    mesh("SM_Chair", (4450, 2020, 0), (0, -90, 0), folder=B)
    span(4700, 4785, 1560, 1700, 0, 190, "#B8282E", B, "VendingMachine", rough=0.4)
    box((4698, 1630, 125), (2, 110, 100), "#FFE6A0", B, "VendingGlass", glow=1.0, collide=False)
    span(4180, 4620, BY1 - T / 2 - 70, BY1 - T / 2, 0, 90, WOOD, B, "Counter", rough=0.45)
    span(4170, 4630, BY1 - T / 2 - 75, BY1 - T / 2, 90, 96, "#E9DFC9", B, "CounterTop", rough=0.4)
    box((4300, BY1 - 60, 118), (26, 22, 40), INK, B, "CoffeeMaker", rough=0.3)
    cyl((4300, BY1 - 75, 106), 14, 18, "#5A3A22", B, "CoffeePot", rough=0.2, collide=False)
    span(4130, 4210, 2250, BY1 - T / 2, 0, 180, "#DDE6E6", B, "Fridge", rough=0.3)
    image("T_ScreenHappy", (4450, BY1 - T / 2 - 2, 230), -90, 160, 90, glow=1.2, folder=B, label="BreakTV")
    span(4250, 4290, 1560, 1840, 0, 45, "#4A5A8A", B, "Couch", rough=0.9)
    span(4210, 4250, 1560, 1840, 0, 85, "#4A5A8A", B, "CouchBack", rough=0.9)
    point((4450, 1950, 290), 7, (1.0, 0.8, 0.55), radius=700, shadows=True, folder=B, label="BreakLight", scatter=0.2)
    point((4450, 2250, 200), 2.5, (0.6, 0.8, 1.0), radius=350, folder=B, label="TVGlow", scatter=0.0)

    # --- the loading dock (X 3215..4785, Y 15..1085): the armored truck, the roll-up door, pallets, the drain
    D = "Dock"
    # yellow lines: the truck's bay and the walkway
    for (x0, x1, y0, y1) in ((3700, 4785, 200, 210), (3700, 4785, 700, 710), (3700, 3710, 200, 710)):
        span(x0, x1, y0, y1, 0, 0.7, "#E2BE45", D, "SafetyLine", rough=0.7, collide=False)
    # the truck: an armoured box, a cab facing the roll-up door, wheels, a gold stripe
    span(3760, 4320, 230, 680, 40, 280, "#4A5548", D, "TruckBody", rough=0.45)
    span(3755, 4325, 225, 685, 150, 165, GOLD, D, "TruckStripe", rough=0.3)
    span(4320, 4560, 250, 660, 40, 230, "#4A5548", D, "TruckCab", rough=0.45)
    span(4555, 4562, 290, 620, 140, 215, "#22303C", D, "TruckWindshield", rough=0.1)
    for x in (3880, 4180, 4460):
        for y in (240, 670):
            cyl((x, y, 40), 80, 34, INK, D, "TruckWheel", rot=(0, 0, 90), rough=0.8)
    span(3752, 3760, 260, 650, 60, 260, "#3E473C", D, "TruckDoors", rough=0.5)
    # the roll-up door in the east wall, ribbed
    span(BX2 - T / 2 - 8, BX2 - T / 2, 200, 760, 0, 330, "#8A949C", D, "RollUpDoor", rough=0.5)
    for z in range(20, 330, 28):
        span(BX2 - T / 2 - 11, BX2 - T / 2 - 8, 200, 760, z, z + 5, "#6E777F", D, "RollUpRib", rough=0.5, collide=False)
    for y in (190, 770):
        span(BX2 - T / 2 - 14, BX2 - T / 2, y - 10, y + 10, 0, 340, "#E2BE45", D, "DoorPost", rough=0.5)
    # pallets of sacks
    for (x, y) in ((3350, 180), (3350, 520), (3550, 180)):
        span(x - 55, x + 55, y - 55, y + 55, 0, 14, "#9A7A52", D, "Pallet", rough=0.8)
        for i in range(5):
            box((x - 25 + (i % 3) * 25, y - 15 + (i // 3) * 30, 32 + (i // 3) * 8), (34, 34, 34), "#C9B48A", D, "CashSack", shape="Sphere", rough=0.9)
    mesh("SM_Barrel", (3300, 1000, 0), (0, 20, 0), folder=D)
    mesh("SM_Crate", (4700, 980, 0), (0, 5, 0), folder=D)
    spawn("NSHideCloset", (3500, T / 2 + 48, 0), 90, "Locker", "Hide", {"width": 110.0, "depth": 95.0})
    # the Underground's way out: a drain in the dock floor (a stop on the tunnels too)
    spawn("NSGrate", (DOCK_GRATE[0], DOCK_GRATE[1], 0), 90, "DockGrate", D,
          {"size": 100.0, "contact": "bankjob", "stop_id": "bank_dock", "stop_name": "Unity Savings & Loan: the loading dock",
           "arrive_yaw": 180.0})
    spot((4100, 550, BZ - 20), (-90, 0), 60, (1.0, 0.72, 0.42), radius=1100, outer=70, inner=30, shadows=True, folder=D, label="DockLamp", scatter=0.4)
    spot((4550, 950, BZ - 20), (-90, 0), 18, (1.0, 0.72, 0.42), radius=600, outer=40, inner=18, shadows=False, folder=D, label="DrainLamp", scatter=0.2)
    mesh("SM_Lamp", (4100, 550, BZ), (0, 0, 0), (0.8, 0.8, 0.8), folder=D, collide=False)

    # --- the alarm: red beacons down the corridors that spin while it's going (ANSChase "lockdown" turns them on)
    for x in (1350, 2600, 3550, 4450):
        box((x, 1300, BZ - 10), (22, 22, 16), "#FF2A2A", "Alarm", "AlarmBeacon", glow=0.6, collide=False)
        a = spot((x, 1300, BZ - 30), (-30, 0), 120, (1.0, 0.08, 0.05), radius=1100, outer=28, inner=12, shadows=False, folder="Alarm", label="AlarmLight", scatter=0.6)
        a.root_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        a.set_editor_property("tags", ["AlarmLight"])


def chases():
    """The night count (a HIDE moment in the counting room) and the lockdown after the photo (a HUNT)."""
    def vecs(pts):
        return [V(*(p + (0,) * (3 - len(p)))) for p in pts]
    c = spawn("NSChase", (3650, 1950, 0), 0, "ChaseCounting", "Gameplay", {
        "id": "counting", "kind": unreal.NSChaseKind.HIDE, "chasers": ["Hale"], "countdown": 7.0,
        "sweep_speed": 175.0, "sweep_look": 2.4, "sweep_sight": 1100.0,
        "trigger_at": V(3650, 1950, 0), "trigger_extent": V(400, 400, 250), "trigger_step": 1,
        "start_who": "Hale", "start_line": "(whistling) ...night count, night count...",
        "start_toast": "Footsteps in the corridor, coming this way... HIDE!",
        "sweep_lines": "Four hundred thousand and one... four hundred thousand and two...|Count's off again. Somebody's been in here.|Who left the press running?|Smells like mop water in here.",
        "done_toast": "...he's gone back to his coffee. Close one.",
        "objective": "He saw you! RUN: break his line of sight, then hide"})
    c.set_editor_property("sweep", vecs([(3550, 1800), (3880, 2080), (3350, 2100), (3600, 1650)]))
    h = spawn("NSChase", (2410, 1950, 0), 0, "ChaseLockdown", "Gameplay", {
        "id": "lockdown", "kind": unreal.NSChaseKind.HUNT, "chasers": ["Dobbs", "Pruitt", "Moss", "Hale"],
        "run_speed": 450.0, "sweep_speed": 215.0, "sweep_look": 1.8, "sweep_sight": 1300.0, "search_secs": 5.0,
        "safe_hold": 1.0, "safe_label": "Mole and Pip lift the grate...", "safe_radius": 130.0,
        "alarm": True, "start_who": "the Chairman", "start_line": "Someone is in my WALLS. Lock. It. DOWN.",
        "start_toast": "LOCKDOWN! The STAFF ONLY door's locked. Get OUT.",
        "objective": "LOCKDOWN. Get out: the drain in the loading dock, or duct A back to your closet",
        "sweep_lines": "Check the lockers!|He's in here somewhere.|Nobody leaves till we find him.|Sweep the corridor!",
        "caught_text": "CAUGHT"})
    h.set_editor_property("sweep", vecs([(1000, 1300), (2170, 1850), (2900, 1300), (3700, 1300), (4000, 600), (3600, 1900),
                                         (2000, 1300), (4450, 1300), (1020, 1900), (3300, 800)]))
    h.set_editor_property("safe_points", vecs([DOCK_GRATE]))


def build():
    if not bp.levels.new_level(MAP):
        raise RuntimeError("could not create " + MAP)

    # ------------------------------------------------------------------------------------------- shell
    # marble in the public half (the closet's grate is a real hole), green carpet in the staff wing
    bp.floor_with_holes(-15, BX1 + 15, -15, 1100, -20, 0, MARBLE, GRATES, bp.HOLE, grid=100, grout=MARBLE_GROUT, rough=0.22, line=1.0)
    span(-15, BX2 + 15, 1100, BY1 + 15, -20, 0, CARPET, "Shell", "Carpet", rough=0.95)
    bp.floor_with_holes(BX1, BX2 + 15, -15, 1100, -20, 0, CONCRETE, [DOCK_GRATE], bp.HOLE, grid=100, grout=CONCRETE_L, rough=0.8, line=1.2)
    span(-15, BX2 + 15, -15, BY1 + 15, BZ, BZ + 20, "#CFC6B2", "Shell", "Ceiling", rough=0.9)
    # outer walls
    wall("y", 0, -15, BX2 + 15, label="WallSouth")
    wall("y", BY1, -15, BX2 + 15, style="wing", label="WallNorth")
    wall("x", 0, 0, BY1, label="WallWest")
    wall("x", BX2, 0, BY1, style="wing", label="WallEast")
    # the old east wall, inside now: the lobby | the dock, a wide doorway into the east corridor, the office | counting room
    wall("x", BX1, 0, BY1, gaps=[(1150, 1450, 0, 250)], style="wing", label="WallEastWing")
    # the closet (and the restrooms nobody uses, behind it)
    wall("y", 400, 0, 700, label="ClosetSouth")
    wall("x", 700, 0, 1100, gaps=[(640, 760, 0, 225)], label="ClosetEast")
    # lobby | staff wing: the STAFF ONLY door, and the closet's vent into duct A
    wall("y", 1100, 0, BX1, gaps=[(1840, 1960, 0, 225), (310, 390, 0, 75)], label="WingSouth")
    # the mechanical space west of the corridor (duct A runs through it), exit vent into the corridor
    wall("x", 700, 1100, 1500, gaps=[(1280, 1360, 0, 75)], style="wing", label="MechEast")
    # the east wing: corridor | counting room, break room; corridor | dock; counting room | break room
    wall("y", 1500, BX1, BX2, gaps=[(3460, 3580, 0, 225), (4390, 4510, 0, 225)], style="wing", label="EastRooms")
    wall("y", 1100, BX1, BX2, gaps=[(3940, 4060, 0, 225)], style="wing", label="EastDock")
    wall("x", 4100, 1500, BY1, style="wing", label="CountBreak")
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
                                                                "color": unreal.LinearColor(0.55, 0.12, 0.12, 1), "tags": ["Lockdown"]})
    for (x, y, sign) in ((3520, 1500, "COUNT ROOM"), (4450, 1500, "BREAK ROOM"), (4000, 1100, "DOCK")):
        spawn("NSDoor", (x, y, 0), 90, sign.title().replace(" ", "") + "Door", "Doors", {"width": 120.0, "height": 222.0, "sign": sign,
                                                                                         "color": unreal.LinearColor(0.32, 0.2, 0.12, 1) if y == 1500 else unreal.LinearColor(0.35, 0.38, 0.4, 1)})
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
    spawn("NSZone", (BX2 / 2, 1750, 180), 0, "StaffWing", "Wing", {"kind": unreal.NSZoneKind.RESTRICTED, "extent": V(BX2 / 2 + 2, 652, 220)})
    spawn("NSZone", ((BX1 + BX2) / 2, 550, 180), 0, "Dock", "Dock", {"kind": unreal.NSZoneKind.RESTRICTED, "extent": V((BX2 - BX1) / 2, 552, 220)})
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
    # Hale, on his break: the table, the coffee, the couch (he does the night count in the counting room)
    person("GuardHale", (4380, 1680, 0), 90, "GuardB", "Hale", [(4380, 1680, 0), (4330, 2160, 0), (4600, 1760, 0)],
           90.0, 6.0, 12.0, torch=False, sight_range=950.0, body_scale=1.04)
    # the Chairman: desk, the window, past the grilles, the shelves
    person("Chairman", (2860, 2170, 0), -90, "Chairman", "the Chairman", [(2860, 2170, 0), (2650, 2240, 0), (2620, 1900, 0), (3020, 1850, 0), (3050, 2180, 0)],
           85.0, 5.0, 9.0, boss=True, sight_range=950.0, sight_angle=46.0)

    east_wing()

    # the navmesh: the whole building (the guards and the Chairman path round the furniture)
    bp.nav_bounds(-15, BX2 + 15, -15, BY1 + 15)

    # ------------------------------------------------------------------------------------------- the job
    spawn("NSMission", (350, 600, 0), 0, "BankJob", "Gameplay", {"checkpoint": V(350, 560, 0), "checkpoint_yaw": 90.0,
                                                     "next_map": "/Game/NightShift/Maps/Lvl_Street", "escape_chase": "lockdown",
                                                     "extra_exits": [V(DOCK_GRATE[0], DOCK_GRATE[1], 0)]})
    chases()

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
