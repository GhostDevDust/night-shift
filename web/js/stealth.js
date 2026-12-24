// Night two's stealth job: a port of NSStealth.cpp.
//   NSZone        a box of space: Restricted (guards care) or Duct (inside the walls, nobody sees you)
//   NSHideCloset  a louvred janitor's locker: E in, look out through the slats, E out
//   NSDuctVent    a vent cover you open and crawl through crouched, or a fixed see-through grille (window)
//   NSMission     the job (ANSMission): briefing, get in, the boss photo, get out, caught and walked back, end card
// The guards themselves are people.js (Person.tickGuard, the torch). Unreal units throughout (cm, X fwd, Z up).
import { THREE, CM, D2R, clamp, smooth, finterp, randInt, setUE, ueMat, flatMat, SHAPES, audio } from './core.js';
import { textCard } from './level.js';
import { Tool } from './story.js';
import { Door } from './interact.js';
import { ACTORS, HOOKS } from './registry.js';

// ------------------------------------------------------------------------------------------------ helpers
const _m = new THREE.Matrix4();

/** An actor-local point (yaw only) to world. */
function toWorld(loc, yaw, p) {
  const c = Math.cos(yaw * D2R), s = Math.sin(yaw * D2R);
  return [loc[0] + p[0] * c - p[1] * s, loc[1] + p[0] * s + p[1] * c, loc[2] + p[2]];
}

/** World AABB of an actor-local box (centre, full size in cm) on an actor turned by a quarter yaw. */
function quarterBox(loc, yaw, at, cm) {
  const c = toWorld(loc, yaw, at);
  const turned = Math.abs(Math.round(yaw / 90)) % 2 === 1;
  const hx = (turned ? cm[1] : cm[0]) / 2, hy = (turned ? cm[0] : cm[1]) / 2, hz = cm[2] / 2;
  return { x0: c[0] - hx, x1: c[0] + hx, y0: c[1] - hy, y1: c[1] + hy, z0: c[2] - hz, z1: c[2] + hz };
}

