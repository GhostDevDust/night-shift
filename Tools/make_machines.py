"""Writes Data/machines/oil.json (the seed oil refinery) and Data/machines/lab.json (the Natural Flavors lab): what each
NSMachine is made of, what moves and when, what flows through it. Positions are in each machine's own frame and
match the meshes' docstrings in Tools/factory_meshes.py. The level (build_plant.py) places the machines.

  python Tools/make_machines.py

The JSON can be edited by hand while the game runs and reloaded with `ns.Machines reload`; this script is the source
for it, though (run it again and hand edits are gone). docs/MACHINES.md has the format.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Data", "machines")

SEED_COLS = ["#2b2321", "#f2c230", "#f5f1e6", "#e3c98f", "#5b5f66", "#f7f3e4", "#7a4a2a", "#c9a874"]
SEED_MIX = "#c9a24a"
FLAKE = "#d8b45a"
CAKE = "#8a6a3a"
CRUDE = "#3b2614"
AMBER = "#9a6a2a"
BLEACHED = "#d6cc94"
GOLD = "#f2c14e"
STEAM = "#f4f4f0"
STEEL = "#a9b4bd"
POWDER = "#f6efe0"


def v(*a):
    return [round(float(x), 2) for x in a]


def gauge(at, angle=30.0, hz=0.15, jitter=5.0, base=0.0, face_out=-1, rock=None):
    """A dial on a face pointing -Y (face_out=-1) or +Y, and its needle wobbling about `base` degrees."""
    x, y, z = at
    yaw = 0 if face_out < 0 else 180
    needle = {"mesh": "SM_GaugeNeedle", "at": v(x, y + 3.4 * face_out, z), "rot": v(base, yaw, 0)}
    needle["rock"] = rock or {"axis": v(0, 1, 0), "angle": angle, "hz": hz, "jitter": jitter}
    return [{"mesh": "SM_Gauge", "at": v(x, y, z), "rot": v(0, yaw, 0)}, needle]


def coupling(at, scale=0.35, rate=90.0, window=None):
    """A small gear turning on top of a drive, axle up (the gear mesh's axle is Y: roll it 90)."""
    spin = {"axis": v(0, 1, 0), "rate": rate}
    if window:
        spin["window"] = window
    return {"mesh": "SM_Gear", "at": v(*at), "rot": v(0, 0, 90), "scale": scale, "spin": spin}


def arc(cx, cz, r, a0, a1, n=8, y=0.0):
    return [v(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y,
              cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def inc(t, up=0.0):
    a = math.radians(40.0)
    return v(t * math.cos(a) - math.sin(a) * up, 0, 78 + t * math.sin(a) + math.cos(a) * up)


# ================================================================================================= the refinery
oil = {}

# 1 BLEND: eight bins over a screw trough to the elevator's boot (toward -X)
bins = {"period": 4.0, "parts": [
    {"mesh": "SM_SeedBins", "collide": True},
    {"mesh": "SM_Auger", "at": v(-45, 0, 145), "spin": {"axis": v(1, 0, 0), "rate": -540}},
], "flows": [], "fx": [], "sounds": [
    {"name": "S_Rattle", "loop": True, "at": v(-45, 0, 150), "volume": 0.35, "range": 1400},
    {"name": "S_Rumble", "loop": True, "at": v(-380, 0, 120), "volume": 0.18, "pitch": 1.3, "range": 1200},
]}
for k, col in enumerate((SEED_COLS[0], SEED_COLS[1], SEED_COLS[3], SEED_COLS[6])):
    bins["flows"].append({"shape": "Sphere", "size": v(3.4, 2.6, 2.2), "color": col, "rough": 0.5,
                          "path": [v(300, -3, 157), v(-418, -3, 157)], "speed": 42, "gap": 11, "seed": 11 + k,
                          "jitter": v(4, 6, 1.5), "random_yaw": True, "shadow": False})
for i, col in enumerate(SEED_COLS):
    x = 280 - 80 * i
    bins["fx"].append({"kind": "drip", "at": v(x, 0, 173), "radius": 3, "rate": 9, "size": 0.028, "color": col, "rough": 0.5,
                       "gravity": 500, "kill_z": 152, "max": 20})
oil["bins"] = bins

# the bucket elevator: buckets up the +X run, over the head, down the -X run, round the boot
up = [v(24, 0, 120), v(24, 0, 690)]
loop_path = up + arc(0, 690, 24, 0, 180)[1:] + [v(-24, 0, 120)] + arc(0, 120, 24, 180, 360)[1:-1]
oil["elevator"] = {"period": 4.0, "parts": [
    {"mesh": "SM_BucketElevator", "collide": True},
    {"mesh": "SM_Pulley", "at": v(0, -14, 690), "scale": 0.7, "spin": {"axis": v(0, 1, 0), "rate": -143}},
    {"mesh": "SM_Pulley", "at": v(0, -14, 120), "scale": 0.7, "spin": {"axis": v(0, 1, 0), "rate": -143}},
], "flows": [
    {"mesh": "SM_ElevBucket", "path": loop_path, "loop": True, "speed": 60, "gap": 38, "side": v(0, 1, 0),
     "shadow": True,
     "layers": [{"shape": "Sphere", "size": v(13, 19, 7), "color": SEED_MIX, "offset": v(3, 0, -9), "from": 0, "until": 575}]},
], "sounds": [{"name": "S_Rattle", "loop": True, "at": v(0, 0, 400), "volume": 0.3, "pitch": 0.8, "range": 1300}]}

# 2 FLAKE: two rollers turn into each other; seeds fall into the nip, flakes drop onto the tray and out the -X side
oil["flaker"] = {"period": 3.0, "parts": [
    {"mesh": "SM_Flaker", "collide": True},
    {"mesh": "SM_FlakeRoller", "at": v(-47, 0, 175), "spin": {"axis": v(0, 1, 0), "rate": 160}},
    {"mesh": "SM_FlakeRoller", "at": v(47, 0, 175), "spin": {"axis": v(0, 1, 0), "rate": -160}},
    {"mesh": "SM_Gear", "at": v(-47, -70, 175), "spin": {"axis": v(0, 1, 0), "rate": 160}},
    {"mesh": "SM_Gear", "at": v(47, -70, 175), "spin": {"axis": v(0, 1, 0), "rate": -160, "start": 11.25}},
    {"mesh": "SM_Pulley", "at": v(47, -88, 175), "scale": 0.93, "spin": {"axis": v(0, 1, 0), "rate": -160}},
    {"mesh": "SM_Pulley", "at": v(205, -88, 70), "scale": 0.5, "spin": {"axis": v(0, 1, 0), "rate": -300}},
], "flows": [
    {"shape": "Sphere", "size": v(3, 2.4, 2.2), "color": SEED_MIX, "path": [v(0, 0, 316), v(0, 0, 222)], "speed": 140,
     "gap": 4, "jitter": v(5, 30, 0), "random_yaw": True},
    {"shape": "Sphere", "size": v(7, 6, 1.1), "color": FLAKE, "rough": 0.7,
     "path": [v(0, 0, 128), v(0, 0, 96), v(-70, 0, 86), v(-160, 0, 71)], "speed": 70, "gap": 5, "jitter": v(2, 30, 0.4),
     "random_yaw": True, "shrink": 12},
], "sounds": [
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 180), "volume": 0.35, "pitch": 0.9, "range": 1600},
    {"name": "S_Rattle", "loop": True, "at": v(0, 0, 200), "volume": 0.2, "pitch": 1.3, "range": 900},
]}

# the incline conveyor up to the cooker (its +X is the way it climbs)
oil["incline"] = {"period": 2.0, "parts": [{"mesh": "SM_InclineConveyor", "collide": True}], "flows": [
    {"shape": "Sphere", "size": v(7, 6, 1.1), "color": FLAKE, "rough": 0.7, "path": [inc(-6, 2), inc(535, 2)],
     "speed": 55, "gap": 5, "jitter": v(0, 18, 0), "random_yaw": True, "grow": 10},
    {"shape": "Cube", "size": v(2.5, 56, 3.5), "color": "#3a3f46", "path": [inc(0, 1.2), inc(535, 1.2)], "speed": 55,
     "gap": 45, "align": True, "side": v(0, 1, 0)},
]}

# 3 COOK: a stack of steam kettles, the drive turning on top, steam out of the stacks
oil["cooker"] = {"period": 6.0, "parts": [
    {"mesh": "SM_Cooker", "collide": True},
    coupling((0, 0, 462), 0.35, 70),
] + gauge((0, -110, 228), angle=18, hz=0.11, jitter=4, base=35), "fx": [
    {"kind": "puff", "at": v(-38, 48, 468), "dir": v(0, 0, 1), "speed": 60, "spread": 12, "rate": 2.5, "life": 1.8,
     "size": v(0.08, 0.38), "color": STEAM},
    {"kind": "puff", "at": v(36, -52, 463), "dir": v(0.2, 0, 1), "speed": 120, "spread": 18, "rate": 18, "life": 1.4,
     "size": v(0.1, 0.45), "color": STEAM, "window": v(0.55, 0.68)},
], "sounds": [
    {"name": "S_Hiss", "t": 0.55, "at": v(36, -52, 460), "volume": 0.35, "range": 1600},
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 300), "volume": 0.2, "pitch": 0.7, "range": 1200},
]}

