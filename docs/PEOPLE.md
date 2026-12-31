# The people of Happy Acres (and what they really are)

Every character is a **blueprint**: a small JSON file that says what the person looks like. A blueprint *extends*
another one and lists only what is different, so a new character is usually ten lines. Each person can also carry an
**alien** block: the true form the Polaroid shows. The true form is the same body in the same clothes with an alien
head, two-fingered hands and patterned skin.

```
Art/people/blueprints/
  base/person.json      every default (start here to see all the knobs)
  base/worker.json      line worker: tee, apron, hairnet, gloves
  base/boss.json        stout manager: short legs, belly, wide head, suit, hard hat
  base/exec.json        tall executive: long legs and neck, narrow head, suit
  base/janitor.json     custodian: coveralls, cap, rubber gloves
  species/*.json        alien species: cyclops, stalker, tri, squid
  cast/*.json           the actual characters (the file name is the name the game uses)
```

## Make a new character

1. Copy a file in `cast/`, give it a new name (say `cast/Marge.json`) and change what you like:

```json
{
  "extends": "base/worker",
  "name": "Marge",
  "skin": "#c68b5e",
  "build": { "belly": 1.2, "height_cm": 160 },
  "head": { "shape": "round", "hair": { "style": "bun", "color": "#6b4a2b" }, "mouth": { "smile": 0.8, "lips": "#a04050" } },
  "outfit": { "top": { "color": "#d9a441" }, "gloves": "#e8e8e8" },
  "alien": { "species": "stalker", "skin": "#9be36b", "belly": "#2f8f5b" }
}
```

2. Build it: `python Tools/people/make.py Marge` (about two minutes; `--quality 0.6` is a quicker rough pass).
   That writes `Art/rig/Marge.nsm` and `Art/rig/Marge_Alien.nsm`, and a model sheet `Art/people/sheets/Marge.png`
   with standing views, the walk cycle from the side and the front, and the true form.
3. See it in the game: `Tools\shot.ps1 -Map /Game/NightShift/Maps/Lvl_Studio -Cmds "ns.After 5 ns.Studio Marge,..."`
   (see *Looking at them in the game* below), or place an `NSSupervisor` in a level with `Body = Marge` and
   `Alien = Marge_Alien`.

No code changes and no editor work are needed for a new character or a new body type: the proportions, the scale and
the eye positions all travel inside the `.nsm` file.

## What a blueprint can say

**build** – the skeleton's proportions, each as a fraction of a realistic adult's: `leg`, `spine`, `neck`, `arm`,
`hand`, `hip` (hip width), `shoulder` (shoulder width), `foot`. Then body mass: `belly`, `chest`, `hips`, `limb`
(arm and leg thickness). `height_cm` is how tall they stand in the game (to the top of the skull; hats and hair add
to it). `arm_spread` and `leg_spread` are degrees the arms and legs are held out from the body when animated: wide
bodies need more so hands clear hips and shoes clear each other.

**skin** – a colour.

**head** – `shape` (`bean`, `block`, `egg`, `bulb`, `pear`, `round`), `w`/`h`/`d` in cm, optional `jowls`, `chin`,
`blush`, `stubble`, `bags`.
- `eyes`: `r` (size), `x` (half the distance between them), `z` (height on the face, 0 chin .. 1 crown),
  `pupil`, `lid` (how open the eyelids rest: 1 wide awake, 0.7 heavy-lidded, 0.6 half shut), `toe`.
- `brows`: `color`, `angle` (+ stern, - worried), `thick`, `lift`, `arch`, `droop`.
- `nose`: `type` (`bulb`, `potato`, `pointy`, `hook`, `snub`, `button`), `size`.
- `mouth`: `w`, `smile` (+ up, - down), `open`, `lips` (a colour, for lipstick), `teeth` (`buck`, `grin`).
- `ears`: `size`, `out`.
- `hair`: `style` (`none`, `buzz`, `short`, `side_part`, `quiff`, `slick`, `bun`, `pony`, `bob`, `long`, `balding`,
  `combover`, `afro`, `curls`, `curly_top`, `mop`), `color`, `volume`, and an optional `streak` of another colour
  combed front to back: `{ "color": "#bfbfc8", "x": 5.0, "w": 5.0 }` (`x` cm from the middle, + = their left, or a
  list for several; `w` its width in cm). Dr. Voss (`ArenaDoc`) and Ms. Hatch wear one.
- `facial`: `style` (`stache`, `walrus`, `handlebar`, `beard`, `goatee`, `chinstrap`, `soul`), `color`, `size`.
- `glasses`: `style` (`round`, `square`), `color`.
- `hat`: `style` (`hardhat`, `cap`, `hairnet`, `beanie`, `toque`), `color`.

