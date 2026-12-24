// The people: a JS port of the game's character pipeline.
//  - .nsw = Art/rig/<Name>.nsm repacked by Tools/export_web.py (same data as UNSSkin::Load reads, incl. the EXT2 block)
//  - Skel   = Tools/people/skel.py / NS::StyleLocal: the mannequin skeleton with a body's cartoon proportions
//  - Loco   = FNSLocoProxy: idle / walk / jog blended by speed, phase-synced, root pinned, limbs spread, head turned
//  - Person = ANSSupervisor: waypoints, following, scripted walks, googly eyes, speech, the claw
// Skinning runs on the GPU (three SkinnedMesh); each bone gets posed * inverse(bind) computed here.
import { THREE, CM, D2R, clamp, lerp, finterp, angInterp, normAngle, yawOf, rand, randInt, setUE, v3, vcMat, flatMat,
  AO_FLOOR, PEOPLE_MATS, getBuf, getJSON, audio } from './core.js';
import { textCard } from './level.js';

// ------------------------------------------------------------------------------------------------ quaternion maths (x, y, z, w), UE convention
function qmul(a, b, o = [0, 0, 0, 1]) {
  const ax = a[0], ay = a[1], az = a[2], aw = a[3], bx = b[0], by = b[1], bz = b[2], bw = b[3];
  o[0] = aw * bx + ax * bw + ay * bz - az * by;
  o[1] = aw * by - ax * bz + ay * bw + az * bx;
  o[2] = aw * bz + ax * by - ay * bx + az * bw;
  o[3] = aw * bw - ax * bx - ay * by - az * bz;
  return o;
}
const qinv = (q) => [-q[0], -q[1], -q[2], q[3]];
function qrot(q, v, o = [0, 0, 0]) {
  const ux = q[0], uy = q[1], uz = q[2], w = q[3];
  const tx = 2 * (uy * v[2] - uz * v[1]), ty = 2 * (uz * v[0] - ux * v[2]), tz = 2 * (ux * v[1] - uy * v[0]);
  const x = v[0] + w * tx + (uy * tz - uz * ty), y = v[1] + w * ty + (uz * tx - ux * tz), z = v[2] + w * tz + (ux * ty - uy * tx);
  o[0] = x; o[1] = y; o[2] = z;
  return o;
}
function qaxis(axis, deg) {
  const a = deg * D2R * 0.5, s = Math.sin(a);
  return [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(a)];
}
function qnorm(q) { const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1; q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; return q; }

// ------------------------------------------------------------------------------------------------ the shared rig
export const rig = { names: [], index: {}, parent: [], refLoc: [], refQuat: [], clips: {} };

export async function loadRig() {
  const [sk, idle, walk, jog] = await Promise.all(['manny_skeleton', 'anim_idle', 'anim_walk', 'anim_jog'].map((n) => getJSON('assets/rig/' + n + '.json')));
  sk.bones.forEach((b, i) => { rig.names.push(b.name); rig.index[b.name] = i; rig.parent.push(b.parent); rig.refLoc.push(b.loc); rig.refQuat.push(b.quat); });
  for (const c of [idle, walk, jog]) rig.clips[c.name] = { length: c.length, n: c.frames.length, q: c.frames.map((f) => f.q), pelvis: c.frames.map((f) => f.pelvis) };
}

function fk(loc, quat, pos, rot) {
  const n = rig.names.length;
  for (let k = 0; k < n; k++) {
    const p = rig.parent[k];
    if (p < 0) { pos[k] = [loc[k][0], loc[k][1], loc[k][2]]; rot[k] = quat[k].slice(); }
    else {
      rot[k] = qmul(rot[p], quat[k], rot[k] || [0, 0, 0, 1]);
      const r = qrot(rot[p], loc[k], pos[k] || [0, 0, 0]);
      r[0] += pos[p][0]; r[1] += pos[p][1]; r[2] += pos[p][2];
      pos[k] = r;
    }
  }
}

function factor(n, s) {
  if (n.startsWith('ik_') || n === 'root') return 1;
  if (n.startsWith('spine_0')) return n.includes('latissimus') ? 1 : s.spine;
  if (n === 'neck_01' || n === 'neck_02' || n === 'head') return s.neck;
  if (n === 'upperarm_l' || n === 'upperarm_r') return s.shoulder;
  if (n.startsWith('upperarm_') || n.startsWith('lowerarm_') || n.startsWith('hand_')) return s.arm;
  if (n.includes('metacarpal') || /^(index|middle|ring|pinky|thumb)_/.test(n)) return s.hand;
  if (n === 'thigh_l' || n === 'thigh_r') return s.hip;
  if (n.startsWith('thigh_') || n.startsWith('calf_') || n.startsWith('foot_')) return s.leg;
  if (n.startsWith('ball_')) return s.foot;
  return 1;
}

const _skels = new Map();
/** The mannequin skeleton with a body shape's proportions, bound with the arms raised (NS::StyleLocal + UNSSkin::Load). */
function skelFor(shape, bindArmRaise) {
  const key = JSON.stringify(shape) + bindArmRaise;
  if (_skels.has(key)) return _skels.get(key);
  const I = rig.index, n = rig.names.length;
  const pos = [], rot = [];
  fk(rig.refLoc, rig.refQuat, pos, rot);
  const pz = pos[I.pelvis][2], tz = pos[I.thigh_l][2], fz = pos[I.foot_l][2];
  const tz2 = fz + shape.leg * (tz - fz);
  const pz2 = tz2 + (pz - tz) * shape.hip;
  const pelvisF = pz > 1 ? pz2 / pz : 1;
  const loc = rig.refLoc.map((l, k) => { const f = k === I.pelvis ? pelvisF : factor(rig.names[k], shape); return [l[0] * f, l[1] * f, l[2] * f]; });
  const bindQuat = rig.refQuat.map((q) => q.slice());
  if (bindArmRaise) {
    const p0 = [], r0 = [];
    fk(loc, rig.refQuat, p0, r0);
    for (const [sd, sign] of [['l', -1], ['r', 1]]) {
      const k = I['upperarm_' + sd], pr = r0[rig.parent[k]];
      bindQuat[k] = qnorm(qmul(qmul(qmul(qinv(pr), qaxis([0, 1, 0], sign * bindArmRaise)), pr), rig.refQuat[k]));
    }
  }
  const bindPos = [], bindRot = [];
  fk(loc, bindQuat, bindPos, bindRot);
  const sk = { shape, loc, pelvisF, bindPos, bindRot, n };
  _skels.set(key, sk);
  return sk;
}