# 4 PRESS: the screw turns in its cage, oil drips out, press cake comes out the end into the cart
press = {"period": 2.4, "parts": [
    {"mesh": "SM_Expeller", "collide": True},
    {"mesh": "SM_PressScrew", "at": v(-10, 0, 135), "spin": {"axis": v(1, 0, 0), "rate": -240}},
    {"mesh": "SM_Pulley", "at": v(215, -66, 205), "spin": {"axis": v(0, 1, 0), "rate": -110}},
    {"mesh": "SM_Pulley", "at": v(330, -66, 70), "scale": 0.42, "spin": {"axis": v(0, 1, 0), "rate": -265}},
    {"mesh": "SM_CakeCart", "at": v(-290, 0, 0), "collide": True},
], "flows": [
    {"shape": "Cube", "size": v(8, 6, 3), "color": CAKE, "path": [v(-205, 0, 128), v(-232, 0, 118), v(-268, 0, 78), v(-285, 0, 70)],
     "speed": 34, "gap": 13, "tumble": 160, "random_yaw": True, "jitter": v(2, 8, 1), "shrink": 8},
], "fx": [], "sounds": [
    {"name": "S_Rumble", "loop": True, "at": v(200, 0, 150), "volume": 0.4, "pitch": 0.8, "range": 1800},
    {"name": "S_Drip", "t": 0.2, "at": v(-40, 0, 80), "volume": 0.18, "range": 700},
    {"name": "S_Drip", "t": 0.65, "at": v(60, 0, 80), "volume": 0.15, "pitch": 0.9, "range": 700},
]}
for x in (-125, -55, 15, 85):
    press["fx"].append({"kind": "drip", "at": v(x, 0, 98), "radius": 6, "rate": 2.2, "size": 0.04, "color": CRUDE,
                        "rough": 0.15, "kill_z": 74})
