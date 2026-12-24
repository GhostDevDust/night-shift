// The quest board: a port of ANSQuestBoard (NSQuestBoard.cpp), the quest-mode screen SNSBoard and the cards drawn by
// NoteCard / PrintCard (NSUI.cpp), and OpenBoard / CloseBoard (NSPlayerController.cpp).
// From the room it's a painting in a gold frame over the closet desk. Press E and the canvas revolves on its middle
// and comes round as a cork board; the camera moves in, and whatever you learned out in the plant gets written up
// in front of you and pinned, with red string between linked cards. Esc / E / Tab hangs the painting back.
// All the maths is done in Unreal space (cm, X forward, Y right, Z up) with the C++'s component hierarchy
// (Root > Spin > Pinboard > cards); toThree() turns a world transform into a three.js matrix.
import { THREE, CM, D2R, clamp, lerp, smooth, back, texture, flatMat, hexLin, SHAPES, audio, ueQuat, v3 } from './core.js';
import { ACTORS, HOOKS } from './registry.js';
import { getQuests, CardState } from './quests.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
const lin2s = (c) => Math.round(255 * clamp(c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055, 0, 1));
const s2lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };

// ================================================================================================ Unreal-space maths
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const M4 = () => new THREE.Matrix4();
const TO3 = new THREE.Matrix4().set(CM, 0, 0, 0, 0, 0, CM, 0, 0, CM, 0, 0, 0, 0, 0, 1);       // UE cm -> three m (y <-> z)
const FROM3 = new THREE.Matrix4().set(100, 0, 0, 0, 0, 0, 100, 0, 0, 100, 0, 0, 0, 0, 0, 1);
/** A UE-space transform (acting on cm) as a three.js object matrix (geometry in metres, three axes). */
function toThree(M, out = M4()) { return out.multiplyMatrices(TO3, M).multiply(FROM3); }
/** FRotationMatrix(FRotator(pitch, yaw, roll)): the columns are the rotated X, Y, Z axes. */
function rot(p, y, r) {
  const P = p * D2R, Y = y * D2R, R = r * D2R;
  const SP = Math.sin(P), CP = Math.cos(P), SY = Math.sin(Y), CY = Math.cos(Y), SR = Math.sin(R), CR = Math.cos(R);
  return M4().makeBasis(V(CP * CY, CP * SY, SP), V(SR * SP * CY - CR * SY, SR * SP * SY + CR * CY, -SR * CP),
    V(-(CR * SP * CY + SR * SY), CY * SR - CR * SP * SY, CR * CP));
}
const basis = (X, Y, Z) => M4().makeBasis(X, Y, Z);
/** FRotationMatrix::MakeFromZ: any frame whose Z is this direction. */
function makeFromZ(d) {
  const Z = d.clone().normalize();
  const up = Math.abs(Z.z) < 1 - 1e-4 ? V(0, 0, 1) : V(1, 0, 0);
  const X = up.clone().cross(Z).normalize(), Y = Z.clone().cross(X);
  return basis(X, Y, Z);
}
// a Plane (faces its +Z, U along +X, V along +Y) turned to face +X with the picture upright for someone looking from +X
const FACE_PX = basis(V(0, -1, 0), V(0, 0, -1), V(1, 0, 0));
const FACE_MX = basis(V(0, 1, 0), V(0, 0, -1), V(-1, 0, 0));
/** T * R * S. */
function xf(loc, R = null, s = [1, 1, 1]) {
  const m = M4().makeScale(s[0], s[1], s[2]);
  if (R) m.premultiply(R);
  return m.setPosition(loc[0], loc[1], loc[2]);
}
const pos = (M) => V().setFromMatrixPosition(M);
const axis = (M, i) => V().setFromMatrixColumn(M, i).normalize();
/** Put a three object at a UE-space world transform. */
function place(obj, M) { obj.matrixAutoUpdate = false; toThree(M, obj.matrix); obj.matrixWorldNeedsUpdate = true; }
const easeInOut = (a) => (a < 0.5 ? 0.5 * Math.pow(2 * a, 2) : 1 - 0.5 * Math.pow(2 * (1 - a), 2));   // FMath::InterpEaseInOut(.., 2)
const hfovToV = (h, aspect) => 2 * Math.atan(Math.tan(h * D2R / 2) / aspect) / D2R;
const CAM_FIX = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -Math.PI / 2);
const CONE = new THREE.ConeGeometry(0.5, 1, 18);     // Unreal's basic Cone: 100 tall, 100 across, apex up

// ================================================================================================ the cards (NoteCard / PrintCard)
// Drawn into canvases the size of the Unreal render targets. Slate font size N is N * 4/3 px at scale 1.
const HAND = '"NSHand", "Ink Free", cursive', SANS = '"Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
const HAND_ASC = 994 / 1024, HAND_DESC = 500 / 1024;    // Indie Flower's metrics
let fontReady = false;
const fontWait = (document.fonts && document.fonts.load ? document.fonts.load('40px NSHand') : Promise.resolve()).then(() => { fontReady = true; }).catch(() => { fontReady = true; });
const INK = { red: 'rgb(196, 32, 44)', pencil: 'rgb(70, 70, 78)', black: 'rgb(28, 26, 30)', blue: 'rgb(30, 48, 140)' };
const inkColor = (n) => INK[n] || INK.blue;
const PAPER = { white: [250, 247, 238], pink: [255, 214, 224], blue: [214, 234, 255], yellow: [255, 241, 160] };
const photoImgs = new Map();
function photoImage(url, onload) {
  if (!url) return null;
  let im = photoImgs.get(url);
  if (!im) { im = new Image(); im.onload = () => onload && onload(); im.src = url; photoImgs.set(url, im); }
  return im.complete && im.naturalWidth ? im : null;
}

/** Slate-style word wrap (whole words; a word longer than the line breaks where it must). */
function wrap(c, text, width) {
  const out = [];
  for (const para of text.split('\n')) {
    let line = '';
    for (const word of para.split(/(\s+)/)) {
      if (!word) continue;
      const tryL = line + word;
      if (c.measureText(tryL.trimEnd()).width <= width || !line.trim()) { line = tryL; continue; }
      out.push(line.trimEnd());
      line = /^\s+$/.test(word) ? '' : word;
    }
    out.push(line.trimEnd());
  }
  return out;
}

