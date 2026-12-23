// Extension points shared by the modules, so a feature (quests, the grates, the bank job) can plug into the game
// without main.js importing it by name.
//
// ACTORS[cls](G, def) builds a gameplay actor exported in level.json (def = { cls, label, loc, rot, props }) and
// returns it (or null). The returned object may have:
//   tick(dt)                      called every frame while the level is live
//   destroy()                     called when the level is torn down
//   focus  { at: [x,y,z], r }      makes it an interactable: the crosshair finds it within 260 cm (UE cm)
//   prompt(player) / canInteract(player) / interact(player)
//   label                         its level label (carry uses it to remember what's gone)
//
// HOOKS.<name> are lists of functions other modules call into (each is optional):
//   levelReady(G)                  after a level's actors exist and the player is placed
//   levelGone(G)                   before a level is torn down
//   photo(G, info)                 a photo was taken: { index, eye, fwd, fromCover, boss, alien }
//   frame(G, dt)                   every frame, after actors tick
export const ACTORS = {};
export const HOOKS = { levelReady: [], levelGone: [], photo: [], frame: [] };
export function hook(name, G, ...args) { for (const f of HOOKS[name]) f(G, ...args); }
