// The plant's machinery and animals: a port of NSPlant.cpp (cows, pens, claw, grinder, mixer, vats, can line, messes).
import { THREE, CM, D2R, clamp, lerp, smooth, back, finterp, angInterp, yawOf, rand, randInt, randInCircle, setUE, ueMat, ueQuat, v3,
  mesh, instanced, flatMat, hexLin, SHAPES, audio } from './core.js';

const _a = new THREE.Matrix4(), _b = new THREE.Matrix4(), _c = new THREE.Matrix4(), _d = new THREE.Matrix4();
const LEG_SOCK = [[55, -28, 65], [55, 28, 65], [-55, -28, 65], [-55, 28, 65]];
const MOOS = ['S_Moo0', 'S_Moo1', 'S_Moo2'];

// ================================================================================================ cows
/** All cows are drawn as instances of the four cow parts (one draw call per part and material). */
export class Herd {
  constructor(G, cap = 56) {
    this.G = G; this.cows = []; this.cap = cap;
    this.body = instanced('SM_CowBody', cap, false);
    this.head = instanced('SM_CowHead', cap, false);
    this.tail = instanced('SM_CowTail', cap, false);
    this.leg = instanced('SM_CowLeg', cap * 4, false);
    // soft blob shadows (42 cows in real shadow maps would cost more than they are worth)
    const cv = document.createElement('canvas'); cv.width = cv.height = 64;
    const c = cv.getContext('2d'), gr = c.createRadialGradient(32, 32, 4, 32, 32, 31);
    gr.addColorStop(0, 'rgba(0,0,0,0.55)'); gr.addColorStop(0.6, 'rgba(0,0,0,0.35)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = gr; c.fillRect(0, 0, 64, 64);
    const g = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    this.blob = new THREE.InstancedMesh(g, new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 }), cap);
    this.blob.frustumCulled = false; this.blob.renderOrder = 3;
    this.blob.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    G.scene.add(this.body, this.head, this.tail, this.leg, this.blob);
  }
  spawn(loc, yaw, opts = {}) {
    const cow = new Cow(this.G, loc, yaw, opts);
    this.cows.push(cow);
    return cow;
  }
  tick(dt) {
    let n = 0;
    for (let i = this.cows.length - 1; i >= 0; i--) {
      const c = this.cows[i];
      c.tick(dt);
      if (c.dead) this.cows.splice(i, 1);
    }
    for (const c of this.cows) {
      if (n >= this.cap) break;
      const s = c.scale;
      ueMat(_a, c.loc[0], c.loc[1], c.loc[2], 0, c.yaw, c.roll, s);
      ueMat(_b, 0, 0, c.bodyLift, 0, 0, c.bodyRoll, 1, 1 + c.breath * 0.008, 1 + c.breath * 0.014);
      _c.multiplyMatrices(_a, _b);
      this.body.setMatrixAt(n, _c);
      this.head.setMatrixAt(n, _d.multiplyMatrices(_c, ueMat(_b, 80, 0, 115, c.headPitch, c.headYaw, c.headRoll)));
      this.tail.setMatrixAt(n, _d.multiplyMatrices(_c, ueMat(_b, -88, 0, 118, c.tailPitch, c.tailYaw, 0)));
      for (let k = 0; k < 4; k++) {
        const L = LEG_SOCK[k];
        this.leg.setMatrixAt(n * 4 + k, _d.multiplyMatrices(_a, ueMat(_b, L[0], L[1], L[2], c.legPitch[k], 0, c.legRoll[k])));
      }
      const fade = clamp(1 - c.loc[2] / 500, 0, 1) * s;
      ueMat(_b, c.loc[0], c.loc[1], 0.6, 0, c.yaw, 0, 2.6 * fade, 1.5 * fade, 1);
      this.blob.setMatrixAt(n, _b);
      n++;
    }
    for (const m of [this.body, this.head, this.tail, this.blob]) { m.count = n; m.instanceMatrix.needsUpdate = true; }
    this.leg.count = n * 4; this.leg.instanceMatrix.needsUpdate = true;
  }
}