function roundRect(c, x, y, w, h, r) {
  c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}

/** A rubber stamp in the corner: it went down the grate. */
function stamp(c, W, H, size) {
  const px = size * 4 / 3, col = 'rgba(104, 52, 160, 0.843)';
  c.save();
  c.font = `bold ${px}px ${SANS}`;
  const tw = c.measureText('PASSED DOWN').width, bw = tw + 20 + 6, bh = px * 1.2 + 6 + 6;
  const cx = W - 14 - bw / 2, cy = H - 16 - bh / 2;
  c.translate(cx, cy); c.rotate(-11 * D2R);
  c.strokeStyle = col; c.lineWidth = 3;
  roundRect(c, -bw / 2 + 1.5, -bh / 2 + 1.5, bw - 3, bh - 3, 6); c.stroke();
  c.fillStyle = col; c.textAlign = 'center'; c.textBaseline = 'middle';
  c.fillText('PASSED DOWN', 0, 0);
  c.restore();
}

function drawNote(c, text, paperName, inkName, passed) {
  const W = 384, H = 288, bg = PAPER[paperName] || PAPER.yellow;
  c.clearRect(0, 0, W, H);
  c.fillStyle = `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`; c.fillRect(0, 0, W, H);
  // ruled like a legal pad: blue lines, a red margin, a darker strip where it was torn off the pad
  c.fillStyle = 'rgba(120, 160, 225, 0.588)';
  for (let y = 112; y < 288; y += 42) c.fillRect(0, y, W, 2);
  c.fillStyle = 'rgba(225, 90, 90, 0.667)'; c.fillRect(46, 0, 2, H);
  const k = [0.86, 0.84, 0.8];
  c.fillStyle = `rgb(${lin2s(s2lin(bg[0]) * k[0])}, ${lin2s(s2lin(bg[1]) * k[1])}, ${lin2s(s2lin(bg[2]) * k[2])})`; c.fillRect(0, 0, W, 9);
  // the handwriting
  const px = 34 * 4 / 3;
  c.font = `${px}px ${HAND}`; c.fillStyle = inkColor(inkName); c.textBaseline = 'alphabetic'; c.textAlign = 'left';
  const step = (HAND_ASC + HAND_DESC) * px * 0.82;
  wrap(c, text, W - 56 - 16).forEach((l, i) => c.fillText(l, 56, 64 + HAND_ASC * px + i * step));
  if (passed) stamp(c, W, H, 17);
}

function drawPrint(c, url, caption, inkName, passed, onload) {
  const W = 360, H = 432;
  c.clearRect(0, 0, W, H);
  c.fillStyle = 'rgb(246, 243, 234)'; c.fillRect(0, 0, W, H);
  const im = photoImage(url, onload);
  if (im) c.drawImage(im, 24, 24, 312, 312);
  else { c.fillStyle = 'rgb(43, 43, 53)'; c.fillRect(24, 24, 312, 312); }
  const px = 32 * 4 / 3;
  c.font = `${px}px ${HAND}`; c.textAlign = 'center'; c.textBaseline = 'alphabetic';
  c.fillStyle = inkName === 'blue' ? inkColor('black') : inkColor(inkName);
  c.fillText(caption, W / 2, H - 18 - HAND_DESC * px, W - 24);
  if (passed) stamp(c, W, H, 16);
}

// ================================================================================================ ANSQuestBoard
const boards = [];
const PIN_GEO = new THREE.SphereGeometry(0.5, 14, 10);

class QuestBoard {
  constructor(G, def) {
    this.G = G; this.label = def.label;
    const p = def.props || {};
    this.W = p.width || 128; this.H = p.height || 96;
    this.viewDist = p.view_dist || 180; this.viewFov = p.view_fov || 62;
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.actorM = xf(this.loc, rot(0, this.yaw, 0));
    this.fwd = [Math.cos(this.yaw * D2R), Math.sin(this.yaw * D2R)];
    this.open = false; this.flip = 'None'; this.flipT = 0; this.angle = 0;
    // the canvas slides this far out from the wall to spin clear of it (and back): nothing hides in the wall
    this.pull = 0; this.lastPull = 0; this.pullMax = this.W * 0.5 + 8;
    this.add = 'None'; this.addVis = -1; this.addT = 0; this.scribbleT = 0; this.flyFrom = null;
    this.vis = []; this.strings = [];
    this.selected = -1; this.hovered = -1;
    this.viewHome = V(this.viewDist, 0, 0); this.viewRel = this.viewHome.clone();
    this.cam = null;                  // { toBoard, t, dur } while the camera blends (and while it's at the board)
    this.objs = [];
    this.build();
    // the crosshair finds it: the canvas's middle
    const D = 4.5;
    this.focus = { at: [this.loc[0] + this.fwd[0] * D, this.loc[1] + this.fwd[1] * D, this.loc[2]], r: 50 };
    boards.push(this);
  }

  add3(o) { this.G.scene.add(o); this.objs.push(o); return o; }
  part(geo, mat, shadow = true) { const m = new THREE.Mesh(geo, mat); m.castShadow = shadow; m.receiveShadow = true; return this.add3(m); }

