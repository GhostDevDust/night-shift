# Night Shift: web build

A three.js port of the Unreal demo that runs in a browser (it's what ghostdevdust.com plays). Same level, same
models and people, same rules: the code is ported from `Source/NightShift` line for line where it can be, in
Unreal units (cm, X forward, Y right, Z up, yaw in degrees). `js/core.js` converts to three.js (metres, Y up).

Play it locally: `python Tools/export_web.py` (once, and after the level or the art changes), then
`node web/tools/serve.cjs` and open http://localhost:8093 (`?level=bank` starts at the bank).

## What comes from where

| Web | Made by | From |
|---|---|---|
| `level.json`, `bank.json` | `Tools/export_web.py` | `Tools/build_plant.py` / `build_bank.py`, run against a stand-in `unreal` module that records every actor (no Unreal needed) |
| `assets/` (meshes, people, sounds, textures, manifest) | `Tools/export_web.py` | `Art/` (people are `Art/rig/*.nsm` repacked as `.nsw`) |
| `data/quests/` | `Tools/export_web.py` | `Data/quests/*.json` |
| `fonts/IndieFlower.ttf` | copied once | Indie Flower, SIL Open Font License (`fonts/OFL.txt`) |

`assets/` and `data/` are generated (gitignored); everything else is source.

| File | Port of |
|---|---|
| `js/main.js` | the game: loading a level, world queries (collision, line of sight), screens, travel between buildings, the frame |
| `js/player.js` | `ANSCharacter`: walking, crouch, hands and tools, focus/interact, mopping, the vent, photos, the Tape Light |
| `js/story.js` | `UNSStory` |
| `js/ui.js` | `SNSHud`, `SNSLaptop`, `SNSRps` (DOM, styled in `style.css` from the Slate code) |
| `js/interact.js` | `NSInteract.cpp`: pickups, laptop, door, vent, Tape Light |
| `js/scene.js` | `ANSScene`: the opening (Gus, the cow, the claw) |
| `js/plant.js` | `NSPlant.cpp`: cows, pens, claw, grinder, mixer, vats, the filling line, messes |
| `js/people.js` | `ANSSupervisor` + `UNSSkin`/`UNSLocoAnim`: blueprint people skinned on the mannequin, googly eyes, true forms |
| `js/nav.js` | where people can walk (the Unreal build's navmesh): a grid over the floors minus the obstacles, A* routes, keeping people out of things |
| `js/quests.js`, `js/board.js`, `js/grate.js` | `UNSQuests`, `ANSQuestBoard` + `SNSBoard`, `ANSGrate` + `SNSGrate` + the tunnels |
| `js/stealth.js` | `NSStealth.cpp`: zones, lockers, ducts, guards, the bank job |
| `js/level.js` | the static level from the json: shell, props, pictures, decals, lights |
| `js/post.js` | the ink outline (`Tools/ns_outline.py`) and tone mapping |
| `js/registry.js` | how features plug in: actor types by Unreal class name, hooks |

Not ported: the `ns.*` console commands (the test hooks are `window.ns` in `main.js`), the studio/lineup levels,
phones (it says so and stops).

Controller: `js/gamepad.js` (the `ANSCharacter::BuildInput` bindings: left stick move, right stick look, A jump, X use,
RT mop/snap, L3 run, R3 crouch, d-pad tools, Menu pause). On the laptop, grate and rock-paper-scissors screens the d-pad
moves a highlight between the buttons, A presses, B backs out; the board takes the arrow keys. A controller plays
without pointer lock; moving the mouse or pressing a key hands control back.

## Keeping it in step

When something changes in Unreal: re-run `Tools/export_web.py` for level/art changes; port behaviour changes to the
matching file above. New actor classes register in `registry.js` `ACTORS` (key = the class name in the json).

## Checks

`node web/tools/check.cjs <script.js> [outDir]` loads the build in headless Chrome (needs the server running, and
puppeteer-core: installed, or `PUPPETEER_DIR=<its folder>`) and
runs the script in the page with `ns` (`ns.start()`, `ns.run(secs)` steps the game, `ns.tp`, `ns.look`, `ns.who`,
`ns.photo()`, `ns.state()`, `ns.G`) and `shot(name)` for screenshots. Headless Chrome draws slowly, so step time
with `ns.run` instead of waiting. Example scripts: `Saved/web-tests/` (local).