export class Cow {
  constructor(G, loc, yaw, o) {
    this.G = G; this.loc = loc.slice(); this.yaw = yaw; this.roll = 0; this.scale = o.pop ? 0.01 : 1;
    this.state = o.loose ? 'Loose' : 'Penned';
    this.wanderRadius = o.wanderRadius || 350;
    this.phase = rand(0, 20); this.T = this.phase; this.eatT = rand(0, 8);
    this.home = loc.slice(); this.wanderTarget = loc.slice();
    this.popT = o.pop ? 0 : 1;
    this.nextLook = this.T + rand(1, 4); this.mooT = rand(4, 60);
    this.lookYaw = 0; this.lookTarget = 0; this.walkAmt = 0; this.walkT = 0; this.pauseT = 0;
    this.follow = null; this.vel = [0, 0, 0]; this.grinder = null; this.dead = false;
    this.breath = 0; this.bodyLift = 0; this.bodyRoll = 0; this.headPitch = 0; this.headYaw = 0; this.headRoll = 0; this.tailYaw = 0; this.tailPitch = 0;
    this.legPitch = [0, 0, 0, 0]; this.legRoll = [0, 0, 0, 0];
  }
  setHome(h) { this.home = h.slice(); this.wanderTarget = h.slice(); }
  poseLegs(swing, flail) {
    for (let i = 0; i < 4; i++) {
      const side = (i === 0 || i === 3) ? 1 : -1;
      this.legPitch[i] = Math.sin(this.walkT) * 24 * swing * side + Math.sin(this.T * 15 + i * 1.7) * 32 * flail;
      this.legRoll[i] = flail * (i % 2 === 0 ? -14 : 14);
    }
  }
  grab() {
    this.state = 'Grabbed';
    audio.play('S_MooPanic', this.loc[0], this.loc[1], this.loc[2], 0.9, rand(0.9, 1.15), 3500);
  }
  drop(grinder) { this.state = 'Dropping'; this.grinder = grinder; this.vel = [0, 0, 60]; }
  destroy() { this.dead = true; }
  tick(dt) {
    this.T += dt;
    const T = this.T;
    if (this.popT < 1) { this.popT = Math.min(1, this.popT + dt * 1.6); this.scale = Math.max(0.01, back(this.popT)); }
    this.breath = Math.sin(T * 2.1);
    let headPitch = 0, headYaw = 0, headRoll = 0, tailYaw = Math.sin(T * 1.9) * 22, bodyRoll = 0, bodyLift = 0;
    switch (this.state) {
      case 'Penned': {
        this.mooT -= dt;
        if (this.mooT <= 0) {
          this.mooT = rand(25, 70);
          if (T > this.phase + 3) audio.play(MOOS[randInt(0, 2)], this.loc[0], this.loc[1], 110, 0.55, rand(0.85, 1.2), 2200);
        }
        const cyc = (T + this.eatT) % 11;
        const eat = cyc < 4 ? smooth(Math.min(cyc, 4 - cyc) * 1.5) : 0;
        if (T > this.nextLook) { this.lookTarget = rand(-28, 28); this.nextLook = T + rand(2, 6); }
        this.lookYaw = finterp(this.lookYaw, this.lookTarget, dt, 2.5);
        headPitch = -30 * eat + Math.sin(T * 7) * 2 * eat;
        headYaw = this.lookYaw * (1 - eat);
        headRoll = Math.sin(T * 5) * 3;
        this.poseLegs(0, 0);
        break;
      }
      case 'Grabbed':
        headYaw = Math.sin(T * 5) * 35; headPitch = 15 + Math.sin(T * 9) * 10; tailYaw = Math.sin(T * 18) * 50; bodyRoll = Math.sin(T * 3) * 6;
        this.poseLegs(0, 1);
        break;
      case 'Dropping':
        this.vel[2] -= 1400 * dt;
        this.loc[2] += this.vel[2] * dt;
        this.roll += 90 * dt;
        this.poseLegs(0, 1);
        headPitch = 30;
        if (this.grinder && this.loc[2] < this.grinder.eatZ()) { this.grinder.eat(this); return; }
        if (this.loc[2] < -500) { this.destroy(); return; }
        break;
      case 'Loose': {
        this.mooT -= dt;
        if (this.mooT <= 0) { this.mooT = rand(9, 18); audio.play('S_Moo2', this.loc[0], this.loc[1], 110, 0.8, rand(1, 1.25), 2500); }
        const P = this.loc;
        const led = this.follow && !this.follow.dead;
        if (led) {
          const L = this.follow.loc, dx = P[0] - L[0], dy = P[1] - L[1], d = Math.hypot(dx, dy) || 1;
          this.wanderTarget = [L[0] + dx / d * 150, L[1] + dy / d * 150, 0];
          this.pauseT = d < 200 ? 0.25 : 0;
        }
        const tx = this.wanderTarget[0] - P[0], ty = this.wanderTarget[1] - P[1];
        if (this.pauseT > 0 || Math.hypot(tx, ty) < 30) {
          if (this.pauseT <= 0) this.pauseT = rand(2, 5);
          this.pauseT -= dt;
          if (this.pauseT <= 0) { const R = randInCircle(this.wanderRadius); this.wanderTarget = [this.home[0] + R[0], this.home[1] + R[1], 0]; }
          this.walkAmt = finterp(this.walkAmt, 0, dt, 4);
          if (T > this.nextLook) { this.lookTarget = rand(-35, 35); this.nextLook = T + rand(1, 3); }
        } else {
          this.yaw = angInterp(this.yaw, yawOf(tx, ty), dt, led ? 4 : 2);
          this.walkAmt = finterp(this.walkAmt, 1, dt, 3);
          this.lookTarget = 0;
        }
        const speed = (led ? 125 : 75) * this.walkAmt;
        const nx = P[0] + Math.cos(this.yaw * D2R) * speed * dt, ny = P[1] + Math.sin(this.yaw * D2R) * speed * dt;
        if (led || !this.G.blocked(nx, ny, 70, this)) { P[0] = nx; P[1] = ny; }
        else this.pauseT = 0.01;
        this.walkT += dt * 7 * this.walkAmt;
        this.lookYaw = finterp(this.lookYaw, this.lookTarget, dt, 3);
        headYaw = this.lookYaw;
        headPitch = Math.sin(this.walkT * 2) * 4 * this.walkAmt;
        bodyLift = Math.abs(Math.sin(this.walkT)) * 3 * this.walkAmt;
        bodyRoll = Math.sin(this.walkT) * 2 * this.walkAmt;
        this.poseLegs(this.walkAmt, 0);
        break;
      }
    }
    this.headPitch = headPitch; this.headYaw = headYaw; this.headRoll = headRoll;
    this.tailPitch = Math.sin(T * 1.3) * 8; this.tailYaw = tailYaw; this.bodyLift = bodyLift; this.bodyRoll = bodyRoll;
  }
}