  // ------------------------------------------------------------------------------------------- the frame, the canvas, the lamp
  build() {
    const W = this.W, H = this.H, D = 4.5, B = 10, Dep = 8, A = this.actorM;
    const lam = (c) => new THREE.MeshLambertMaterial({ color: c });
    // (no dark slot behind the canvas any more: it slides out to turn, so the wall just shows inside the frame)
    // the gold frame stays on the wall; the canvas turns inside it
    const gold = flatMat({ color: 'C99A3E' });
    const Z = H * 0.5 + B * 0.5 + 0.6, Y = W * 0.5 + B * 0.5 + 0.6;
    for (const [x, y, z, sx, sy, sz] of [[Dep * 0.5, 0, Z, Dep, W + B * 2 + 1.2, B], [Dep * 0.5, 0, -Z, Dep, W + B * 2 + 1.2, B],
      [Dep * 0.5, Y, 0, Dep, B, H + 1.2], [Dep * 0.5, -Y, 0, Dep, B, H + 1.2]]) {
      place(this.part(SHAPES.Cube, gold), A.clone().multiply(xf([x, y, z], null, [sx / 100, sy / 100, sz / 100])));
    }
    // the canvas: painting on the front, cork on the back (they turn with Spin)
    this.stretcher = this.part(SHAPES.Cube, flatMat({ color: '4A3020' }));
    this.painting = this.part(SHAPES.Plane, new THREE.MeshLambertMaterial({ map: texture('T_PaintingJanitor') }), false);
    this.cork = this.part(SHAPES.Plane, new THREE.MeshLambertMaterial({ map: texture('T_Cork') }), false);
    // a brass picture lamp over the frame
    const brass = flatMat({ color: 'B5862F' });
    place(this.part(SHAPES.Cylinder, brass, false), A.clone().multiply(xf([10, 0, Z + 13], rot(90, 0, 0), [0.022, 0.022, 0.2])));
    place(this.part(SHAPES.Cylinder, brass, false), A.clone().multiply(xf([20, 0, Z + 13], rot(0, 0, 90), [0.055, 0.055, W * 0.42 / 100])));
    const lampAt = [30, 0, Z + 12], lampTo = [D, 0, -H * 0.12];
    const lamp = this.lamp = new THREE.SpotLight(new THREE.Color(1, 0.86, 0.66), 2.4, 3.6, 72 * D2R, 1 - 44 / 72, 2);
    const la = pos(A.clone().multiply(xf(lampAt))), lt = pos(A.clone().multiply(xf(lampTo)));
    v3(la.x, la.y, la.z, lamp.position); v3(lt.x, lt.y, lt.z, lamp.target.position);
    this.add3(lamp); this.add3(lamp.target);
    // the pencil the janitor scribbles with: tip at the origin, the rest of it up +Z
    this.pencilParts = [];
    const pp = (geo, z0, len, r, col, R = null) => {
      const m = this.part(geo, flatMat({ color: col }), false);
      m.visible = false;
      this.pencilParts.push({ m, rel: xf([0, 0, z0 + len * 0.5], R, [r / 50, r / 50, len / 100]) });
    };
    pp(CONE, 0, 2.4, 0.42, 'E8C9A0', rot(180, 0, 0));
    pp(CONE, 0, 0.8, 0.16, '2B2B35', rot(180, 0, 0));
    pp(SHAPES.Cylinder, 2.4, 11.5, 0.42, 'F5C542');
    pp(SHAPES.Cylinder, 13.9, 1.1, 0.44, 'C8CCD4');
    pp(SHAPES.Cylinder, 15, 1.5, 0.42, 'F28BA8');
    this.layoutSpin();
  }

  spinM() { return this.actorM.clone().multiply(xf([4.5 + this.pull, 0, 0], rot(0, this.angle, 0))); }
  /** Cards go on this: X out of the cork, Y the viewer's left, Z up. */
  pinboardM() { return this.spinM().multiply(xf([-1.35, 0, 0], rot(0, 180, 0))); }
  // (the quest-mode camera backs off with the canvas while it's out, so it stays framed)
  viewM() { return this.actorM.clone().multiply(xf([this.viewRel.x + this.pull, this.viewRel.y, this.viewRel.z], rot(0, 180, 0))); }

  /** The canvas turned to this.angle, and everything pinned on it. */
  layoutSpin() {
    const S = this.spinM(), W = this.W, H = this.H;
    place(this.stretcher, S.clone().multiply(xf([0, 0, 0], null, [2.6 / 100, W / 100, H / 100])));
    place(this.painting, S.clone().multiply(xf([1.35, 0, 0], FACE_PX, [W / 100, H / 100, 1])));
    place(this.cork, S.clone().multiply(xf([-1.35, 0, 0], FACE_MX, [W / 100, H / 100, 1])));
    this.PB = this.pinboardM(); this.PBi = this.PB.clone().invert();
    for (const v of this.vis) { this.placeFace(v); this.placePin(v); }
    for (const s of this.strings) this.layString(s);
    this.lastAngle = this.angle; this.lastPull = this.pull;
  }

  // ------------------------------------------------------------------------------------------- interact
  prompt() {
    const Q = this.G.quests, n = Q ? Q.numPending() : 0;
    return n > 0 ? `Turn the painting around   ·   ${n} new to pin up` : 'Turn the painting around';
  }
  canInteract() { return !this.open && this.flip === 'None'; }
  interact() { openBoard(this.G, this); }

  // ------------------------------------------------------------------------------------------- quest mode
  openUp() {
    if (this.open) return;
    this.open = true;
    this.flip = 'Opening'; this.flipT = 0;
    this.selected = this.hovered = -1;
    this.viewRel.copy(this.viewHome);
    this.blendCamera(true, 0.8);
    audio.play('S_Flip', this.loc[0], this.loc[1], this.loc[2], 0.8, 1, 1500);
    const Q = this.G.quests; if (Q) Q.boardOpen = true;
  }
  close() {
    if (!this.open) return;
    this.skipAhead();
    this.open = false;
    this.selected = this.hovered = -1;
    this.flip = 'Closing'; this.flipT = 0;
    // the camera stays on the board while it spins back; it goes home when the canvas is flat on the wall again
    audio.play('S_Flip', this.loc[0], this.loc[1], this.loc[2], 0.7, 0.9, 1500);
    const Q = this.G.quests; if (Q) Q.boardOpen = false;
  }
  isBusy() { return this.flip !== 'None' || this.add !== 'None'; }
  /** What the janitor is busy doing ('' = free to browse). */
  status() {
    switch (this.add) {
      case 'Raise': case 'Write': return 'Writing it down...';
      case 'Fly': case 'Pin': return 'Pinning it up...';
      case 'String': case 'Rest': return 'Connecting the dots...';
      default: return '';
    }
  }

