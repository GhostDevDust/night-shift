# Night two: the bank job (Unity Savings & Loan)

`Lvl_Bank`. Play it with `Play-Bank.cmd`, `ns.Bank` from the console, or finish night one (13 seconds after the end
card, the plant hands over to the bank).

You clean the bank at night. The lobby is public: nobody cares where the custodian mops. Past the **STAFF ONLY**
door is the restricted wing: guards with flashlights, the security office, the vault, a supply room and the
**Chairman's office**. The Underground want his picture, taken through *your* camera, and brought back out.

## How it plays

1. **The briefing.** You start in the janitor's closet looking at a floor grate. Mole and Pip come up under it: talk
   to them (E). They tell you the job, the rules, and point at the vent behind you.
2. **Get in.** Either walk through the STAFF ONLY door when the corridor guard has his back turned, or open the vent
   in the closet's north wall (E), crouch (C) and crawl through duct A; it comes out at the west end of the corridor.
3. **Get the picture.** The Chairman walks his office: the desk, the window, past the west wall, the shelves. The
   safe way: through the supply room, the vent in its east wall into duct B, which runs inside the wall and has two
   barred grilles that look straight into the office. Wait for him to cross in front of one and take the photo.
   (Duct B's third vent opens into the office itself if you're feeling brave.) Photos from cover use no flash, so
   nobody notices. The lens shows his true form: a gold squid-thing in a green suit.
4. **Get out.** Back to the janitor's closet without being caught. If they catch you with the photo, they take it.

## Being seen

- Guards (and the Chairman) only care about you inside the restricted wing. They look where their head points, in
  a cone (their flashlight shows it), out to about 13 m, and not through walls or closed doors.
- The **eye meter** at the top of the screen is how close the most suspicious one is to catching you. Further away,
  off to the side of their view, or **crouched (C)**, it fills slower; right behind them they hear you anyway.
  - "Hm?": they stop and look where they saw something.
  - "Who's there?!": they walk over to where they last saw you, then stand and look around.
  - Out of sight long enough and they give up ("...must've been the pipes").
  - Full: **CAUGHT**. The screen goes dark and you're walked back to the janitor's closet.
- A camera flash in the open is very noticeable to anyone who can see it.
- **Hiding places:** the janitor's lockers (E to step in, look out through the slats; E to step out). Five line
  the corridor and one is in the supply room. **Ducts:** inside one, nobody can see you (HIDDEN).
- RESTRICTED AREA shows at the top whenever you're somewhere they'd catch you.

## Who's who

| | Blueprint | Does |
|---|---|---|
| Dobbs | `cast/GuardA` | walks the corridor end to end |
| Pruitt | `cast/GuardB` | watches the security monitors, steps out to look down the corridor now and then |
| Moss | `cast/GuardA` (smaller) | loops the supply room and the Chairman's door |
| the Chairman | `cast/Chairman` | walks his office; sees you if you walk in on him |

## Building blocks (for the next mission)

| | |
|---|---|
| `ANSZone` (`NSStealth`) | a box: `Restricted` (guards care) or `Duct` (hidden) |
| `ANSHideCloset` | a louvered locker you hide in |
| `ANSDuctVent` | a vent cover you open and crawl through, or a fixed see-through grille (`bWindow`) |
| `ANSMission` | the job: briefing (an Underground contact in `Data/quests/bankjob.json`), objectives, caught / sent back to `Checkpoint`, boss photo, way out, end card |
| `ANSSupervisor` | `bGuard`, `SightRange`, `SightAngle`, `bTorch` (flashlight), `bBoss` |
| `ANSCharacter` | crouch (C / Ctrl), lockers, photos from cover |

The level is code: `Tools/build_bank.py` (run `Tools/bank.ps1`). It borrows `build_plant.py`'s helpers.
Signs and posters: `Tools/make_bank_art.py`, then `Tools/assets.ps1 textures`.

Test commands: `ns.Bank`, `ns.Blind 1|0` (guards see nothing), `ns.Job brief|photo`, `ns.Crouch`, `ns.Hide`,
`ns.Vent`, `ns.Who <name> [dist]`, `ns.Put <name> x y`, `ns.Walk <secs>`, plus `ns.Sewer`, `ns.Tp`, `ns.Look`,
`ns.Photo`, `ns.Equip 2`.
