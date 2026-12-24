// The plant's machinery and animals: a port of NSPlant.cpp (cows, pens, claw, grinder, mixer, vats, filling line, messes).
import { THREE, CM, D2R, clamp, lerp, smooth, back, finterp, angInterp, yawOf, rand, randInt, randInCircle, setUE, ueMat, ueQuat, v3,
  mesh, model, instanced, flatMat, hexLin, SHAPES, audio } from './core.js';

const _a = new THREE.Matrix4(), _b = new THREE.Matrix4(), _c = new THREE.Matrix4(), _d = new THREE.Matrix4(), _h = new THREE.Matrix4();
const LEG_SOCK = [[55, -28, 65], [55, 28, 65], [-55, -28, 65], [-55, 28, 65]];
const MOOS = ['S_Moo0', 'S_Moo1', 'S_Moo2'];
/** Things only the Polaroid sees (cow 221's transmitter) live on this layer: G.photoCam renders it, the eye doesn't. */
export const LENS_LAYER = 5;

// ear tags: the numbers are drawn into one atlas (8 x 8 slots of 128 x 64 px), one slot per living cow
const TAG_COLS = 8, TAG_ROWS = 8;
function tagNumberGeometry() {
  // a 10 x 5 cm card facing the cow's +X (the number reads from in front of her), like the UTextRenderComponent
  const g = new THREE.BufferGeometry(), hw = 5 * CM, hh = 2.5 * CM;
  g.setAttribute('position', new THREE.Float32BufferAttribute([0, hh, hw, 0, -hh, hw, 0, -hh, -hw, 0, hh, -hw], 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute([1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0], 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 1, 1], 2));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  return g;
}

/** FRandomStream: the pens hand out ear tags from a seeded stream (2210), so the numbers match the Unreal build. */
class RandomStream {
  constructor(seed) { this.seed = seed >>> 0; }
  frac() { this.seed = (Math.imul(this.seed, 196314165) + 907633515) >>> 0; return Math.fround((this.seed >>> 9) / 8388608); }
  randRange(min, max) { const r = max - min + 1; return min + (r > 0 ? Math.min(Math.trunc(Math.fround(this.frac() * r)), r - 1) : 0); }
}