  // ------------------------------------------------------------------------------------------- the camera (SetViewTargetWithBlend)
  blendCamera(toBoard, dur) {
    this.cam = { toBoard, t: 0, dur };
    this.G.cameraOverride = (camera) => this.poseCamera(camera);
  }
  poseCamera(camera) {
    const P = this.G.player, C = this.cam;
    const vm = this.viewM(), vl = pos(vm);
    const board = { loc: [vl.x, vl.y, vl.z], pitch: 0, yaw: this.yaw + 180, fov: this.viewFov };
    const me = { loc: P.eye.slice(), pitch: P.pitch, yaw: P.yaw, fov: 88 };
    const k = C ? easeInOut(clamp(C.t / C.dur, 0, 1)) : 1;
    const [a, b] = !C || C.toBoard ? [me, board] : [board, me];
    const dyaw = ((b.yaw - a.yaw) % 360 + 540) % 360 - 180;
    const L = [lerp(a.loc[0], b.loc[0], k), lerp(a.loc[1], b.loc[1], k), lerp(a.loc[2], b.loc[2], k)];
    v3(L[0], L[1], L[2], camera.position);
    ueQuat(lerp(a.pitch, b.pitch, k), a.yaw + dyaw * k, 0, camera.quaternion).multiply(CAM_FIX);
    const fov = hfovToV(lerp(a.fov, b.fov, k), camera.aspect);
    if (Math.abs(camera.fov - fov) > 1e-4) { camera.fov = fov; camera.updateProjectionMatrix(); }
  }
  tickCamera(dt) {
    const C = this.cam;
    if (!C) return;
    C.t += dt;
    if (!C.toBoard && C.t >= C.dur) {
      // home: the janitor's own eyes again
      this.cam = null;
      const G = this.G;
      if (G.cameraOverride) G.cameraOverride = null;
      G.camera.fov = hfovToV(88, G.camera.aspect); G.camera.updateProjectionMatrix();
    }
  }

  // ------------------------------------------------------------------------------------------- cards
  findVis(card) { return this.vis.findIndex((v) => v.card === card); }
  /** Card indices on the board, in the order they went up. */
  pinnedCards() { return this.vis.filter((v) => v.pinned).map((v) => v.card); }

  autoPlace(size) {
    // spiral out from the middle until it doesn't cover anything already up
    for (let i = 0; i < 400; i++) {
      const A = i * 0.62, R = i * 0.9;
      const P = [Math.cos(A) * R * 1.3, Math.sin(A) * R];
      if (Math.abs(P[0]) > this.W * 0.5 - size[0] * 0.5 - 4 || Math.abs(P[1]) > this.H * 0.5 - size[1] * 0.5 - 4) continue;
      let free = true;
      for (const v of this.vis) {
        if (Math.abs(v.at[0] - P[0]) < (v.size[0] + size[0]) * 0.5 + 2 && Math.abs(v.at[1] - P[1]) < (v.size[1] + size[1]) * 0.5 + 2) { free = false; break; }
      }
      if (free) return P;
    }
    return [lerp(-40, 40, Math.random()), lerp(-25, 25, Math.random())];
  }

  makeVis(card) {
    const C = this.G.quests.cards[card];
    const v = { card, size: [23, 17.25], px: [384, 288], isPhoto: false, at: [0, 0], tilt: 0, depth: 0.15, lift: 0, written: -1,
      passedShown: false, pinned: false, rel: M4(), pinRel: M4(), redraw: false };
    if (C.isPhoto) { v.size = [18, 21.6]; v.px = [360, 432]; v.isPhoto = true; }
    v.at = C.hasAt ? C.at.slice() : this.autoPlace(v.size);
    v.tilt = C.tilt;
    v.depth = 0.12 + 0.04 * this.vis.length;
    v.canvas = document.createElement('canvas'); v.canvas.width = v.px[0]; v.canvas.height = v.px[1];
    v.tex = new THREE.CanvasTexture(v.canvas); v.tex.colorSpace = THREE.SRGBColorSpace; v.tex.anisotropy = 8;
    v.mat = new THREE.MeshLambertMaterial({ map: v.tex, emissive: 0xffffff, emissiveMap: v.tex, emissiveIntensity: 0.1 });
    v.face = this.part(SHAPES.Plane, v.mat, true);
    v.face.castShadow = true;
    this.setFaceWorld(v, this.heldXf(v));
    this.lightHeld(v, 1);
    v.pin = this.part(PIN_GEO, new THREE.MeshPhongMaterial({ color: hexLin(C.isPhoto ? 'F2B53A' : 'E0413F'), specular: 0x555555, shininess: 70 }), false);
    v.pinRel = xf(this.pinPoint(v).toArray(), null, [0.024, 0.024, 0.024]);
    v.pin.visible = false;
    this.placePin(v);
    return v;
  }

  draw(v, chars) {
    const Q = this.G.quests, C = Q && Q.cards[v.card];
    if (!C) return;
    if (chars === v.written && C.passed === v.passedShown && !v.redraw) return;
    v.written = chars; v.passedShown = C.passed; v.redraw = false;
    const T = C.text.slice(0, chars), c = v.canvas.getContext('2d');
    const again = () => { v.redraw = true; };
    if (C.isPhoto) { const ph = this.G.story.photos[C.photo]; drawPrint(c, ph && ph.url, T, C.ink, C.passed, again); }
    else drawNote(c, T, C.paper, C.ink, C.passed);
    if (!fontReady) fontWait.then(again);
    v.tex.needsUpdate = true;
  }