/** One mesh from a list of cube parts: { at: [x,y,z] cm, cm: [sx,sy,sz] cm, rot: [pitch,yaw,roll] } in a UE frame. */
function cubes(parts, mat, shadow = true) {
  let nv = 0, ni = 0;
  const geos = parts.map((p) => {
    const r = p.rot || [0, 0, 0];
    const g = SHAPES.Cube.clone().applyMatrix4(ueMat(_m, p.at[0], p.at[1], p.at[2], r[0], r[1], r[2], p.cm[0] / 100, p.cm[1] / 100, p.cm[2] / 100));
    nv += g.attributes.position.count; ni += g.index.count;
    return g;
  });
  const pos = new Float32Array(nv * 3), nrm = new Float32Array(nv * 3), idx = new Uint32Array(ni);
  let vo = 0, io = 0;
  for (const g of geos) {
    pos.set(g.attributes.position.array, vo * 3); nrm.set(g.attributes.normal.array, vo * 3);
    const a = g.index.array;
    for (let i = 0; i < a.length; i++) idx[io + i] = a[i] + vo;
    vo += g.attributes.position.count; io += a.length;
    g.dispose();
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  geo.setIndex(new THREE.BufferAttribute(idx, 1));
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = shadow; m.receiveShadow = true;
  return m;
}

/** NS::Flat with an Unreal linear colour. */
const flatLin = (r, g, b) => flatMat({ color: new THREE.Color(r, g, b) });

/** Per-level state: the zones, lockers and vents of the level that's loaded now. */
function state(G) {
  if (!G._stealth || G._stealth.scene !== G.scene) G._stealth = { scene: G.scene, zones: [], lockers: [], vents: [], doors: [] };
  return G._stealth;
}

const addBox = (list, b) => { if (!list.includes(b)) list.push(b); };
const dropBox = (list, b) => { const i = list.indexOf(b); if (i >= 0) list.splice(i, 1); };

// ============================================================================================ zone
/** A box of space (actor transform + extent, no collision). */
export class Zone {
  constructor(G, def) {
    const p = def.props;
    this.label = def.label;
    this.kind = /duct/i.test(String(p.kind || '')) ? 'Duct' : 'Restricted';
    this.extent = (p.extent || [200, 200, 200]).slice();
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    state(G).zones.push(this);
  }
  contains(P) {
    const dx = P[0] - this.loc[0], dy = P[1] - this.loc[1], c = Math.cos(-this.yaw * D2R), s = Math.sin(-this.yaw * D2R);
    const lx = dx * c - dy * s, ly = dx * s + dy * c, lz = P[2] - this.loc[2];
    return Math.abs(lx) <= this.extent[0] && Math.abs(ly) <= this.extent[1] && Math.abs(lz) <= this.extent[2];
  }
}

// ============================================================================================ locker
/** A tall janitor's locker with a louvred door: E to step inside and pull the door to (you look out through the
 *  slats and nobody can see you), E again to step out. +X is the way the door faces; origin on the floor. */
export class HideCloset {
  constructor(G, def) {
    const p = def.props;
    this.G = G; this.label = def.label;
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.W = p.width || 110; this.D = p.depth || 95; this.H = p.height || 225;
    const col = p.color || [0.32, 0.42, 0.5];
    this.sign = p.label || 'JANITORIAL';
    this.inside = false; this.open = 0; this.openT = 0;
    this.build(col);
    // collision: the cabinet (walking, sight lines, photos), and the closed door (Unreal's DoorBlock)
    const { W, D, H } = this, T = 3;
    for (const [at, cm] of [[[-D * 0.5 + T * 0.5, 0, H * 0.5], [T, W, H]], [[0, -W * 0.5 + T * 0.5, H * 0.5], [D, T, H]],
      [[0, W * 0.5 - T * 0.5, H * 0.5], [D, T, H]], [[0, 0, H - T * 0.5], [D, W, T]], [[0, 0, 2], [D, W, 4]]]) {
      const b = quarterBox(this.loc, this.yaw, at, cm);
      G.solids.push(b);
      if (b.z1 - b.z0 > 20) G.colliders.boxes.push(b);
    }
    this.doorBlock = quarterBox(this.loc, this.yaw, [D * 0.5 - 2, 0, H * 0.5], [4, W - 6, H - 8]);
    this.blocking = false;
    this.setBlocking(true);
    this.focus = { at: toWorld(this.loc, this.yaw, [D * 0.5 + 4, 0, 110]), r: 42 };
    state(G).lockers.push(this);
  }

  build(col) {
    const { W, D, H } = this, T = 3, c = col;
    const body = flatLin(c[0], c[1], c[2]), dark = flatLin(c[0] * 0.25, c[1] * 0.25, c[2] * 0.25);
    const door = flatLin(Math.min(1, c[0] * 1.12), Math.min(1, c[1] * 1.12), Math.min(1, c[2] * 1.12));
    this.root = new THREE.Group();
    setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, this.yaw, 0);
    // the cabinet: back, sides, top, a plinth; dark inside
    this.root.add(cubes([
      { at: [-D * 0.5 + T * 0.5, 0, H * 0.5], cm: [T, W, H] },
      { at: [0, -W * 0.5 + T * 0.5, H * 0.5], cm: [D, T, H] },
      { at: [0, W * 0.5 - T * 0.5, H * 0.5], cm: [D, T, H] },
      { at: [0, 0, H - T * 0.5], cm: [D, W, T] },
    ], body));
    this.root.add(cubes([
      { at: [-D * 0.5 + T + 0.3, 0, H * 0.5], cm: [0.5, W - T * 2, H - 10] },
      { at: [0, 0, 2], cm: [D, W, 4] },
    ], dark, false));
    // the louvred door, hinged on its left edge: stiles, rails, and slats tipped down so you can peek out
    this.hinge = new THREE.Group();
    setUE(this.hinge, D * 0.5, -W * 0.5 + 2, 0);
    this.root.add(this.hinge);
    const DW = W - 4, parts = [
      { at: [0, 3, H * 0.5], cm: [T, 6, H - 6] },
      { at: [0, DW - 3, H * 0.5], cm: [T, 6, H - 6] },
      { at: [0, DW * 0.5, H - 14], cm: [T, DW, 18] },
      { at: [0, DW * 0.5, H * 0.47], cm: [T, DW, 10] },
      { at: [0, DW * 0.5, 12], cm: [T, DW, 20] },
    ];
    for (let z = 28; z < H - 28; z += 9) {
      if (Math.abs(z - H * 0.47) < 8) continue;
      parts.push({ at: [0, DW * 0.5, z], cm: [1.8, DW - 12, 5], rot: [-38, 0, 0] });
    }
    this.hinge.add(cubes(parts, door));
    const knob = new THREE.Mesh(SHAPES.Sphere, flatMat({ color: '#C99A3E' }));
    setUE(knob, 2.5, DW - 10, H * 0.47, 0, 0, 0, 0.04);
    this.hinge.add(knob);
    // the sign (a TextRender, world size 7)
    const card = textCard(this.sign, { w: 512, h: 96, px: 70, color: '#f5f0e1' });
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: card.tex, transparent: true, depthWrite: false }));
    const h = 7 * 1.15;
    plane.scale.set(h * card.aspect * CM, h * CM, 1);
    const holder = new THREE.Group(); setUE(holder, 1.8, DW * 0.5, H - 14); holder.rotation.y = Math.PI / 2;    // faces +X
    holder.add(plane);
    this.hinge.add(holder);
    this.G.scene.add(this.root);
  }

  setBlocking(on) {
    if (on === this.blocking) return;
    this.blocking = on;
    const G = this.G;
    if (on) { addBox(G.solids, this.doorBlock); addBox(G.colliders.boxes, this.doorBlock); }
    else { dropBox(G.solids, this.doorBlock); dropBox(G.colliders.boxes, this.doorBlock); }
  }

  insidePoint() { return toWorld(this.loc, this.yaw, [-6, 0, 92]); }
  outsidePoint() { return toWorld(this.loc, this.yaw, [this.D * 0.5 + 60, 0, 92]); }
  isOccupied() { return this.inside; }

  prompt() { return this.inside ? 'Step out' : 'Hide in the locker'; }
  interact(by) { if (!by) return; if (this.inside) this.leave(by); else this.enter(by); }

  enter(by) {
    if (this.inside || !by) return;
    this.inside = true;
    this.openT = 0.45;
    by.wantCrouch = false;                 // stands up inside (there's headroom)
    const p = this.insidePoint();
    by.place(p[0], p[1], 0, this.yaw, -4);
    by.hideIn(this);
    audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.35, 1.9, 1200);
  }

  leave(by) {
    if (!this.inside) return;
    this.inside = false;
    this.openT = 0.5;
    if (by) {
      const p = this.outsidePoint();
      by.place(p[0], p[1], 0, by.yaw, by.pitch);
      by.leaveHide();
    }
    audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.35, 1.7, 1200);
  }

  /** The player calls this every physics step while hidden here: stay put inside. */
  hold(by) {
    const p = this.insidePoint();
    by.loc[0] = p[0]; by.loc[1] = p[1];
    by.vel[0] = by.vel[1] = 0;
  }

  tick(dt) {
    this.openT = Math.max(0, this.openT - dt);
    this.open = finterp(this.open, this.openT > 0 ? 1 : 0, dt, this.openT > 0 ? 14 : 7);
    setUE(this.hinge, this.D * 0.5, -this.W * 0.5 + 2, 0, 0, -95 * smooth(this.open), 0);
    this.setBlocking(this.open < 0.1);
  }

  destroy() { this.G.scene.remove(this.root); }
}