// ================================================================================================ pens
export class Pens {
  constructor(G, def) {
    this.G = G; this.loc = def.loc;
    this.rows = def.props.rows || 3; this.cols = def.props.cols || 9;
    this.stallWidth = 150; this.rowPitch = 420; this.refill = 7;
    const sx = this.stallWidth / 240;
    const rails = instanced('SM_PenRail', this.rows * (this.cols * 2 + 1));
    const troughs = instanced('SM_Trough', this.rows * this.cols);
    let r = 0, t = 0;
    const [ox, oy] = this.loc;
    for (let R = 0; R < this.rows; R++) {
      const y0 = -(R * this.rowPitch);
      for (let C = 0; C < this.cols; C++) {
        const x = C * this.stallWidth + this.stallWidth * 0.5;
        troughs.setMatrixAt(t++, ueMat(_a, ox + x, oy + y0 - 40, 0, 0, 0, 0, sx, 1, 1));
        rails.setMatrixAt(r++, ueMat(_a, ox + x, oy + y0 - 300, 0, 0, 0, 0, sx, 1, 1));
      }
      for (let C = 0; C <= this.cols; C++) rails.setMatrixAt(r++, ueMat(_a, ox + C * this.stallWidth, oy + y0 - 175, 0, 0, 90, 0, 1, 1, 0.85));
      // nobody walks through a row of stalls
      G.colliders.boxes.push({ x0: ox - 12, x1: ox + this.cols * this.stallWidth + 12, y0: oy + y0 - 312, y1: oy + y0 - 12 });
    }
    rails.instanceMatrix.setUsage(THREE.StaticDrawUsage); troughs.instanceMatrix.setUsage(THREE.StaticDrawUsage);
    G.scene.add(rails, troughs);
    this.stalls = [];
    for (let R = 0; R < this.rows; R++) for (let C = 0; C < this.cols; C++) {
      const loc = this.stallLoc(R, C);
      this.stalls.push({ loc, cow: this.spawnCow(loc, false), empty: 0, reserved: false });
    }
  }
  stallLoc(R, C) { return [this.loc[0] + C * this.stallWidth + this.stallWidth * 0.5, this.loc[1] - (R * this.rowPitch + 190), 0]; }
  spawnCow(loc, pop) { return this.G.herd.spawn(loc, 90 + rand(-4, 4), { pop }); }
  tick(dt) {
    for (const s of this.stalls) {
      const gone = !s.cow || s.cow.dead || s.cow.state !== 'Penned';
      if (!gone || s.reserved) continue;
      s.empty += dt;
      if (s.empty > this.refill) { s.cow = this.spawnCow(s.loc, true); s.empty = 0; }
    }
  }
  reserveStall(row, col) {
    const s = this.stalls[clamp(row, 0, this.rows - 1) * this.cols + clamp(col, 0, this.cols - 1)];
    if (s.cow && !s.cow.dead && s.cow.state === 'Penned') s.cow.destroy();
    s.reserved = true;
    return s.loc.slice();
  }
  pickCow() {
    const ok = this.stalls.filter((s) => s.cow && !s.cow.dead && s.cow.state === 'Penned' && s.cow.scale > 0.99);
    return ok.length ? ok[randInt(0, ok.length - 1)].cow : null;
  }
}