  /** A card's place on the board (pinboard space), lifted a little when you point at it. */
  boardRel(v) {
    const pop = 1 + 0.06 * v.lift;
    const R = M4().makeRotationAxis(V(1, 0, 0), v.tilt * D2R).multiply(FACE_PX);
    return xf([v.depth + v.lift * 0.9, -v.at[0], v.at[1]], R, [v.size[0] / 100 * pop, v.size[1] / 100 * pop, 1]);
  }
  boardXf(v) { return this.PB.clone().multiply(this.boardRel(v)); }
  /** Pinboard-space point of the pin head: a little under the middle of the top edge. */
  pinPoint(v) {
    const R = M4().makeRotationAxis(V(1, 0, 0), v.tilt * D2R).multiply(FACE_PX);
    const L = xf([v.depth, -v.at[0], v.at[1]], R, [v.size[0] / 100, v.size[1] / 100, 1]);
    return V(0, -50 + (v.isPhoto ? 1.15 : 1.5) * 100 / v.size[1], 0).applyMatrix4(L).add(V(0.9, 0, 0));
  }
  /** Held up in front of the camera, filling about 60% of the screen's height (16:9). */
  heldXf(v) {
    const Cam = this.viewM(), F = axis(Cam, 0), R = axis(Cam, 1), U = axis(Cam, 2);
    const B = basis(R, U.clone().negate(), F.clone().negate());
    const Q = M4().makeRotationAxis(F.clone().negate(), -3 * D2R).multiply(B);
    const tanHalfV = Math.tan(this.viewFov * 0.5 * D2R) * 9 / 16;
    const dist = v.size[1] / (2 * tanHalfV) / 0.6;
    const at = pos(Cam).addScaledVector(F, dist).addScaledVector(U, -1.5);
    return xf(at.toArray(), Q, [v.size[0] / 100, v.size[1] / 100, 1]);
  }
  setFaceWorld(v, M) { v.rel = this.PBi ? this.PBi.clone().multiply(M) : M.clone(); this.placeFace(v); }
  placeFace(v) { if (v.face) place(v.face, this.PB.clone().multiply(v.rel)); }
  placePin(v) { if (v.pin) place(v.pin, this.PB.clone().multiply(v.pinRel)); }
  faceWorld(v) { return this.PB.clone().multiply(v.rel); }
  /** 1: lit like it's in your hands (its own colours), 0: lit by the board's lamp. */
  lightHeld(v, held) {
    v.mat.emissiveIntensity = lerp(0.1, 0.72, clamp(held, 0, 1));
    v.mat.color.setScalar(held >= 0.5 ? 0.25 : 1);
  }
  writeSecs(v) {
    const C = this.G.quests.cards[v.card];
    return clamp(0.4 + (C ? C.text.length : 8) * 0.065, 0.9, 3.4);
  }

  placePencil(v, U) {
    const C = this.G.quests.cards[v.card];
    if (!C) return;
    // roughly where the words are landing on the card (0..1 across, 0..1 down)
    const len = Math.max(1, C.text.length), perLine = C.isPhoto ? 20 : 15;
    const lines = Math.max(1, Math.ceil(len / perLine));
    const P = Math.min(U * lines, lines - 0.001), line = Math.floor(P), frac = P - line;
    const fill = line < lines - 1 ? 1 : (len - perLine * (lines - 1)) / perLine;
    let X, Y;
    if (C.isPhoto) { const half = 0.42 * clamp(fill, 0.15, 1); X = 0.5 - half + 2 * half * frac; Y = 0.86; }
    else { X = 0.16 + 0.76 * fill * frac; Y = 0.32 + line * 0.145; }
    const T = this.G.time;
    X += Math.sin(T * 37) * 0.008;
    Y += Math.sin(T * 23) * 0.012 - 0.02 * Math.abs(Math.sin(T * 11));
    const F = this.faceWorld(v);
    const tip = V((X - 0.5) * 100, (Y - 0.5) * 100, 0).applyMatrix4(F).addScaledVector(axis(F, 2), 0.2);
    const Cam = this.viewM();
    const dir = axis(Cam, 0).multiplyScalar(-0.55).addScaledVector(axis(Cam, 1), 0.5).addScaledVector(axis(Cam, 2), -0.65).normalize();
    const PM = xf(tip.toArray(), makeFromZ(dir));
    for (const p of this.pencilParts) place(p.m, PM.clone().multiply(p.rel));
  }
  showPencil(on) { for (const p of this.pencilParts) p.m.visible = on; }

  // ------------------------------------------------------------------------------------------- pinning
  startNext() {
    const Q = this.G.quests, P = Q ? Q.pending() : [];
    if (P.length === 0) { this.add = 'None'; this.showPencil(false); return; }
    this.selected = this.hovered = -1;
    this.vis.push(this.makeVis(P[0]));
    this.addVis = this.vis.length - 1;
    this.draw(this.vis[this.addVis], 0);
    this.add = 'Raise'; this.addT = 0;
    audio.play2D('S_Pickup', 0.3, 1.5);
  }

  /** Put it on the board, pin it, string it. */
  settle(v) {
    const Q = this.G.quests, C = Q && Q.cards[v.card];
    if (!C) return;
    this.draw(v, C.text.length);
    this.setFaceWorld(v, this.boardXf(v));
    this.lightHeld(v, 0);
    v.pinRel = xf(this.pinPoint(v).toArray(), null, [0.024, 0.024, 0.024]);
    v.pin.visible = true; this.placePin(v);
    v.pinned = true;
    Q.pin(v.card);
    this.addStrings(v.card, true);
  }

  /** Finish whatever's being written and pinned right now (Space). */
  skipAhead() {
    const Q = this.G.quests;
    if (this.flip === 'Opening') { this.flip = 'None'; this.angle = 180; this.pull = 0; this.layoutSpin(); }
    if (this.add !== 'None' && this.vis[this.addVis] && !this.vis[this.addVis].pinned) this.settle(this.vis[this.addVis]);
    // and anything else waiting (pinning can bring more to mind, so keep going until there's nothing left)
    for (let guard = 0; Q && guard < 64; guard++) {
      const P = Q.pending();
      if (P.length === 0) break;
      const v = this.makeVis(P[0]);
      this.vis.push(v);
      this.settle(v);
    }
    for (const s of this.strings) { s.grow = 1; this.layString(s); }
    this.add = 'None';
    this.showPencil(false);
  }