// ------------------------------------------------------------------------------------------------ bodies (.nsw)
const bodies = new Map();
const srgb2lin = new Float32Array(256);
for (let i = 0; i < 256; i++) { const c = i / 255; srgb2lin[i] = c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }

function parseBody(buf, name) {
  const dv = new DataView(buf);
  if (String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3)) !== 'NSW1') throw new Error('bad person file ' + name);
  const hl = dv.getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, hl)));
  let off = 8 + hl;
  let NV = 0, NI = 0;
  for (const s of head.sections) { NV += s.nv; NI += s.ni; }
  const pos = new Float32Array(NV * 3), nrm = new Float32Array(NV * 3), col = new Float32Array(NV * 3);
  const sidx = new Uint16Array(NV * 4), sw = new Uint8Array(NV * 4);
  const index = new Uint32Array(NI);
  const g = new THREE.BufferGeometry();
  const mats = [];
  let vo = 0, io = 0, vote = 0;
  for (const s of head.sections) {
    const P = new Float32Array(buf.slice(off, off + s.nv * 12)); off += s.nv * 12;
    const N = new Int8Array(buf, off, s.nv * 4); off += s.nv * 4;
    const C = new Uint8Array(buf, off, s.nv * 4); off += s.nv * 4;
    const B = new Uint8Array(buf, off, s.nv * 4); off += s.nv * 4;
    const W = new Uint8Array(buf, off, s.nv * 4); off += s.nv * 4;
    const ib = s.idx16 ? 2 : 4;
    const Ix = s.idx16 ? new Uint16Array(buf.slice(off, off + s.ni * 2)) : new Uint32Array(buf.slice(off, off + s.ni * 4));
    off += s.ni * ib; off += (4 - (off % 4)) % 4;
    const kind = PEOPLE_MATS[clamp(s.mat, 0, 5)];
    const floor = AO_FLOOR[kind];
    for (let i = 0; i < s.nv; i++) {
      const o = (vo + i) * 3;
      pos[o] = P[i * 3] * CM; pos[o + 1] = P[i * 3 + 2] * CM; pos[o + 2] = P[i * 3 + 1] * CM;
      nrm[o] = N[i * 4] / 127; nrm[o + 1] = N[i * 4 + 2] / 127; nrm[o + 2] = N[i * 4 + 1] / 127;
      const ao = floor + (1 - floor) * (C[i * 4 + 3] / 255);
      col[o] = srgb2lin[C[i * 4]] * ao; col[o + 1] = srgb2lin[C[i * 4 + 1]] * ao; col[o + 2] = srgb2lin[C[i * 4 + 2]] * ao;
    }
    sidx.set(B, vo * 4); sw.set(W, vo * 4);
    for (let i = 0; i < s.ni; i++) index[io + i] = Ix[i] + vo;
    for (let t = 0; t < Math.min(s.ni / 3, 60); t++) {
      const a = index[io + t * 3] * 3, b = index[io + t * 3 + 1] * 3, c = index[io + t * 3 + 2] * 3;
      const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
      const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
      vote += Math.sign((uy * vz - uz * vy) * nrm[a] + (uz * vx - ux * vz) * nrm[a + 1] + (ux * vy - uy * vx) * nrm[a + 2]);
    }
    g.addGroup(io, s.ni, mats.length);
    mats.push(vcMat(kind));
    vo += s.nv; io += s.ni;
  }
  if (vote < 0) for (let i = 0; i < NI; i += 3) { const t = index[i + 1]; index[i + 1] = index[i + 2]; index[i + 2] = t; }
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.setAttribute('skinIndex', new THREE.BufferAttribute(sidx, 4));
  g.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4, true));
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.8, 0), 1.6);
  g.boundingBox = new THREE.Box3(new THREE.Vector3(-1.2, -0.2, -1.2), new THREE.Vector3(1.2, 2.2, 1.2));
  const ext = head.ext || { shape: { leg: 0.62, spine: 0.82, neck: 0.45, arm: 1, hand: 1.35, hip: 0.9, shoulder: 0.85, foot: 1 }, scale: 1, armSpread: 0, height: 150, bindArmRaise: 0, legSpread: 0, eyes: [] };
  return { name, geometry: g, materials: mats, bones: head.bones, ext, skel: skelFor(ext.shape, ext.bindArmRaise), tris: NI / 3 };
}

export async function loadBody(name) {
  if (bodies.has(name)) return bodies.get(name);
  const p = getBuf('assets/rig/' + name + '.nsw').then((b) => parseBody(b, name));
  bodies.set(name, p);
  return p;
}

/** A skinned mesh of a body: bones hold posed * inverse(bind), so the bind matrices are identity. */
function makeSkin(body) {
  const bones = body.bones.map((n) => { const b = new THREE.Bone(); b.name = n; return b; });
  const mesh = new THREE.SkinnedMesh(body.geometry, body.materials);
  for (const b of bones) mesh.add(b);
  mesh.bind(new THREE.Skeleton(bones, bones.map(() => new THREE.Matrix4())), new THREE.Matrix4());
  mesh.castShadow = true; mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  mesh.userData.map = body.bones.map((n) => rig.index[n]);
  mesh.userData.bones = bones;
  return mesh;
}

// ------------------------------------------------------------------------------------------------ locomotion
const WALK_NATIVE = 295, JOG_NATIVE = 590;
const _qa = [0, 0, 0, 1], _qb = [0, 0, 0, 1];

function sampleClip(clip, phase01, outQ, outPelvis) {
  const f = (((phase01 % 1) + 1) % 1) * clip.n;
  const i0 = Math.floor(f) % clip.n, i1 = (i0 + 1) % clip.n, t = f - Math.floor(f);
  const A = clip.q[i0], B = clip.q[i1];
  for (let k = 0; k < A.length; k++) {
    const a = A[k], b = B[k];
    const s = (a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]) < 0 ? -1 : 1;
    const q = outQ[k] || (outQ[k] = [0, 0, 0, 1]);
    q[0] = a[0] + (b[0] * s - a[0]) * t; q[1] = a[1] + (b[1] * s - a[1]) * t; q[2] = a[2] + (b[2] * s - a[2]) * t; q[3] = a[3] + (b[3] * s - a[3]) * t;
  }
  const pa = clip.pelvis[i0], pb = clip.pelvis[i1];
  outPelvis[0] = lerp(pa[0], pb[0], t); outPelvis[1] = lerp(pa[1], pb[1], t); outPelvis[2] = lerp(pa[2], pb[2], t);
}
/** out = out * w + other * (1 - w), per bone. */
function blendInto(outQ, outP, oQ, oP, w) {
  for (let k = 0; k < outQ.length; k++) {
    const a = outQ[k], b = oQ[k];
    const s = (a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]) < 0 ? -1 : 1;
    a[0] = a[0] * w + b[0] * s * (1 - w); a[1] = a[1] * w + b[1] * s * (1 - w); a[2] = a[2] * w + b[2] * s * (1 - w); a[3] = a[3] * w + b[3] * s * (1 - w);
  }
  outP[0] = outP[0] * w + oP[0] * (1 - w); outP[1] = outP[1] * w + oP[1] * (1 - w); outP[2] = outP[2] * w + oP[2] * (1 - w);
}