// ================================================================================================ claw
export class Claw {
  constructor(G, def) {
    this.G = G; this.loc = def.loc;
    const p = def.props;
    this.railLength = p.rail_length || 4600; this.span = p.span || 2200; this.railZ = p.rail_z || 1050; this.clawScale = p.claw_scale || 1.5;
    this.waitTime = 2.5;
    this.step = 'Wait'; this.stepT = 0; this.grip = 0; this.held = null; this.heldOff = [0, 0, 0]; this.scriptTarget = null; this.first = false;
    const root = new THREE.Group();
    setUE(root, this.loc[0], this.loc[1], this.loc[2]);
    const steel = flatMat({ color: '#3E6E75' }), ink = flatMat({ color: '#2B2B35' });
    const cube = (mat, x, y, z, sx, sy, sz, parent) => { const m = new THREE.Mesh(SHAPES.Cube, mat); setUE(m, x, y, z, 0, 0, 0, sx, sy, sz); m.castShadow = true; parent.add(m); return m; };
    cube(steel, this.railLength * 0.5, 0, this.railZ - 30, this.railLength / 100, 0.5, 0.6, root);
    cube(steel, this.railLength * 0.5, this.span, this.railZ - 30, this.railLength / 100, 0.5, 0.6, root);
    this.bridge = new THREE.Group(); root.add(this.bridge);
    cube(flatMat({ color: '#F7C531' }), 0, this.span * 0.5, this.railZ + 35, 0.8, this.span / 100 + 0.6, 0.7, this.bridge);
    cube(ink, 0, this.span * 0.5, this.railZ + 35, 0.82, this.span / 100 + 0.62, 0.16, this.bridge);
    this.trolley = mesh('SM_ClawTrolley'); this.bridge.add(this.trolley);
    this.cable = new THREE.Mesh(SHAPES.Cylinder, ink); this.bridge.add(this.cable);
    this.hubRoot = new THREE.Group(); this.bridge.add(this.hubRoot);
    this.hubRoot.add(mesh('SM_ClawHub'));
    this.prongs = [0, 1, 2].map(() => { const m = mesh('SM_ClawProng'); this.hubRoot.add(m); return m; });
    G.scene.add(root);
    this.pos = [this.railLength * 0.5, this.span * 0.5, this.travelZ()];
    this.from = this.pos.slice(); this.to = this.pos.slice();
    this.apply();
  }
  travelZ() { return this.railZ - 260; }
  hubWorld() { return [this.loc[0] + this.pos[0], this.loc[1] + this.pos[1], this.loc[2] + this.pos[2]]; }
  grabTarget(a) { this.scriptTarget = a; }
  apply() {
    const P = this.pos;
    setUE(this.bridge, P[0], 0, 0);
    setUE(this.trolley, 0, P[1], this.railZ + 70);
    const top = this.railZ + 70, len = Math.max(10, top - P[2]);
    setUE(this.cable, 0, P[1], P[2] + len * 0.5, 0, 0, 0, 0.07, 0.07, len / 100);
    setUE(this.hubRoot, 0, P[1], P[2], 0, 0, 0, this.clawScale);
    const pitch = lerp(-38, 6, this.grip);
    for (let i = 0; i < 3; i++) {
      const A = i * 120 + 30;
      const pr = this.prongs[i];
      pr.position.set(35 * Math.cos(A * D2R) * CM, -52 * CM, 35 * Math.sin(A * D2R) * CM);
      ueQuat(0, A + 180, 0, pr.quaternion).multiply(ueQuat(pitch, 0, 0, _q));
    }
    if (this.held && this.attached) {
      const h = this.hubWorld();
      this.held.loc[0] = h[0] + this.heldOff[0]; this.held.loc[1] = h[1] + this.heldOff[1]; this.held.loc[2] = h[2] + this.heldOff[2];
    }
  }
  go(step, target) {
    if (step === 'ToCow' || step === 'ToGrinder' || step === 'Raise') {
      audio.play('S_Whir', this.loc[0] + this.pos[0], this.loc[1] + this.pos[1], this.railZ, 0.5, step === 'Raise' ? 1.3 : 1, 3500);
    }
    this.step = step; this.stepT = 0; this.from = this.pos.slice(); this.to = target.slice(); this.first = true;
  }
  local(w) { return [w[0] - this.loc[0], w[1] - this.loc[1], w[2] - this.loc[2]]; }
  tick(dt) {
    this.stepT += dt;
    const first = this.first; this.first = false;
    const travel = (speed) => {
      const dur = Math.max(0.6, Math.hypot(this.to[0] - this.from[0], this.to[1] - this.from[1], this.to[2] - this.from[2]) / speed);
      const a = smooth(this.stepT / dur);
      for (let i = 0; i < 3; i++) this.pos[i] = lerp(this.from[i], this.to[i], a);
      return this.stepT >= dur;
    };
    const G = this.G, isCow = this.held && this.held.state !== undefined;
    switch (this.step) {
      case 'Wait':
        this.grip = finterp(this.grip, 0, dt, 4);
        if (this.scriptTarget && this.stepT > 0.5) {
          this.held = this.scriptTarget; this.scriptTarget = null; this.attached = false;
          const L = this.local(this.held.loc);
          this.go('ToCow', [L[0], L[1], this.travelZ()]);
        } else if (this.stepT > this.waitTime && !this.scriptTarget) {
          const cow = G.pens.pickCow();
          if (cow) { this.held = cow; this.attached = false; const L = this.local(cow.loc); this.go('ToCow', [L[0], L[1], this.travelZ()]); }
        }
        break;
      case 'ToCow':
        if (!this.held || this.held.dead || (isCow && this.held.state !== 'Penned')) { this.held = null; this.go('Wait', this.pos); break; }
        if (!isCow) { const L = this.local(this.held.loc); this.to = [L[0], L[1], this.travelZ()]; }
        if (travel(420)) this.go('Lower', [this.pos[0], this.pos[1], this.local(this.held.loc)[2] + 300]);
        break;
      case 'Lower':
        if (travel(260)) this.go('Close', this.pos);
        break;
      case 'Close': {
        const h = this.hubWorld();
        if (first) audio.play('S_Clank', h[0], h[1], h[2], 0.7, rand(0.9, 1.1), 3000);
        this.grip = Math.min(1, this.stepT / 0.5);
        if (this.stepT > 0.6) {
          if (this.held && !this.held.dead) {
            if (isCow) this.held.grab(); else this.held.clawGrab();
            this.heldOff = [this.held.loc[0] - h[0], this.held.loc[1] - h[1], this.held.loc[2] - h[2]];
            this.attached = true;
          }
          this.go('Raise', [this.pos[0], this.pos[1], this.travelZ()]);
        }
        break;
      }
      case 'Raise':
        if (travel(200)) { const g = this.local(G.grinder.mouth()); this.go('ToGrinder', [g[0], g[1], this.travelZ()]); }
        break;
      case 'ToGrinder':
        if (travel(380)) this.go('LowerDrop', [this.pos[0], this.pos[1], this.travelZ() - 40]);
        break;
      case 'LowerDrop':
        if (travel(150)) this.go('Open', this.pos);
        break;
      case 'Open': {
        const h = this.hubWorld();
        if (first) audio.play('S_Clank', h[0], h[1], h[2], 0.6, 1.2, 3000);
        this.grip = 1 - Math.min(1, this.stepT / 0.35);
        if (this.stepT > 0.15 && this.held) {
          if (!this.held.dead) { if (isCow) this.held.drop(G.grinder); else this.held.clawDrop(G.grinder); }
          this.held = null; this.attached = false;
        }
        if (this.stepT > 0.8) this.go('RaiseEmpty', [this.pos[0], this.pos[1], this.travelZ()]);
        break;
      }
      case 'RaiseEmpty':
        if (travel(200)) this.go('Wait', this.pos);
        break;
    }
    this.apply();
  }
}
const _q = new THREE.Quaternion();