oil["press"] = press

# 5 SOLVENT BATH: the extractor's carousel turns; miscella bubbles in the sight glass; a relief valve sighs
oil["extractor"] = {"period": 8.0, "parts": [
    {"mesh": "SM_Extractor", "collide": True},
    coupling((0, 0, 530), 0.42, 36),
    {"shape": "Cube", "size": v(10, 2, 130), "at": v(-70, -173.5, 230), "color": AMBER, "glow": 0.6, "rough": 0.2},
], "flows": [
    {"shape": "Sphere", "size": 2.4, "color": "#e0b878", "glow": 0.6, "path": [v(-70, -175, 170), v(-70, -175, 292)],
     "speed": 22, "gap": 16, "jitter": v(3, 0, 0)},
], "fx": [
    {"kind": "puff", "at": v(-90, 60, 520), "dir": v(0, 0, 1), "speed": 140, "spread": 16, "rate": 20, "life": 1.2,
     "size": v(0.06, 0.3), "color": "#e9f0f0", "window": v(0.8, 0.88)},
], "sounds": [
    {"name": "S_Hiss", "t": 0.8, "at": v(-90, 60, 500), "volume": 0.3, "pitch": 1.2, "range": 1600},
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 250), "volume": 0.18, "pitch": 0.55, "range": 1400},
]}

# the desolventizer-toaster: a smaller stack cooker that cooks the hexane back out of the meal
oil["toaster"] = {"period": 7.0, "parts": [
    {"mesh": "SM_Cooker", "scale": 0.75, "collide": True},
    coupling((0, 0, 347), 0.27, 60),
], "fx": [
    {"kind": "puff", "at": v(-28.5, 36, 352), "dir": v(0, 0, 1), "speed": 55, "spread": 10, "rate": 2, "life": 1.6,
     "size": v(0.06, 0.3), "color": STEAM},
    {"kind": "puff", "at": v(27, -39, 348), "dir": v(0, 0, 1), "speed": 100, "spread": 16, "rate": 16, "life": 1.3,
     "size": v(0.08, 0.36), "color": STEAM, "window": v(0.3, 0.42)},
], "sounds": [{"name": "S_Hiss", "t": 0.3, "at": v(27, -39, 345), "volume": 0.28, "pitch": 0.9, "range": 1400}]}