// ============================================================================================ vents
/** A grille in a wall opening at floor level: the way into the ducts. E opens it (it swings up and stays open);
 *  crouch (C) to crawl through. As a window it's a fixed grille in a duct's side you can look and take photos
 *  through, but not climb through. +X faces out of the wall; origin = bottom middle of the opening. */
export class DuctVent {
  constructor(G, def) {
    const p = def.props;
    this.G = G; this.label = def.label;
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.W = p.width || 80; this.H = p.height || 75; this.window = !!p.window;
    this.isOpenNow = false; this.swing = 0;
    this.build();
    // stops bodies, not eyes, flashes or cameras: it is never one of G.solids, so sight lines and photos go through
    this.blocker = quarterBox(this.loc, this.yaw, [0, 0, this.H * 0.5], [6, this.W, this.H]);
    G.colliders.boxes.push(this.blocker);
    if (!this.window) this.focus = { at: toWorld(this.loc, this.yaw, [3, 0, this.H * 0.5]), r: Math.max(this.W, this.H) * 0.45 };
    state(G).vents.push(this);
  }

  build() {
    const { W, H } = this;
    this.root = new THREE.Group();
    setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, this.yaw, 0);
    this.hinge = new THREE.Group();
    setUE(this.hinge, 1, 0, H);
    this.root.add(this.hinge);
    // a frame and horizontal louvres, hanging from the hinge along the top edge
    const parts = [
      { at: [0, 0, -2.5], cm: [2.5, W, 5] },
      { at: [0, 0, -H + 2.5], cm: [2.5, W, 5] },
      { at: [0, -W * 0.5 + 2.5, -H * 0.5], cm: [2.5, 5, H] },
      { at: [0, W * 0.5 - 2.5, -H * 0.5], cm: [2.5, 5, H] },
    ];
    if (this.window) {
      // a register you can see straight through: thin upright bars
      for (let y = -W * 0.5 + 11; y < W * 0.5 - 6; y += 9) parts.push({ at: [0, y, -H * 0.5], cm: [1.6, 1.6, H - 6] });
    } else {
      for (let z = -12; z > -H + 8; z -= 8) parts.push({ at: [0, 0, z], cm: [1.4, W - 8, 3.6], rot: [-30, 0, 0] });
    }
    this.hinge.add(cubes(parts, flatMat({ color: '#8A949C' })));
    this.G.scene.add(this.root);
  }

  isOpen() { return this.isOpenNow; }
  prompt(by) {
    if (!this.isOpenNow) return 'Open the vent';
    if (by && !by.crouched) return 'Crouch (C) to crawl in   ·   E: close it';
    return 'Close the vent';
  }
  canInteract() { return !this.window; }
  interact() {
    if (this.window) return;
    this.isOpenNow = !this.isOpenNow;
    if (this.isOpenNow) dropBox(this.G.colliders.boxes, this.blocker);
    else addBox(this.G.colliders.boxes, this.blocker);
    audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.45, this.isOpenNow ? 1.5 : 1.8, 1500);
  }

  tick(dt) {
    this.swing = finterp(this.swing, this.isOpenNow ? 1 : 0, dt, 8);
    // swings up and out into the room
    setUE(this.hinge, 1, 0, this.H, 82 * smooth(this.swing), 0, 0);
  }

  destroy() { this.G.scene.remove(this.root); }
}