// ================================================================================================ grinder
export class Grinder {
  constructor(G, def) {
    this.G = G; this.loc = def.loc;
    this.T = 0; this.grind = 0; this.spin = 0; this.emitAcc = 0; this.live = [];
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2]);
    this.shake = new THREE.Group(); this.root.add(this.shake);
    this.shake.add(mesh('SM_GrinderBody'));
    this.rollerA = mesh('SM_GrinderRoller'); this.rollerB = mesh('SM_GrinderRoller');
    this.shake.add(this.rollerA, this.rollerB);
    this.lamp = new THREE.Mesh(SHAPES.Sphere, new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 0.3, 0.2) }));
    setUE(this.lamp, 0, -265, 600, 0, 0, 0, 0.35);
    this.shake.add(this.lamp);
    this.blobs = instanced('SM_MeatBlob', 96, false);
    G.scene.add(this.root, this.blobs);
    G.colliders.boxes.push({ x0: this.loc[0] - 235, x1: this.loc[0] + 235, y0: this.loc[1] - 235, y1: this.loc[1] + 300 });
  }
  eatZ() { return this.loc[2] + 470; }
  mouth() { return [this.loc[0], this.loc[1], this.loc[2] + 640]; }
  emit(p, v, s) { if (this.live.length < 96) this.live.push({ p, v, life: 0, s }); }
  eat(victim) {
    if (victim) victim.destroy();
    this.grind = 3.2;
    const m = this.mouth();
    audio.play('S_Grind', m[0], m[1], m[2], 1, rand(0.9, 1.05), 4500);
    for (let i = 0; i < 7; i++) {
      const R = randInCircle(1);
      this.emit([m[0] + R[0] * 60, m[1] + R[1] * 60, m[2] - 80], [R[0] * 220, R[1] * 220, rand(500, 750)], rand(0.7, 1.1));
    }
  }
  tick(dt) {
    this.T += dt;
    const T = this.T, busy = this.grind > 0 ? 1 : 0, mixer = this.G.mixer;
    this.grind = Math.max(0, this.grind - dt);
    this.spin += dt * (70 + 520 * busy);
    setUE(this.rollerA, -60, 0, 430, this.spin, 0, 0);
    setUE(this.rollerB, 60, 0, 430, -this.spin, 0, 0);
    const sh = busy * 2.2;
    setUE(this.shake, Math.sin(T * 61) * sh, Math.sin(T * 47) * sh, Math.abs(Math.sin(T * 33)) * sh);
    this.lamp.visible = busy ? (T % 0.4) < 0.2 : true;
    if (busy && mixer) {
      this.emitAcc += dt;
      while (this.emitAcc > 0.07) {
        this.emitAcc -= 0.07;
        const P = [this.loc[0], this.loc[1] + 300, this.loc[2] + 170];
        const R = randInCircle(70), S = mixer.surface(), Tf = 0.95;
        this.emit(P, [(S[0] + R[0] - P[0]) / Tf, (S[1] + R[1] - P[1]) / Tf, (S[2] - P[2]) / Tf + 0.5 * 980 * Tf], rand(0.6, 1));
      }
    }
    let n = 0;
    for (let i = this.live.length - 1; i >= 0; i--) {
      const B = this.live[i];
      B.life += dt; B.v[2] -= 980 * dt;
      B.p[0] += B.v[0] * dt; B.p[1] += B.v[1] * dt; B.p[2] += B.v[2] * dt;
      const inMixer = mixer && B.v[2] < 0 && B.p[2] < mixer.surface()[2] && Math.hypot(B.p[0] - mixer.loc[0], B.p[1] - mixer.loc[1]) < 230;
      if (inMixer) mixer.splash(0.04);
      if (inMixer || B.life > 3 || B.p[2] < this.loc[2]) { this.live.splice(i, 1); continue; }
      const sp = Math.hypot(B.v[0], B.v[1], B.v[2]), sq = 1 + clamp(sp / 2500, 0, 0.35);
      const yaw = yawOf(B.v[0], B.v[1]), pitch = Math.atan2(B.v[2], Math.hypot(B.v[0], B.v[1])) / D2R;
      this.blobs.setMatrixAt(n++, ueMat(_a, B.p[0], B.p[1], B.p[2], pitch, yaw, 0, sq * B.s, B.s / sq, B.s / sq));
    }
    this.blobs.count = n; this.blobs.instanceMatrix.needsUpdate = true;
  }
}