**outfit**
- `top`: `type` (`tee`, `polo`, `tank`, `jacket`, `coveralls`, `dress`), `color`, `sleeves` (`short`, `long`),
  `shirt` (the shirt colour under a jacket).
- `bottoms`: `type` (`pants`, `shorts`, `skirt`), `color`, `pockets`.
- `shoes`: `type`, `color`, `sole`.
- `gloves`: a colour, or null. `apron`: a colour, or null.
- `extras`: `tie`, `patch`, `badge`, `pearls` (each a colour).

**alien** – `species` (`cyclops`, `stalker`, `tri`, `squid`), then anything to change from that species' file:
`skin`, `belly` (the skin runs from the belly colour at the feet to the skin colour at the crown), `glow` (antenna
bulbs and lures), `iris`, `spots`, and a `head` block (`eye_r`, `lid`, `smile`, `teeth`, `feelers`, ...). `null`
means the person is exactly what they look like (Gus).

## How they are built (and why the arms stay on)

`Tools/people/` is the generator:

| File | What it does |
|---|---|
| `blueprint.py` | reads a blueprint and everything it extends |
| `skel.py` | the cartoon skeleton: the mannequin's bones with this body's proportions; poses it with the game's clips |
| `body.py` | the body: one clay figure (torso, shoulders, arms, hands, legs) with the outfit grown over it as cloth shells |
| `heads.py`, `hair.py` | the head, face, hair, hats, facial hair, glasses |
| `aliens.py` | the true forms' heads and skin |
| `solid.py` | layered solids -> one smooth mesh, with crisp colour edges between layers |
| `weights.py` | skin weights by diffusion through the inside of the body |
| `assemble.py`, `nsm.py`, `make.py` | put it together, write the `.nsm`, render the model sheets |
| `render.py` | the offline renderer used for the sheets |

Three things make these hold together where the old ones did not:

- **One surface.** Skin and clothes are a single mesh. A shirt is the body's own surface pushed out a centimetre and
  kept only where the shirt is, so a sleeve cannot gap from a shoulder. (The old people were separate arm, torso and
  leg parts pushed together.)
- **Weights through the flesh.** Each vertex is tied to bones by how far it is from them *through the inside of the
  body*, not in a straight line. An arm beside the chest does not pick up the spine, and around every joint the bones
  blend over about the limb's own thickness, which is what bends cleanly.
- **A wider rest pose.** The bodies are modelled with the arms lifted further out than the mannequin's 45 degrees
  (`bind_arm_raise`), so a chunky sleeve end is not touching the chest when the mesh is made. The game binds them
  in that same pose.

Two smaller things keep them clean up close: cloth edges are rounded over (soft clay lips, not cliffs), and where
two colours meet the mesh is cut along the true border, with both sides sharing the same weights so the seam never
opens when the body moves.

In the game (`NSRig`, `NSPlant`): a hidden mannequin plays the real idle / walk / jog clips with this body's bone
lengths, and the body is skinned to it. The head never bends, so it is not skinned at all: it rides the head bone as
its own mesh (that took the plant from about 46 to 68 frames a second on the GTX 970). The googly eyes are separate
balls on the head bone that look at you; the eyelids are half shells that swing down to blink, and each person's
resting eyelid height comes from the blueprint. Step rate follows leg length, so short legs take short steps
without sliding; in the plant the people walk at about 100-115 cm/s.

Model sheets and the cast catalogue are in `Art/people/sheets/`; in-game shots of the current cast are in `Promo/`
(`people_v4_*.png`).

## Looking at them in the game

`Lvl_Studio` is an empty photo studio. These console commands work in any level:

| Command | Does |
|---|---|
| `ns.Studio [A+B+C or all] [spacing] [0 people, 1 true forms, 2 both rows]` | spawn blueprint people in a row in front of you |
| `ns.Treadmill <cm/s>` | everyone walks on the spot at that speed (0 stands, -1 back to normal) |
| `ns.Face <degrees>` | turn everyone (90 = their left side to the camera) |
| `ns.Freeze 1` / `0` | hold them mid-step |
| `ns.Reveal 1` / `0` | show the true forms to the eye |
| `ns.Cam x y z yaw pitch [fov]`, `ns.Cam off` | a free camera |
| `ns.CamOn <name> <dist> <angle> <height> [fov]` | camera on one person; angle 0 = from their front |
| `ns.Hud 0` / `1` | hide the HUD |

`ns.DumpAnim` writes the skeleton and clips the offline previews use (`Art/rig/manny_skeleton.json`,
`anim_*.json`); run it again only if the mannequin or its clips change.