// ============================================================================================ the job
export const Step = { Briefing: 'Briefing', GetIn: 'GetIn', Escape: 'Escape', Done: 'Done' };
const YELLOW = [1, 0.85, 0.3];

/** Directs a stealth job (the bank): the objective, what the HUD's eye meter shows, being caught (fade out, walked
 *  back to the checkpoint, the photo taken off you), the boss photo, getting back out, the end card.
 *  Guards are people with `guard`: they only care about you inside Restricted zones, and never see you in a duct
 *  or a locker. */
export class Mission {
  constructor(G, def) {
    const p = def.props;
    this.G = G; this.label = def.label;
    this.title = p.title || 'THE BANK JOB';
    this.contact = p.contact || 'bankjob';            // the Underground's briefing (Data/quests)
    this.bossName = p.boss_name || 'the Chairman';
    this.checkpoint = (p.checkpoint || [0, 0, 0]).slice();    // where you're walked back to, and the way out
    this.checkpointYaw = p.checkpoint_yaw || 0;
    this.exitRadius = p.exit_radius || 220;
    this.step = Step.Briefing; this.timesCaught = 0; this.elapsed = 0;
    this.guardsBlind = false;                         // testing: nobody sees anything
    this.caughtT = -1; this.aimed = false; this.caughtBy = null; this.havePhoto = false;
    this.begun = false; this.restored = false;
    G.mission = this;
    // been here before (through the tunnels): carry on from there, no fresh start
    const S = G.story, J = G.carry && G.carry.jobs && G.carry.jobs[this.title];
    if (J) {
      this.step = J.step; this.timesCaught = J.caught; this.havePhoto = J.photo; this.elapsed = J.elapsed;
      S.owned.add(Tool.Mop); S.owned.add(Tool.Polaroid); S.gusGone = true;
      this.restored = true;
      return;
    }
    // night two: you've got your mop and the Polaroid already
    S.owned.add(Tool.Mop); S.owned.add(Tool.Polaroid);
    S.equip(Tool.Mop);
    S.gusGone = true;
    S.toast('Night two. Unity Savings & Loan.', YELLOW, 5);
  }

