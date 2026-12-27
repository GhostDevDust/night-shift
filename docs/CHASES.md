# Running, chases and the map (Dec 27)

Dustin's ask: "give the ability to run/sprint. I want a few times where the aliens are chasing you or you're running to
a hiding spot... add a mini map but kind of crude (like hand drawn) with a red X where you want to go, a yellow circle
where you are, for each level."

## Sprinting

- **Shift** (hold) sprints: 660 cm/s against a 360 walk. On a controller, **click L3** and you keep running until you
  stop (holding a stick down while steering is miserable).
- **Stamina**: about six seconds flat out. It comes back once you ease off (faster standing still). Run it dry and
  you're **winded**: no sprinting until it's back to 40%, you walk a bit slower, and you can hear him puffing
  (`S_Breath`). The bar at the bottom of the screen only shows while it isn't full ("run", or "*huff* ...*puff*...").
- It feels like running: the view widens a touch, the head bobs and sways with the stride, the footsteps quicken.
- Sprinting is still loud: guards near enough hear it (in the restricted wing, and to anyone sweeping in a chase).
- `ANSCharacter::TickSprint`. Test: `ns.Sprint 1|0 [stamina]`.

## The chases (`ANSChase`, `Source/NightShift/NSChase.*`)

A chase is an actor the level builder places, started by the story (`ANSChase::Start(this, "plimpton")`), by a job's
`EscapeChase`, or by walking into its trigger box. It runs the people listed in `Chasers` (by display name or
blueprint): they stop doing their own thing (`ANSSupervisor::bChaseOwned`) and run along the navmesh
(`ANSSupervisor::ChaseTo`) to where they last saw you.

Three kinds:

| | |
|---|---|
| **Chase** | They know where you are and come running. Lose them and it's over. |
| **Hide** | Footsteps: a countdown (`HIDE!  6`), then they walk in and look round the room (the `Sweep` points). If they see you, it turns into a chase. Stay hidden and they leave. |
| **Hunt** | A lockdown: they sweep the place (alarm, red lights, locked doors) until you get out at a safe point. Seen: a chase; lost: back to sweeping. |

The rules:
- **Caught**: one of them gets within `CatchDist` (about a metre). A fade, and the chase starts over from where it
  began (`Retry`); you keep your photos. Being caught counts on a job's end card.
- **Losing them**: break their line of sight, then hide: a **locker** (E) or a **duct**. If one of them saw you get
  into a locker (within the last second, close enough), they walk over and pull you out ("Saw you get in there.
  OUT."). Ducts are always safe (they don't fit). Out of sight long enough (`LoseSecs`) and far enough off, you've
  just outrun them. Either way they search round where they last saw you for `SearchSecs`, then give up ("...lost
  him.") and walk back to what they were doing.
- **Safe points** (`SafePoints`, `SafeRadius`, `SafeHold`): get there and stay `SafeHold` seconds (lifting a lid) and
  you're away. The job hears about it (`ANSMission::OnChaseDone`).
- While they sweep they see in their normal cone (`SweepSight`, shorter if you crouch); while chasing they see you
  anywhere in line of sight (`SightRange`).
- The HUD: a pulsing chip under the eye meter (`RUN!`, `THEY'RE COMING`, `HIDE!  5`, `THEY'RE HERE. DON'T MOVE.`,
  `SEARCHING FOR YOU...`, `LOCKDOWN`), the eye meter shows how close the nearest one is, the music swells with it,
  and the objective card says what to do. The red X on the map points at the nearest locker they won't get to first
  (or the way out).
- Only one chase runs at a time: starting one quietly ends another.

## The four moments

| Where | Id | Kind | What happens |
|---|---|---|---|
| Night one, the plant | `plimpton` | Chase | You photograph Mr. Plimpton: "Was that a CAMERA? ...Gentlemen. Fetch me that janitor." Exec Grell and Exec Vonn come for the camera. Six lockers round the plant now: your closet, the restroom, the hall's north and south walls, the refinery, the flavour lab. Then post the photo. |
| Night two, the bank | `counting` | Hide | Walk into the new counting room and Hale comes down the corridor for the night count. Seven seconds to get in a locker (two in the room). He counts, looks round, mutters, leaves. |
| Night two, the bank | `lockdown` | Hunt | The Chairman's photo: "Someone is in my WALLS. Lock. It. DOWN." The alarm, red beacons spinning down the corridors, the STAFF ONLY door locks (`ANSDoor::bLocked`; guards still open it). Dobbs, Pruitt, Moss and Hale sweep the wing. Out through duct A to your closet, or down the new drain in the loading dock (Mole and Pip lift the grate). Caught: back to where you took the photo. |
| Night three, Main Street | `street` | Chase | The third photo: "Who's THAT?! He's got a CAMERA! Get him!" Mack and the Director come out of the lot, and the man by the diner comes down the alley from Main Street. Get to the alley's manhole (or press E on it) and down. |

## The map (`NSMap.*`, `Tools/make_maps.py`)

A page torn out of the janitor's notebook with the level sketched on it in ballpoint: wobbly lines that overshoot the
corners, scribbled labels, the lockers (`[|||]`), the drains, the ducts dashed in pencil, a coffee ring. A small card
in the bottom-left corner; **M** (controller: View) holds it up big (tap to flip it up, hold to peek).

- **Yellow circle**: you (a pencil tick shows which way you're facing). **Red X**: where you want to go
  (`NSMap::Target`): a chase's hiding place or way out; a job's next step (the grate for the briefing, the boss, the
  way out; on the tail, whoever you're following, then the end of the alley, then the manhole); night one's
  objective (the laptop, Gus, the mop, the nearest mess, your closet's drain, the camera behind the toilet,
  Plimpton).
- The page is drawn from the level's real walls: `Tools/maps.ps1` dumps every static mesh's footprint and the
  doors/lockers/vents/grates (`Tools/dump_layout.py` -> `Data/maps/<Level>.layout.json`, run headless), then
  `Tools/make_maps.py` draws `Art/maps/<Level>.png` (the card), `<Level>_big.png` and `Data/maps/<Level>.json` (the
  world rectangle it covers), plus the sprites (`x.png`, `you.png`, `tick.png`). The game loads them at runtime (like
  the handwriting font), so no asset import. Machines built at runtime (the refinery, the pens) are drawn by hand from
  the `sketch` list in `make_maps.py`; labels, titles and bounds are per level there too.
- **Rebuild a level, rebuild its map**: `Tools/maps.ps1 Lvl_Bank` (or `-DrawOnly` to redraw from the last dump).
- The page has world X to the right and Y down the page: facing +X, +Y is on your right, so the map turns the way you do.

## Test commands

`ns.Chase <id>|state|stop|safe|list`, `ns.Map 1|0`, `ns.Sprint 1|0 [stamina]`, plus `ns.Hide`, `ns.Job brief|photo`,
`ns.Tail meet|evidence`, `ns.Blind 1|0`.
