# Night Shift (working title)

Aliens have "peacefully" taken over. They run the media, stage the news, and own the Happy Acres meat plant.
You're the night janitor. Nobody looks at the janitor, so you see everything.

This is the first demo level: the plant floor at 3 AM.

## Play
Double-click `Play.cmd` (runs the level in a window from the editor build; Unreal 5.8 must be installed).

**In a browser:** `web/` is a three.js port of the whole demo (both nights, the quest board, the grates and tunnels),
played at ghostdevdust.com. `python Tools/export_web.py`, then `node web/tools/serve.cjs` and open
http://localhost:8093. See `web/README.md`.

| Key | Does |
|---|---|
| WASD / mouse | walk / look (Space jumps) |
| Shift (hold) | sprint: about six seconds of stamina, then you're winded (controller: click L3) |
| M (or Esc > Map) | the map: a hand-drawn page, red X = where to go, yellow circle = you (tap: hold it up, tap again to put it away; it's no longer always in the corner) |
| E | interact (laptop, pick things up, the painting = quest board, a lift button, something to read) |
| F | the keychain flashlight on Gus's key ring (once you're promoted; controller: Y) |
| Left mouse | hold to mop a mess · snap a photo with the Polaroid |
| 1 / 2 / 3 / 4 | mop (or Mop-Driver) / Polaroid / Tape Light / empty hands |
| Esc (or P; controller: Start) | the pause menu: Resume, **Travel** (jump to any night or floor for a demo), Quit |
| Esc, Tab or E | close the laptop / hang the painting back |
| Click, A / D, Space | on the quest board: look closer at a card, hurry the writing along |
| C or Ctrl | crouch (night two: quieter, harder to see, fits through vents) |
| Right mouse (hold) | with the Polaroid: look through the lens (zoomed in, no flash, nobody notices) |

**Travel (pause menu, Dec 31):** starts a spot fresh and sets it up: the broom closet, the plant floor after Gus, the
refinery, the flavour lab, the promotion, Sub-level B (Arena 1, or a trial from the gallery), Level 2 (the offices,
Signal & Imaging from the custodial closet), photographing Plimpton, the bank, Main Street. The list is
`ANSPlayerController::WarpSpots()` in `NSPlayerController.cpp` (each spot = a level + `ns.*` console commands; add one there).
Test commands: `ns.Pause [travel]`, `ns.Warp <n>`, `ns.GusGone`, `ns.Met <contact>`.

## The demo, beat by beat
1. You start in your broom closet (your base) with Gus, the other janitor. Check the laptop: Mr. Plimpton wants
   one of you to clean the mess by the grinder and the other to walk the loose cow back to its pen.
2. Rock, paper, scissors with Gus (E on Gus). You always lose. Gus heads off to lead the cow back to an empty
   stall... and the claw takes Gus instead of a cow. The executives touring the floor stop, watch the grinder,
   and carry on. Plimpton: "Custodian! Back to work." (`NSScene` directs this; `ns.Scene` skips to it.)
3. Grab the mop by the door and walk the plant floor: rows of cows, the claw picking them up and dropping them
   in the grinder, the vats tipping chemicals into the mixer, and the filling line: empty cans slide out of a hopper,
   and stop by stop get a squirt of the green chemical (piped from the mixer), a dash of flavour dust, a dab of meat
   (pumped over from the grinder) and a lid, then go out through a strip curtain in the wall to shipping.
4. The loose cow made three messes. Mop them up.
5. **Promoted** (Dec 30). A little later the freight lift comes down and Ms. Hatch from Facilities walks over:
   "Congratulations, custodian. You've been promoted." She gives you Gus's key ring ("He won't be needing them"), with a
   little flashlight on it (F). The keys run the freight lift between your closet and the restroom.
6. **Work order: Arena 1.** Down on Sub-level B, past decontamination and the observation gallery, mop up the arena
   after tonight's bioweapon trial while Specimen H-7 watches from its pen. Then get out: thirty seconds to the next
   trial. Watch it from the gallery window.