  /** Unreal decides in BeginPlay, once the quests exist: the briefing if the contact is there, else straight in. */
  begin() {
    if (this.begun) return;
    this.begun = true;
    if (this.restored) return;
    const Q = this.G.quests;
    // night two starts after night one: the Underground's first call (Gus, the closet drain) has been and gone
    if (Q && Q.contacts) for (const K of Q.contacts) if (K.call && K.call.length) K.called = true;
    this.setStep(Q && Q.findContact && Q.findContact(this.contact) >= 0 ? Step.Briefing : Step.GetIn);
  }

  zones() { return state(this.G).zones; }
  isTrespassing(P) { return this.zones().some((z) => z.kind === 'Restricted' && z.contains(P)); }
  isInDuct(P) { return this.zones().some((z) => z.kind === 'Duct' && z.contains(P)); }
  /** Guards look for this: in a restricted zone, not in a locker or a duct. */
  canBeSeen(J) {
    return !!J && !this.guardsBlind && this.caughtT < 0 && this.step !== Step.Done && this.isTrespassing(J.loc) && !J.isHiddenFromGuards();
  }
  hasPhoto() { return this.havePhoto; }

  /** Nothing between a and b: the level's solids (walls, closed lockers) and the doors as they hang right now
   *  (Unreal's door panels block sight; they swing open when someone is near). */
  lineOfSight(a, b) {
    if (!this.G.lineOfSight(a, b)) return false;
    for (const d of state(this.G).doors) if (d.blocks(a, b)) return false;
    return true;
  }

  guards() { return this.G.people.filter((p) => p.guard && !p.dead); }

