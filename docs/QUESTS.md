# The quest board

The painting over the desk in the broom closet ("CLEANLINESS IS GODLINESS", a heroic janitor with his mop) is
the quest board. Walk up to it and press **E**: the canvas revolves on its middle, half of it swinging into the wall,
and comes round as a cork board with your notes, photos and red string. Press **Esc** (or E) and it swings back to the
painting.

It starts blank. Things go up on it as you find them out:

1. **Out in the plant you learn something.** You overhear a conversation (subtitles at the bottom, speech over their
   heads) or you get something in a Polaroid. That's a *mental note* (or evidence in your pocket): a toast tells you,
   and a yellow sticky note under the objective says to pin it up.
2. **At the board, your janitor writes it up and pins it.** A scrap of notepad paper comes up in front of you, the
   pencil scribbles the note, it flies to its spot, a pin goes in and red string runs to whatever it connects to.
   Photos come out of your pocket, get a caption scribbled on and go up the same way. Space hurries it along.
3. **Pinning something can make you think of something else**, which gets written straight up after it.
4. Click a card (or A / D) to lean in and read what you know about it. The questline list (top left) shows each
   quest's next step, or SOLVED.

## The demo questline: Cow 221

- After the opening (Gus is gone), Mr. Plimpton and the two execs talk on their tour of the floor. Get within about
  6.5 m of them and you overhear it; get right up in Plimpton's face and they clam up ("Do you MIND, custodian?"),
  walk too far off and you miss the rest (they'll say it again later).
- Mental note: **COW 221 ??**. Pin it on the board: new quest, *find cow 221 in the pens*.
- Every cow wears a yellow ear tag with a number. Cow 221 is in the back row of the pens (as Plimpton said), toward the grinder end,
  and the claw never takes her. Photograph her (within ~9 m, in frame, nothing in the way).
- The photo shows what the lens sees: a transmitter strapped behind her horns, antenna and all. Pin the photo: red
  string to the note, and your janitor scribbles **she's WIRED. who's listening??** on a fresh card. Solved.

## The Underground: eyes in the sewer grates

The people the broadcast never took live under the plant. There are three sewer grates set into the floor (by the
closet door, by the mess near the grinder, past the end of the canning line): real 80 cm holes with a black pit and
still water under the bars.

- **They watch you.** Once Gus is gone, whenever you're within ~8 m of a grate (the nearest one) and none of *them*
  is within ~4 m of it, a pair of eyes comes up to just under the bars, follows you and blinks. A second, smaller
  pair pokes up now and then. When Plimpton, an exec or a worker walks close, the eyes sink back into the water.
- **The first time you look straight at them**, Pip whispers "...he's LOOKING at us", Mole hisses "Down, Pip!" and
  they duck. Mental note: **EYES in the drain??** Pin it: new quest, *Eyes in the Grate*.
- **E at a grate (eyes up) = crouch and talk.** The view drops and leans in, the eyes come right up to the bars.
  The first time, Mole and Pip introduce themselves (mental note: **the UNDERGROUND**). After that it's a quick
  hello, then **pass something down**: any card pinned on your board. Cards they care about get an answer and a
  purple *PASSED DOWN* stamp on the board; anything else gets a shrug. If one of them walks up mid-talk, the eyes
  vanish ("Someone's coming!" / "Act natural. MOP.").
- Passing them the **photo of cow 221** is the payoff: it's not a bug, it's a transmitter; she's *broadcasting*.
  Mental note **221 isn't listening - she's BROADCASTING**, strung to the photo and to the Underground card.
  Pin it: *Eyes in the Grate* solved. Useful passes also grow The Underground's followers on the laptop.
- Later, coming near a grate gets a whisper now and then ("Psst. Custodian.").

## The tunnels (fast travel)

Every sewer grate is a stop on the Underground's tunnels. Walk up to a grate once and it's on your list, whichever
building it's in. To travel: crouch at any grate (E), get through their hello, then **Take the tunnels... [T]** and
pick a stop (click or 1-9). The screen goes black ("...through the tunnels..."), and you come up next to that grate:
in the same building straight away, or in the other one after it loads.

| Stop | Where |
|---|---|
| `plant_closet` | Happy Acres: outside your closet |
| `plant_grinder` | Happy Acres: by the grinder |
| `plant_cans` | Happy Acres: past the canning line |
| `bank_closet` | Unity Savings & Loan: the janitor's closet |

So, plant to bank: walk up to the bank's grate once (night two starts right next to it), and from then on any
plant grate takes you there and the bank's grate takes you back.

**What comes with you** (`NSCarry`, on the GameInstance; nothing is saved to disk, so quitting still starts over):
tools, items, mail, photos and posts, the quest board (everything pinned goes back up), what you've overheard and
passed down, the Underground, how far the bank job got, and what's already done in each building: taken pickups,
cleaned messes, the opened vent, and Gus (still gone). The night-one end card doesn't come back.

A new grate is an `NSGrate` with `StopId`, `StopName` and `ArriveYaw` (the side of the grate you come up on);
`Tools/build_plant.py` (`GRATE_STOPS`) and `build_bank.py` set them. Test: `ns.Tunnel <stop>|all|list`,
`ns.Bank`, `ns.Plant` (all keep what you've got), `ns.Sewer tunnels`.

## Adding a questline

Each file in `Data/quests/*.json` is one questline (read at the start of play; no rebuild needed).

```json
{
  "id": "cow221",                 // unique
  "title": "Cow 221",             // the board and the HUD call it this
  "solved": "She's wired...",     // shown once every card is pinned
  "objectives": [                 // the current step = the first whose card you don't know yet
    { "until": "photo221", "text": "Find cow 221 in the pens..." }
  ],
  "conversations": [ ... ],
  "cards": [ ... ]
}
```

**Cards** (things on the board):

| key | |
|---|---|
| `id` | unique across all questlines |
| `kind` | `note` (default) or `photo` |
| `text` | the handwriting on the note; for a photo, the caption scribbled on the print |
| `detail` | what you know about it (the panel when you look closer) |
| `found` | a line said when you learn it (a photo's pop-up caption) |
| `learn` | how you learn it, one of: `{"heard": "<conversation id>"}`, `{"photo": "<actor tag>", "range": 900}`, `{"after": "<card id>"}` (pinning that card makes you think of this one), `{"seen": "<contact id>"}` (first look at their eyes), `{"talked": "<contact id>"}` (first talk), `{"passed": "<card id>"}` (handing that card down a grate) |
| `links` | card ids it's tied to with red string (either side can list it) |
| `at` | `[x, y]` cm from the board's centre (x right, y up; the board is 128 x 96). Leave it out to let the board find a free spot |
| `tilt` | degrees |
| `paper` | `yellow` (default), `white`, `pink`, `blue` |
| `ink` | `blue` (default), `red`, `pencil`, `black` |

**Photo targets** are actor tags. Every cow is tagged `cow:<ear tag>`. To make anything else photographable for a
quest, give it a tag in `Tools/build_plant.py` (`actor.tags = ["photo:memo"]`) and use `"learn": {"photo": "photo:memo"}`.

**Conversations:**

| key | |
|---|---|
| `id` | what a card's `learn.heard` points at |
| `speakers` | people by blueprint (`Plimpton`, `ExecA`, `WorkerA`...) or display name; all must be standing within `spread` (520) of each other |
| `names` | how the subtitles name them, same order |
| `requires` | `opening` (after Gus), `mop` (he has the mop), `known:<card>`, `pinned:<card>` |
| `hear` | how close you have to get (cm, default 650) |
| `too_close` | what the first speaker says if you walk right up in front of them |
| `lines` | `{"who": <index into speakers>, "say": "..."}` |

**Contacts** (people you pass things to; `Data/quests/underground.json` has the Underground):

| key | |
|---|---|
| `id` | what a grate's `Contact` and a card's `learn.seen` / `learn.talked` point at |
| `names` | who's talking (`who` in lines indexes this): the first pair of eyes, then the second |
| `requires` | same as conversations (`opening`, `known:<card>`, `pinned:<card>`), plus `mop` (the janitor has his mop) |
| `call` | lines whispered up the drains once, as subtitles wherever you are, the moment `requires` is first met (the Underground reaching out after Gus) |
| `story` | `{"called": "<stage>", "met": "<stage>"}`: move the story on (never back) when they call, and when the first talk ends (`ENSStage` names) |
| `spotted` | lines (`{"who", "say"}`) the first time you look at them; then they duck |
| `intro` | the first talk; when it ends, cards with `learn.talked` come to mind |
| `psst` | one-liners when you come near later |
| `hello` | opening line when you talk again (one at random) |
| `takes` | `{"card": "<id>", "lines": [...]}`: what they say when you pass that card (it gets stamped PASSED DOWN; cards with `learn.passed` = it come to mind) |
| `shrug` | a card they've no use for |
| `empty` | you've nothing pinned yet |
| `company` | one of them walked up mid-talk |

Grates are `NSGrate` actors (`Contact`, `Size`, `Depth`, `SeeRange`, `WatchRange`); `Tools/build_plant.py` places
them (the plant has one, `CLOSET_GRATE`, in the broom closet floor) and cuts the floor round their tiles.

## Code

| | |
|---|---|
| `NSQuests` | `UNSQuests`: loads the JSON, card states (hidden / known / pinned), conversations, photo checks, the HUD line |
| `NSQuestBoard` | `ANSQuestBoard`: the painting / cork board, the revolve, writing, pinning, string, quest-mode camera |
| `NSUI` | `SNSBoard` (quest-mode screen), `NoteCard` / `PrintCard` (cards drawn into textures with `FWidgetRenderer`), HUD sticky note + subtitles |
| `NSPlant` | cows' ear tags; `ANSCowPens` `KeepTag/KeepRow/KeepCol/bKeepWired` = cow 221 |
| `NSGrate` | `ANSGrate`: the sewer grate, its pit, the eyes (peek, follow, blink, duck), whispers |
| `NSUI` `SNSGrate` | crouched at a grate: their lines, the pass-it-down menu |

The handwriting is Indie Flower or Ink Free from `C:\Windows\Fonts` (Windows has them; nothing is copied into the
repo). Drop any `.ttf` at `Art/fonts/Hand.ttf` to use that instead. The painting is `Art/textures/T_PaintingJanitor.png`
(`Tools/sd_painting.py`: Stable Diffusion via ComfyUI, then the ribbon lettering in PIL); `T_Cork.png` comes from the
same script.

Test commands: `ns.Board` / `ns.Board close`, `ns.BoardSkip`, `ns.Card <n|id|none>`, `ns.Hear <conversation>`,
`ns.Talk <conversation>`, `ns.Learn <card>`, `ns.Cow <ear tag> [dist]`, `ns.SkipOpening` (count Gus as gone),
`ns.Grate <n> [dist] [yaw]` (stand by grate n, 0 = westmost), `ns.Sewer open|next|pass <card>|close|spot`.

Packaging note: `Data/` is read from disk like `Art/rig`; a packaged build needs it staged (Project Settings, Additional
Non-Asset Directories to Copy).