  addStrings(card, instant) {
    const Q = this.G.quests, C = Q && Q.cards[card];
    if (!C) return;
    const red = flatMat({ color: 'D7263D', glow: 0.12 });
    let added = 0;
    const one = (A, B) => {
      if (A === B || !Q.cards[A] || !Q.cards[B]) return;
      if (this.strings.some((s) => (s.a === A && s.b === B) || (s.a === B && s.b === A))) return;
      const va = this.vis[this.findVis(A)], vb = this.vis[this.findVis(B)];
      if (!va || !vb || !va.pinned || !vb.pinned) return;
      const S = { a: A, b: B, segs: [], pts: [], grow: instant ? 1 : 0 };
      // it sags a little between the pins
      const PA = this.pinPoint(va), PB = this.pinPoint(vb);
      const sag = clamp(PA.distanceTo(PB) * 0.07, 0.8, 7), N = 12;
      for (let i = 0; i <= N; i++) {
        const t = i / N, P = PA.clone().lerp(PB, t);
        P.z -= sag * 4 * t * (1 - t);
        P.x = Math.max(PA.x, PB.x) + 0.1;
        S.pts.push(P);
      }
      for (let i = 0; i < N; i++) { const m = this.part(SHAPES.Cylinder, red, false); m.visible = false; S.segs.push(m); }
      this.layString(S);
      this.strings.push(S);
      added++;
    };
    for (const L of C.links) one(card, Q.findCard(L));
    for (const v of this.vis) if (v.pinned && Q.cards[v.card] && Q.cards[v.card].links.includes(C.id)) one(v.card, card);
    if (added > 0 && !instant) audio.play2D('S_Scribble', 0.25, 0.6);
  }

  layString(S) {
    const N = S.segs.length, shown = S.grow * N;
    for (let i = 0; i < N; i++) {
      const part = clamp(shown - i, 0, 1), seg = S.segs[i];
      if (part <= 0) { seg.visible = false; continue; }
      const A = S.pts[i], B = A.clone().lerp(S.pts[i + 1], part), D = B.clone().sub(A), L = D.length();
      if (L < 0.01) { seg.visible = false; continue; }
      seg.visible = true;
      place(seg, this.PB.clone().multiply(xf(A.clone().add(B).multiplyScalar(0.5).toArray(), makeFromZ(D), [0.0034, 0.0034, (L + 0.12) / 100])));
    }
  }

  // ------------------------------------------------------------------------------------------- looking around
  rayToBoard(px, py) {
    const cam = this.G.camera;
    this.poseCamera(cam);
    cam.updateMatrixWorld();
    const el = this.G.renderer.domElement, r = el.getBoundingClientRect();
    const p = new THREE.Vector3(((px - r.left) / r.width) * 2 - 1, -((py - r.top) / r.height) * 2 + 1, 0.5).unproject(cam);
    const d3 = p.sub(cam.position).normalize();
    const O = V(cam.position.x / CM, cam.position.z / CM, cam.position.y / CM), D = V(d3.x, d3.z, d3.y);
    const N = axis(this.PB, 0), den = D.dot(N);
    if (Math.abs(den) < 1e-4) return null;
    const t = pos(this.PB).sub(O).dot(N) / den;
    return t < 0 ? null : O.addScaledVector(D, t);
  }
  cardAt(hit) {
    for (let i = this.vis.length - 1; i >= 0; i--) {      // the last one up is on top
      const v = this.vis[i];
      if (!v.pinned || !v.face) continue;
      const L = hit.clone().applyMatrix4(this.faceWorld(v).invert());
      if (Math.abs(L.x) <= 53 && Math.abs(L.y) <= 53) return v.card;
    }
    return -1;
  }
  hoverAt(px, py) {
    const hit = this.isBusy() ? null : this.rayToBoard(px, py);
    this.hovered = hit ? this.cardAt(hit) : -1;
  }
  clickAt(px, py) {
    if (this.isBusy()) return;
    this.hoverAt(px, py);
    this.select(this.hovered === this.selected ? -1 : this.hovered);
  }
  select(card) {
    if (card === this.selected) return;
    this.selected = card;
    if (card !== -1) audio.play2D('S_Pickup', 0.2, 1.7);
  }
  cycle(dir) {
    if (this.isBusy()) return;
    const P = this.pinnedCards();
    if (P.length === 0) return;
    let i = P.indexOf(this.selected);
    i = i < 0 ? (dir > 0 ? 0 : P.length - 1) : (i + dir + P.length) % P.length;
    this.select(P[i]);
  }

  /** Back from another building: everything that was on the board goes straight back up. */
  restore() {
    const Q = this.G.quests;
    if (!Q) return;
    const up = [];
    Q.cards.forEach((c, i) => { if (c.state === CardState.Pinned) up.push(i); });
    up.sort((a, b) => Q.cards[a].knownAt - Q.cards[b].knownAt);
    for (const card of up) { if (this.findVis(card) >= 0) continue; const v = this.makeVis(card); this.vis.push(v); this.settle(v); }
  }

  // ------------------------------------------------------------------------------------------- tick
  tick(dt) {
    this.tickCamera(dt);
    // revolve: open swings round with a little overshoot and settles; closing swings straight back
    // out from the wall, round, back in
    if (this.flip === 'Opening') {
      this.flipT += dt;
      const t = this.flipT;
      this.pull = this.pullMax * smooth(clamp(t / 0.35, 0, 1)) * (1 - smooth(clamp((t - 1.0) / 0.35, 0, 1)));
      this.angle = 180 * back(clamp((t - 0.3) / 0.75, 0, 1));
      if (t >= 1.35) {
        this.flip = 'None'; this.angle = 180; this.pull = 0;
        audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.25, 1.7, 900);
        this.layoutSpin();
        this.startNext();
      }
    } else if (this.flip === 'Closing') {
      this.flipT += dt;
      const t = this.flipT;
      this.pull = this.pullMax * smooth(clamp(t / 0.3, 0, 1)) * (1 - smooth(clamp((t - 0.85) / 0.3, 0, 1)));
      this.angle = 180 * (1 - smooth(clamp((t - 0.25) / 0.6, 0, 1)));
      if (t >= 1.15) {
        this.flip = 'None'; this.angle = 0; this.pull = 0;
        audio.play('S_Clank', this.loc[0], this.loc[1], this.loc[2], 0.25, 1.5, 900);
        this.blendCamera(false, 0.65);
      }
    }
    if (this.angle !== this.lastAngle || this.pull !== this.lastPull) this.layoutSpin();
    if (!this.open && this.flip === 'None') return;