  setStep(s) {
    this.step = s;
    const St = this.G.story;
    if (!St) return;
    switch (s) {
      case Step.GetIn:
        St.toast("The STAFF ONLY wing: they see you back there, you're done.", YELLOW, 5);
        break;
      case Step.Escape:
        St.toast("GOT HIM. Now get back to the janitor's closet. Don't get caught with it.", [0.7, 1, 0.6], 6);
        audio.play2D('S_Sparkle', 0.6, 1.1);
        break;
      case Step.Done: {
        const n = this.timesCaught, t = Math.floor(this.elapsed);
        St.endTitle = this.title + ': DONE';
        St.endLine = `${this.bossName}, on film.   Caught ${n} time${n === 1 ? '' : 's'}   ·   ${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
        St.endT = 0;
        St.followerAccum += 25;
        audio.play2D('S_Sparkle', 0.7, 0.9);
        break;
      }
      default: break;
    }
  }

  objective() {
    switch (this.step) {
      case Step.Briefing: return 'Talk to the eyes in the drain grate (E)';
      case Step.GetIn: return `Sneak into the STAFF ONLY wing and photograph ${this.bossName}`;
      case Step.Escape: return "Get back to the janitor's closet without being caught";
      default: return 'The Underground has his picture.';
    }
  }

  caught(by) {
    if (this.caughtT >= 0 || this.step === Step.Done) return;
    this.caughtT = 0;
    this.caughtBy = by || null;
    this.timesCaught++;
    if (by) by.say(['HEY! You! Restricted area!', 'Gotcha. Custodian, this area is OFF LIMITS.', 'Freeze! ...oh. The janitor.'][randInt(0, 2)], 3);
    audio.play2D('S_Boop', 0.8, 0.6);
    if (this.G.player) this.G.player.inputLocked = true;
  }

  sendBack() {
    const G = this.G, J = G.player, S = G.story;
    if (J) {
      J.leaveHide();
      J.wantCrouch = false;
      J.place(this.checkpoint[0], this.checkpoint[1], this.checkpoint[2], this.checkpointYaw, 0);
      J.inputLocked = false;
    }
    for (const g of this.guards()) g.calmDown();
    if (S) {
      if (this.havePhoto) {
        this.havePhoto = false;
        this.setStep(Step.GetIn);
        S.toast('They took the photo. "No cameras past the lobby, custodian."', [1, 0.5, 0.4], 6);
      } else S.toast('Walked back to the closet. "The restrooms are THAT way, custodian."', [1, 0.7, 0.5], 6);
    }
  }

  /** The Polaroid went off at `at`: anyone who sees the flash gets very suspicious (unless you're out of sight). */
  onFlash(at, by) {
    const outOfSight = !!by && (by.isHiddenFromGuards() || !this.isTrespassing(by.loc));
    for (const g of this.guards()) {
      if (g.isGrabbed() || !g.loco) continue;
      const eye = g.eyePoint();
      const D = Math.hypot(eye[0] - at[0], eye[1] - at[1], eye[2] - at[2]);
      if (D > 1800) continue;
      if (!this.lineOfSight(eye, at)) continue;
      if (outOfSight) {
        if (D < 900) g.say('...lightning?', 2);
        continue;
      }
      // a flash at night is hard to miss, even from the corner of your eye
      g.notice(at, 0.8 * clamp(1.4 - D / 1800, 0.3, 1));
    }
  }

  onBossPhoto() {
    if (this.step !== Step.GetIn && this.step !== Step.Briefing) return;
    this.havePhoto = true;
    this.setStep(Step.Escape);
  }

  tick(dt) {
    const G = this.G, S = G.story, J = G.player;
    if (!this.begun) this.begin();
    if (this.step !== Step.Done) this.elapsed += dt;
    if (!this.aimed && J) {
      this.aimed = true;
      J.pitch = -24; J.yaw = this.checkpointYaw;
    }

    if (this.step === Step.Briefing) {
      const Q = G.quests;
      const c = Q && Q.findContact ? Q.findContact(this.contact) : -1;
      if (Q && c >= 0 && Q.contacts && Q.contacts[c] && Q.contacts[c].met) this.setStep(Step.GetIn);
    }
    if (this.step === Step.Escape && J && Math.hypot(J.loc[0] - this.checkpoint[0], J.loc[1] - this.checkpoint[1]) < this.exitRadius && this.caughtT < 0) {
      this.setStep(Step.Done);
    }

    // caught: fade out, walked back, fade in
    let black = 0;
    if (this.caughtT >= 0) {
      const was = this.caughtT;
      this.caughtT += dt;
      if (was < 0.9 && this.caughtT >= 0.9) this.sendBack();
      black = this.caughtT < 0.9 ? clamp((this.caughtT - 0.35) / 0.5, 0, 1) : clamp(1 - (this.caughtT - 1.3) / 0.6, 0, 1);
      if (this.caughtT > 2) this.caughtT = -1;
    }

    if (S) {
      let detect = 0;
      for (const g of this.guards()) detect = Math.max(detect, g.suspicion);
      const tucked = !!J && J.isHiddenFromGuards();
      S.missionObjective = this.objective();
      S.detect = this.caughtT >= 0 ? 1 : detect;
      S.trespass = !!J && this.isTrespassing(J.loc) && !tucked && this.step !== Step.Done;
      S.hiddenNow = tucked && this.step !== Step.Done;
      if (this.caughtT >= 0 || S.blackout > 0) S.blackout = black;
      S.caughtNow = this.caughtT >= 0;
    }
  }

  /** Leaving the building: remember how the job stood (the tunnels bring you back), and clear the HUD. */
  destroy() {
    const G = this.G, S = G.story;
    if (G.carry) {
      G.carry.jobs = G.carry.jobs || {};
      G.carry.jobs[this.title] = { step: this.step, caught: this.timesCaught, photo: this.havePhoto, elapsed: this.elapsed };
    }
    if (S) {
      S.missionObjective = ''; S.detect = 0; S.trespass = false; S.hiddenNow = false; S.caughtNow = false; S.blackout = 0;
      if (S.endT >= 0 && S.endTitle === this.title + ': DONE') S.endT = -1;
    }
    if (G.mission === this) G.mission = null;
  }
}

// ============================================================================================ doors as sight blockers
/** The level's doors (interact.js), seen as their hanging panels: a closed door blocks sight and flashes. */
class DoorSight {
  constructor(door, def) {
    this.door = door;
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.W = def.props.width || 110; this.H = def.props.height || 220;
  }
  blocks(a, b) {
    const th = 100 * smooth(this.door.open) * D2R;
    // the hinge at local Y = -W/2; the panel runs along local +Y turned toward +X as it opens
    const h = toWorld(this.loc, this.yaw, [0, -this.W * 0.5, 0]);
    const e = toWorld(this.loc, this.yaw, [Math.sin(th) * this.W, -this.W * 0.5 + Math.cos(th) * this.W, 0]);
    // 2D segment crossing: a->b against h->e
    const rx = b[0] - a[0], ry = b[1] - a[1], sx = e[0] - h[0], sy = e[1] - h[1];
    const den = rx * sy - ry * sx;
    if (Math.abs(den) < 1e-9) return false;
    const qx = h[0] - a[0], qy = h[1] - a[1];
    const t = (qx * sy - qy * sx) / den, u = (qx * ry - qy * rx) / den;
    if (t <= 0 || t >= 1 || u < 0 || u > 1) return false;
    const z = a[2] + (b[2] - a[2]) * t - this.loc[2];
    return z >= 0 && z <= this.H;
  }
}

// ============================================================================================ registration
ACTORS.NSZone = (G, d) => { new Zone(G, d); return null; };
ACTORS.NSHideCloset = (G, d) => new HideCloset(G, d);
ACTORS.NSDuctVent = (G, d) => new DuctVent(G, d);
ACTORS.NSMission = (G, d) => new Mission(G, d);

HOOKS.levelReady.push((G) => {
  if (!G.mission || !(G.mission instanceof Mission)) return;
  const st = state(G);
  st.doors = [];
  for (const def of G.L.actors) {
    if (def.cls !== 'NSDoor') continue;
    const d = G.actors.get(def.label);
    if (d instanceof Door) st.doors.push(new DoorSight(d, def));
  }
  G.mission.begin();
  installTestApi(G);
});

// ------------------------------------------------------------------------------------------------ test hooks
// The Unreal console commands for the job (ns.Blind, ns.Job, ns.Crouch, ns.Hide, ns.Vent, ns.Put), on window.ns.
function installTestApi(G) {
  const ns = typeof window !== 'undefined' && window.ns;
  if (!ns || ns.hide) return;
  const near = (list) => {
    const P = ns.G.player;
    let best = null, bd = 1e9;
    for (const a of list) { const d = Math.hypot(a.loc[0] - P.loc[0], a.loc[1] - P.loc[1]); if (d < bd) { bd = d; best = a; } }
    return best;
  };
  Object.assign(ns, {
    Step,
    blind(on = true) { if (ns.G.mission) ns.G.mission.guardsBlind = !!on; },
    job(what) {
      const M = ns.G.mission, Q = ns.G.quests;
      if (!M) return;
      if (what === 'brief' && Q) {
        const i = Q.findContact(M.contact);
        if (i >= 0) { if (Q.onTalked) Q.onTalked(i); else Q.contacts[i].met = true; }
      } else if (what === 'photo') M.onBossPhoto();
    },
    crouch() { ns.G.player.toggleCrouch(); },
    hide() { const P = ns.G.player; if (P.hideSpot) P.hideSpot.leave(P); else { const l = near(state(ns.G).lockers); if (l) l.interact(P); } },
    vent() { const v = near(state(ns.G).vents.filter((x) => !x.window)); if (v) v.interact(ns.G.player); return v && v.label; },
    put(name, x, y) {
      const p = ns.G.people.find((q) => q.label === name || q.displayName === name || q.bodyName === name);
      if (p) p.standAt([x, y, 0], ns.G.player.loc);
    },
    mission() {
      const M = ns.G.mission, S = ns.G.story;
      if (!M) return null;
      return { step: M.step, caught: M.timesCaught, photo: M.havePhoto, caughtT: +M.caughtT.toFixed(2), detect: +S.detect.toFixed(3),
        trespass: S.trespass, hidden: S.hiddenNow, blackout: +S.blackout.toFixed(2), objective: S.missionObjective,
        endT: S.endT, endTitle: S.endTitle, endLine: S.endLine,
        guards: M.guards().map((g) => ({ name: g.displayName, at: g.loc.map(Math.round), sus: +g.suspicion.toFixed(3), wary: g.wary })) };
    },
  });
}

