# Machines: the refinery, the flavour lab, and how to make more

Two wings came off the plant hall on Dec 26, both full of working machinery:

- **The seed oil refinery** (through the strip curtain in the hall's west wall, by the walkway). Nine steps round the
  room, numbered on placards and on the big poster on the far wall:
  1. **Blend**: eight bins, one per seed (canola, corn, cottonseed, soybean, sunflower, safflower, grapeseed, rice
     bran), trickle into a screw trough ("TODAY'S BLEND: whatever's cheapest"). A bucket elevator lifts it all.
  2. **Flake**: two big rollers geared together squash the seeds flat; a motor and belt drive them.
  3. **Cook**: an incline conveyor carries the flakes up into a stack of steam kettles. Steam blows out the vents.
  4. **Press**: a screw turns in a barrel cage; crude oil drips out into the tray; press cake comes out the end into a
     cart. The cake goes back to the cows.
  5. **Solvent bath**: the hexane extractor (white tanks of HEXANE on the wall) gets the last of the oil; the
     desolventizer cooks the hexane back out of the meal (sacks of COW FEED).
  6. **Degum**: lye goes in, the separator spins, and soapstock pours out into a barrel.
  7. **Bleach**: grey clay goes in the tank; the filter press squeezes it back out (its plates open one after
     another and the spent clay drops into the bin).
  8. **Deodorize**: the tall column, 240 C, steam and a vacuum pump with a flywheel. The distillate is sold as
     vitamin E.
  9. **Bottle**: bottles index along, get filled, capped and labelled, and drop into cases of Heart Smart oil.

  The pipes are colour coded by what's in them, with glowing sight glasses: crude brown, amber, grey (with clay),
  pale (bleached), gold (finished). A gold pipe takes the oil out through the wall, along the hall and into the meat
  pipe over the filling line ("OIL -> LINE 3: into the meat").
- **The Natural Flavors lab** (through the strip curtain in the hall's north wall, by the flavour doser): the spray
  dryer (an atomizer spinning on top, powder pouring into a sack on a scale whose dial climbs, a new sack every
  cycle), its cyclone, the pneumatic tube out through the wall to the **flavour doser on the line** (a puff of powder
  lands in its hopper every few seconds), a copper still dripping into a flask, benches with a rotary evaporator and a
  centrifuge, a fume hood, the flavour library (NATURAL STRAWBERRY FLAVOR: contains no strawberries; NATURAL VANILLA
  FLAVOR: source: beaver...), and **Natural Flavor #9** in its railed-off alcove. Dr. Feld and Doreen (LabTechA/B)
  work there; Sal Grease (OilWorker) walks the refinery.

**Natural Flavor #9** (`Data/quests/flavor9.json`): after the opening, overhear Dr. Feld and Doreen ("It sang at me"),
then photograph the #9 cabinet. The cabinet hides from the Polaroid and the lens sees what's in it. Pin it; pass it
down to the Underground.

## How a machine is put together

A machine is one `NSMachine` actor (`Source/NightShift/NSMachine.h`) whose `Kind` names an entry in
`Data/machines/<file>.json` (`oil/press` = the entry `press` in `oil.json`). Everything is in the machine's own frame:
cm, X forward, Y right, Z up, the floor under it at z 0. `Tools/make_machines.py` writes the JSON files (edit that and
run it); `Tools/factory_meshes.py` makes the meshes (each builder's docstring says where its moving parts go);
`Tools/build_wings.py` places the machines, builds the rooms round them and runs the pipes.

While the game runs, `ns.Machines reload` re-reads the JSON and rebuilds every machine in place (handy for tuning
speeds and positions), `ns.Machines list` lists them.

```json
"press": {
  "period": 2.4,                       // the machine's cycle in seconds; windows below are fractions of it
  "parts":  [ ... ],
  "flows":  [ ... ],
  "fx":     [ ... ],
  "sounds": [ ... ],
  "lights": [ ... ]
}
```

### parts

| key | |
|---|---|
| `mesh` | a generated mesh, `SM_...` (its own colours) |
| `shape` + `size` | or an engine shape (`Cube`, `Sphere`, `Cylinder`, `Cone`, `Plane`), `size` in cm |
| `pivot: true` | or nothing at all: an empty point other parts hang off (a crank) |
| `color`, `rough`, `glow` | a flat colour (on a shape, or painted over a mesh) |
| `at`, `rot`, `scale` | where (`rot` is [pitch, yaw, roll]) |
| `id`, `parent` | attach to an earlier part (it carries this one with it) |
| `collide` | blocks the janitor and the people (the body of a machine) |
| `shadow` | false: casts none |
| `lens` | `"only"`: only the Polaroid sees it; `"hide"`: the Polaroid doesn't |
| `repeat` | `{"count", "step": [x,y,z], "rot": [..], "move": [x,y,z], "delay"}`: a row of copies; each moves `move` further and runs `delay` later (filter press plates) |
| `spin` | `{"axis", "rate"` (deg/s)`, "window", "ease", "start"}`: turn; with a window it spins up and down |
| `move` | `{"by": [x,y,z], ...timing}`: slide there and back |
| `rock` | `{"axis", "angle", "jitter", ...timing}`: swing (a gauge needle: `jitter` adds a nervous wobble) |
| `pulse` | `{"by": [sx,sy,sz], ...timing}`: swell (hoses, bellows, a sack filling) |
| `shake` | `{"amount", ...timing}`: rattle in place |
| `blink` | `{...timing}`: shown only in the window (or `hz` flashing) |

**Timing**: `window: [from, to]` (fractions of the cycle; it may wrap), `profile` (`press` = ease out, hold, ease
back; `saw` = steadily 0 to 1 then snap back; `hold`; `bounce` = a quick hit and a slow return; `step`; `sine`),
`hz` (a sine at that rate, ignores the cycle), `ease: [in, out]`, `shift` (start later).

### flows (things riding a path)

`path` (points), `loop`, and either `speed` (cm/s, steady; with a `window` it moves only then) or
`step: {"pitch", "window"}` (moves one pitch each cycle, in the window: the bottling line). `gap` between items,
`jitter`, `random_yaw`, `tumble` (deg/s), `align` (point along the path) or `side: [0,1,0]` (align and keep the
item's Y on that axis: buckets round a pulley), `grow`/`shrink` (cm to scale in at the start, out at the end).
The look is `mesh` / `shape` like a part (from `from` until `until` cm along the path), plus `layers`, each with its
own look, `offset` and `from`/`until`: an empty bottle, then the oil from the filler on, the cap from the capper on.

### fx

- `puff`: steam, powder, mist. `at`, `dir`, `speed`, `spread`, `rate` per second (or `burst` N at the window's
  start), `life`, `size: [start, end]`, `drag`, `gravity`, `radius`, `color`, `window`.
- `drip`: drops that fall (`gravity` 980) until `kill_z`.
- `stream`: a pour from `at` to `to`, `width`, `color`, `glow`, `wobble`, shown in its `window`.

### sounds and lights

Sounds: `{"name", "t"` (when in the cycle)`, "at", "volume", "pitch", "pitch_jit", "range"}` or `"loop": true`
(S_Hum, S_Rumble, S_Rattle and S_Song loop; `Tools/make_machine_sounds.py` makes the machine ones). Lights:
`{"at", "parent", "color", "cd", "radius", "flicker", "blink"}`.

A machine stops animating and goes quiet when the camera is more than `ActiveRange` (42 m) away.

## Strip curtains

`NSStripCurtain` (same file): plastic strips across a doorway that swing out of the way of whoever walks through and
settle back. `Width`, `Height`, `StripWidth`, `Color`; spans local Y, the doorway faces X.
