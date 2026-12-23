// Things the janitor can use: a port of NSInteract.cpp (pickups, the laptop, the closet door, the high vent, the
// Tape Light stuck to a wall).
import { THREE, CM, D2R, R2D, clamp, smooth, finterp, rand, setUE, v3, mesh, model, flatMat, SHAPES, audio } from './core.js';
import { textCard } from './level.js';
import { Stage, Tool, Story } from './story.js';

const lin = (c) => new THREE.Color(c[0], c[1], c[2]);

// ------------------------------------------------------------------------------------------------ pickup
export class Pickup {
  constructor(G, def) {
    this.G = G; this.label = def.label;
    const p = def.props || {};
    this.item = p.item || 'DuctTape'; this.count = p.count || 1; this.bob = !!p.bob;
    this.loc = def.loc.slice(); this.base = this.loc.slice(); this.T = Math.random() * 6;
    this.rot = def.rot ? def.rot.slice() : [0, 0, 0];
    this.fall = !!p.fall; this.fallVel = (p.fall_vel || [0, 0, 0]).slice();
    this.root = new THREE.Group();
    let r = 14;
    if (p.mesh_name) {
      const m = mesh(p.mesh_name); const s = p.mesh_scale || [1, 1, 1];
      setUE(m, 0, 0, 0, 0, 0, 0, s[0], s[1], s[2]);
      this.root.add(m);
      r = Math.max(12, model(p.mesh_name).geometry.boundingSphere.radius * 100 * Math.max(s[0], s[1], s[2]));
    } else {
      const s = p.shape_scale || [0.2, 0.2, 0.2], c = p.color || [0.8, 0.8, 0.8];
      const m = new THREE.Mesh(SHAPES.Cube, flatMat({ color: lin(c) })); m.castShadow = true;
      setUE(m, 0, 0, 0, 0, 0, 0, s[0], s[1], s[2]);
      this.root.add(m);
      r = Math.max(12, Math.hypot(s[0], s[1], s[2]) * 50);
    }
    this.focus = { at: () => this.loc, r };
    this.sync();
    G.scene.add(this.root);
  }
  sync() { setUE(this.root, this.loc[0], this.loc[1], this.loc[2], this.rot[0], this.rot[1], this.rot[2]); }
  prompt() { return 'Take ' + Story.itemName(this.item); }
  canInteract() { return !(this.item === 'Mop' && this.G.story.stage < Stage.GrabMop); }
  interact(by) {
    this.G.story.addItem(this.item, this.count);
    if (by) by.playPickup();
    this.G.carry.markGone(this.G, this);
    this.destroy();
  }
  destroy() { this.dead = true; this.G.scene.remove(this.root); }
  tick(dt) {
    this.T += dt;
    if (this.fall) {
      this.fallVel[2] -= 980 * dt;
      const n = [this.loc[0] + this.fallVel[0] * dt, this.loc[1] + this.fallVel[1] * dt, this.loc[2] + this.fallVel[2] * dt];
      const g = this.G.groundAt(n[0], n[1], this.loc[2]);
      if (n[2] - 6 <= g) {
        this.loc = [n[0], n[1], g + 6]; this.fall = false; this.base = this.loc.slice();
        audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.35, 1.8, 1500);
      } else { this.loc = n; this.rot[0] += 200 * dt; this.rot[1] += 140 * dt; }
      this.sync();
      return;
    }
    if (this.bob) {
      this.loc[2] = this.base[2] + 4 + 4 * Math.sin(this.T * 2.5);
      this.rot[1] += 40 * dt;
      this.sync();
    }
  }
}

// ------------------------------------------------------------------------------------------------ laptop
export class Laptop {
  constructor(G, def) {
    this.G = G; this.label = def.label; this.loc = def.loc.slice();
    this.root = mesh('SM_Laptop');
    setUE(this.root, def.loc[0], def.loc[1], def.loc[2], def.rot[0], def.rot[1], def.rot[2]);
    G.scene.add(this.root);
    this.focus = { at: [this.loc[0], this.loc[1], this.loc[2] + 12], r: 26 };
  }
  prompt() { const u = this.G.story.unread(); return u > 0 ? `Use laptop  (${u} new)` : 'Use laptop'; }
  interact() { this.G.openLaptop(); }
  destroy() { this.G.scene.remove(this.root); }
}