class Loco {
  constructor(skel, armSpread, legSpread) {
    this.skel = skel; this.armSpread = armSpread; this.legSpread = legSpread;
    this.speed = 0; this.lookYaw = 0; this.lookPitch = 0;
    this.idleRate = rand(0.9, 1.1); this.idleT = rand(0, 7); this.phase = Math.random();
    this.q = []; this.qm = []; this.qj = [];
    this.pel = [0, 0, 0]; this.pm = [0, 0, 0]; this.pj = [0, 0, 0];
    this.pos = []; this.rot = [];
    this.loc = skel.loc.map((l) => l.slice());
  }

  update(dt) {
    const sk = this.skel, C = rig.clips, I = rig.index;
    const wIdle = 1 - clamp(this.speed / 50, 0, 1), wJog = clamp((this.speed - 230) / 150, 0, 1);
    this.idleT += dt * this.idleRate;
    const native = lerp(WALK_NATIVE, JOG_NATIVE, wJog) * sk.shape.leg;
    const rate = Math.max(0.45, this.speed / native);
    const len = lerp(C.walk.length, C.jog.length, wJog);
    this.phase = (this.phase + dt * rate / len) % 1;

    sampleClip(C.idle, this.idleT / C.idle.length, this.q, this.pel);
    if (wIdle < 1) {
      sampleClip(C.walk, this.phase, this.qm, this.pm);
      if (wJog > 0) { sampleClip(C.jog, this.phase, this.qj, this.pj); blendInto(this.qm, this.pm, this.qj, this.pj, 1 - wJog); }
      blendInto(this.q, this.pel, this.qm, this.pm, wIdle);
    }
    const q = this.q;
    for (let k = 0; k < q.length; k++) qnorm(q[k]);
    // cartoon proportions: animation rotations, stylized bone lengths; the root is pinned
    const loc = this.loc;
    loc[I.pelvis][0] = this.pel[0] * sk.pelvisF; loc[I.pelvis][1] = this.pel[1] * sk.pelvisF; loc[I.pelvis][2] = this.pel[2] * sk.pelvisF;
    loc[0][0] = loc[0][1] = loc[0][2] = 0;
    // limbs held a little out from the body: a turn about the body's forward axis, applied in component space
    const legNow = this.legSpread * (1 - wIdle);
    const spread = (k, deg) => {
      if (!deg) return;
      let pr = [0, 0, 0, 1];
      const chain = [];
      for (let p = rig.parent[k]; p >= 0; p = rig.parent[p]) chain.push(p);
      for (let c = chain.length - 1; c >= 0; c--) pr = qmul(pr, q[chain[c]], [0, 0, 0, 1]);
      q[k] = qnorm(qmul(qmul(qmul(qinv(pr), qaxis([0, 1, 0], deg)), pr), q[k]));
    };
    for (const [sd, out] of [['l', -1], ['r', 1]]) {
      spread(I['upperarm_' + sd], out * this.armSpread);
      spread(I['thigh_' + sd], out * legNow);
      spread(I['foot_' + sd], -out * legNow);
    }
    // head turn (the head and neck bones run along local X, so a turn is a roll about X)
    const turn = (k, yaw, pitch) => { q[k] = qmul(qmul(q[k], qaxis([1, 0, 0], yaw), _qa), qaxis([0, 0, 1], pitch), [0, 0, 0, 1]); };
    turn(I.neck_02, this.lookYaw * 0.4, this.lookPitch * 0.4);
    turn(I.head, this.lookYaw * 0.6, this.lookPitch * 0.6);
    fk(loc, q, this.pos, this.rot);
  }

  /** Write posed * inverse(bind) into a skin's bones. */
  apply(skin) {
    const sk = this.skel, map = skin.userData.map, bones = skin.userData.bones;
    for (let i = 0; i < map.length; i++) {
      const k = map[i];
      if (k === undefined) continue;
      const r = qmul(this.rot[k], qinv(sk.bindRot[k]), _qb);
      const t = qrot(r, sk.bindPos[k]);
      const b = bones[i];
      // a UE rotation seen through the y/z swap: the vector part swaps and flips sign
      b.quaternion.set(-r[0], -r[2], -r[1], r[3]);
      b.position.set((this.pos[k][0] - t[0]) * CM, (this.pos[k][2] - t[2]) * CM, (this.pos[k][1] - t[1]) * CM);
    }
  }
}

// ------------------------------------------------------------------------------------------------ a person on the floor
const EYE_WHITE = new THREE.MeshPhongMaterial({ color: new THREE.Color(0.97, 0.97, 0.95), specular: 0x555555, shininess: 60, emissive: new THREE.Color(0.2, 0.2, 0.2) });
const EYE_PUPIL = new THREE.MeshPhongMaterial({ color: new THREE.Color(0.012, 0.012, 0.016), specular: 0x888888, shininess: 90 });
const EYE_GEO = new THREE.SphereGeometry(1, 20, 14);
const LID_GEO = new THREE.SphereGeometry(1, 20, 8, 0, Math.PI * 2, 0, Math.PI / 2).rotateZ(-Math.PI / 2);   // dome over +X
const _bx = new THREE.Vector3(), _by = new THREE.Vector3(), _bz = new THREE.Vector3();

