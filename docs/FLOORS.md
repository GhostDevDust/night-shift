# The promotion, the freight lift and the plant's other floors (Dec 30)

Dustin's ask: "after the other guy's fed into the blender, a little later one of the managers approaches you and says
congratulations you've been promoted, and gives you a key ring, giving you access to other floors. It'd be cool to
walk past a bioweapon arena, maybe even clean it, and a tech area that you sneak into (that's where you find the
special camera). I'd like a flashlight, and some of these to be a 'go clean up this mess', as well as a little more
sleuthing."

Everything is in `Lvl_Plant`, stacked: **Sub-level B** under the hall (floor z -1500), the **plant floor** (z 0) and
**Level 2** over the closet wing (floor z 1080), joined by a freight lift you really ride. Built by
`Tools/build_floors.py` (called from `build_plant.py`); the code is `Source/NightShift/NSFloors.*`.

## Night one, now

1. The opening is the same: the laptop, rock-paper-scissors, the mop, the three messes, Gus and the claw.
2. **Promoted.** Once Gus is gone and the three messes are mopped, a little later (`ANSPromotion`, 6 s) you hear the
   freight lift coming down. **Ms. Gloria Hatch (Facilities)** walks out, comes over and makes it official:
   "Congratulations, custodian. You've been promoted... These were Gus's. He won't be needing them." She hands you
   **Gus's key ring** (with a keychain **flashlight**: F), your first **work order** lands on the laptop, and she rides
   back up to her office. Walk away mid-speech and she comes after you ("Custodian! I'm TALKING to you.").
3. **Work order #2207: Arena 1** (`Data/jobs/orders.json`, id `arena`). Take the lift to **B**: the lobby,
   decontamination (the arch mists you), the observation gallery (Dr. Voss and Brick, the trial log), and through the
   window, four metres down, the arena pit. Stairs go down from the gallery's west door. Six messes (goo, stuffing,
   scorch). Specimen H-7 watches you from its pen and throws itself at the bars if you get close.
4. All clean: the PA thanks you and gives you **thirty seconds to clear the arena** ("TRIAL IN 30" chip). Then the
   trial: buzzer, red beacons, the gate goes up, a dummy dressed as a sewer worker comes down on its cable, the Hound
   tears it apart, sniffs at the big drain ("It KNOWS what's down there") and is sent back to its pen. Still in the pit
   when the gate opens? It comes for you; get up the stairs (it can't climb) or Brick hauls you out by the collar
   (heat +1). Watch it from the gallery window.
5. **The Underground call** (after the trial): "We saw what they gave you. His keys." At the closet drain Mole and Pip
   send you **up to Level 2**: Gus said Imaging threw out a camera "that shows them the way they really are".
   Meanwhile Ms. Hatch mails **work order #2208: the Level 2 corridor** (the leaky water cooler; a reason to be up
   there with a mop).
6. **Signal & Imaging** (restricted, dark, guarded): Officer Kemp walks it with his flashlight, Wes minds the screens.
   Ways in: the badge door (it only opens for staff... slip in behind Kemp when he comes through), or **your keys open
   the custodial closet** on Level 2, and a duct runs from it behind Imaging (a grille looks down into Imaging, a vent
   drops you in, the duct goes on to the signal room). The **reject bin** in Imaging has the camera: R&D's tag says
   "DEFECTIVE: photographs staff AS-IS. DESTROY." Caught with it still in the wing and Kemp takes it back to the bin.
7. Tape it up (laptop: Craft), equip it, photograph Plimpton: the rest of night one is as before.

## Sleuthing (new questlines, `Data/quests/`)