// ================================================================================================ mixer + vats
export class Mixer {
  constructor(G, def) {
    this.G = G; this.loc = def.loc; this.gooZ = 285; this.T = 0; this.splashAmt = 0; this.bub = [];
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2]);
    this.root.add(mesh('SM_MixerTank'));
    this.paddle = mesh('SM_MixerPaddle'); this.goo = mesh('SM_GooSurface', false);
    this.goo.material = new THREE.MeshLambertMaterial({ vertexColors: true, emissive: new THREE.Color(0.22, 0.42, 0.08) });
    this.root.add(this.paddle, this.goo);
    this.bubbles = new THREE.InstancedMesh(SHAPES.Sphere, new THREE.MeshLambertMaterial({ color: hexLin('#B6F25A'), emissive: hexLin('#B6F25A'), emissiveIntensity: 0.6 }), 40);
    this.bubbles.frustumCulled = false; this.bubbles.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.root.add(this.bubbles);
    G.scene.add(this.root);
    G.colliders.circles.push({ x: this.loc[0], y: this.loc[1], r: 245 });
  }
  surface() { return [this.loc[0], this.loc[1], this.loc[2] + this.gooZ]; }
  splash(a) { this.splashAmt = Math.min(1.5, this.splashAmt + a); }
  tick(dt) {
    this.T += dt;
    const T = this.T;
    this.splashAmt = finterp(this.splashAmt, 0, dt, 1.5);
    setUE(this.paddle, 0, 0, 430, 0, T * 60, 0);
    const wob = Math.sin(T * 2.3) * 0.012 + Math.sin(T * 9) * 0.03 * this.splashAmt;
    setUE(this.goo, 0, 0, this.gooZ + Math.sin(T * 1.7) * 3 + this.splashAmt * 4 * Math.sin(T * 12), 0, 0, 0, 1 + wob, 1 - wob, 1 + this.splashAmt * 0.6);
    if (Math.random() < dt * (3 + 10 * this.splashAmt) && this.bub.length < 40) {
      const R = randInCircle(180);
      this.bub.push({ p: [R[0], R[1], this.gooZ], s: rand(0.12, 0.3), age: 0, life: rand(0.8, 1.6) });
      if (Math.random() < 0.35) { const S = this.surface(); audio.play('S_Bubble', S[0], S[1], S[2], 0.35, rand(0.7, 1.4), 1500); }
    }
    let n = 0;
    for (let i = this.bub.length - 1; i >= 0; i--) {
      const B = this.bub[i];
      B.age += dt;
      if (B.age > B.life) { this.bub.splice(i, 1); continue; }
      const A = B.age / B.life;
      const S = B.s * back(Math.min(1, A * 3)) * (A > 0.9 ? (1 - A) * 10 : 1);
      this.bubbles.setMatrixAt(n++, ueMat(_a, B.p[0], B.p[1], B.p[2] + 4 + A * 6, 0, 0, 0, S, S, S * 0.8));
    }
    this.bubbles.count = n; this.bubbles.instanceMatrix.needsUpdate = true;
  }
}