# a process tank with a sight glass in the colour of what's in it, its mixer turning, bubbles rising
def tank(col, glow, bubble, rate=50.0):
    return {"period": 5.0, "parts": [
        {"mesh": "SM_ProcessTank", "collide": True},
        coupling((0, 0, 356), 0.3, rate),
        {"shape": "Cube", "size": v(10, 2, 132), "at": v(0, -78.5, 190), "color": col, "glow": glow, "rough": 0.2},
    ], "flows": [
        {"shape": "Sphere", "size": 2.2, "color": bubble, "glow": glow + 0.2, "path": [v(0, -80, 128), v(0, -80, 252)],
         "speed": 18, "gap": 19, "jitter": v(3, 0, 0)},
    ], "sounds": [{"name": "S_Rumble", "loop": True, "at": v(0, 0, 330), "volume": 0.12, "pitch": 1.6, "range": 900}]}


oil["crude"] = tank(CRUDE, 0.25, "#6a4a2a")

# 6 DEGUM: lye goes in, the separator spins the gums out as soapstock
degum = {"period": 3.0, "parts": [
    {"mesh": "SM_Separator", "collide": True},
    {"mesh": "SM_SepBowl", "at": v(0, 0, 168), "spin": {"axis": v(0, 0, 1), "rate": 720}},
    {"mesh": "SM_Barrel", "at": v(-125, 0, 0), "collide": True},
    {"mesh": "SM_Barrel", "at": v(30, 120, 0), "color": "#e8e3d0", "rough": 0.5, "collide": True},
    {"shape": "Cylinder", "size": v(16, 16, 22), "at": v(30, 120, 103), "color": "#2e3c6e"},
    {"shape": "Cylinder", "size": v(5, 5, 30), "at": v(30, 120, 122), "color": STEEL, "rough": 0.3,
     "move": {"by": v(0, 0, 10), "hz": 1.0}},
], "fx": [
    {"kind": "stream", "at": v(-93, 0, 101), "to": v(-118, 0, 92), "width": 3.2, "color": "#7a5a20", "wobble": 0.25},
], "sounds": [
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 170), "volume": 0.3, "pitch": 2.1, "range": 1300},
    {"name": "S_Chug", "t": 0.0, "at": v(30, 120, 120), "volume": 0.1, "pitch": 1.6, "range": 700},
    {"name": "S_Chug", "t": 0.33, "at": v(30, 120, 120), "volume": 0.1, "pitch": 1.6, "range": 700},
    {"name": "S_Chug", "t": 0.66, "at": v(30, 120, 120), "volume": 0.1, "pitch": 1.6, "range": 700},
]}
oil["degum"] = degum

# 7 BLEACH: grey clay goes into the oil...
bleach = tank("#8f8a6a", 0.35, "#c9c3a0", rate=80)
bleach["parts"] += [
    {"shape": "Cylinder", "size": v(18, 18, 26), "at": v(-30, 35, 318), "color": "#6c7882"},
    {"shape": "Cone", "size": v(80, 80, 66), "at": v(-30, 35, 364), "rot": v(180, 0, 0), "color": "#9aa0a4", "rough": 0.8},
    {"shape": "Sphere", "size": v(74, 74, 22), "at": v(-30, 35, 398), "color": "#b8bcbe", "rough": 0.95},
]
oil["bleach"] = bleach