| Questline | How you find things out |
|---|---|
| **The Promotion** (`promotion.json`) | Hatch's speech (card *PROMOTED?! an hour after Gus*); Gus's writing in the restroom's end stall (read it); Hatch on the phone in her office ("Friday. Line three. Same as the last one."); **your personnel file** open on a desk in Personnel: *Transfer date: FRIDAY*. Pinned: *the PROMOTION is a TRANSFER*. |
| **Arena 1** (`arena.json`) | The handlers in the gallery (*they're breeding it for the SEWERS*); the trial log on the whiteboard (*DEPLOY: SEWER SWEEP (spring)*); a photo of H-7 once you have the camera; pass the trial log down a grate to warn the Underground. |
| **Signal & Imaging** (`imaging.json`) | Kemp and Wes talking (the reject bin, the knocking in the duct); the uplink screen in the signal room (*221 -> CHANNEL 6 -> ALL HOMES, 98.7%*: ties cow 221 to night three's Channel 6); the tray of rejected badges by the bin (needs the flashlight: *none of the faces are faces*). |

The Underground have something to say about every one of them (`underground.json` takes).

## The pieces

| | |
|---|---|
| `ANSLift` | The freight lift. A car (steel box, wooden bumpers, a caged bulb) that really moves in its shaft; a scissor gate at each end (instanced bars that fold); bi-parting landing doors (top half up into the wall, bottom half down into the floor); three floor buttons on the car's panel, a call button beside each landing, a lit letter over each door. Needs `NeedItem` (the key ring). Floors are data on the actor (`FloorKeys/Names/Z/Rear`): the car's front opens onto the plant floor and B, its back onto Level 2. The janitor rides on the car floor (character movement bases on it); people the story sends along are `Riders`. Won't shut on someone in the doorway. |
| `ANSPromotion` | Directs the promotion: waits for the stage `Promoted`, brings Hatch down in the lift, walks her to you, plays the `promotion` conversation (a `direct`, `manual` one), gives the keys on line `KeysAtLine`, hands out the `arena` order, rides her back up (`OfficePath`). |
| `ANSSpecimen` | H-7: parts like the cows (`SM_Spec*`), paces its pen, watches you, lunges at the bars (`GateIn`/`GateOut`), scripted moves for the trial (`GoTo`, `Maul`, `Sniff`, `Charge`, `Roar`). Tagged `photo:specimen`. |
| `ANSArena` | Arena 1: watches the `arena` order, the PA and the countdown, the gate (`SM_PenGate`, lifts), the winch and the dummy (`SM_ArenaDummy`), red lights tagged `ArenaBeacon`, hauling you out of the pit. Sets the story flag `trial` when it's over. |
| `ANSClue` | Something to read (a whiteboard, a file, a screen, graffiti): E holds it up on screen (`UNSStory::Read`), E again or walking off puts it down; cards with `"learn": {"read": "<ClueId>"}` come to mind. `bDark`: too dark to read without the flashlight. |
| `ANSPlantWatch` | The plant's own security (an `ANSMission` with no job): restricted zones and guards like the bank, the story's objective stays up, caught = walked back to the lift lobby (and the camera goes back in the bin if you're still in the wing with it). |
| `ANSDoor` | Now locks: `NeedItem` (Gus's keys open the custodial closets) or `bStaffOnly` (badge doors: never for the janitor; people still open them). Looking at a locked one says why. |
| `ANSPoop` | Messes have a `Kind` (`Poop`, `Goo`, `Stuffing`, `Scorch`, `Water`, `Coffee`: each a heap over a splat, `SM_*` in `Tools/floor_meshes.py`) and a `Job` (the work order they count for; empty = the opening's three). |
| `UNSStory` | New stages `Promoted` and `ArenaJob` (between `CleanMess` and `BackToCloset`); `FindCamera` now means Signal & Imaging. Work orders (`Orders`, `GiveOrder`, `CompleteOrder`: the mail, the objective line "Work order: ... (2/3)", heat -1 when done, `next` order after `next_delay` s), story `Flags`, the reading panel, `bTorchOn`, a scene chip (`SceneText`) and objective (`SceneObjective`). All carried by `UNSCarry`. |
| The flashlight | `ANSCharacter::Torch`: a spot light low on the left of the view (shadows on), F / controller Y, needs the key ring. In a restricted area guards see you from 40% further and quicker with it on, and they notice where its beam lands ("Who's got a light on in here?") and come to look. Signal & Imaging is dark (a post-process volume drops the exposure there). |
| Quests | Requirements `item:<Id>`, `order:<id>` (done), `stage:<Name>` (reached), `flag:<name>`; card learn `read`; conversations `direct` (said to you: no clamming up, they look at you) and `manual` (only the story starts them); overhearing and subtitles only from your own floor. |
| The map | One page per floor: `Lvl_Plant_B` and `Lvl_Plant_2` are drawn from the same layout dump (`floor_z` in `Tools/make_maps.py`; `Tools/maps.ps1 Lvl_Plant` draws all three). The page follows the floor you're on; when what you want is on another floor, the red X sits on the lift. |

### Work orders (`Data/jobs/orders.json`)

```json
{ "id": "arena", "title": "Arena 1: post-trial clean-up",
  "objective": "Work order: clean up Arena 1 (Sub-level B: ...)", "floor": "B",
  "mail": { "from": "...", "subject": "...", "body": "..." },
  "done_toast": "...", "done_mail": { ... },
  "next": "corridor", "next_delay": 40 }
```
Place the messes in a level script with `Job` = the id (`mess("goo", x, y, z, "arena")` in `build_floors.py`); the
story counts them when the level starts. Give an order from code (`UNSStory::GiveOrder`), or chain it with `next`.

## Building and testing

- Meshes: `Tools/floor_meshes.py` (`python Tools/preview_floor.py` renders `Saved/floor-previews`), signs and screens
  `Tools/make_floor_art.py`, sounds `Tools/make_floor_sounds.py`, people `Hatch`, `ArenaDoc`, `Handler`, `SecGuard`,
  `SignalTech` (`Art/people/blueprints/cast`). Machines `floors/decon`, `floors/uplink` (`Tools/make_machines.py`).
- Then `Tools/assets.ps1 meshes|textures|sounds`, `Tools/plant.ps1`, `Tools/maps.ps1 Lvl_Plant`.
- Test commands: `ns.Promote [done]`, `ns.Lift B|1|2 [ride]`, `ns.Floor B|1|2` (stand at that floor's lift landing),
  `ns.Order <id> give|clean|done`, `ns.Trial [secs]`, `ns.Torch 1|0`, `ns.Read <clue>|close`, `ns.Flag <name> [0]`,
  and `ns.Stage ArenaJob` (or later) hands you the keys and the orders up to there.
- Light leaks: the floors are stacked and most lamps don't cast shadows, so every lamp's radius stops short of the
  floor above or below it (B's lamps hang low, Level 2's sit high). Keep it that way when adding lights.