// ================================================================================================ cows
/** All cows are drawn as instances of the four cow parts (one draw call per part and material). */
export class Herd {
  constructor(G, cap = 56) {
    this.G = G; this.cows = []; this.cap = cap;
    this.body = instanced('SM_CowBody', cap, false);
    this.head = instanced('SM_CowHead', cap, false);
    this.tail = instanced('SM_CowTail', cap, false);
    this.leg = instanced('SM_CowLeg', cap * 4, false);
    // a yellow ear tag hanging off each cow's right ear, her number facing forward (NSPlant.cpp ANSCow::OnConstruction)
    this.tag = new THREE.InstancedMesh(SHAPES.Cube, flatMat({ color: 'FFD23F' }), cap);
    this.tag.frustumCulled = false; this.tag.castShadow = false; this.tag.receiveShadow = true;
    this.tag.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.tagCanvas = document.createElement('canvas'); this.tagCanvas.width = 128 * TAG_COLS; this.tagCanvas.height = 64 * TAG_ROWS;
    this.tagTex = new THREE.CanvasTexture(this.tagCanvas); this.tagTex.colorSpace = THREE.SRGBColorSpace; this.tagTex.anisotropy = 4;
    const tg = tagNumberGeometry();
    this.tagSlot = new THREE.InstancedBufferAttribute(new Float32Array(cap), 1);
    this.tagSlot.setUsage(THREE.DynamicDrawUsage);
    tg.setAttribute('aSlot', this.tagSlot);
    const tm = new THREE.MeshLambertMaterial({ map: this.tagTex, alphaTest: 0.35 });
    tm.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float aSlot;')
        .replace('#include <uv_vertex>', `#include <uv_vertex>
          #ifdef USE_MAP
          vMapUv = (vMapUv + vec2(mod(aSlot, ${TAG_COLS}.0), ${TAG_ROWS - 1}.0 - floor(aSlot / ${TAG_COLS}.0))) / vec2(${TAG_COLS}.0, ${TAG_ROWS}.0);
          #endif`);
    };
    tm.customProgramCacheKey = () => 'nscowtag';
    this.tagText = new THREE.InstancedMesh(tg, tm, cap);
    this.tagText.frustumCulled = false; this.tagText.castShadow = false;
    this.tagText.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.slots = new Array(TAG_COLS * TAG_ROWS).fill(null);
    this.wire = null; this.wiredCow = null;
    if (G.photoCam) G.photoCam.layers.enable(LENS_LAYER);
    G.scene.add(this.tag, this.tagText);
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
    // her number goes in a free slot of the tag atlas
    cow.slot = this.slots.indexOf(null);
    if (cow.slot >= 0) { this.slots[cow.slot] = cow; this.drawTag(cow.slot, cow.tag); }
    if (cow.wired && !this.wire) this.buildWire();
    if (cow.wired) this.wiredCow = cow;
    return cow;
  }
  drawTag(slot, n) {
    const c = this.tagCanvas.getContext('2d'), x = (slot % TAG_COLS) * 128, y = Math.floor(slot / TAG_COLS) * 64;
    c.clearRect(x, y, 128, 64);
    c.save();
    c.beginPath(); c.rect(x, y, 128, 64); c.clip();
    c.font = 'bold 66px "Segoe UI", Roboto, Arial, sans-serif';
    c.textAlign = 'center'; c.textBaseline = 'middle';
    c.fillStyle = 'rgb(40, 34, 30)';
    c.fillText(String(n), x + 64, y + 35, 124);
    c.restore();
    this.tagTex.needsUpdate = true;
  }
  /** A transmitter strapped behind her horns: the lens sees it, nobody else does (bVisibleInSceneCaptureOnly). */
  buildWire() {
    const g = this.wire = new THREE.Group();
    g.matrixAutoUpdate = false;
    const lit = (c, glow) => new THREE.MeshLambertMaterial({ color: c, emissive: glow ? c : 0x000000, emissiveIntensity: glow || 0 });
    const part = (shape, x, y, z, sx, sy, sz, mat) => {
      const m = new THREE.Mesh(SHAPES[shape], mat); setUE(m, x, y, z, 0, 0, 0, sx, sy, sz);
      m.layers.set(LENS_LAYER); m.castShadow = false; g.add(m); return m;
    };
    part('Cube', 24, 0, 45, 0.22, 0.18, 0.11, lit(hexLin('3A3A48')));
    part('Sphere', 35.5, -4, 46, 0.035, 0.035, 0.035, lit(new THREE.Color(0.1, 1, 0.3), 4));
    part('Sphere', 35.5, 4, 46, 0.035, 0.035, 0.035, lit(new THREE.Color(1, 0.7, 0.1), 4));
    part('Cylinder', 20, -5, 78, 0.035, 0.035, 0.58, lit(hexLin('2B2B35')));
    part('Sphere', 20, -5, 109, 0.12, 0.12, 0.12, lit(new THREE.Color(1, 0.05, 0.05), 0.9));
    part('Cylinder', 22, 8, 58, 0.16, 0.16, 0.025, lit(hexLin('C8CCD4')));
    g.visible = false;
    this.G.scene.add(g);
  }
  tick(dt) {
    let n = 0;
    for (let i = this.cows.length - 1; i >= 0; i--) {
      const c = this.cows[i];
      c.tick(dt);
      if (c.dead) { this.cows.splice(i, 1); if (c.slot >= 0 && this.slots[c.slot] === c) this.slots[c.slot] = null; }
    }
    if (this.wire) this.wire.visible = false;
    for (const c of this.cows) {
      if (n >= this.cap) break;
      const s = c.scale;
      ueMat(_a, c.loc[0], c.loc[1], c.loc[2], 0, c.yaw, c.roll, s);
      ueMat(_b, 0, 0, c.bodyLift, 0, 0, c.bodyRoll, 1, 1 + c.breath * 0.008, 1 + c.breath * 0.014);
      _c.multiplyMatrices(_a, _b);
      this.body.setMatrixAt(n, _c);
      _h.multiplyMatrices(_c, ueMat(_b, 80, 0, 115, c.headPitch, c.headYaw, c.headRoll));
      this.head.setMatrixAt(n, _h);
      this.tag.setMatrixAt(n, _d.multiplyMatrices(_h, ueMat(_b, 38, 40, 9, 0, 0, -10, 0.012, 0.1, 0.08)));
      this.tagText.setMatrixAt(n, _d.multiplyMatrices(_h, ueMat(_b, 38.9, 40, 9, 0, 0, -10)));
      this.tagSlot.array[n] = c.slot >= 0 ? c.slot : 0;
      if (c.wired && this.wire) { this.wire.matrix.copy(_h); this.wire.matrixWorldNeedsUpdate = true; this.wire.visible = true; }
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
    for (const m of [this.body, this.head, this.tail, this.blob, this.tag, this.tagText]) { m.count = n; m.instanceMatrix.needsUpdate = true; }
    this.tagSlot.needsUpdate = true;
    this.leg.count = n * 4; this.leg.instanceMatrix.needsUpdate = true;
  }
}