# ...and the filter press squeezes it back out: plates open one after another, cakes of spent clay drop
fp = {"period": 10.0, "parts": [
    {"mesh": "SM_FilterPress", "collide": True},
    {"mesh": "SM_FilterPlate", "at": v(130, 0, 140), "repeat": {"count": 10, "step": v(-9, 0, 0), "move": v(-21, 0, 0),
                                                              "delay": 0.012},
     "move": {"by": v(0, 0, 0), "window": v(0.45, 0.95), "ease": v(0.3, 0.25)}},
    {"shape": "Cylinder", "size": v(9, 9, 70), "at": v(170, 0, 140), "rot": v(90, 0, 0), "color": "#d9e0e6", "rough": 0.2,
     "move": {"by": v(30, 0, 0), "window": v(0.42, 0.97), "ease": v(0.2, 0.2)}},
], "fx": [], "sounds": [
    {"name": "S_Thunk", "t": 0.45, "at": v(150, 0, 140), "volume": 0.35, "pitch": 0.8, "range": 1500},
    {"name": "S_Thunk", "t": 0.96, "at": v(150, 0, 140), "volume": 0.45, "pitch": 0.7, "range": 1500},
    {"name": "S_Chug", "t": 0.42, "at": v(245, 0, 140), "volume": 0.25, "pitch": 0.6, "range": 1200},
]}
for k, x in enumerate((100, 40, -20, -80)):
    fp["fx"].append({"kind": "drip", "shape": "Cube", "at": v(x, 0, 120), "radius": 14, "burst": 3, "size": v(0.12, 0.12),
                     "color": "#8d9296", "rough": 0.9, "life": 1.2, "kill_z": 46, "window": v(0.6 + 0.04 * k, 0.66 + 0.04 * k)})
oil["filterpress"] = fp

# 8 DEODORIZE: steam through it at 240 C under vacuum; golden oil in the sight glass, vapour out the top
oil["deodorizer"] = {"period": 5.0, "parts": [
    {"mesh": "SM_Deodorizer", "collide": True},
    {"shape": "Cube", "size": v(10, 2, 104), "at": v(0, -90.5, 145), "color": GOLD, "glow": 0.9, "rough": 0.2},
] + gauge((0, -90, 250), angle=6, hz=0.2, jitter=4, base=105), "flows": [
    {"shape": "Sphere", "size": 2.0, "color": "#fff1b8", "glow": 1.0, "path": [v(0, -92, 96), v(0, -92, 194)], "speed": 30,
     "gap": 14, "jitter": v(3, 0, 0)},
], "fx": [
    {"kind": "puff", "at": v(150, 0, 862), "dir": v(1, 0, 0.35), "speed": 60, "spread": 12, "rate": 3, "life": 1.8,
     "size": v(0.1, 0.5), "color": STEAM},
    {"kind": "puff", "at": v(-128, 0, 174), "dir": v(-0.4, 0, 1), "speed": 80, "spread": 14, "rate": 14, "life": 1.0,
     "size": v(0.05, 0.25), "color": STEAM, "window": v(0.2, 0.3)},
], "sounds": [
    {"name": "S_Hiss", "t": 0.2, "at": v(-128, 0, 170), "volume": 0.25, "pitch": 1.3, "range": 1300},
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 400), "volume": 0.16, "pitch": 0.5, "range": 1200},
]}

# its vacuum pump: a flywheel and a piston (75 rpm)
oil["vacpump"] = {"period": 0.8, "parts": [
    {"mesh": "SM_VacuumPump", "collide": True},
    {"mesh": "SM_Flywheel", "at": v(-65, -52, 95), "spin": {"axis": v(0, 1, 0), "rate": -450}},
    {"shape": "Cylinder", "size": v(7, 7, 64), "at": v(4, 0, 95), "rot": v(90, 0, 0), "color": "#d9e0e6", "rough": 0.2,
     "move": {"by": v(14, 0, 0), "profile": "sine"}},
], "sounds": [{"name": "S_Chug", "t": 0.1, "at": v(80, 0, 95), "volume": 0.22, "pitch": 0.9, "range": 1300}]}