export class Vat {
  constructor(G, def) {
    this.G = G; this.loc = def.loc; this.period = def.props.period || 11; this.phaseOffset = def.props.phase_offset || 0; this.T = 0;
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, def.rot[1], 0);
    const stand = mesh('SM_VatStand'); setUE(stand, 0, 0, 0, 0, 0, 0, 1, 1, 500 / 300);
    this.pivot = new THREE.Group();
    this.pivot.add(mesh('SM_Vat'));
    this.root.add(stand, this.pivot);
    this.stream = mesh('SM_GooStream', false); this.stream.visible = false;
    G.scene.add(this.root, this.stream);
    G.colliders.circles.push({ x: this.loc[0], y: this.loc[1], r: 150 });
    this.lip = new THREE.Vector3();
  }
  tick(dt) {
    this.T += dt;
    const P = ((this.T + this.phaseOffset) % this.period) / this.period;
    let tilt = 0;
    if (P < 0.12) tilt = smooth(P / 0.12); else if (P < 0.45) tilt = 1; else if (P < 0.57) tilt = 1 - smooth((P - 0.45) / 0.12);
    const jig = (P > 0.12 && P < 0.45) ? Math.sin(this.T * 13) * 0.6 : 0;
    setUE(this.pivot, 0, 0, 500, -66 * tilt + jig, 0, 0);
    const pour = tilt > 0.8, mixer = this.G.mixer;
    if (pour && !this.stream.visible) audio.play('S_Pour', this.loc[0], this.loc[1], 500, 0.7, rand(0.85, 1.1), 2500);
    this.stream.visible = pour;
    if (pour) {
      this.root.updateMatrixWorld(true);
      v3(118, 0, 112, this.lip).applyMatrix4(this.pivot.matrixWorld);
      const bottom = mixer ? mixer.surface()[2] * CM : 0;
      const len = Math.max(0.1, this.lip.y - bottom);
      const W = 1 + Math.sin(this.T * 17) * 0.08;
      this.stream.position.copy(this.lip);
      this.stream.scale.set(W, len, 2 - W);
      if (mixer) mixer.splash(dt * 0.4);
    }
  }
}

// ================================================================================================ can line
export class CanLine {
  constructor(G, def) {
    this.loc = def.loc; this.segments = def.props.segments || 12; this.speed = 90; this.spacing = 70; this.offset = 0;
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, def.rot[1], 0);
    const belt = instanced('SM_ConveyorSeg', this.segments);
    for (let i = 0; i < this.segments; i++) belt.setMatrixAt(i, ueMat(_a, i * 200 + 100, 0, 0));
    this.cans = instanced('SM_Can', Math.ceil(this.segments * 200 / this.spacing) + 2, false);
    this.root.add(belt, this.cans);
    G.scene.add(this.root);
    const len = this.segments * 200, dir = Math.cos(def.rot[1] * D2R);
    const xa = this.loc[0], xb = this.loc[0] + dir * len;
    G.colliders.boxes.push({ x0: Math.min(xa, xb), x1: Math.max(xa, xb), y0: this.loc[1] - 46, y1: this.loc[1] + 46 });
  }
  tick(dt) {
    const len = this.segments * 200;
    this.offset = (this.offset + this.speed * dt) % this.spacing;
    let n = 0;
    for (let X = this.offset; X < len; X += this.spacing) {
      const S = Math.min(back(clamp(X / 60, 0, 1)), clamp((len - X) / 60, 0, 1));
      this.cans.setMatrixAt(n++, ueMat(_a, X, 0, 90, 0, X * 0.7, 0, Math.max(0.01, S)));
    }
    this.cans.count = n; this.cans.instanceMatrix.needsUpdate = true;
  }
}

