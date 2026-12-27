# Night three: the tail (Main Street, 3 AM)

`Lvl_Street`. Play it with `Play-Street.cmd`, `ns.Street` from the console, or finish the bank (14 seconds after its
end card, the bank hands over to the street).

Chet Sterling reads the Channel 6 news: the face that tells the whole city what happened today. Every night at three
he walks out of the station on foot. The Underground want to know where he goes. You follow him like a private eye,
and get what he's up to on film.

## How it plays

1. **The briefing.** You start in the sewer under Main Street. Mole and Pip are in the drain grate ahead of you
   (E). They explain the job and the camera's lens.
2. **Up the ladder** (E at its foot). You come out of a manhole on the south sidewalk. Sterling is across the street
   outside Channel 6, on the phone. Get close enough to hear and you learn what the call's about.
3. **The tail.** He walks east along Main Street, stops, checks behind him, crosses Elm at the corner, buys
   tomorrow's paper from Sal at the newsstand, jaywalks over to admire himself in the pawn shop's window full of TVs
   (and watches the street behind him in the reflection), checks again, and ducks into the alley by the diner.
4. **The stakeout.** At the end of the alley is a lot behind the buildings: a CLOSED SET. A crater in the asphalt,
   film lights, a TV camera, the Channel 6 van, the "meteor" waiting on a dolly, two "witnesses" rehearsing their
   lines, the man running it, and a security man with a torch. Sterling stays put from here; get the photos.
5. **Get out: run.** With all three photos the set sees you (`ANSChase` "street", `docs/CHASES.md`): Mack and the
   Director come out of the lot after you and the man by the diner comes down the alley from Main Street. Get to the
   manhole in the alley (stand on it a moment to lift the lid, or E) and down to the sewer. End card.

## The rules of a tail

- **The distance chip** under the eye meter: `TAILING · 14 m` (fine), `TOO CLOSE` (he notices you twice as fast,
  and right behind him he hears your footsteps, worse running), `LOSING HIM` (more than ~29 m back, or he's been out
  of your sight a while).
- **Lose him**: more than 42 m behind, or out of sight for 14 seconds (and more than 12 m off). The screen goes dark
  ("YOU LOST HIM") and that stretch of the route starts over: he goes back to where it began, you to a spot behind.
- **He looks back.** He stops for half a second first (you can see it coming), then turns round. The chip says
  `HE'S LOOKING BACK!`. While he looks, anyone he can see in his view (about 55 degrees either side, out to 26 m,
  not through cars or walls) gets noticed. The eye meter fills:
  - moving: full rate; running: much worse; standing still: under half; crouched: a bit less again.
  - a passer-by right next to you: about half (you're one of a crowd).
  - pointing the camera at him through the lens: worse.
  - **blending in** (`NSBlendSpot`: E at a phone booth, the bus stop, a bench, a shop window): almost nothing.
    You can look around as much as you like; E stops.
  - closer than 6 m: twice as bad.
  - "Hm?" at about 40%, "...is somebody there?" at about 70% (and he keeps looking), full: **HE MADE YOU**
    ("Are you FOLLOWING me?!"), and the stretch starts over.
- When he isn't looking back he only sees what's ahead of him (and hears you right behind him).
- **The shop window**: at Honest Ed's he faces the TVs, and the reflection shows him the street behind him
  (`HE'S WATCHING THE SHOP WINDOW... THE REFLECTION!`). Don't stand behind him.
- A camera flash he can see is very suspicious. Use the lens.

## The lens (new): hold right mouse (left trigger) with the Polaroid

The view zooms right in (the photo too: about 16 degrees instead of 70), the Polaroid's flash stays off, and nobody
knows you took a picture. You walk slowly while you look through it. A photo through the lens counts things as far
away as they look (a quest card's photo range is scaled by the zoom). It works in every level.

## The case file (evidence)

Three photos (quest cards in `Data/quests/tail.json`, tags set on the people while the right thing is happening):

| card | tag | when |
|---|---|---|
| `tail_handoff` Sterling + tomorrow's paper | `photo:handoff` on Sterling | at the newsstand, while Sal hands it over and while he reads it |
| `tail_meteor` the "meteor" | `photo:meteor` on the meteor prop | any time |
| `tail_meeting` Sterling + the director | `photo:meeting` on the Director | from when Sterling reaches the set |

Overheard (mental notes): `tail_phone` (the phone call), `tail_tomorrow` (at the newsstand), `tail_plan` (on the set).
They all go on the quest board like any other card.

## The set (a stakeout)

The lot is an `NSZone` Restricted: Mack (security, torch) walks it; Doreen and Earl (the witnesses) see you if you
walk into their view. Caught: thrown out into the alley ("Closed set, pal. Beat it."). Sterling still looks round
toward the alley every 13 seconds or so: stay behind the dumpsters, crouch, and shoot from the alley through the lens.

## Who's who

| | Blueprint | |
|---|---|---|
| Chet Sterling | `cast/Anchor` | the one you tail (`target` in tail.json) |
| Sal | `cast/Vendor` | the newsstand |
| the Director | `cast/Director` | runs the set |
| Doreen, Earl | `cast/WitnessA`, `cast/WitnessB` | the "witnesses" (Doreen is human: she's just being paid) |
| Mack | `cast/GuardB` | set security |
| passers-by | `cast/NightOwl`, `cast/Drunk`, `cast/WorkerA`, `cast/WorkerB` | somebody to stand next to |

## Building blocks

| | |
|---|---|
| `ANSTailJob` (`NSTail`) | the job: an `ANSMission` (zones, guards, caught, end card) plus a target walking a route from `Data/jobs/<Script>.json` |
| `Data/jobs/tail.json` | the route, beat by beat (walk, face, wait for you, look back, talk, hold), checkpoints, the rules' numbers, the case file |
| `ANSBlendSpot` | somewhere to blend in: `Prompt`, `Doing`, `Stand`/`LeaveAt` (local), `EyeDrop` (sitting), `Cover` |
| `ANSLadder` | the manholes: E at the foot or up top; `Top`, `TopYaw`, `BottomYaw`, `bNoBottom`, `bLockedUntilEscape` |
| `ANSProxSpot` | the base of both: found by the crosshair by distance and facing, no collision needed |
| `ANSMission::NextMap` | where a job goes after its end card (the bank's is the street) |

A beat in tail.json: `go` (points to walk), `speed`, `face`, `wait_near` (wait for you this close, up on the street),
`check` (seconds looking back) and `look` (where; default: back the way he came), `lines` (`who` by blueprint),
`card` (learned if you heard at least half the lines), `hold`, `mirror`, `tag` [who, tag] (+ `keep_tag`),
`others` (what other people do as it starts), `start` [x, y, yaw] (where he starts this stretch over),
`checkpoint` [x, y, yaw] (where you start over), `stakeout`, `loop` + `check_every`.

The level is code: `Tools/build_street.py` (run `Tools/street.ps1`). Meshes: `Tools/street_meshes.py` (merged into
`gen_meshes.py`). Signs and posters: `Tools/make_street_art.py`.

Test commands: `ns.Street`, `ns.Tail <beat id or index>|evidence|state`, `ns.Blend`, `ns.Ladder [up|down]`,
`ns.Aim 1|0`, `ns.Follow <cm>|0` (an autopilot that tails him at that distance and freezes when he looks back: for end-to-end runs), plus `ns.Blind 1|0` (nobody sees you, Sterling included), `ns.Job brief`, `ns.Who <name> [dist]`.