# 9 BOTTLE: bottles index along; filled, capped, labelled, into the case
STOP = 40.0
S_FILL, S_CAP, S_LABEL = 120.0, 200.0, 280.0
X0 = -215.0
oil["bottler"] = {"period": 2.0, "parts": [
    {"mesh": "SM_ConveyorSeg", "at": v(-100, 0, 0), "collide": True},
    {"mesh": "SM_ConveyorSeg", "at": v(100, 0, 0), "collide": True},
    {"mesh": "SM_OilFiller", "at": v(X0 + S_FILL, 0, 0), "collide": True},
    {"shape": "Cylinder", "size": v(3.4, 3.4, 40), "at": v(X0 + S_FILL, 0, 190), "color": "#d9e0e6", "rough": 0.2,
     "move": {"by": v(0, 0, -30), "window": v(0.32, 0.96), "ease": v(0.15, 0.15)}},
    {"mesh": "SM_Capper", "at": v(X0 + S_CAP, 0, 0), "collide": True},
    {"mesh": "SM_SeamerHead", "at": v(X0 + S_CAP, 0, 152), "spin": {"axis": v(0, 0, 1), "rate": 900, "window": v(0.4, 0.9)},
     "move": {"by": v(0, 0, -28), "window": v(0.34, 0.95), "ease": v(0.2, 0.2)}},
    {"mesh": "SM_Labeler", "at": v(X0 + S_LABEL, 62, 0), "collide": True},
    {"mesh": "SM_LabelRoll", "at": v(X0 + S_LABEL, 62, 181), "spin": {"axis": v(0, 0, 1), "rate": 240, "window": v(0.35, 0.9)}},
    {"shape": "Cube", "size": v(84, 64, 62), "at": v(238, 0, 31), "color": "#6c7882", "collide": True},
    {"mesh": "SM_OilCase", "at": v(238, 0, 62)},
], "flows": [
    {"mesh": "SM_OilBottle", "path": [v(X0, 0, 90), v(205, 0, 90), v(232, 0, 82), v(238, 0, 66)],
     "step": {"pitch": STOP, "window": v(0.0, 0.3)}, "gap": STOP, "grow": 14, "shrink": 14, "shadow": True,
     "layers": [{"mesh": "SM_OilFill", "from": S_FILL + 1}, {"mesh": "SM_BottleCap", "from": S_CAP + 1},
                {"mesh": "SM_BottleLabel", "from": S_LABEL + 1}]},
], "fx": [
    {"kind": "stream", "at": v(X0 + S_FILL, 0, 140), "to": v(X0 + S_FILL, 0, 120), "width": 2.2, "color": GOLD, "glow": 0.4,
     "window": v(0.48, 0.86)},
], "sounds": [
    {"name": "S_Pour", "t": 0.48, "at": v(X0 + S_FILL, 0, 120), "volume": 0.12, "pitch": 1.8, "range": 900},
    {"name": "S_Clank", "t": 0.62, "at": v(X0 + S_CAP, 0, 130), "volume": 0.14, "pitch": 1.7, "range": 900},
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 90), "volume": 0.12, "pitch": 1.4, "range": 900},
]}

# a steam leak on the header (one hiss now and then)
oil["leak"] = {"period": 9.0, "fx": [
    {"kind": "puff", "at": v(0, 0, 0), "dir": v(0, -0.3, -1), "speed": 90, "spread": 20, "rate": 24, "life": 1.1,
     "size": v(0.06, 0.32), "color": STEAM, "window": v(0.1, 0.2)},
], "sounds": [{"name": "S_Hiss", "t": 0.1, "at": v(0, 0, 0), "volume": 0.2, "pitch": 1.4, "range": 1400}]}

# ================================================================================================= the lab
lab = {}

# the spray dryer: atomizer screaming on top, powder out the bottom into a sack on a scale; a new sack each cycle
lab["dryer"] = {"period": 9.0, "parts": [
    {"mesh": "SM_SprayDryer", "collide": True},
    coupling((0, 0, 655), 0.45, 1100),
    {"mesh": "SM_Gear", "at": v(0, -24, 118), "scale": 0.24, "spin": {"axis": v(0, 1, 0), "rate": 120}},
    {"mesh": "SM_SackScale", "collide": True},
    {"mesh": "SM_PowderSack", "at": v(0, 0, 17.7), "pulse": {"by": v(0.06, 0.06, 0.1), "profile": "saw", "window": v(0.0, 0.94)}},
    {"shape": "Sphere", "size": v(30, 20, 8), "at": v(0, 0, 32), "color": POWDER, "rough": 0.95,
     "move": {"by": v(0, 0, 26), "profile": "saw", "window": v(0.0, 0.94)}},
] + gauge((0, 31, 118), angle=150, base=-75, rock={"axis": v(0, 1, 0), "angle": 150, "profile": "saw",
                                                    "window": v(0.0, 0.94), "jitter": 2}), "fx": [
    {"kind": "stream", "at": v(0, 0, 87), "to": v(0, 0, 56), "width": 3.6, "color": POWDER, "window": v(0.03, 0.9), "wobble": 0.3},
    {"kind": "puff", "at": v(0, 0, 62), "radius": 6, "dir": v(0, 0, 1), "speed": 14, "spread": 10, "rate": 3, "life": 1.2,
     "size": v(0.02, 0.07), "color": POWDER},
], "sounds": [
    {"name": "S_Rumble", "loop": True, "at": v(0, 0, 640), "volume": 0.3, "pitch": 2.4, "range": 1500},
    {"name": "S_Hiss", "t": 0.95, "at": v(0, 0, 80), "volume": 0.15, "pitch": 1.8, "range": 800},
]}

