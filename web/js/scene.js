// The opening scene (a port of ANSScene, NSPlant.cpp): after rock-paper-scissors Gus goes for the loose cow, walks
// her back to her stall, and the claw takes him instead. Everyone watches the grinder for a moment, then carries on.
import { Stage } from './story.js';

export class OpeningScene {
  constructor(G, def) {
    this.G = G; this.label = def.label;
    const p = def.props || {};
    this.stallRow = p.stall_row || 0; this.stallCol = p.stall_col === undefined ? 13 : p.stall_col;
    this.refs = { gus: p.gus, cow: p.cow, claw: p.claw, pens: p.pens, grinder: p.grinder, boss: p.boss };
    this.step = 'Idle'; this.stepT = 0; this.stall = [0, 0, 0]; this.coax = 0;
  }
  wire() {
    const A = this.G.actors, r = this.refs;
    this.gus = A.get(r.gus) || null; this.cow = A.get(r.cow) || null; this.claw = A.get(r.claw) || this.G.claw;
    this.pens = A.get(r.pens) || this.G.pens; this.grinder = A.get(r.grinder) || this.G.grinder; this.boss = A.get(r.boss) || null;
  }
  go(s) { this.step = s; this.stepT = 0; }
  /** Out on the plant floor (not the closet or the restroom past the +Y wall) and near enough to see Gus. */
  watching(J, Gus) { return J.loc[1] < 1390 && Math.hypot(J.loc[0] - Gus.loc[0], J.loc[1] - Gus.loc[1]) < 2600; }

  /** After rock-paper-scissors. */
  start() {
    if (this.step !== 'Idle' || !this.gus || this.gus.dead) return;
    if (this.pens) this.stall = this.pens.reserveStall(this.stallRow, this.stallCol);
    this.gus.say("Ha! Mop's in the corner, pal. I got Bessie.", 4);
    // out the closet door, down the aisle, to the cow
    const C = this.cow ? this.cow.loc : [2700, -150, 0];
    this.gus.scriptGo([[800, 1300, 0], [900, 900, 0], [1500, 450, 0], [C[0] - 160, C[1] + 90, 0]], 190);
    this.go('GusToCow');
  }

  tick(dt) {
    this.stepT += dt;
    const G = this.G, S = G.story, J = G.player, Gus = this.gus;
    const everyone = (fn) => { for (const p of G.people) if (p !== Gus && !p.dead) fn(p); };
    switch (this.step) {
      case 'GusToCow':
        if (!Gus) { this.go('Done'); break; }
        if (Gus.scriptDone()) {
          Gus.say("C'mon, Bessie. Back to bed.", 3);
          if (this.cow) this.cow.follow = Gus;
          // along the aisle to the front of the empty stall
          Gus.scriptGo([[this.stall[0] + 60, -250, 0], [this.stall[0], -290, 0]], 120);
          this.go('LeadCow');
        }
        break;
      case 'LeadCow':
        if (Gus.scriptDone()) {
          // hop over the trough into the stall and wave her in
          Gus.scriptGo([[this.stall[0], this.stall[1] + 40, 0]], 100, true);     // straight over the trough
          this.go('IntoStall');
        }
        break;
      case 'IntoStall':
        if (Gus.scriptDone()) {
          Gus.hold(60, this.cow ? this.cow.loc : [this.stall[0], this.stall[1] + 300, 0]);
          Gus.say('In ya go. Easy... easy...', 4);
          this.go('WaitWatch');
        }
        break;
      case 'WaitWatch':
        // the claw only comes for him once you're out on the floor to see it
        if (this.stepT > 2 && J && this.watching(J, Gus)) {
          if (this.claw) this.claw.grabTarget(Gus);
          this.go('WaitClaw');
        } else if ((this.stepT % 7) < dt && this.stepT > 1) {
          Gus.hold(60, this.cow ? this.cow.loc : [this.stall[0], this.stall[1] + 300, 0]);
          Gus.say(this.coax++ % 2 ? 'Easy, girl... easy...' : "C'mon, Bessie. In ya go.", 3);
        }
        break;
      case 'WaitClaw':
        if (this.stepT > 3 && (this.stepT % 6) < dt) Gus.say("...hey, who's driving that thing?", 3);
        if (Gus.isGrabbed()) {
          if (this.cow) { this.cow.follow = null; this.cow.setHome(this.cow.loc); }
          S.toast('GUS?!', [1, 0.45, 0.35], 4);
          if (J) J.cinematic(Gus, 7.5);
          this.go('Grabbed');
        }
        break;
      case 'Grabbed':
        if (Gus.dead) {
          // ground. Everyone on the floor stops and watches the grinder...
          const M = this.grinder ? this.grinder.mouth() : [3250, -750, 600];
          everyone((p) => p.hold(3.6 + Math.random() * 0.6, M));
          if (J) J.cinematic({ loc: [M[0], M[1], M[2] - 120] }, 3.5);
          this.gus = null;
          this.go('Watch');
        }
        break;
      case 'Watch':
        if (this.stepT > 4.2) {
          // ...and carries on as if nothing happened
          if (this.boss) this.boss.say("Hm. Line's running a little behind.", 3);
          if (this.cow) this.cow.setHome([this.stall[0], this.stall[1] + 300, 0]);
          this.go('Resume');
        }
        break;
      case 'Resume':
        if (this.stepT > 3) {
          if (this.boss && J) { this.boss.hold(2.5, J.loc); this.boss.say('Custodian! Back to work.', 4); }
          S.toast('Mr. Plimpton: "Custodian! Back to work."', [1, 0.85, 0.3], 5);
          S.gusGone = true;
          if (S.messCleaned >= S.messTotal && S.stage === Stage.CleanMess) S.setStage(Stage.BackToCloset);   // mopped up already
          this.go('Done');
        }
        break;
      default: break;
    }
  }
}
export { Stage };