// ------------------------------------------------------------------------------------------------ door
export class Door {
  constructor(G, def) {
    this.G = G; this.label = def.label; this.loc = def.loc.slice();
    const p = def.props || {};
    const W = p.width || 110, H = p.height || 220, col = p.color || [0.95, 0.55, 0.25], sign = p.sign === undefined ? 'CUSTODIAN' : p.sign;
    this.open = 0; this.W = W;
    this.root = new THREE.Group(); setUE(this.root, def.loc[0], def.loc[1], def.loc[2], def.rot[0], def.rot[1], def.rot[2]);
    // the door lies in the actor's YZ plane; the hinge is at local Y = -Width/2, it swings toward +X
    this.hinge = new THREE.Group(); setUE(this.hinge, 0, -W * 0.5, 0); this.root.add(this.hinge);
    const panel = new THREE.Mesh(SHAPES.Cube, flatMat({ color: lin(col) })); panel.castShadow = true; panel.receiveShadow = true;
    setUE(panel, 0, W * 0.5, H * 0.5, 0, 0, 0, 0.07, W / 100, H / 100);
    const knob = new THREE.Mesh(SHAPES.Sphere, flatMat({ color: lin([1, 0.8, 0.3]) }));
    setUE(knob, 7, W - 14, 100, 0, 0, 0, 0.09);
    this.hinge.add(panel, knob);
    if (sign) {
      const card = textCard(sign, { w: 512, h: 96, px: 70, color: '#fffaeb' });
      const plane = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: card.tex, transparent: true, depthWrite: false }));
      const h = 13 * 1.15;
      plane.scale.set(h * card.aspect * CM, h * CM, 1);
      const holder = new THREE.Group(); setUE(holder, 4.5, W * 0.5, H * 0.78); holder.rotation.y = Math.PI / 2;   // faces +X
      holder.add(plane);
      this.hinge.add(holder);
    }
    G.scene.add(this.root);
  }
  tick(dt) {
    const G = this.G, P = G.player;
    let near = P && Math.hypot(P.loc[0] - this.loc[0], P.loc[1] - this.loc[1]) < 260;
    for (const p of G.people) { if (near) break; if (!p.dead && !p.isGrabbed() && Math.hypot(p.loc[0] - this.loc[0], p.loc[1] - this.loc[1]) < 190) near = true; }
    this.open = finterp(this.open, near ? 1 : 0, dt, 6);
    setUE(this.hinge, 0, -this.W * 0.5, 0, 0, -100 * smooth(this.open), 0);
  }
  destroy() { this.G.scene.remove(this.root); }
}

// ------------------------------------------------------------------------------------------------ vent
export class Vent {
  constructor(G, def) {
    this.G = G; this.label = def.label; this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.contents = (def.props && def.props.contents) || ['Flashlight', 'Memo'];
    this.progress = 0; this.sfxT = 0; this.fallT = -1; this.T = 0;
    this.root = new THREE.Group(); setUE(this.root, def.loc[0], def.loc[1], def.loc[2], def.rot[0], def.rot[1], def.rot[2]);
    const hole = new THREE.Mesh(SHAPES.Cube, flatMat({ color: lin([0.02, 0.02, 0.025]) }));
    setUE(hole, 0.5, 0, 0, 0, 0, 0, 0.02, 0.56, 0.36);
    this.cover = mesh('SM_VentCover');
    setUE(this.cover, 1, 0, 0);
    this.root.add(hole, this.cover);
    G.scene.add(this.root);
    this.reach = { at: this.loc, r: 36 };
    this.fwd = [Math.cos(this.yaw * D2R), Math.sin(this.yaw * D2R), 0];
    this.right = [-Math.sin(this.yaw * D2R), Math.cos(this.yaw * D2R), 0];
  }
  isOpen() { return this.progress >= 1; }
  unscrew(dt) {
    if (this.progress >= 1) return;
    this.progress = Math.min(1, this.progress + dt / 2.6);
    this.sfxT -= dt;
    if (this.sfxT <= 0) { this.sfxT = 0.3; audio.play('S_Scrub', this.loc[0], this.loc[1], this.loc[2], 0.5, 2.2, 1500); }
    if (this.progress >= 1) this.openUp();
  }
  /** Opened on an earlier visit: no cover, nothing left inside. */
  openQuietly() { this.progress = 1; this.fallT = 100; this.cover.visible = false; }
  openUp() {
    const G = this.G;
    G.carry.markGone(G, this);
    this.fallT = 0;
    this.coverLoc = [this.loc[0] + this.fwd[0], this.loc[1] + this.fwd[1], this.loc[2]];
    this.coverRot = [0, this.yaw, 0];
    this.coverVel = [this.fwd[0] * 120, this.fwd[1] * 120, 60];
    this.root.remove(this.cover); G.scene.add(this.cover);
    audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.8, 0.8, 2500);
    G.story.toast("The cover pops off... something's in there.", [0.7, 1, 0.6], 3);
    this.contents.forEach((id, i) => {
      const at = [this.loc[0] + this.fwd[0] * 25 + this.right[0] * (i * 22 - 10), this.loc[1] + this.fwd[1] * 25 + this.right[1] * (i * 22 - 10), this.loc[2]];
      const sp = rand(60, 120);
      G.spawnPickup({ label: '', loc: at, rot: [0, rand(0, 360), 0], props: {
        item: id, mesh_name: id === 'Flashlight' ? 'SM_Flashlight' : id === 'Memo' ? 'SM_Memo' : null, mesh_scale: [1.4, 1.4, 1.4],
        fall: true, fall_vel: [this.fwd[0] * sp, this.fwd[1] * sp, 50] } });
    });
  }
  tick(dt) {
    this.T += dt;
    if (this.fallT < 0) {
      // screws loosening: the cover rattles as you work at it
      const j = this.progress > 0 && this.progress < 1 ? Math.sin(this.T * 40) * 0.6 * this.progress : 0;
      setUE(this.cover, 1, 0, 0, 0, 0, j);
      return;
    }
    if (this.fallT > 3) return;
    this.fallT += dt;
    const V = this.coverVel, P = this.coverLoc;
    V[2] -= 980 * dt;
    P[0] += V[0] * dt; P[1] += V[1] * dt; P[2] += V[2] * dt;
    if (P[2] <= 4) {
      P[2] = 4; V[0] = V[1] = V[2] = 0;
      this.coverRot = [-90, this.yaw, 0];
      if (this.fallT < 10) { audio.play('S_Clank', P[0], P[1], P[2], 0.6, 1.4, 2000); this.fallT = 10; }
    } else { this.coverRot[0] -= 260 * dt; this.coverRot[2] += 90 * dt; }
    setUE(this.cover, P[0], P[1], P[2], this.coverRot[0], this.coverRot[1], this.coverRot[2]);
  }
  destroy() { this.G.scene.remove(this.root); this.G.scene.remove(this.cover); }
}