# the cyclone beside it; a puff out of its drop leg now and then
lab["cyclone"] = {"period": 3.5, "parts": [{"mesh": "SM_Cyclone", "collide": True}], "fx": [
    {"kind": "puff", "at": v(0, 0, 188), "dir": v(0, 0, -1), "speed": 50, "spread": 12, "rate": 18, "life": 0.9,
     "size": v(0.04, 0.16), "color": POWDER, "window": v(0.3, 0.36)},
]}

# the end of the pneumatic tube, over the doser on the line: a slug of powder lands every few seconds
lab["tubeend"] = {"period": 7.0, "fx": [
    {"kind": "puff", "at": v(0, 0, 0), "dir": v(0, 0, -1), "speed": 60, "spread": 22, "burst": 10, "life": 0.9,
     "size": v(0.05, 0.18), "color": POWDER, "window": v(0.0, 0.05)},
], "sounds": [{"name": "S_Hiss", "t": 0.0, "at": v(0, 0, 0), "volume": 0.14, "pitch": 2.0, "range": 900}]}

# the copper still: fire under the pot, distillate dripping into a flask
lab["still"] = {"period": 4.0, "parts": [
    {"mesh": "SM_Still", "collide": True},
    {"mesh": "SM_Flask", "at": v(238, 0, 0)},
    {"shape": "Sphere", "size": v(34, 6, 18), "at": v(0, -62, 30), "color": "#ffb02e", "glow": 4,
     "pulse": {"by": v(0.12, 0, 0.35), "hz": 3.1}},
], "fx": [
    {"kind": "drip", "at": v(238, 0, 62), "rate": 1.4, "size": 0.03, "color": "#c98a3a", "rough": 0.2, "kill_z": 14},
    {"kind": "puff", "at": v(200, 0, 192), "radius": 20, "dir": v(0, 0, 1), "speed": 20, "spread": 6, "rate": 1.2, "life": 2,
     "size": v(0.04, 0.2), "color": STEAM},
], "lights": [{"at": v(0, -95, 35), "color": "#ff8a2a", "cd": 22, "radius": 380, "flicker": 0.45}],
    "sounds": [{"name": "S_Bubble", "t": 0.25, "at": v(0, 0, 150), "volume": 0.18, "pitch": 0.6, "range": 900},
               {"name": "S_Bubble", "t": 0.7, "at": v(0, 0, 150), "volume": 0.14, "pitch": 0.5, "range": 900},
               {"name": "S_Drip", "t": 0.5, "at": v(238, 0, 30), "volume": 0.12, "pitch": 1.3, "range": 600}]}

# bench things (placed on a bench top)
lab["rotovap"] = {"period": 3.0, "parts": [
    {"mesh": "SM_Rotovap"},
    {"mesh": "SM_RotoFlask", "at": v(0, 0, 46), "rot": v(-30, 0, 0), "spin": {"axis": v(0, 0, 1), "rate": 200}},
], "fx": [{"kind": "puff", "at": v(-18, 0, 24), "radius": 9, "dir": v(0, 0, 1), "speed": 8, "spread": 3, "rate": 1.5,
           "life": 1.3, "size": v(0.01, 0.04), "color": STEAM}]}
lab["centrifuge"] = {"period": 7.0, "parts": [
    {"mesh": "SM_BenchCentrifuge"},
    {"mesh": "SM_CentRotor", "at": v(0, 0, 20), "spin": {"axis": v(0, 0, 1), "rate": 1600, "window": v(0.05, 0.8),
                                                         "ease": v(0.2, 0.3)}},
], "sounds": [{"name": "S_Whir", "t": 0.05, "at": v(0, 0, 20), "volume": 0.12, "pitch": 1.7, "range": 700}]}