export class Person {
  constructor(G, def) {
    this.G = G;
    const p = def.props || {};
    this.label = def.label;
    this.bodyName = p.body || 'Plimpton';
    this.alienName = p.alien === undefined ? 'Plimpton_Alien' : p.alien;
    this.boss = p.boss === undefined ? true : p.boss;
    this.human = !!p.human; this.gus = !!p.gus;
    this.walkSpeed = p.walk_speed || 175;
    this.pauseMin = p.pause_min === undefined ? 2 : p.pause_min; this.pauseMax = p.pause_max === undefined ? 4 : p.pause_max;
    this.pauseFaceDir = p.pause_face_dir || null;
    this.displayName = p.display_name || 'Mr. Plimpton';
    this.followOffset = p.follow_offset || null;
    this.followLabel = p.follow_leader || null;
    this.leader = null;
    this.pauseLookAt = p.pause_look_at && (p.pause_look_at[0] || p.pause_look_at[1]) ? p.pause_look_at : null;
    this.investigateAt = null; this.watch = null;
    this.waypoints = (p.waypoints || [def.loc]).map((w) => w.slice());
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.scripted = false; this.grabbed = false; this.falling = false; this.investigating = false; this.dead = false;
    this.scriptPath = []; this.scriptIdx = 0; this.scriptSpeed = 160; this.holdT = 0; this.holdLook = [0, 0, 0];
    this.fallVel = [0, 0, 0]; this.fallInto = null;
    this.next = 0; this.T = rand(0, 10); this.pause = rand(0.5, 2); this.alert = 0; this.barkT = 0; this.speed = 0;
    this.look = 0; this.lookP = 0; this.lookAround = 0; this.lookAroundT = 0;
    this.blinkT = 0; this.nextBlink = rand(1.5, 5); this.saccadeT = 0; this.saccade = [0, 0, 0];
    this.frozen = false; this.treadmill = -1;
    // guarding (stealth jobs, G.mission): only cares about you inside a restricted zone (see tickGuard)
    this.guard = !!p.guard;
    this.sightRange = p.sight_range === undefined ? 1300 : p.sight_range;
    this.sightAngle = p.sight_angle === undefined ? 48 : p.sight_angle;      // half the width of their view, degrees
    this.torch = !!p.torch;                                                     // carries a flashlight
    this.bodyScale = p.body_scale === undefined ? 1 : p.body_scale;
    this.suspicion = 0;                                                         // 0 calm .. 1 caught you
    this.wary = 0;                                                              // 0 calm, 1 looking, 2 coming to look
    this.lastSeen = [0, 0, 0]; this.sinceSeen = 99; this.pathT = 0;
    this.torchLight = null;
    this.root = new THREE.Group();
    this.root.name = 'person_' + this.label;
    this.driver = new THREE.Group();
    this.root.add(this.driver);
    G.scene.add(this.root);
    this.eyes = [];
    if (this.guard && this.torch) this.makeTorch();
    this.ready = this.build();
  }