// ------------------------------------------------------------------------------------------------ tape light
/** Stuck flat to a surface, shining straight out of it. People who can see it wander over to look. */
export class TapeLight {
  constructor(G, at, normal) {
    this.G = G; this.loc = at.slice(); this.label = '';
    const yaw = Math.atan2(normal[1], normal[0]) * R2D, pitch = Math.atan2(normal[2], Math.hypot(normal[0], normal[1])) * R2D;
    this.root = new THREE.Group(); setUE(this.root, at[0], at[1], at[2], pitch, yaw, 0);
    const m = mesh('SM_TapeLight'); setUE(m, 0, 0, 0, 0, 0, 0, 1.2); this.root.add(m);
    G.scene.add(this.root);
    const spot = G.tapeSpot;
    spot.intensity = 90; spot.distance = 16; spot.angle = 30 * D2R; spot.penumbra = 0.6;
    spot.position.copy(v3(at[0] + normal[0] * 14, at[1] + normal[1] * 14, at[2] + normal[2] * 14));
    spot.target.position.copy(v3(at[0] + normal[0] * 600, at[1] + normal[1] * 600, at[2] + normal[2] * 600));
    this.focus = { at: this.loc, r: 16 };
    this.checkT = 0; this.T = 0; this.seen = new Map();
    audio.play('S_Scrub', at[0], at[1], at[2], 0.6, 0.7, 1500);    // r-r-rip
  }
  prompt() { return 'Peel off the Tape Light'; }
  interact() {
    const S = this.G.story;
    S.owned.add(Tool.TapeLight); S.equip(Tool.TapeLight);
    audio.play2D('S_Pickup', 0.6);
    this.destroy();
  }
  destroy() {
    this.dead = true; this.G.scene.remove(this.root); this.G.tapeSpot.intensity = 0;
    const i = this.G.interactables.indexOf(this); if (i >= 0) this.G.interactables.splice(i, 1);
    const k = this.G.tickers.indexOf(this); if (k >= 0) this.G.tickers.splice(k, 1);
  }
  tick(dt) {
    this.T += dt; this.checkT -= dt;
    if (this.checkT > 0) return;
    this.checkT = 0.5;
    // anyone who can see the light comes over to look (once in a while each)
    for (const p of this.G.people) {
      if (p.dead || !p.loco) continue;
      const eye = [p.loc[0], p.loc[1], p.loc[2] + 160];
      const d = Math.hypot(this.loc[0] - eye[0], this.loc[1] - eye[1], this.loc[2] - eye[2]);
      if (d > 1500 || d < 120) continue;
      const last = this.seen.get(p);
      if (last !== undefined && this.T - last < 30) continue;
      const fx = Math.cos(p.yaw * D2R), fy = Math.sin(p.yaw * D2R);
      if ((fx * (this.loc[0] - eye[0]) + fy * (this.loc[1] - eye[1])) / d < -0.2) continue;     // behind them
      if (!this.G.lineOfSight(eye, this.loc, 40)) continue;
      if (p.investigate(this.loc)) this.seen.set(p, this.T);
    }
  }
}