# Natural Flavor #9: the cabinet the techs keep "topped up"; the pump milks it through four hoses. The lens sees
# what's in there (the cabinet hides from the Polaroid; the creature shows only to it).
lab["flavor9"] = {"period": 2.4, "parts": [
    {"mesh": "SM_Flavor9", "collide": True, "lens": "hide"},
    {"mesh": "SM_AlienGland", "lens": "only", "pulse": {"by": v(0.025, 0.025, 0.04), "hz": 0.42}},
    {"shape": "Cylinder", "size": v(11, 11, 128), "at": v(-66, 0, 360), "color": "#3a3a44", "rough": 0.4,
     "repeat": {"count": 4, "step": v(44, 0, 0), "delay": 0.12},
     "pulse": {"by": v(0.35, 0.35, 0), "window": v(0.0, 0.35), "ease": v(0.4, 0.4)}},
    {"shape": "Cube", "size": v(178, 26, 22), "at": v(0, 0, 432), "color": "#8f9aa4", "rough": 0.35},
    {"shape": "Cylinder", "size": v(40, 40, 46), "at": v(0, 0, 466), "color": "#c28fe0", "rough": 0.5,
     "pulse": {"by": v(0.18, 0.18, -0.25), "window": v(0.0, 0.45)}},
    {"shape": "Cylinder", "size": v(14, 14, 60), "at": v(0, 0, 520), "color": "#6c7882"},
    {"mesh": "SM_Beaker", "at": v(70, -100, 0)},
], "fx": [
    {"kind": "drip", "at": v(70, -99, 70), "rate": 1.0, "size": 0.04, "color": "#c28fe0", "glow": 1.2, "kill_z": 10},
], "lights": [{"at": v(0, -140, 250), "color": "#c28fe0", "cd": 7, "radius": 360, "flicker": 0.3}],
    "sounds": [{"name": "S_Chug", "t": 0.0, "at": v(0, 0, 466), "volume": 0.16, "pitch": 0.55, "range": 1000},
               {"name": "S_Song", "loop": True, "at": v(0, 0, 160), "volume": 0.12, "range": 700}]}

# =================================================================================================== the other floors (Dec 30)
floors = {}
# Sub-level B's decontamination arch: mist from the nozzles every few seconds, a green lamp on top
floors["decon"] = {"period": 5.0, "parts": [
    {"mesh": "SM_DeconArch"},
    {"shape": "Sphere", "size": v(13, 13, 13), "at": v(0, 0, 266), "color": "#7dff8a", "glow": 3.0, "rough": 0.3,
     "blink": {"hz": 0.9}},
], "fx": [
    # (fine wisps, not a cloud: it's a quick spritz as you walk through)
    {"kind": "puff", "at": v(0, -82, 160), "dir": v(0, 1, -0.25), "speed": 120, "spread": 22, "rate": 12, "life": 0.9,
     "size": v(0.03, 0.15), "color": "#f2fff6", "window": v(0.0, 0.28)},
    {"kind": "puff", "at": v(0, 82, 160), "dir": v(0, -1, -0.25), "speed": 120, "spread": 22, "rate": 12, "life": 0.9,
     "size": v(0.03, 0.15), "color": "#f2fff6", "window": v(0.0, 0.28)},
    {"kind": "puff", "at": v(0, 0, 242), "dir": v(0, 0, -1), "speed": 100, "spread": 26, "rate": 10, "life": 1.0,
     "size": v(0.03, 0.17), "color": "#f2fff6", "window": v(0.02, 0.3)},
], "sounds": [{"name": "S_Hiss", "t": 0.0, "at": v(0, 0, 170), "volume": 0.32, "pitch": 0.85, "range": 1400}],
    "lights": [{"at": v(0, 0, 215), "color": "#9dffb0", "cd": 7, "radius": 380}]}
# Level 2's uplink mast in the signal room: a slow red beacon on top and a hum
floors["uplink"] = {"period": 2.4, "parts": [
    {"mesh": "SM_UplinkMast", "collide": True},
    {"shape": "Sphere", "size": v(16, 16, 16), "at": v(0, 0, 334), "color": "#ff3b30", "glow": 4.0, "rough": 0.3,
     "blink": {"window": v(0.0, 0.5)}},
], "lights": [{"at": v(0, 0, 334), "color": "#ff4a3a", "cd": 9, "radius": 520, "blink": {"window": v(0.0, 0.5)}}],
    "sounds": [{"name": "S_Hum", "loop": True, "at": v(0, 0, 60), "volume": 0.2, "pitch": 0.7, "range": 900}]}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, d in (("oil", oil), ("lab", lab), ("floors", floors)):
        d = {"_about": "Written by Tools/make_machines.py (edit that, then run it). Format: docs/MACHINES.md.", **d}
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        print("Data/machines/%s.json: %s" % (name, ", ".join(k for k in d if not k.startswith("_"))))