let _bodyBox = null;
/** SM_CowBody's box in Unreal units (cm, X forward, Z up). */
function cowBodyBox() {
  if (_bodyBox) return _bodyBox;
  const b = model('SM_CowBody').geometry.boundingBox;
  _bodyBox = { min: [b.min.x / CM, b.min.z / CM, b.min.y / CM], max: [b.max.x / CM, b.max.z / CM, b.max.y / CM] };
  return _bodyBox;
}

export class Cow {
  constructor(G, loc, yaw, o) {
    this.G = G; this.loc = loc.slice(); this.yaw = yaw; this.roll = 0; this.scale = o.pop ? 0.01 : 1;
    // the number on her ear tag (0: pick one); quests ask for her as "cow:<n>". Kept: never goes on the line.
    this.tag = o.tag > 0 ? o.tag : randInt(100, 399);
    this.keep = !!o.keep; this.wired = !!o.wired; this.slot = -1;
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
  /** Actor tags, like the Unreal cow's "cow:<n>" (quest photo leads look these up). */
  get tags() { return ['cow:' + this.tag]; }
  /** GetActorBounds(true): only the body collides, so it's the body's box (turned with her, as an axis-aligned box). */
  bounds() {
    const B = cowBodyBox(), s = this.scale, c = Math.cos(this.yaw * D2R), sn = Math.sin(this.yaw * D2R);
    const lx = (B.min[0] + B.max[0]) * 0.5, ly = (B.min[1] + B.max[1]) * 0.5, lz = (B.min[2] + B.max[2]) * 0.5;
    const ex = (B.max[0] - B.min[0]) * 0.5, ey = (B.max[1] - B.min[1]) * 0.5, ez = (B.max[2] - B.min[2]) * 0.5;
    return {
      origin: [this.loc[0] + (lx * c - ly * sn) * s, this.loc[1] + (lx * sn + ly * c) * s, this.loc[2] + (lz + this.bodyLift) * s],
      ext: [(Math.abs(c) * ex + Math.abs(sn) * ey) * s, (Math.abs(sn) * ex + Math.abs(c) * ey) * s, ez * s],
    };
  }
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
      // (npc: false: people don't count the pens; Gus climbs into a stall in the opening)
      G.colliders.boxes.push({ x0: ox - 12, x1: ox + this.cols * this.stallWidth + 12, y0: oy + y0 - 312, y1: oy + y0 - 12, npc: false });
    }
    rails.instanceMatrix.setUsage(THREE.StaticDrawUsage); troughs.instanceMatrix.setUsage(THREE.StaticDrawUsage);
    G.scene.add(rails, troughs);
    // the one head office wants kept off the line (data/quests/cow221.json): her ear tag and stall
    const P = def.props;
    this.keepTag = P.keep_tag === undefined ? 221 : P.keep_tag;
    this.keepRow = P.keep_row === undefined ? 2 : P.keep_row;
    this.keepCol = P.keep_col === undefined ? 10 : P.keep_col;
    this.keepWired = P.keep_wired === undefined ? true : !!P.keep_wired;
    this.usedTags = new Set(); this.tagRng = new RandomStream(2210);
    this.stalls = [];
    for (let R = 0; R < this.rows; R++) for (let C = 0; C < this.cols; C++) {
      const loc = this.stallLoc(R, C);
      const keep = this.keepTag > 0 && R === clamp(this.keepRow, 0, this.rows - 1) && C === clamp(this.keepCol, 0, this.cols - 1);
      this.stalls.push({ loc, cow: this.spawnCow(loc, false, keep ? this.keepTag : 0, keep), empty: 0, reserved: false });
    }
  }
  stallLoc(R, C) { return [this.loc[0] + C * this.stallWidth + this.stallWidth * 0.5, this.loc[1] - (R * this.rowPitch + 190), 0]; }
  /** Three digits, never the kept cow's, no repeats while there are numbers left. */
  nextTag() {
    for (let i = 0; i < 500; i++) {
      const n = this.tagRng.randRange(100, 399);
      if (n === this.keepTag || this.usedTags.has(n)) continue;
      this.usedTags.add(n);
      return n;
    }
    return this.tagRng.randRange(400, 999);
  }
  spawnCow(loc, pop, tag = 0, keep = false) {
    return this.G.herd.spawn(loc, 90 + rand(-4, 4), { pop, tag: tag > 0 ? tag : this.nextTag(), keep, wired: keep && this.keepWired });
  }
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
    if (s.cow && !s.cow.dead && s.cow.keep) return s.loc.slice();
    if (s.cow && !s.cow.dead && s.cow.state === 'Penned') s.cow.destroy();
    s.reserved = true;
    return s.loc.slice();
  }
  pickCow() {
    const ok = this.stalls.filter((s) => s.cow && !s.cow.dead && !s.cow.keep && s.cow.state === 'Penned' && s.cow.scale > 0.99);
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
      case 'Lower':
        // someone to fetch (the opening scene): let the cow it was going for be and go for them instead
        if (this.scriptTarget && this.held !== this.scriptTarget) {
          this.held = this.scriptTarget; this.scriptTarget = null; this.attached = false;
          const L = this.local(this.held.loc);
          this.go('ToCow', [L[0], L[1], this.travelZ()]);
          break;
        }
        if (this.step === 'Lower') { if (travel(260)) this.go('Close', this.pos); break; }
        if (!this.held || this.held.dead || (isCow && this.held.state !== 'Penned')) { this.held = null; this.go('Wait', this.pos); break; }
        if (!isCow) { const L = this.local(this.held.loc); this.to = [L[0], L[1], this.travelZ()]; }
        if (travel(420)) this.go('Lower', [this.pos[0], this.pos[1], this.local(this.held.loc)[2] + 300]);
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
// The cow goes in the top; what comes out of the chute on +Y drops into the meat pump (SM_MeatPump, in the level)
// and is piped to the filling line. A cow going in throws a little pink up out of the hopper that falls back in.
const CHUTE_MOUTH = [0, 312, 130];          // grinder-local: where the chute's opening is
const PUMP_INLET_Z = 104;                   // the pump's funnel (top at z 112), under the mouth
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
  /** A blob of meat in flight; it's gone once it falls back below killZ. */
  emit(p, v, s, killZ) { if (this.live.length < 96) this.live.push({ p, v, life: 0, s, killZ }); }
  eat(victim) {
    if (victim) victim.destroy();
    this.grind = 3.2;
    const m = this.mouth();
    audio.play('S_Grind', m[0], m[1], m[2], 1, rand(0.9, 1.05), 4500);
    for (let i = 0; i < 7; i++) {
      const R = randInCircle(1);
      this.emit([m[0] + R[0] * 60, m[1] + R[1] * 60, m[2] - 80], [R[0] * 90, R[1] * 90, rand(380, 520)], rand(0.7, 1.1), m[2] - 110);
    }
  }
  tick(dt) {
    this.T += dt;
    const T = this.T, busy = this.grind > 0 ? 1 : 0;
    this.grind = Math.max(0, this.grind - dt);
    this.spin += dt * (70 + 520 * busy);
    setUE(this.rollerA, -60, 0, 430, this.spin, 0, 0);
    setUE(this.rollerB, 60, 0, 430, -this.spin, 0, 0);
    const sh = busy * 2.2;
    setUE(this.shake, Math.sin(T * 61) * sh, Math.sin(T * 47) * sh, Math.abs(Math.sin(T * 33)) * sh);
    this.lamp.visible = busy ? (T % 0.4) < 0.2 : true;
    if (busy) {
      // ground meat out of the chute, down into the pump
      this.emitAcc += dt;
      while (this.emitAcc > 0.09) {
        this.emitAcc -= 0.09;
        const M = CHUTE_MOUTH;
        this.emit([this.loc[0] + M[0] + rand(-8, 8), this.loc[1] + M[1], this.loc[2] + M[2] + rand(-4, 4)],
          [rand(-12, 12), rand(60, 110), rand(-10, 15)], rand(0.35, 0.55), this.loc[2] + PUMP_INLET_Z);
      }
    }
    let n = 0;
    for (let i = this.live.length - 1; i >= 0; i--) {
      const B = this.live[i];
      B.life += dt; B.v[2] -= 980 * dt;
      B.p[0] += B.v[0] * dt; B.p[1] += B.v[1] * dt; B.p[2] += B.v[2] * dt;
      if ((B.v[2] < 0 && B.p[2] < B.killZ) || B.life > 3 || B.p[2] < this.loc[2]) { this.live.splice(i, 1); continue; }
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

// ================================================================================================ the filling line
// NSCanLine. The belt indexes one can (Pitch) at a time and stops; at every stop the stations dose the can under
// them: chemical, flavour powder, a dab of meat, the lid. Empty cans slide out of the hopper down its chute onto the
// belt's first edge; full ones go out through the strip curtain in the wall at exitX. Line-local cm: X along the belt,
// belt top z 90. Heights match the meshes (gen_meshes.py: SM_CanHopper's chute, the stations' tips, SM_CanOpen).
const CHUTE_DEG = 35.47, CHUTE_LEN = 196.5, CHUTE_END_Z = 91;
const BELT_Z = 90, CAN_FLOOR = 2.5, FILL = 16, CAN_TOP = 26, MEAT_S = 0.42;
const CHEM_TIP = 150, POWDER_TIP = 152, MEAT_TIP = 150, HEAD_UP = 170, HEAD_DOWN = 117.5;
const PORT_TOP = 185, STRIP_LEN = 79, STRIP_W = 21.5, GRAINS = 160;    // the wall port (build_plant.py HOLE_Z1) and its curtain
export class CanLine {
  constructor(G, def) {
    const p = def.props || {};
    this.G = G; this.loc = def.loc; this.yaw = def.rot[1] || 0;
    this.segments = p.segments || 14; this.pitch = p.pitch || 70;
    this.moveTime = p.move_time || 0.5; this.dwellTime = p.dwell_time || 0.6;
    this.chemX = p.chem_x ?? 1600; this.exitX = p.exit_x ?? 2685;
    this.base = ((this.chemX % this.pitch) + this.pitch) % this.pitch;            // the stops: base + k * pitch
    const snap = (x) => this.base + Math.round((x - this.base) / this.pitch) * this.pitch;
    this.powderX = snap(p.powder_x ?? 1950); this.meatX = snap(p.meat_x ?? 2230); this.lidX = snap(p.lid_x ?? 2510);
    this.T = 0; this.lastSquirt = -1; this.lastPress = -1; this.grains = []; this.grainAcc = 0;
    this.root = new THREE.Group(); setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, this.yaw, 0);
    const belt = instanced('SM_ConveyorSeg', this.segments);
    for (let i = 0; i < this.segments; i++) belt.setMatrixAt(i, ueMat(_a, i * 200 + 100, 0, 0));
    const N = Math.ceil((this.exitX + 110 + CHUTE_LEN + 2 * this.pitch) / this.pitch) + 2;
    this.cans = instanced('SM_CanOpen', N);
    const lime = hexLin('#8bea3c');
    this.liquidMat = new THREE.MeshLambertMaterial({ color: lime, emissive: lime, emissiveIntensity: 0.55 });
    this.liquid = new THREE.InstancedMesh(SHAPES.Cylinder, this.liquidMat, N);
    this.powder = new THREE.InstancedMesh(SHAPES.Sphere, flatMat({ color: '#F3ECDC' }), N);
    this.meat = instanced('SM_MeatBlob', N + 1, false);
    this.lids = instanced('SM_CanLid', N);
    this.grainMesh = new THREE.InstancedMesh(SHAPES.Sphere, flatMat({ color: '#F6EFE0' }), GRAINS);
    this.strips = new THREE.InstancedMesh(SHAPES.Cube, flatMat({ color: '#8FB7C6' }), 6);
    for (const m of [this.liquid, this.powder, this.grainMesh, this.strips]) {
      m.frustumCulled = false; m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.castShadow = false; m.receiveShadow = true;
    }
    this.stream = new THREE.Mesh(SHAPES.Cylinder, this.liquidMat); this.stream.visible = false;
    this.dust = new THREE.Mesh(SHAPES.Cylinder, flatMat({ color: '#F6EFE0' })); this.dust.visible = false;
    this.head = mesh('SM_SeamerHead');
    this.root.add(belt, this.cans, this.liquid, this.powder, this.meat, this.lids, this.grainMesh, this.strips, this.stream, this.dust, this.head);
    G.scene.add(this.root);
    const len = this.segments * 200, c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R);
    const xa = this.loc[0], xb = this.loc[0] + c * len, ya = this.loc[1], yb = this.loc[1] + s * len;
    G.colliders.boxes.push({ x0: Math.min(xa, xb) - Math.abs(s) * 46, x1: Math.max(xa, xb) + Math.abs(s) * 46,
      y0: Math.min(ya, yb) - Math.abs(c) * 46, y1: Math.max(ya, yb) + Math.abs(c) * 46 });
  }
  /** Line-local -> world (for sounds). */
  world(x, y, z) {
    const c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R);
    return [this.loc[0] + c * x - s * y, this.loc[1] + s * x + c * y, this.loc[2] + z];
  }
  /** Where a can s cm along the path is: up the hopper's chute for s < 0, on the belt after (eased over the lip). */
  pose(s) {
    const ca = Math.cos(CHUTE_DEG * D2R), sa = Math.sin(CHUTE_DEG * D2R);
    const cx = s < 0 ? s * ca : s, cz = s < 0 ? CHUTE_END_Z - s * sa : CHUTE_END_Z;
    const a = smooth((s + 12) / 24);
    return [lerp(cx, s, a), lerp(cz, BELT_Z, a), lerp(-CHUTE_DEG, 0, a)];
  }
  tick(dt) {
    this.T += dt;
    const P = this.pitch, cyc = this.moveTime + this.dwellTime;
    const N = Math.floor(this.T / cyc), f = this.T - N * cyc;
    const dwell = f >= this.moveTime, mv = dwell ? 1 : smooth(f / this.moveTime), U = dwell ? (f - this.moveTime) / this.dwellTime : 0;
    // how far each station has got with the can at its stop (the ones already past are done)
    const chemA = dwell ? clamp((U - 0.08) / 0.6, 0, 1) : 0;
    const powA = dwell ? clamp((U - 0.25) / 0.45, 0, 1) : 0;
    const drop = dwell ? clamp(U / 0.22, 0, 1) : 0;
    const press = !dwell ? 0 : U < 0.1 ? 0 : U < 0.32 ? smooth((U - 0.1) / 0.22) : U < 0.5 ? 1 : 1 - smooth((U - 0.5) / 0.3);
    const lidA = dwell && U >= 0.32 ? 1 : 0;
    const done = (D, X, a) => (D - P >= X - 1 ? 1 : Math.abs(D - X) < 1 ? a : 0);

    const jMin = Math.floor((-CHUTE_LEN - P - this.base) / P), jMax = Math.ceil((this.exitX + 110 + P - this.base) / P);
    let nc = 0, nl = 0, np = 0, nm = 0, nlid = 0, pushes = [];
    const floorZ = BELT_Z + CAN_FLOOR;
    for (let j = jMin; j <= jMax; j++) {
      const D = this.base + j * P, s = D - P * (1 - mv);
      if (s < -CHUTE_LEN - P || s > this.exitX + 110) continue;
      const id = j - N, yaw = (id * 47) % 360;
      const [x, z, pitch] = this.pose(s);
      this.cans.setMatrixAt(nc++, ueMat(_a, x, 0, z, pitch, yaw, 0));
      if (Math.abs(s - (this.exitX - 8)) < 40) pushes.push(s - (this.exitX - 8));
      const chem = done(D, this.chemX, chemA);
      if (chem <= 0) continue;
      const h = Math.max(0.3, FILL * chem);
      this.liquid.setMatrixAt(nl++, ueMat(_a, x, 0, floorZ + h / 2, 0, 0, 0, 0.19, 0.19, h / 100));
      const pw = done(D, this.powderX, powA);
      if (pw > 0) this.powder.setMatrixAt(np++, ueMat(_a, x, 0, floorZ + FILL + 0.4, 0, 0, 0, 0.13 * Math.sqrt(pw), 0.13 * Math.sqrt(pw), 0.05 * pw));
      // the meat: hangs off the nozzle while its can comes in, drops at the stop, then rides in the can
      if (Math.abs(D - this.meatX) < 1) {
        const rest = floorZ + FILL + 3, tip = MEAT_TIP - 4;
        const g = dwell ? 1 : mv;
        const mz = dwell ? lerp(tip, rest, drop * drop) : tip + 2 * (1 - g);
        this.meat.setMatrixAt(nm++, ueMat(_a, dwell ? x : this.meatX, 0, mz, 0, id * 61, 0, MEAT_S * (0.3 + 0.7 * g)));
      } else if (D - P >= this.meatX - 1) {
        this.meat.setMatrixAt(nm++, ueMat(_a, x, 0, floorZ + FILL + 3, 0, id * 61, 0, MEAT_S));
      }
      if (done(D, this.lidX, lidA) > 0) this.lids.setMatrixAt(nlid++, ueMat(_a, x, 0, z + CAN_TOP, 0, yaw, 0));
    }
    this.cans.count = nc; this.liquid.count = nl; this.powder.count = np; this.meat.count = nm; this.lids.count = nlid;
    for (const m of [this.cans, this.liquid, this.powder, this.meat, this.lids]) m.instanceMatrix.needsUpdate = true;

    // the chemical squirt
    const squirt = dwell && U > 0.08 && U < 0.7;
    this.stream.visible = squirt;
    if (squirt) {
      const bottom = floorZ + FILL * chemA, len = CHEM_TIP - bottom, w = 1 + Math.sin(this.T * 31) * 0.12;
      setUE(this.stream, this.chemX, 0, bottom + len / 2, 0, 0, 0, 0.045 * w, 0.045 * w, len / 100);
      if (this.lastSquirt !== N) { this.lastSquirt = N; const W = this.world(this.chemX, 0, 130); audio.play('S_Pour', W[0], W[1], W[2], 0.12, rand(1.6, 1.9), 1100); }
    }
    // flavour dust: a thin pour with a few specks drifting off it
    const pour = dwell && U > 0.08 && U < 0.45;
    this.dust.visible = pour;
    if (pour) {
      const bottom = floorZ + FILL, len = POWDER_TIP - bottom, w = 1 + Math.sin(this.T * 23) * 0.2;
      setUE(this.dust, this.powderX, 0, bottom + len / 2, 0, 0, 0, 0.022 * w, 0.022 * w, len / 100);
      this.grainAcc += dt * 90;
      for (; this.grainAcc >= 1; this.grainAcc--) if (this.grains.length < GRAINS) this.grains.push({ p: [this.powderX + rand(-3, 3), rand(-3, 3), POWDER_TIP - rand(2, 20)], vz: -rand(5, 40), s: rand(0.004, 0.008) });
    }
    let ng = 0;
    for (let i = this.grains.length - 1; i >= 0; i--) {
      const g = this.grains[i];
      g.vz -= 980 * dt; g.p[2] += g.vz * dt;
      if (g.p[2] < floorZ + FILL + 1) { this.grains.splice(i, 1); continue; }
      this.grainMesh.setMatrixAt(ng++, ueMat(_a, g.p[0], g.p[1], g.p[2], 0, 0, 0, g.s));
    }
    this.grainMesh.count = ng; this.grainMesh.instanceMatrix.needsUpdate = true;
    // the lid press
    setUE(this.head, this.lidX, 0, HEAD_UP - (HEAD_UP - HEAD_DOWN) * press);
    if (lidA && this.lastPress !== N) { this.lastPress = N; const W = this.world(this.lidX, 0, 140); audio.play('S_Clank', W[0], W[1], W[2], 0.22, rand(1.25, 1.45), 1400); }
    // the strip curtain: the strips a can passes under swing out of its way
    const hx = this.exitX - 8;
    for (let i = 0; i < 6; i++) {
      const y = (i - 2.5) * STRIP_W, ay = Math.abs(y), w = ay < 20 ? 1 : ay < 40 ? 0.35 : 0.08;
      let push = 0;
      for (const d of pushes) if (d > -14 && d < 26) push = Math.max(push, Math.sin(Math.PI * (d + 14) / 40));
      const th = 50 * push * w + 1.5 * Math.sin(this.T * 1.7 + i * 1.3);
      const r = th * D2R;
      this.strips.setMatrixAt(i, ueMat(_a, hx + Math.sin(r) * STRIP_LEN / 2, y, PORT_TOP - Math.cos(r) * STRIP_LEN / 2, th, 0, 0, 0.008, (STRIP_W - 1) / 100, STRIP_LEN / 100));
    }
    this.strips.count = 6; this.strips.instanceMatrix.needsUpdate = true;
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
  /** Cleaned on an earlier visit: no pile, no prize, nothing counted. */
  cleanQuietly() { this.dirt = 0; this.sparkle = 99; this.hasPrize = false; }
  scrub(dt) {
    if (this.dirt <= 0) return;
    this.dirt = Math.max(0, this.dirt - dt / 2.4);
    this.scrubSfx -= dt;
    if (this.scrubSfx <= 0) { this.scrubSfx = 0.42; audio.play('S_Scrub', this.loc[0], this.loc[1], this.loc[2], 0.7, rand(0.9, 1.15), 1200); }
    this.wobble = 1;
    this.sudsAmt = Math.min(1, this.sudsAmt + dt * 4);
    if (this.dirt <= 0) {
      this.sparkle = 0;
      this.G.carry.markGone(this.G, this);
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