    // writing up the next thing and pinning it
    const Q = this.G.quests, v = this.vis[this.addVis];
    if (this.add !== 'None' && v && Q) {
      this.addT += dt;
      const C = Q.cards[v.card];
      switch (this.add) {
        case 'Raise': {
          // up from your pocket into view
          const U = 1 - Math.pow(1 - Math.min(1, this.addT / 0.35), 3);
          const X = this.heldXf(v), at = pos(X), up = axis(this.viewM(), 2);
          const from = at.clone().addScaledVector(up, -v.size[1] * 1.8);
          X.setPosition(from.lerp(at, U));
          this.setFaceWorld(v, X);
          if (this.addT >= 0.35) { this.add = 'Write'; this.addT = 0; this.scribbleT = 0; }
          break;
        }
        case 'Write': {
          this.setFaceWorld(v, this.heldXf(v));
          const secs = this.writeSecs(v), U = Math.min(1, this.addT / secs);
          this.draw(v, Math.ceil(U * C.text.length));
          this.showPencil(U < 1);
          if (U < 1) this.placePencil(v, U);
          this.scribbleT -= dt;
          if (this.scribbleT <= 0 && U < 1) { audio.play2D('S_Scribble', 0.55, lerp(0.95, 1.1, Math.random())); this.scribbleT = 1.05; }
          if (this.addT >= secs + 0.4) {
            this.add = 'Fly'; this.addT = 0;
            this.flyFrom = this.faceWorld(v);
            this.showPencil(false);
          }
          break;
        }
        case 'Fly': {
          const U = smooth(Math.min(1, this.addT / 0.6));
          const To = this.boardXf(v);
          const a = { p: V(), q: new THREE.Quaternion(), s: V() }, b = { p: V(), q: new THREE.Quaternion(), s: V() };
          this.flyFrom.decompose(a.p, a.q, a.s); To.decompose(b.p, b.q, b.s);
          const X = M4().compose(a.p.lerp(b.p, U).addScaledVector(axis(this.viewM(), 2), 7 * Math.sin(U * Math.PI)), a.q.slerp(b.q, U), a.s.lerp(b.s, U));
          this.setFaceWorld(v, X);
          this.lightHeld(v, U < 0.97 ? 1 - U * 0.85 : 0);
          if (this.addT >= 0.6) {
            this.setFaceWorld(v, To);
            this.lightHeld(v, 0);
            v.pinned = true;
            v.pin.visible = true;
            audio.play2D('S_Pin', 0.8, lerp(0.95, 1.05, Math.random()));
            Q.pin(v.card);
            this.add = 'Pin'; this.addT = 0;
          }
          break;
        }
        case 'Pin': {
          // the pin comes in from in front and pushes home
          const U = Math.min(1, this.addT / 0.2), pp = this.pinPoint(v), s = 0.024 * (1 + 0.4 * Math.sin(U * Math.PI));
          v.pinRel = xf([pp.x + 6 * (1 - U), pp.y, pp.z], null, [s, s, s]);
          this.placePin(v);
          if (this.addT >= 0.25) {
            v.pinRel = xf(pp.toArray(), null, [0.024, 0.024, 0.024]);
            this.placePin(v);
            this.addStrings(v.card, false);
            this.add = 'String'; this.addT = 0;
          }
          break;
        }
        case 'String':
          if (this.addT >= 0.5) { this.add = 'Rest'; this.addT = 0; }
          break;
        case 'Rest':
          if (this.addT >= 0.35) {
            const last = v.card;
            this.startNext();
            if (this.add === 'None') this.select(last);     // all done: look at the last thing you put up
          }
          break;
        default: break;
      }
    }

    // red string runs out from the pin
    for (const s of this.strings) {
      if (s.grow >= 1) continue;
      s.grow = Math.min(1, s.grow + dt / 0.45);
      this.layString(s);
    }

    // cards you've passed down the grate since you last looked get their stamp (and photos load in)
    if (Q && this.open) {
      for (const w of this.vis) if (w.pinned && Q.cards[w.card] && (Q.cards[w.card].passed !== w.passedShown || w.redraw)) this.draw(w, Q.cards[w.card].text.length);
    }

    // what you're pointing at lifts off the board a touch
    for (const w of this.vis) {
      if (!w.pinned || !w.face) continue;
      const want = (w.card === this.hovered || w.card === this.selected) ? 1 : 0;
      if (Math.abs(w.lift - want) <= 0.002) continue;
      w.lift = w.lift + (want - w.lift) * clamp(dt * 14, 0, 1);
      w.rel = this.boardRel(w); this.placeFace(w);
    }

    // the camera leans in on whatever you picked
    let want = this.viewHome;
    const sv = this.vis[this.findVis(this.selected)];
    if (this.open && this.flip === 'None' && this.add === 'None' && sv && sv.pinned) {
      const at = pos(this.boardXf(sv)).addScaledVector(axis(this.PB, 0), 46);
      want = at.applyMatrix4(this.actorM.clone().invert());
    }
    this.viewRel.lerp(want, clamp(dt * 5, 0, 1));
  }

  destroy() {
    for (const o of this.objs) this.G.scene && this.G.scene.remove(o);
    for (const v of this.vis) { v.tex.dispose(); v.mat.dispose(); }
    const i = boards.indexOf(this); if (i >= 0) boards.splice(i, 1);
  }
}