  async build() {
    const body = await loadBody(this.bodyName);
    this.body = body;
    this.scale = body.ext.scale * this.bodyScale;       // the level's BodyScale times the scale the blueprint asks for
    setUE(this.driver, 0, 0, 0, 0, -90, 0, this.scale);      // the mannequin faces +Y
    this.loco = new Loco(body.skel, body.ext.armSpread, body.ext.legSpread);
    this.skin = makeSkin(body);
    this.driver.add(this.skin);
    this.buildEyes();
    // speech over the head
    this.barkCard = textCard('', { w: 1024, h: 96, px: 64, stroke: 'rgba(20,20,28,0.9)', color: '#ffffff' });
    this.bark = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.barkCard.tex, transparent: true, depthWrite: false, fog: false }));
    this.bark.position.set(0, (this.headTop() + 26) * CM, 0);
    this.bark.visible = false;
    this.bark.renderOrder = 10;
    this.root.add(this.bark);
    this.loco.update(0);
    this.loco.apply(this.skin);
    this.sync();
    if (!this.human && this.alienName) {
      // the true form: only the Polaroid sees it. Loaded in the background.
      loadBody(this.alienName).then((ab) => {
        this.alienSkin = makeSkin(ab);
        this.alienSkin.visible = false;
        this.driver.add(this.alienSkin);
      }).catch((e) => console.error('true form failed', this.alienName, e));
    }
  }

  headTop() { return (this.body ? this.body.ext.height : 150) * (this.scale || 1); }

  buildEyes() {
    const sk = this.body.skel, hk = rig.index.head;
    const hb = sk.bindRot[hk], hp = sk.bindPos[hk], hi = qinv(hb);
    this.eyeUpLocal = qrot(hi, [0, 0, 1]);
    for (const e of this.body.ext.eyes) {
      const pivot = new THREE.Group();
      pivot.matrixAutoUpdate = false;
      const white = new THREE.Mesh(EYE_GEO, EYE_WHITE);
      white.scale.setScalar(e.r * CM);
      const pupil = new THREE.Mesh(EYE_GEO, EYE_PUPIL);
      pupil.position.set(e.r * 0.9 * CM, 0, 0);
      pupil.scale.set(e.pupil * 0.5 * CM, e.pupil * CM, e.pupil * CM);
      pivot.add(white, pupil);
      this.driver.add(pivot);
      let hinge = null, lid = null;
      if (e.lid >= 0) {
        hinge = new THREE.Group();
        hinge.matrixAutoUpdate = false;
        lid = new THREE.Mesh(LID_GEO, new THREE.MeshLambertMaterial({ color: new THREE.Color(e.lidCol[0], e.lidCol[1], e.lidCol[2]), side: THREE.DoubleSide }));
        lid.scale.setScalar(e.r * 1.075 * CM);
        hinge.add(lid);
        this.driver.add(hinge);
      }
      this.eyes.push({
        e, pivot, hinge, lid,
        loc: qrot(hi, [e.pos[0] - hp[0], e.pos[1] - hp[1], e.pos[2] - hp[2]]),
        fwd: qrot(hi, e.dir), now: null, wonk: rand(-5, 5),
      });
    }
  }

  setBasis(obj, p, x, up) {
    // orthonormal frame from forward x and an up hint (UE vectors in mesh space) -> a three matrix
    const d = x[0] * up[0] + x[1] * up[1] + x[2] * up[2];
    let zx = up[0] - x[0] * d, zy = up[1] - x[1] * d, zz = up[2] - x[2] * d;
    const zl = Math.hypot(zx, zy, zz) || 1; zx /= zl; zy /= zl; zz /= zl;
    const yx = zy * x[2] - zz * x[1], yy = zz * x[0] - zx * x[2], yz = zx * x[1] - zy * x[0];
    _bx.set(x[0], x[2], x[1]); _by.set(zx, zz, zy); _bz.set(yx, yz, yy);
    obj.matrix.makeBasis(_bx, _by, _bz);
    obj.matrix.setPosition(p[0] * CM, p[2] * CM, p[1] * CM);
  }

  /** World (UE) point -> the driver's mesh space. */
  toMesh(w) {
    const dx = w[0] - this.loc[0], dy = w[1] - this.loc[1], dz = w[2] - this.loc[2];
    const c = Math.cos(-this.yaw * D2R), s = Math.sin(-this.yaw * D2R);
    const ax = dx * c - dy * s, ay = dx * s + dy * c;
    return [-ay / this.scale, ax / this.scale, dz / this.scale];
  }

  updateEyes(dt) {
    if (!this.eyes.length) return;
    const cam = this.G.player.eye;
    const f = [Math.cos(this.yaw * D2R), Math.sin(this.yaw * D2R)];
    let target = [this.loc[0] + f[0] * 600, this.loc[1] + f[1] * 600, this.loc[2] + 140];
    if (this.alert > 0) target = cam.slice();
    else if (this.holdT > 0) target = this.holdLook.slice();
    else {
      const tx = cam[0] - this.loc[0], ty = cam[1] - this.loc[1], d = Math.hypot(tx, ty);
      if (d < 750 && (tx * f[0] + ty * f[1]) / (d || 1) > 0.1) target = cam.slice();
    }
    this.saccadeT -= dt;
    if (this.saccadeT <= 0) { this.saccadeT = rand(0.6, 2.4); const r = rand(5, 30); this.saccade = [rand(-1, 1) * r, rand(-1, 1) * r, rand(-1, 1) * r]; }
    target[0] += this.saccade[0]; target[1] += this.saccade[1]; target[2] += this.saccade[2];
    const tm = this.toMesh(target);
    const hk = rig.index.head, hr = this.loco.rot[hk], hp = this.loco.pos[hk];
    const up = qrot(hr, this.eyeUpLocal);
    this.nextBlink -= dt;
    if (this.nextBlink <= 0) { this.blinkT = 0.16; this.nextBlink = rand(1.8, 5.5) * (Math.random() < 0.15 ? 0.15 : 1); }
    this.blinkT = Math.max(0, this.blinkT - dt);
    const open = this.blinkT > 0 ? Math.abs(this.blinkT / 0.08 - 1) : 1;
    const maxA = 34 * D2R;
    for (const E of this.eyes) {
      const p = qrot(hr, E.loc); p[0] += hp[0]; p[1] += hp[1]; p[2] += hp[2];
      const rest = qrot(hr, E.fwd);
      let d = [tm[0] - p[0], tm[1] - p[1], tm[2] - p[2]];
      const dl = Math.hypot(d[0], d[1], d[2]) || 1; d[0] /= dl; d[1] /= dl; d[2] /= dl;
      const ang = Math.acos(clamp(d[0] * rest[0] + d[1] * rest[1] + d[2] * rest[2], -1, 1));
      if (ang > maxA) {
        // slide back toward the rest direction: an eyeball only turns so far
        const k = Math.sin(maxA) / Math.sin(ang), k0 = Math.cos(maxA) - Math.cos(ang) * k;
        d = [rest[0] * k0 + d[0] * k, rest[1] * k0 + d[1] * k, rest[2] * k0 + d[2] * k];
      }
      d = qrot(qaxis(up, E.wonk), d);
      // the gaze is kept relative to the head so it does not lag when the head moves
      const local = qrot(qinv(hr), d);
      if (!E.now) E.now = local;
      const a = Math.min(1, dt * 14);
      E.now[0] += (local[0] - E.now[0]) * a; E.now[1] += (local[1] - E.now[1]) * a; E.now[2] += (local[2] - E.now[2]) * a;
      const nl = Math.hypot(E.now[0], E.now[1], E.now[2]) || 1; E.now[0] /= nl; E.now[1] /= nl; E.now[2] /= nl;
      this.setBasis(E.pivot, p, qrot(hr, E.now), up);
      if (E.hinge) {
        this.setBasis(E.hinge, p, rest, up);
        E.lid.rotation.z = E.e.lid * 150 * open * D2R;       // swung right back it hides behind the brow
      } else E.pivot.scale.set(1, Math.max(0.08, open), 1);
    }
  }

  say(line, secs = 3.5) {
    if (!this.bark) return;
    this.barkCard.draw(line);
    this.bark.visible = true;
    this.barkT = secs;
    // someone close by already talking: stack this line above theirs rather than over it
    const busy = this.G.people.some((o) => o !== this && o.barkT > 0 && o.bark && o.bark.visible && Math.hypot(o.loc[0] - this.loc[0], o.loc[1] - this.loc[1]) < 260);
    this.bark.position.y = (this.headTop() + 26 + (busy ? 34 : 0)) * CM;
    // near enough to hear: a subtitle too, unless something you're overhearing has the subtitle
    const J = this.G.player, Q = this.G.quests;
    if (Q && J && Q.subT <= 0 && this.displayName && Math.hypot(J.loc[0] - this.loc[0], J.loc[1] - this.loc[1]) < 1500) Q.subtitle(this.displayName, line, secs);
  }

  onPhotographed(by) {
    if (this.grabbed || this.falling) return;
    // snapped from somewhere they can't see (a vent, a locker): they only see the flash
    if (by && by.isHiddenFromGuards && by.isHiddenFromGuards()) { this.say('...hm? Lightning?', 2.5); return; }
    this.watch = by || null;
    this.alert = 3.5;
    const B = ['No photos on the floor, custodian!', 'Hm? Is that a camera?', 'Delete that. Now.'];
    const C = ["Hey! What's the flash for?", '...did you just take my picture?', 'Back to work, mop boy.'];
    this.say((this.boss ? B : C)[randInt(0, 2)]);
  }

  /** Show the true form (the Polaroid's view) or the disguise. */
  setReveal(on) {
    if (this.human || !this.alienSkin || !this.skin) return;
    this.skin.visible = !on;
    for (const E of this.eyes) { E.pivot.visible = !on; if (E.hinge) E.hinge.visible = !on; }
    this.alienSkin.visible = on;
    if (on) { this.loco.apply(this.alienSkin); this.alienSkin.updateMatrixWorld(true); }
  }

  /** Wander over to look at something odd (a Tape Light). False if busy. */
  investigate(P) {
    if (this.scripted || this.investigating || this.holdT > 0 || this.isGrabbed() || this.leader || this.gus || this.alert > 0 || this.dead) return false;
    const dx = this.loc[0] - P[0], dy = this.loc[1] - P[1], d = Math.hypot(dx, dy) || 1;
    this.scriptGo([[P[0] + dx / d * 140, P[1] + dy / d * 140, this.loc[2]]], this.walkSpeed * 1.1);
    this.investigating = true;
    this.investigateAt = P.slice();
    this.say(['Hm? Who left a light on?', "What's this doing here?", '...hello?'][randInt(0, 2)], 2.5);
    return true;
  }
  scriptStop() { this.scripted = false; this.scriptPath = []; }

  /** Walk these points in order. direct: straight at them, through anything (Gus hopping into the stall). */
  scriptGo(path, speed, direct = false) { this.scriptPath = path; this.scriptIdx = 0; this.scriptSpeed = speed; this.scripted = path.length > 0; this.pause = 0; this.scriptDirect = direct; this.navKey = null; }

  /** Where to head for now on the way to tgt: tgt itself when the way's clear, else the next corner of a route
   *  round whatever's in between (G.nav, nav.js). */
  navStep(tgt) {
    const N = this.G.nav;
    if (!N || (this.scripted && this.scriptDirect)) return tgt;
    const key = Math.round(tgt[0] / 10) + ',' + Math.round(tgt[1] / 10);
    // a new target, or every few seconds in case something moved: plan again (straight if nothing's in the way)
    if (this.navKey !== key || this.T - this.navAt > 3) {
      this.navKey = key; this.navAt = this.T;
      this.navPath = N.clear(this.loc, tgt) ? null : N.path(this.loc, tgt);
    }
    const Pth = this.navPath;
    if (!Pth || !Pth.length) return tgt;
    while (Pth.length > 1 && Math.hypot(Pth[0][0] - this.loc[0], Pth[0][1] - this.loc[1]) < 30) Pth.shift();
    if (Pth.length > 1 && N.clear(this.loc, Pth[1])) Pth.shift();
    return Pth[0];
  }
  scriptDone() { return !this.scripted; }
  hold(secs, at) { this.holdT = secs; this.holdLook = at.slice(); }
  isGrabbed() { return this.grabbed || this.falling; }
  standAt(p, lookAt) {
    this.scripted = false; this.scriptPath = []; this.leader = null;
    this.loc = p.slice(); this.yaw = yawOf(lookAt[0] - p[0], lookAt[1] - p[1]);
    this.hold(9999, lookAt); this.speed = 0;
  }

  clawGrab() {
    this.grabbed = true; this.scripted = false; this.holdT = 0;
    this.say(['WHOA! HEY! PUT ME DOWN!', "I'M NOT A COW! I'M NOT A COW!"][randInt(0, 1)], 6);
    audio.play('S_MooPanic', this.loc[0], this.loc[1], this.loc[2] + 160, 0.6, 1.6, 4000);
  }
  clawDrop(grinder) {
    this.grabbed = false; this.falling = true; this.fallInto = grinder; this.fallVel = [0, 0, 80];
    this.say('noooooo...', 3);
  }

  destroy() {
    this.dead = true;
    this.G.scene.remove(this.root);
    if (this.torchLight) { this.torchLight.intensity = 0; this.torchBeam.visible = false; }   // lights stay: see makeTorch
  }

  sync() {
    this.root.position.set(this.loc[0] * CM, this.loc[2] * CM, this.loc[1] * CM);
    this.root.rotation.y = -this.yaw * D2R;
  }

  tick(dt) {
    if (this.dead || !this.loco || this.frozen) return;
    this.T += dt;
    const G = this.G, P = G.player;
    let wantSpeed = 0, wantYaw = this.yaw;
    const fx = Math.cos(this.yaw * D2R), fy = Math.sin(this.yaw * D2R);
    if (this.treadmill >= 0) {
      this.speed = finterp(this.speed, this.treadmill, dt, 3);
      this.loco.speed = this.speed / Math.max(0.5, this.scale); this.loco.lookYaw = 0; this.loco.lookPitch = 0;
    } else if (this.grabbed || this.falling) {
      // dangling from the claw: legs run on thin air, a slow helpless spin
      if (this.falling) {
        this.fallVel[2] -= 1400 * dt;
        this.loc[2] += this.fallVel[2] * dt;
        if (this.fallInto && this.loc[2] + 60 < this.fallInto.eatZ()) { this.fallInto.eat(this); return; }
        if (this.loc[2] < -500) { this.destroy(); return; }
      }
      this.yaw += 70 * dt;
      this.loco.speed = 560; this.loco.lookYaw = Math.sin(this.T * 6) * 50; this.loco.lookPitch = 20;
    } else {
      const goTo = (tgt, speed, last) => {
        const tx = tgt[0] - this.loc[0], ty = tgt[1] - this.loc[1], d = Math.hypot(tx, ty);
        if (d < 25) return true;
        const tk = Math.round(tgt[0]) + ',' + Math.round(tgt[1]);
        if (tk !== this.goKey) { this.goKey = tk; this.bestD = d; this.stuckT = 0; }
        // steer for the next corner of the way round (or straight at it)
        const st = this.navStep(tgt), sx = st[0] - this.loc[0], sy = st[1] - this.loc[1], sd = Math.hypot(sx, sy) || 1;
        wantYaw = yawOf(sx, sy);
        const facing = (fx * sx + fy * sy) / sd;
        wantSpeed = speed * clamp((facing - 0.2) / 0.6, 0, 1) * (last ? clamp(d / 60, 0.35, 1) : 1);
        // a point up against furniture can't be reached exactly: facing it, walking, and no closer counts as there
        if (facing > 0.6) { if (d < this.bestD - 3) { this.bestD = d; this.stuckT = 0; } else this.stuckT += dt; }
        if (this.stuckT > 1.5 && d < 110) { this.goKey = null; return true; }
        if (this.stuckT > 4) { this.stuckT = 0; this.bestD = d; this.navKey = null; }      // plan the way again
        return false;
      };
      const W = this.watch && this.watch.loc ? this.watch : P;
      if (this.alert > 0) {
        this.alert -= dt;
        wantYaw = yawOf(W.loc[0] - this.loc[0], W.loc[1] - this.loc[1]);
      } else if (this.holdT > 0) {
        this.holdT -= dt;
        wantYaw = yawOf(this.holdLook[0] - this.loc[0], this.holdLook[1] - this.loc[1]);
      } else if (this.investigating && !this.scripted) {
        this.investigating = false;
        this.hold(4.5, this.investigateAt);
        this.say(['Duct tape. Of course.', 'Strange. Very strange.', "I'll report this."][randInt(0, 2)], 3);
      } else if (this.scripted) {
        if (goTo(this.scriptPath[this.scriptIdx], this.scriptSpeed, this.scriptIdx === this.scriptPath.length - 1)) {
          if (++this.scriptIdx >= this.scriptPath.length) this.scripted = false;
        }
      } else if (this.leader && !this.leader.isGrabbed() && !this.leader.dead) {
        const L = this.leader, c = Math.cos(L.yaw * D2R), s = Math.sin(L.yaw * D2R), o = this.followOffset;
        const want = [L.loc[0] + o[0] * c - o[1] * s, L.loc[1] + o[0] * s + o[1] * c];
        const tx = want[0] - this.loc[0], ty = want[1] - this.loc[1], d = Math.hypot(tx, ty);
        if (d > 45) {
          wantYaw = yawOf(tx, ty);
          const facing = (fx * tx + fy * ty) / d;
          wantSpeed = Math.min(this.walkSpeed * 1.15, d * 1.6) * clamp((facing - 0.2) / 0.6, 0, 1);
        } else wantYaw = L.yaw;
      } else if (this.pause > 0) {
        this.pause -= dt;
        if (this.pauseLookAt) wantYaw = yawOf(this.pauseLookAt[0] - this.loc[0], this.pauseLookAt[1] - this.loc[1]);
        else if (this.pauseFaceDir) wantYaw = yawOf(this.pauseFaceDir[0], this.pauseFaceDir[1]);
      } else if (this.waypoints.length > 0) {
        if (goTo(this.waypoints[this.next % this.waypoints.length], this.walkSpeed, true)) {
          this.next = (this.next + 1) % this.waypoints.length;
          this.pause = rand(this.pauseMin, this.pauseMax);
        }
      }
      // personal space: nobody walks through the janitor; they wait (and say so)
      this.excuseT = Math.max(0, (this.excuseT || 0) - dt);
      const Jp = this.G.player;
      if (Jp && wantSpeed > 0 && !(this.scripted && this.scriptDirect)) {
        const dx = Jp.loc[0] - this.loc[0], dy = Jp.loc[1] - this.loc[1], dj = Math.hypot(dx, dy);
        if (dj < 140 && (Math.cos(this.yaw * D2R) * dx + Math.sin(this.yaw * D2R) * dy) / Math.max(dj, 1) > 0.35) {
          this.blockedT = (this.blockedT || 0) + dt;
          if (!(this.scripted && this.blockedT > 2.2)) wantSpeed = 0;     // someone on a job (Gus) squeezes past in the end
          if (this.blockedT > 1.2 && this.excuseT <= 0 && !this.guard) { this.say(this.boss ? 'Out of my way, custodian.' : this.gus ? "'Scuse me, pal." : 'Excuse me.', 2.5); this.excuseT = 8; }
        } else this.blockedT = 0;
      }
      // accelerate like a person, turn like one (faster when standing)
      this.speed = finterp(this.speed, wantSpeed, dt, wantSpeed > this.speed ? 2.5 : 4);
      this.yaw = angInterp(this.yaw, wantYaw, dt, this.speed > 40 ? 2.6 : 4.5);
      this.loc[0] += Math.cos(this.yaw * D2R) * this.speed * dt;
      this.loc[1] += Math.sin(this.yaw * D2R) * this.speed * dt;
      // nobody walks through the machines, the walls or the furniture (Gus's hop into the stall excepted)
      if (this.G.nav && !(this.scripted && this.scriptDirect)) this.G.nav.pushOut(this.loc, 30 * (this.scale || 1));

      // where the head turns: what they are watching, the janitor if close and in front, else a look around
      let wantLook = 0;
      const lookTo = (p) => clamp(-normAngle(yawOf(p[0] - this.loc[0], p[1] - this.loc[1]) - this.yaw), -70, 70);
      if (this.holdT > 0) wantLook = lookTo(this.holdLook);
      else {
        const tx = P.loc[0] - this.loc[0], ty = P.loc[1] - this.loc[1];
        const rel = normAngle(yawOf(tx, ty) - this.yaw);
        if (Math.hypot(tx, ty) < 650 && Math.abs(rel) < 100) wantLook = lookTo(P.loc);
      }
      if (wantLook === 0 && this.speed < 30 && this.alert <= 0 && this.holdT <= 0) {
        this.lookAroundT -= dt;
        if (this.lookAroundT <= 0) { this.lookAround = rand(-45, 45); this.lookAroundT = rand(1.5, 3.5); }
        wantLook = this.lookAround;
      }
      this.look = finterp(this.look, wantLook, dt, 3);
      this.lookP = finterp(this.lookP, this.holdT > 0 ? -8 : 0, dt, 3);
      this.loco.speed = this.speed / Math.max(0.5, this.scale);
      this.loco.lookYaw = this.look;
      this.loco.lookPitch = this.lookP + (this.barkT > 0 ? Math.sin(this.T * 13) * 3 : 0);
    }
    if (this.tickGuard) this.tickGuard(dt);
    this.loco.update(dt);
    this.loco.apply(this.skin);
    this.updateEyes(dt);
    this.sync();
    this.barkT -= dt;
    if (this.barkT <= 0) this.bark.visible = false;
    else {
      const d = Math.hypot(P.eye[0] - this.loc[0], P.eye[1] - this.loc[1], P.eye[2] - this.loc[2]);
      const h = clamp(d / 70, 9, 40) * 1.5 * CM;
      this.bark.scale.set(h * this.barkCard.aspect, h, 1);
    }
  }

  // ============================================================================================ guarding
  // A port of ANSSupervisor's guard parts (NSPlant.cpp: TickGuard, EyePoint, GazeDir, Notice, CalmDown, the torch).
  // The job itself (zones, lockers, ducts, being caught) is G.mission (stealth.js).

  /** The flashlight: a shadowed spot held at the hip, pointing where they look, and a faint beam (Unreal shows it in
   *  its volumetric fog). Made with the person, while the level is built: a light added later recompiles every
   *  material. */
  makeTorch() {
    const L = new THREE.SpotLight(new THREE.Color(1, 0.93, 0.78), 110 * TORCH_K, 1500 * CM, 24 * D2R, 1 - 13 / 24, 2);
    L.castShadow = true;
    L.shadow.mapSize.set(512, 512);
    L.shadow.camera.near = 0.2; L.shadow.camera.far = 15;
    L.shadow.bias = -0.0004; L.shadow.normalBias = 0.02;
    this.G.scene.add(L, L.target);
    this.torchLight = L;
    const beam = new THREE.Mesh(TORCH_BEAM_GEO, TORCH_BEAM_MAT);
    beam.frustumCulled = false; beam.renderOrder = 3; beam.userData.noOutline = true;
    this.G.scene.add(beam);
    this.torchBeam = beam;
    this.placeTorch();
  }

  /** Held at the hip (22, 18, HeadTop * 0.58 in the body's frame), aimed (-13 pitch, yaw - Look * 0.8). */
  placeTorch() {
    if (!this.torchLight) return;
    const c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R), h = this.headTop() * 0.58;
    const x = this.loc[0] + 22 * c - 18 * s, y = this.loc[1] + 22 * s + 18 * c, z = this.loc[2] + h;
    const yaw = this.yaw - this.look * 0.8, p = -13 * D2R, cp = Math.cos(p);
    const f = [Math.cos(yaw * D2R) * cp, Math.sin(yaw * D2R) * cp, Math.sin(p)];
    v3(x, y, z, this.torchLight.position);
    v3(x + f[0] * 500, y + f[1] * 500, z + f[2] * 500, this.torchLight.target.position);
    setUE(this.torchBeam, x, y, z, -13, yaw, 0);
  }

  eyePoint() { return [this.loc[0], this.loc[1], this.loc[2] + this.headTop() * 0.85]; }

  /** The body's facing turned by where the head is looking (+look = their left). */
  gazeDir() { const a = (this.yaw - this.look) * D2R; return [Math.cos(a), Math.sin(a), 0]; }

  /** Something caught their eye at `at` (a camera flash): this much more suspicious, looking there. */
  notice(at, amount) {
    if (!this.guard) return;
    this.suspicion = clamp(this.suspicion + amount, 0, 1);
    this.lastSeen = at.slice();
    this.sinceSeen = 0;
  }

  /** Forget all about it (after they've walked you out). */
  calmDown() {
    this.suspicion = 0;
    this.wary = 0;
    this.sinceSeen = 99;
    this.scriptStop();
    this.holdT = 0;
  }

  /** Called by tick() every frame (people.js runs it for everyone; it only does anything for guards). */
  tickGuard(dt) {
    if (!this.guard || this.isGrabbed()) return;
    if (this.torch) this.placeTorch();
    const G = this.G, M = G.mission;
    if (!M || !M.canBeSeen) return;
    const J = G.player;

    // can they see you? A cone in front of their face, clear line of sight, closer and more central = faster;
    // crouching halves it; right behind them they hear you anyway
    let vis = 0;
    if (J && M.canBeSeen(J)) {
      const eye = this.eyePoint();
      const tgt = [J.loc[0], J.loc[1], J.loc[2] + (J.crouched ? 10 : 45)];
      const tx = tgt[0] - eye[0], ty = tgt[1] - eye[1], tz = tgt[2] - eye[2];
      const D = Math.hypot(tx, ty, tz);
      if (D < this.sightRange) {
        const g = this.gazeDir(), d2 = Math.hypot(tx, ty) || 1;
        const cos = (g[0] * tx + g[1] * ty) / d2;
        const edge = Math.cos(this.sightAngle * D2R);
        const close = d2 < 160;
        if ((cos > edge || close) && (M.lineOfSight ? M.lineOfSight(eye, tgt) : G.lineOfSight(eye, tgt))) {
          const centre = cos > edge ? clamp((cos - edge) / (1 - edge) * 1.6, 0.35, 1) : 0;
          vis = Math.pow(1 - D / this.sightRange, 0.6) * centre * (J.crouched ? 0.5 : 1);
          if (close) vis = Math.max(vis, J.crouched ? 0.25 : 0.6);
        }
      }
    }
    if (vis > 0) {
      this.suspicion += dt * (0.12 + 0.75 * vis);      // ~1.5 s to catch you head-on at 5 m, ~2.3 s at 10 m
      this.lastSeen = J.loc.slice();
      this.sinceSeen = 0;
    } else {
      this.sinceSeen += dt;
      if (this.sinceSeen > 2) this.suspicion -= dt * 0.16;
    }
    this.suspicion = clamp(this.suspicion, 0, 1);

    if (this.suspicion >= 1) { M.caught(this); return; }
    this.pathT -= dt;
    if (this.suspicion > 0.6 && this.wary < 2) {
      this.wary = 2;
      this.say(["Who's there?!", 'Hey! Somebody back there?', 'I see you...'][randInt(0, 2)], 2.5);
      const e = this.eyePoint();
      audio.play('S_Boop', e[0], e[1], e[2], 0.5, 1.4, 2000);
      this.pathT = 0;
    } else if (this.suspicion > 0.22 && this.wary < 1) {
      this.wary = 1;
      this.say(['Hm?', '...?', 'Huh?'][randInt(0, 2)], 2);
      this.hold(2.2, this.lastSeen);
    }
    if (this.wary === 2) {
      // come and look: walk to where they last saw you (stopping short), then stand and stare a while
      if (this.pathT <= 0 && this.sinceSeen < 0.5) {
        this.pathT = 0.6;
        const ax = this.loc[0] - this.lastSeen[0], ay = this.loc[1] - this.lastSeen[1], al = Math.hypot(ax, ay);
        const k = al > 1e-4 ? 90 / al : 0;
        this.holdT = 0;
        this.scriptGo([[this.lastSeen[0] + ax * k, this.lastSeen[1] + ay * k, this.loc[2]]], this.walkSpeed * 1.45);
      } else if (this.scriptDone() && this.holdT <= 0 && this.sinceSeen > 0.5) {
        this.hold(3, [this.lastSeen[0] + rand(-150, 150), this.lastSeen[1] + rand(-150, 150), this.lastSeen[2]]);
      }
    }
    if (this.suspicion < 0.08 && this.wary > 0) {
      if (this.wary === 2) this.say(["...must've been the pipes.", 'Hm. Rats, probably.', 'Nobody. Back to it.'][randInt(0, 2)], 2.5);
      this.wary = 0;
      this.scriptStop();
    }
  }
}