7. After the trial, a tag on Gus's key ring: "S&I reject bin. The camera sees what they are." Up to Level 2: sneak into
   Signal & Imaging (past Officer Kemp's flashlight, or through the duct from the custodial closet your keys open) and
   take it from the reject bin.
8. It's cracked. Craft it (Busted Polaroid + Duct Tape) and equip it. Photograph Mr. Plimpton. The lens shows what he
   really is. Post the photo. End of night one.

**Dec 31: night one kept simple.** The Underground (Mole and Pip) don't appear until night two, and the side questlines
(cow 221, Natural Flavor #9, the promotion, the arena, Signal & Imaging) are off in `Lvl_Plant` (`"off_in"` in their
`Data/quests/*.json`); readable things are still there to read. Hatch's speech is `Data/quests/hatch.json`.

**Voices (Dec 31).** Everyone speaks out loud in their own voice (no words over heads; the subtitle stays). The clips are
Kokoro speech made on this PC: `node Tools/voices.mjs` finds every line (quests, jobs, the C++ `Say`/`PA` calls, the
level builders' chase lines, and `Saved/voice-missing.txt`, which the game writes for any line without a clip) and makes
what's missing into `Data/voices/<voice>/<hash>.wav` (using Ghost HQ's `tools/tts-batch.mjs`). Who sounds like whom:
`Data/voices.json`. Played by `Source/NightShift/NSVoice.cpp`. Change a line? Run the tool again.

## The quest board
The painting over your desk (a heroic janitor: CLEANLINESS IS GODLINESS) revolves into a cork board when you press E.
It starts blank. Overhear something or photograph a lead out in the plant and it's a mental note; back at the board
your janitor scribbles it on notepad paper and pins it up, photos too, with red string between what connects.
The demo questline: after Gus, Plimpton and the execs talk about **cow 221** on their tour. Pin it, find her ear tag
in the pens, photograph her (the lens shows she's wired), pin that. **`docs/QUESTS.md`** has how it works and how to
write a new questline (`Data/quests/*.json`, no code).

**The Underground** watch from the sewer grate in your closet floor (and the one in the bank's closet): eyes come up
behind the bars when you're near and no alien is, and duck when one walks by. Crouch at a grate (E) to meet Mole and Pip and pass down what's pinned on your
board; the second questline (*Eyes in the Grate*) ends when you hand them cow 221's photo.

## Night two: the bank
`Play-Bank.cmd` (or finish night one). Unity Savings & Loan after hours: get past the guards' flashlights into the
STAFF ONLY wing, photograph the Chairman, get back to the janitor's closet with the picture. Hide in the janitor's
lockers, crawl the air ducts (one has grilles that look into his office), crouch to stay low. **`docs/BANK.md`**
has the layout, the rules of being seen, and the building blocks for the next mission.

**Dec 31:** one guard, Dobbs, walks both corridors on a loop (he also does the night count and the lockdown). Close up
(about 3 m, 2.3 m crouched) he catches you on sight; further off the meter fills. Any glimpse and he comes to where he
saw you, looks round for about six seconds, then goes back to his rounds (`ANSSupervisor::TickGuard`). The vents open
again (their blocker lets eyes through, so focus now also finds them with a body trace).

## Night three: the tail
`Play-Street.cmd` (or finish the bank). Come up a manhole onto Main Street at 3 AM and tail Chet Sterling, Channel 6's
anchor, without him making you: hang back, and when he looks round (or checks the street in a shop window's
reflection) be somewhere else or blend in (a phone booth, the bus stop, a bench, a shop window). He leads you past
the newsstand (tomorrow's paper, tonight) to a closed set behind the diner where a fibreglass "meteor" waits to be
dropped in a crater at four. Get the three photos in the case file through the lens, then back down the alley's
manhole. **`docs/STREET.md`** has the rules, the case file and the building blocks (the route is data:
`Data/jobs/tail.json`).


**Dec 31:** no checklist of what to find: the notepad under the objective starts blank and fills in your handwriting
as you see him do things (the tail's cards, in the order you learn them). The street's ends have iron gates across
them with the road running on past into the dark (`gate()` in `Tools/build_street.py`, end buildings `PUSH` further
off). The shop glows (Channel 6's lobby, the laundromat, the bar) no longer sit in the same plane as the glass (they
flickered against it as you moved).
## The plant's new wings: the refinery and the flavour lab (Dec 26)
Two rooms off the plant floor, full of working machinery, each a process you can walk from start to finish
(**`docs/MACHINES.md`** has the tour and how they're made):
- **The seed oil refinery**, through the strip curtain in the west wall (follow the walkway): nine numbered steps round
  the room. Eight seed bins (canola, corn, cottonseed, soybean, sunflower, safflower, grapeseed, rice bran: "TODAY'S
  BLEND: whatever's cheapest") feed a screw and a bucket elevator; geared rollers flake the seeds; a stack cooker
  steams them; a screw press squeezes out the crude oil (the press cake goes back to the cows); hexane gets the rest;
  then degum (lye, a spinning separator, soapstock), bleach (clay, a filter press whose plates open one by one),
  deodorize (240 C, a vacuum pump with a flywheel) and bottle (fill, cap, label, case: Heart Smart(TM), cholesterol
  free, it never had any). Colour-coded pipes with glowing sight glasses show the oil turning from black to gold, and
  a gold pipe carries it out across the hall into the meat pipe over the filling line.
- **The Natural Flavors lab**, through the strip curtain in the north wall by the flavour doser: a spray dryer
  filling sacks of flavour powder (and a pneumatic tube out through the wall to the doser on the line), a copper still,
  a rotary evaporator and a centrifuge, the flavour library (NATURAL STRAWBERRY FLAVOR: contains no strawberries...),
  Dr. Feld and Doreen, and **Natural Flavor #9** in its railed-off corner. Overhear the techs, photograph #9's cabinet:
  the lens shows what's really in there (questline `Data/quests/flavor9.json`; pass the photo to the Underground).

Machines are `NSMachine` actors put together from data (`Data/machines/*.json`, written by `Tools/make_machines.py`;
`ns.Machines reload` re-reads them while the game runs); their meshes are `Tools/factory_meshes.py`
(`python Tools/preview_factory.py` builds them and renders previews), the rooms and pipes `Tools/build_wings.py`, the
signs `Tools/make_factory_art.py`, the machine sounds `Tools/make_machine_sounds.py`.

## The tunnels
Every sewer grate is a stop on the Underground's tunnels: crouch at one, **Take the tunnels... [T]**, and come up at
any grate you've been to, in the plant or the bank. Everything you've got comes with you (`docs/QUESTS.md`).

## Crafting: tools that combine
Recipes use up items and can need a tool you already own (laptop: Craft). Crafted combos become new tools:
- **Mop-Driver** = Mop + Screwdriver + Duct Tape. Still mops, and reaches screws way up high: hold LMB on the vent
  high on the plant wall by the closet. The cover drops and a flashlight and a memo tumble out.
- **Tape Light** = Flashlight + Duct Tape. Lights your way in hand; LMB sticks it to any wall or floor (E peels it
  back off). Anyone who can see it walks over to look ("Who left a light on?") - a distraction for later stealth.
- **Polaroid** = Busted Polaroid + Duct Tape (story). **Tinfoil Hat** = Tinfoil + Duct Tape (for fun).
The duct tape roll in the closet has 3 uses. Recipes live in `UNSStory::OnWorldBeginPlay`.

## Dec 24: the janitor as the disguise, heat, music
- **Look busy:** in the restricted wing, hold LMB with the mop out and mop the floor (you walk slowly). A guard some
  way off (over about 3 m) takes you for the night cleaner ("Oh. The cleaner."): he glances ("?") but it goes no
  further. Up close it doesn't help, and if he'd already spotted you sneaking, mopping won't undo it.
- **Running is loud:** sprinting in the restricted wing within about 7 m of a guard makes him turn and look.
- **Heat (0-5):** being caught or made, and posting what the lens sees, raise it; a job done clean lowers it. Each
  point makes guards notice you about 12% quicker. Shown on the end cards; a toast when it changes. Kept across the
  nights of a session (like everything else: nothing is saved to disk yet).
- **Caught with the photo:** they really take it now (the print goes blank, "Confiscated.").
- **The Tinfoil Hat** does something now: with it you hear conversations from much further off.
- **The duct tape roll** has four uses (four recipes need it).
- **The alert sound** (S_Boop: caught, "Who's there?!", "HE MADE YOU") was never generated, so those moments were
  silent; it is now (`Tools/make_sounds.py alert`).
- **Music** (music-lab, `Art/music`, imported as `M_GraveyardShift` and `M_LightsOut` by `Tools/assets.ps1 sounds`):
  Graveyard Shift in the plant, Lights Out on the jobs, swelling as the guards grow suspicious (`UNSStory::Tick`).
- Test: `ns.Sus [label]` logs each guard's suspicion, whether you look busy, and the heat.
- Not done yet: saves to disk, a main menu and settings in the Unreal build; the web port doesn't have these changes.

## Dec 27: running, chases, the map, the bank's east wing
**`docs/CHASES.md`** has all of it.
- **Sprint with stamina** (Shift, or click L3): faster than before, about six seconds of it, a wider view and a
  running bob; empty, you're winded and puffing until it's back to 40%.
- **Chases** (`NSChase`): photograph Plimpton and his executives come for the camera (lose them, hide in a locker:
  six round the plant now); the bank's counting room (HIDE! Hale's coming for the night count); the bank's lockdown
  after the Chairman's photo (alarm, red beacons, the STAFF ONLY door locked, every guard hunting you: out through
  duct A or the new drain in the loading dock); Main Street after the third photo (run for the alley's manhole).
  Caught: it starts over from where it began; you keep the photos.
- **The map**: a page from the janitor's notebook, sketched in ballpoint from each level's real walls, in the corner
  (M to hold it up). Red X: where you want to go. Yellow circle: you. `Tools/maps.ps1` redraws them.
- **The bank's east wing** (`docs/BANK.md`): the counting room with a money press (the lens shows what's printed
  on the bills: a new questline, `Data/quests/press.json`), the guards' break room (Hale), the loading dock with an
  armoured truck, a roll-up door and the Underground's second drain (a tunnel stop too).

## Dec 30: the promotion, the freight lift, the other floors
**`docs/FLOORS.md`** has the tour and the building blocks.
- **The freight lift** (`NSLift`): a car you really ride, scissor gates, bi-parting landing doors, floor buttons, call
  buttons, a lit letter over each door. It runs on Gus's key ring.
- **Sub-level B: Containment**: the lobby, a misting decontamination arch, the observation gallery (Dr. Voss and Brick,
  the trial log) over **Arena 1**, a pit with a big drain, a dummy winch and the pen of **Specimen H-7** (`NSSpecimen`,
  `NSArena`: the trial after you clean up).
- **Level 2: Administration**: Ms. Hatch's office and Personnel (windows down onto the kill floor), the corridor, a
  custodial closet your keys open, and **Signal & Imaging**: dark, restricted, guarded (`NSPlantWatch`): the badge
  station, the reject bin with the camera, the signal room's racks, uplink mast and screens.
- **Work orders** ("go clean up this mess"): `Data/jobs/orders.json`, messes of new kinds (goo, stuffing, scorch,
  water, coffee).
- **Things to read** (`NSClue`): the trial log, your personnel file, the uplink screen, the rejected badges, Gus's
  writing in the restroom. Three new questlines: *The Promotion*, *Arena 1*, *Signal & Imaging*.
- **The flashlight**: F. Guards see it (and where it lands).
- New people: Ms. Hatch, Dr. Voss, Brick, Officer Kemp, Wes.

## How it's built
- **Engine:** Unreal 5.8, C++ gameplay (`Source/NightShift`), tuned for a GTX 970 (no Lumen/Nanite/VSM).
- **Models** are made in code: `Tools/sdf.py` + `Tools/gen_meshes.py` model soft, toy-like shapes with signed
  distance fields, bake ambient occlusion into vertex colours, and write `.glb` files (`Art/meshes`).
  `Tools/assets.ps1` imports them (and the materials, textures and outline).
- **Posters and signs** are drawn by `Tools/make_posters.py` (`Art/textures`).
- **The level** is built by `Tools/plant.ps1` (`Tools/build_plant.py`); rebuild it after changing the layout.
- **People** are *blueprints*: a small JSON file per character in `Art/people/blueprints/` that extends a body type
  (`base/worker`, `base/boss`, `base/exec`, `base/janitor`) and, for the ones who are not what they seem, names an
  alien species for the true form (`cyclops`, `stalker`, `tri`, `squid`). `python Tools/people/make.py [Name]`
  builds them into `Art/rig/<Name>.nsm` (+ `<Name>_Alien.nsm`) and renders a model sheet with the walk cycle to
  `Art/people/sheets/`. Each body is ONE continuous clay figure with its clothes grown over it, weighted to the
  skeleton through its inside, so arms, sleeves and shoulders cannot come apart. In game a hidden mannequin plays the
  real idle/walk/jog clips with that body's bone lengths (`UNSLocoAnim`) and the mesh is skinned to it (`UNSSkin`);
  googly eyes look at you, eyelids blink. **`docs/PEOPLE.md` has the whole recipe: how to make a new character,
  every blueprint setting, and the studio commands for looking at them.**
- **The photo trick:** Mr. Plimpton is two meshes. The disguise is hidden from scene captures; the true form is
  visible *only* in scene captures. The Polaroid is a scene capture.

| File | What |
|---|---|
| `NSCharacter` | the janitor: first person, mop/Polaroid view models, interaction, photos |
| `NSPlant` | cows, pens, the claw, grinder, mixer, vats, the filling line, the messes, Mr. Plimpton |
| `NSStory` | objectives, inventory, crafting, mail, photos, The Underground feed |
| `NSUI` | the HUD and the JunkBook laptop (Slate) |
| `NSInteract` | pickups, the laptop, the closet door |
| `NSPlayerController` | opens/closes the laptop and the quest board; `ns.*` test commands |
| `NSQuests`, `NSQuestBoard` | questlines, overheard conversations, photo leads; the painting that turns into the board |
| `NSGrate` | sewer grates and the Underground's eyes; crouch and pass things down |
| `NSStealth` | stealth jobs: restricted/duct zones, hiding lockers, vents, the mission (caught, objectives, end card) |
| `NSTail` | tailing someone (night three): the route from Data/jobs, being made or losing him, blend-in spots, manhole ladders |
| `NSMachine` | machines from data (the refinery and the lab): parts that spin, slide, rock, pulse; things riding paths; steam, drips, pours; cycle-timed sounds. Also `NSStripCurtain` |
| `NSFloors` | the other floors (Dec 30): the freight lift, the promotion, the arena and Specimen H-7, things to read, the plant's security |

## Test commands (console or `-ExecCmds`)
`ns.Stage n`, `ns.Give Item`, `ns.Equip 0|1|2`, `ns.Laptop 0-3|close`, `ns.Photo`, `ns.Post`, `ns.Boss [dist]`,
`ns.Tp x y z`, `ns.Look x y z`, `ns.Use 1|0`, `ns.CleanAll`, `ns.Shot name` (screenshot with UI),
`ns.After secs command`, quest board: `ns.Board [close]`, `ns.BoardSkip`, `ns.Card n`, `ns.Hear id`, `ns.Talk id`,
`ns.Learn card`, `ns.Cow tag [dist]`, Underground: `ns.SkipOpening`, `ns.Grate n`, `ns.Sewer open|next|pass card|close`.
The other floors: `ns.Promote [done]`, `ns.Lift B|1|2 [ride]`, `ns.Floor B|1|2`, `ns.Order id give|clean|done`, `ns.Trial`,
`ns.Torch 1|0`, `ns.Read clue|close`, `ns.Flag name`. `Tools/shot.ps1 -Cmds "..."` runs the game and takes scripted screenshots.
For looking at characters (`Lvl_Studio` is an empty photo studio): `ns.Studio`, `ns.Treadmill`, `ns.Face`,
`ns.Freeze`, `ns.Reveal`, `ns.Cam`, `ns.CamOn`, `ns.CamFace`, `ns.Hud` (see `docs/PEOPLE.md`).
`Tools/build.ps1` compiles the game code.