// ================================================================================================ SNSBoard (the screen over it)
class BoardScreen {
  constructor(G) {
    this.G = G; this.root = $('board'); this.board = null; this.listSig = null;
    const R = this.root;
    R.innerHTML = `
      <div class="q-list"><div class="q-head">QUEST BOARD</div><div class="q-items"></div></div>
      <div class="banner hand" hidden></div>
      <div class="blank hand" hidden>Nothing up here yet.<br>Keep your ears open out on the floor.</div>
      <div class="detail" hidden><div class="d-top"><div class="d-text hand"></div><div class="d-quest"></div></div>
        <div class="d-detail"></div><div class="d-passed" hidden>Passed down the grate to the Underground.</div></div>
      <div class="status" hidden><span class="s hand"></span><span class="kp"><span class="key light"><span class="kb-only">Space</span><span class="pad-only">A</span></span>hurry up</span></div>
      <div class="keys"><span class="kp"><span class="key light"><span class="kb-only">Click / A D</span><span class="pad-only">&larr; &rarr;</span></span>look closer</span><span class="kp"><span class="key light"><span class="kb-only">Esc</span><span class="pad-only">B</span></span>hang the painting back</span></div>`;
    const q = (s) => R.querySelector(s);
    this.e = { items: q('.q-items'), banner: q('.banner'), blank: q('.blank'), detail: q('.detail'), dText: q('.d-text'), dQuest: q('.d-quest'),
      dDetail: q('.d-detail'), dPassed: q('.d-passed'), status: q('.status'), statusText: q('.status .s') };
    R.addEventListener('mousemove', (e) => { if (this.board) this.board.hoverAt(e.clientX, e.clientY); });
    R.addEventListener('mousedown', (e) => {
      const B = this.board;
      if (!B) return;
      e.preventDefault();
      if (e.button === 2) B.select(-1);
      else if (B.isBusy()) B.skipAhead();
      else B.clickAt(e.clientX, e.clientY);
    });
    R.addEventListener('contextmenu', (e) => e.preventDefault());
  }
  get isOpen() { return !!this.board; }
  show(board) { this.board = board; this.listSig = null; this.root.hidden = false; this.tick(0); }
  hide() { this.board = null; this.root.hidden = true; }

  key(e) {
    const B = this.board;
    if (!B || e.repeat) return;
    const k = e.code;
    if (k === 'Escape' || k === 'Tab' || k === 'KeyE') { closeBoard(this.G); return; }
    if (k === 'Space' || k === 'Enter') { if (B.isBusy()) B.skipAhead(); return; }
    if (k === 'KeyA' || k === 'ArrowLeft') { B.cycle(-1); return; }
    if (k === 'KeyD' || k === 'ArrowRight') { B.cycle(1); return; }
    if (k === 'KeyS' || k === 'ArrowDown') B.select(-1);
  }

  shown() {
    const B = this.board;
    if (!B || B.isBusy()) return -1;
    return B.selected !== -1 ? B.selected : B.hovered;
  }

  rebuildList() {
    const Q = this.G.quests;
    let html = '', n = 0;
    (Q ? Q.quests : []).forEach((L, i) => {
      if (!L.onBoard) return;
      n++;
      const step = L.solved ? `SOLVED.  ${L.solvedLine}` : Q.stepText(i);
      html += `<div class="q-title hand ${L.solved ? 'solved' : ''}">${esc(L.title)}</div>
        <div class="q-step ${L.solved ? 'solved' : ''}">${esc(step || 'Put it all together on the board.')}</div>`;
    });
    if (n === 0) html = '<div class="q-none">No leads yet.</div>';
    this.e.items.innerHTML = html;
  }

  tick() {
    const B = this.board, Q = this.G.quests, E = this.e;
    if (!B) return;
    let sig = '';
    if (Q) Q.quests.forEach((L, i) => { sig += `${+L.onBoard}${+L.solved}${i}|${Q.stepText(i)};`; });
    if (sig !== this.listSig) { this.listSig = sig; this.rebuildList(); }
    // NEW QUEST / SOLVED, on a strip of red tape
    const ban = !!(Q && Q.bannerT > 0);
    E.banner.hidden = !ban;
    if (ban) { if (E.banner.textContent !== Q.banner) E.banner.textContent = Q.banner; E.banner.style.opacity = String(clamp(Q.bannerT * 2, 0, 1)); }
    // a blank board
    E.blank.hidden = !(!B.isBusy() && B.pinnedCards().length === 0 && Q && Q.numPending() === 0);
    // the card you're looking at
    const C = Q && Q.cards[this.shown()];
    E.detail.hidden = !C;
    if (C) {
      const t = C.isPhoto ? `Photo:  ${C.text}` : C.text;
      if (E.dText.textContent !== t) E.dText.textContent = t;
      const QL = Q.quests[Q.findQuest(C.quest)], qt = QL ? QL.title.toUpperCase() : '';
      if (E.dQuest.textContent !== qt) E.dQuest.textContent = qt;
      if (E.dDetail.textContent !== C.detail) E.dDetail.textContent = C.detail;
      E.dPassed.hidden = !C.passed;
    }
    // what the janitor's busy with
    const st = B.status();
    E.status.hidden = !st;
    if (st && E.statusText.textContent !== st) E.statusText.textContent = st;
  }
}

// ================================================================================================ OpenBoard / CloseBoard
let screen = null;
function getScreen(G) {
  if (!screen) { screen = new BoardScreen(G); G.uis.board = screen; }
  return screen;
}

export function openBoard(G, board) {
  if (!board || G.mode !== 'play' || board.open) return;
  G.enterUI('board');
  getScreen(G).show(board);
  if (G.hud) G.hud.setVisible(false);
  if (G.story) { G.story.showPhoto = -1; G.story.showPhotoT = 0; }   // the whole HUD goes (SetHudVisible), the photo pop-up too
  board.openUp();
}

export function closeBoard(G) {
  const sc = getScreen(G), B = sc.board;
  if (!B) return;
  sc.hide();
  B.close();
  if (G.hud) G.hud.setVisible(true);
  // hands back once the canvas is home (1.15 s) and the camera's back behind your eyes (0.65 s)
  G.leaveUI(1.85);
}

ACTORS.NSQuestBoard = (G, def) => { getQuests(G); getScreen(G); return new QuestBoard(G, def); };

HOOKS.levelReady.push((G) => { for (const b of boards) if (b.G === G) b.restore(); });
HOOKS.levelGone.push((G) => {
  const sc = screen;
  if (sc && sc.board) { sc.hide(); G.mode = 'play'; if (G.hud) G.hud.setVisible(true); }
  G.cameraOverride = null;
  for (const b of boards.slice()) b.destroy();
});

/** For tests: the board in this level. */
export function firstBoard() { return boards[0] || null; }
if (typeof window !== 'undefined') window.nsBoard = { open: (G) => openBoard(G, boards[0]), close: closeBoard, first: firstBoard };