// the flashlight: Unreal's 110 cd spot, scaled like level.js scales the level's spots; its beam is a soft additive cone
const TORCH_K = 0.6, TORCH_LEN = 650;
const TORCH_BEAM_GEO = (() => {
  const r = Math.tan(24 * D2R) * TORCH_LEN * CM, h = TORCH_LEN * CM;
  // apex at the lamp, opening along +X (a UE-style local frame, placed with setUE)
  return new THREE.ConeGeometry(r, h, 28, 1, true).translate(0, -h / 2, 0).rotateZ(Math.PI / 2);
})();
const TORCH_BEAM_MAT = new THREE.ShaderMaterial({
  uniforms: { uColor: { value: new THREE.Color(1, 0.93, 0.78) }, uLen: { value: TORCH_LEN * CM }, uI: { value: 0.07 } },
  vertexShader: `varying float vAx; varying vec3 vN; varying vec3 vV;
    void main() {
      vAx = position.x;
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      vN = normalize(normalMatrix * normal); vV = -mv.xyz;
      gl_Position = projectionMatrix * mv;
    }`,
  fragmentShader: `uniform vec3 uColor; uniform float uLen, uI; varying float vAx; varying vec3 vN; varying vec3 vV;
    void main() {
      float a = clamp(vAx / uLen, 0.0, 1.0);
      float f = abs(dot(normalize(vN), normalize(vV)));
      float k = uI * pow(1.0 - a, 2.0) * smoothstep(0.0, 0.06, a) * f * f;
      gl_FragColor = vec4(uColor * k, 1.0);
    }`,
  transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false,
});