// ================================================================================================ the mess
export class Poop {
  constructor(G, def) {
    this.G = G; this.loc = def.loc; this.size = def.props.size || 1; this.hasPrize = !!def.props.has_prize;
    this.dirt = 1; this.T = rand(0, 10); this.wobble = 0; this.sudsAmt = 0; this.sparkle = -1; this.scrubSfx = 0;
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, def.rot[1], 0, this.size);
    this.pile = mesh('SM_Poop'); this.splat = mesh('SM_PoopSplat', false);
    this.root.add(this.pile, this.splat);
    const flyMat = flatMat({ color: '#1E1E26' }), sudMat = new THREE.MeshLambertMaterial({ color: new THREE.Color(0.9, 0.97, 1), emissive: new THREE.Color(0.9, 0.97, 1), emissiveIntensity: 0.7 });
    this.flies = [0, 1, 2].map(() => { const m = new THREE.Mesh(SHAPES.Sphere, flyMat); this.root.add(m); return m; });
    this.suds = Array.from({ length: 9 }, () => { const m = new THREE.Mesh(SHAPES.Sphere, sudMat); m.visible = false; this.root.add(m); return m; });
    G.scene.add(this.root);
  }
  isClean() { return this.dirt <= 0; }
  scrub(dt) {
    if (this.dirt <= 0) return;
    this.dirt = Math.max(0, this.dirt - dt / 2.4);
    this.scrubSfx -= dt;
    if (this.scrubSfx <= 0) { this.scrubSfx = 0.42; audio.play('S_Scrub', this.loc[0], this.loc[1], this.loc[2], 0.7, rand(0.9, 1.15), 1200); }
    this.wobble = 1;
    this.sudsAmt = Math.min(1, this.sudsAmt + dt * 4);
    if (this.dirt <= 0) {
      this.sparkle = 0;
      audio.play2D('S_Sparkle', 0.8);
      this.G.story.onMessCleaned();
      this.G.story.toast('Sparkling!', '#b3f2ff', 2);
      if (this.hasPrize) this.G.spawnPickup({ loc: [this.loc[0], this.loc[1], this.loc[2] + 25], yaw: 30, item: 'BustedPolaroid', mesh: 'SM_PolaroidBusted', scale: 1.6, bob: true });
    }
  }
  tick(dt) {
    this.T += dt;
    const T = this.T;
    this.wobble = finterp(this.wobble, 0, dt, 5);
    this.sudsAmt = finterp(this.sudsAmt, 0, dt, 0.7);
    const D = Math.max(this.dirt, 0), sq = Math.sin(T * 22) * 0.12 * this.wobble, k = 0.2 + 0.8 * D;
    setUE(this.pile, 0, 0, 1, 0, 0, 0, k * (1 + sq), k * (1 + sq), k * (1 - sq));
    this.pile.visible = D > 0;
    setUE(this.splat, 0, 0, 0.3 + 3, 0, 0, 0, 0.3 + 0.7 * D, 0.3 + 0.7 * D, 1);
    this.splat.visible = D > 0;
    for (let i = 0; i < 3; i++) {
      const A = T * (2.2 + i * 0.7) + i * 2.1, f = this.flies[i];
      f.visible = D > 0;
      setUE(f, Math.cos(A) * (28 + i * 6), Math.sin(A * 1.3) * (24 + i * 5), 42 + 9 * Math.sin(A * 2.7 + i), 0, 0, 0, 0.028);
    }
    const burst = this.sparkle >= 0 ? this.sparkle : -1;
    if (this.sparkle >= 0) this.sparkle += dt;
    for (let i = 0; i < 9; i++) {
      const A = i * 0.698 + T * 0.4, s = this.suds[i];
      if (burst >= 0 && burst < 1) {
        const R = 20 + 70 * burst;
        s.visible = true;
        setUE(s, Math.cos(A) * R, Math.sin(A) * R, 10 + 50 * burst + 10 * Math.sin(i), 0, 0, 0, 0.12 * (1 - burst));
      } else if (this.sudsAmt > 0.02 && D > 0) {
        const R = 18 + 10 * Math.sin(i * 3.1);
        s.visible = true;
        setUE(s, Math.cos(A) * R, Math.sin(A) * R, 4 + 6 * Math.abs(Math.sin(i + T * 2)), 0, 0, 0, (0.05 + 0.04 * Math.sin(T * 5 + i)) * this.sudsAmt);
      } else s.visible = false;
    }
  }
}
