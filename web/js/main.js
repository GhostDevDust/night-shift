// Night Shift, web build: boot, the world (one level at a time: the meat plant, the bank), the frame loop, input.
// Game logic runs in Unreal units like the C++ it ports (cm, X forward, Y right, Z up, yaw in degrees); three.js
// draws in metres with Y up (see core.js). Modules plug in through registry.js (actor types and hooks).
import { THREE, CM, D2R, clamp, v3, loadModels, audio, SOUNDS, loadState, getJSON } from './core.js';
import { buildLevel } from './level.js';
import { loadRig, Person } from './people.js';
import { Herd, Pens, Claw, Grinder, Mixer, Vat, CanLine, Poop } from './plant.js';
import { Story, Stage, Tool } from './story.js';
import { Player } from './player.js';
import { Pickup, Laptop, Door, Vent, TapeLight } from './interact.js';
import { OpeningScene } from './scene.js';
import { Hud, LaptopUI, RpsUI } from './ui.js';
import { Post } from './post.js';
import { ACTORS, HOOKS, hook } from './registry.js';
import { Pad } from './gamepad.js';

const LEVELS = {
  plant: { file: 'level.json', title: 'Happy Acres Meat Co.', loading: 'Clocking in at Happy Acres...' },
  bank: { file: 'bank.json', title: 'Unity Savings & Loan', loading: 'Night two: Unity Savings & Loan...' },
};
// optional features (each registers itself in registry.js); a missing one is skipped
const FEATURES = ['./nav.js', './quests.js', './board.js', './grate.js', './stealth.js'];
const $ = (id) => document.getElementById(id);

// ============================================================================================ plant actors
ACTORS.NSCowPens = (G, d) => (G.pens = new Pens(G, d));
ACTORS.NSGrinder = (G, d) => (G.grinder = new Grinder(G, d));
ACTORS.NSMixer = (G, d) => (G.mixer = new Mixer(G, d));
ACTORS.NSClaw = (G, d) => (G.claw = new Claw(G, d));
ACTORS.NSVat = (G, d) => new Vat(G, d);
ACTORS.NSCanLine = (G, d) => (G.canLine = new CanLine(G, d));
ACTORS.NSPoop = (G, d) => { const p = new Poop(G, d); p.label = d.label; G.poops.push(p); return p; };
ACTORS.NSCow = (G, d) => {
  const c = G.herd.spawn(d.loc, d.rot[1], { loose: !!d.props.loose, wanderRadius: d.props.wander_radius });
  c.label = d.label; c.managed = true;          // the herd ticks it
  return c;
};
ACTORS.NSSupervisor = (G, d) => { const p = new Person(G, d); G.people.push(p); return p; };
ACTORS.NSScene = (G, d) => (G.opening = new OpeningScene(G, d));
ACTORS.NSDoor = (G, d) => new Door(G, d);
ACTORS.NSLaptop = (G, d) => new Laptop(G, d);
ACTORS.NSPickup = (G, d) => new Pickup(G, d);
ACTORS.NSVent = (G, d) => { const v = new Vent(G, d); G.vents.push(v); return v; };

// ============================================================================================ what carries between levels
class Carry {
  constructor() { this.gone = {}; this.stops = []; this.arriveAt = ''; this.jobs = {}; }
  set(G) { return this.gone[G.level] || (this.gone[G.level] = new Set()); }
  markGone(G, a) { if (a && a.label) this.set(G).add(a.label); }
  visit(id, name, level) { if (!this.stops.some((s) => s.id === id)) this.stops.push({ id, name, level }); }
  findStop(id) { return this.stops.find((s) => s.id === id) || null; }
}

// ============================================================================================ the game
class Game {
  constructor() {
    this.settings = { sens: +(localStorage.getItem('ns-sens') || 0.11), outline: localStorage.getItem('ns-outline') !== '0' };
    const r = this.renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
    r.outputColorSpace = THREE.SRGBColorSpace;
    $('game').appendChild(r.domElement);
    this.camera = new THREE.PerspectiveCamera(60, 16 / 9, 0.05, 400);
    this.vmCamera = new THREE.PerspectiveCamera(60, 16 / 9, 0.01, 10);
    this.photoCam = new THREE.PerspectiveCamera(70, 1, 0.05, 400);
    this.photoRT = new THREE.WebGLRenderTarget(512, 512);
    this.post = new Post(r); this.post.outline = this.settings.outline;
    this.story = new Story(this);
    this.carry = new Carry();
    this.mode = 'play'; this.started = false; this.paused = false; this.locked = false;
    this.time = 0; this.level = null;
    this.keys = new Set();
    this.hud = new Hud(this); this.laptop = new LaptopUI(this); this.rps = new RpsUI(this);
    this.uis = {};                       // feature screens (board, grate) register here: { open, close, key, tick, isOpen }
    window.addEventListener('resize', () => this.resize());
    this.bindInput();
    this.pad = new Pad(this);            // controller (gamepad.js)
  }

  hasLevel(name) { return !!(LEVELS[name] && LEVELS[name].available); }

  // ------------------------------------------------------------------------------------------- building a level
  resetWorld() {
    this.scene = new THREE.Scene();
    this.vmScene = new THREE.Scene();
    const hemi = new THREE.HemisphereLight(new THREE.Color(0.8, 0.78, 0.92), new THREE.Color(0.5, 0.42, 0.36), 1.7);
    const key = new THREE.DirectionalLight(new THREE.Color(1, 0.94, 0.84), 1.6); key.position.set(0.3, 1, 0.4);
    this.vmScene.add(hemi, key);
    this.colliders = { boxes: [], circles: [] };
    this.solids = [];
    this.actors = new Map();
    this.people = []; this.interactables = []; this.tickers = []; this.vents = []; this.poops = [];
    this.herd = null; this.pens = null; this.claw = null; this.grinder = null; this.mixer = null; this.opening = null;
    this.groundFn = null; this.mission = null; this.cameraOverride = null;
    // made up front so the light count never changes mid-level (that recompiles every material)
    this.tapeSpot = new THREE.SpotLight(new THREE.Color(1, 0.93, 0.78), 0, 16, 30 * D2R, 0.6, 2);
    this.scene.add(this.tapeSpot, this.tapeSpot.target);
  }

  async load(name, onStatus) {
    const lv = LEVELS[name];
    this.resetWorld();
    this.level = name;
    const L = this.L = await getJSON(lv.file + '?v=' + BUILD);
    onStatus && onStatus('Building ' + lv.title + '...');
    // static: shell, props, pictures, decals, lights
    buildLevel(this, L);
    if (L.actors.some((a) => a.cls === 'NSCowPens' || a.cls === 'NSCow')) { this.herd = new Herd(this); }
    for (const def of L.actors) {
      const make = ACTORS[def.cls];
      if (!make) { console.warn('no web version of', def.cls, def.label); continue; }
      def.props = def.props || {};
      const a = make(this, def);
      if (!a) continue;
      if (def.label) this.actors.set(def.label, a);
      if (a.tick && !a.managed && !(a instanceof Person)) this.tickers.push(a);
      if (a.focus) this.interactables.push(a);
    }
    this.wire();
    // the janitor
    this.player = new Player(this);
    const st = L.start || { loc: [0, 0, 100], rot: [0, 0, 0] };
    this.player.place(st.loc[0], st.loc[1], 0, st.rot[1], st.rot[0] || 0);     // (the plant starts you looking at the laptop)
    this.restore();
    await Promise.all(this.people.map((p) => p.ready));
    hook('levelReady', this);
    this.resize();
  }

  /** Connect actors to each other by label (the export writes references as labels). */
  wire() {
    for (const p of this.people) {
      const f = p.followLabel;
      if (f && this.actors.get(f)) p.leader = this.actors.get(f);
      if (p.gus) {
        p.focus = { at: () => [p.loc[0], p.loc[1], p.loc[2] + 110], r: 42 };
        p.prompt = () => 'Settle it: rock, paper, scissors';
        p.canInteract = () => this.story.stage === Stage.RockPaper && !p.dead;
        p.interact = () => this.openRps();
        this.interactables.push(p);
      }
    }
    if (this.opening) this.opening.wire();
  }

  /** Coming back to a level: what's gone stays gone (taken pickups, cleaned messes, opened vents, Gus). */
  restore() {
    const gone = this.carry.set(this), S = this.story;
    for (const label of gone) {
      const a = this.actors.get(label);
      if (!a) continue;
      if (a instanceof Pickup) { a.destroy(); this.drop(a); }
      else if (a instanceof Poop) a.cleanQuietly();
      else if (a instanceof Vent) a.openQuietly();
    }
    if (S.gusGone && this.opening) {
      const gus = this.opening.gus;
      if (gus) { gus.destroy(); this.people.splice(this.people.indexOf(gus), 1); this.drop(gus); }
      this.opening.gus = null; this.opening.step = 'Done';
      if (this.opening.cow && this.pens) {
        const st = this.pens.reserveStall(this.opening.stallRow, this.opening.stallCol);
        const c = this.opening.cow; c.loc = [st[0], st[1] + 300, 0]; c.setHome(c.loc);
      }
    }
  }

  drop(a) {
    for (const list of [this.interactables, this.tickers]) { const i = list.indexOf(a); if (i >= 0) list.splice(i, 1); }
  }

  /** A pickup made at runtime: { loc, rot, props } like the level's, or the short form { loc, yaw, item, mesh, scale, bob }. */
  spawnPickup(def) {
    if (!def.props) {
      const s = def.scale || 1;
      def = { label: '', loc: def.loc, rot: [0, def.yaw || 0, 0], props: { item: def.item, mesh_name: def.mesh || null, mesh_scale: [s, s, s], bob: !!def.bob, fall: !!def.fall, fall_vel: def.fallVel } };
    }
    const p = new Pickup(this, def);
    this.tickers.push(p); this.interactables.push(p);
    return p;
  }
  spawnTapeLight(at, normal) {
    for (const t of this.tickers) if (t instanceof TapeLight) t.destroy();
    const t = new TapeLight(this, at, normal);
    this.tickers.push(t); this.interactables.push(t);
    return t;
  }

  teardown() {
    hook('levelGone', this);
    for (const a of this.actors.values()) if (a.destroy && !(a instanceof Person)) { try { a.destroy(); } catch (e) { /* already gone */ } }
    this.scene.traverse((o) => { if (o.isMesh && o.geometry && !o.geometry.userData.shared) { /* geometry is shared across levels: keep */ } });
    this.scene = null; this.vmScene = null;
  }

  // ------------------------------------------------------------------------------------------- world queries (UE cm)
  groundAt(x, y, z) { return this.groundFn ? this.groundFn(x, y, z) : 0; }

  /** Room above the feet here, up to the first solid overhead. */
  headroom(x, y, feetZ) {
    let room = 1e9;
    for (const b of this.solids) {
      if (b.z0 < feetZ + 20 || x < b.x0 - 30 || x > b.x1 + 30 || y < b.y0 - 30 || y > b.y1 + 30) continue;
      room = Math.min(room, b.z0 - feetZ);
    }
    return room;
  }

  /** Push a walking circle (radius r, feet at feetZ, height h) out of the walls, props and people. */
  collide(loc, r, feetZ, h, self) {
    const lo = feetZ + 20, hi = feetZ + h;
    for (let pass = 0; pass < 2; pass++) {
      for (const b of this.colliders.boxes) {
        const z0 = b.z0 === undefined ? 0 : b.z0, z1 = b.z1 === undefined ? 160 : b.z1;
        if (z1 <= lo || z0 >= hi) continue;
        const cx = clamp(loc[0], b.x0, b.x1), cy = clamp(loc[1], b.y0, b.y1);
        let dx = loc[0] - cx, dy = loc[1] - cy, d = Math.hypot(dx, dy);
        if (d >= r) continue;
        if (d < 1e-4) {
          // inside: out through the nearest side
          const o = [loc[0] - b.x0, b.x1 - loc[0], loc[1] - b.y0, b.y1 - loc[1]], m = Math.min(...o);
          if (m === o[0]) loc[0] = b.x0 - r; else if (m === o[1]) loc[0] = b.x1 + r; else if (m === o[2]) loc[1] = b.y0 - r; else loc[1] = b.y1 + r;
          continue;
        }
        loc[0] = cx + dx / d * r; loc[1] = cy + dy / d * r;
      }
      for (const c of this.colliders.circles) {
        if (c.z1 !== undefined && (c.z1 <= lo || c.z0 >= hi)) continue;
        this.pushCircle(loc, r, c.x, c.y, c.r);
      }
      for (const p of this.people) {
        if (p === self || p.dead || p.isGrabbed() || !p.loco) continue;
        this.pushCircle(loc, r, p.loc[0], p.loc[1], 30 * (p.scale || 1));
      }
      if (this.herd) for (const c of this.herd.cows) if (c.state === 'Loose') this.pushCircle(loc, r, c.loc[0], c.loc[1], 62);
    }
  }
  pushCircle(loc, r, x, y, cr) {
    const dx = loc[0] - x, dy = loc[1] - y, d = Math.hypot(dx, dy), m = r + cr;
    if (d >= m) return;
    if (d < 1e-4) { loc[0] = x + m; return; }
    loc[0] = x + dx / d * m; loc[1] = y + dy / d * m;
  }

  /** For wandering cows: is this spot inside anything? */
  blocked(x, y, r) {
    for (const b of this.colliders.boxes) {
      const cx = clamp(x, b.x0, b.x1), cy = clamp(y, b.y0, b.y1);
      if (Math.hypot(x - cx, y - cy) < r) return true;
    }
    for (const c of this.colliders.circles) if (Math.hypot(x - c.x, y - c.y) < r + c.r) return true;
    return false;
  }

  /** First solid along a ray from o (UE cm) in direction d, within maxT: { t, point, normal } or null. */
  raycast(o, d, maxT = 1e5) {
    const dl = Math.hypot(d[0], d[1], d[2]) || 1, dx = d[0] / dl, dy = d[1] / dl, dz = d[2] / dl;
    let best = maxT, hit = null;
    for (const b of this.solids) {
      let t0 = 0, t1 = best, n = -1, sgn = 0;
      const ax = [[b.x0, b.x1, o[0], dx], [b.y0, b.y1, o[1], dy], [b.z0, b.z1, o[2], dz]];
      let ok = true;
      for (let k = 0; k < 3; k++) {
        const [mn, mx, oo, dd] = ax[k];
        if (Math.abs(dd) < 1e-9) { if (oo < mn || oo > mx) { ok = false; break; } continue; }
        let ta = (mn - oo) / dd, tb = (mx - oo) / dd, s = -1;
        if (ta > tb) { const t = ta; ta = tb; tb = t; s = 1; }
        if (ta > t0) { t0 = ta; n = k; sgn = s; }
        if (tb < t1) t1 = tb;
        if (t0 > t1) { ok = false; break; }
      }
      if (!ok || n < 0 || t0 >= best) continue;
      best = t0; hit = { t: t0, n, sgn };
    }
    if (!hit) return null;
    const normal = [0, 0, 0]; normal[hit.n] = hit.sgn;
    return { t: hit.t, point: [o[0] + dx * hit.t, o[1] + dy * hit.t, o[2] + dz * hit.t], normal };
  }
  /** Nothing solid between a and b (slack: how far short of b a hit still counts as clear). */
  lineOfSight(a, b, slack = 0) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], L = Math.hypot(d[0], d[1], d[2]);
    const h = this.raycast(a, d, L);
    return !h || h.t >= L - slack - 1;
  }

  // ------------------------------------------------------------------------------------------- photos
  /** What the Polaroid sees, as a data URL: the true forms show, the hands don't. */
  capturePhoto(player) {
    const cam = this.photoCam;
    player.applyCamera(cam);
    cam.updateMatrixWorld(true);
    for (const p of this.people) p.setReveal && p.setReveal(true);
    this.post.render(this.scene, cam, null, null, this.photoRT, 512, 512);
    for (const p of this.people) p.setReveal && p.setReveal(false);
    const px = new Uint8Array(512 * 512 * 4);
    this.renderer.readRenderTargetPixels(this.photoRT, 0, 0, 512, 512, px);
    const cv = document.createElement('canvas'); cv.width = cv.height = 512;
    const c = cv.getContext('2d'), img = c.createImageData(512, 512);
    for (let y = 0; y < 512; y++) img.data.set(px.subarray((511 - y) * 2048, (512 - y) * 2048), y * 2048);
    c.putImageData(img, 0, 0);
    return cv.toDataURL('image/jpeg', 0.88);
  }

  // ------------------------------------------------------------------------------------------- screens
  enterUI(mode) {
    this.mode = mode;
    this.keys.clear(); if (this.player) { this.player.move = [0, 0]; this.player.useHeld = false; this.player.sprint = false; this.player.inputLocked = true; }
    if (document.pointerLockElement) document.exitPointerLock();
  }
  leaveUI(unlockAfter = 0) {
    this.mode = 'play';
    const P = this.player;
    if (P) { if (unlockAfter > 0) setTimeout(() => { if (this.mode === 'play' && this.player === P) P.inputLocked = false; }, unlockAfter * 1000); else P.inputLocked = false; }
    this.relock();
  }
  relock() {
    if (this.pad && this.pad.active) { this.showPaused(false); return; }   // a controller doesn't need the mouse
    const c = this.renderer.domElement;
    try {
      const p = c.requestPointerLock({ unadjustedMovement: false });
      if (p && p.catch) p.catch(() => this.showPaused(true));
    } catch (e) { this.showPaused(true); }
  }
  showPaused(on) { this.paused = on && this.started; $('paused').hidden = !this.paused; }

  openLaptop(tab = -1) { if (this.mode !== 'play') return; this.enterUI('laptop'); this.laptop.open(tab); }
  closeLaptop() { if (this.mode !== 'laptop') return; this.laptop.close(); this.leaveUI(); }
  openRps() { if (this.mode !== 'play') return; this.enterUI('rps'); this.rps.open(); }
  rpsDone() {
    this.rps.close(); this.leaveUI();
    this.story.setStage(Stage.GrabMop);
    if (this.opening) this.opening.start();
  }

  // ------------------------------------------------------------------------------------------- travel
  async travel(name, arriveAt = '') {
    if (this.travelling || !LEVELS[name]) return;
    this.travelling = true;
    const S = this.story;
    const black = arriveAt ? 'tunnels' : 'card';
    if (S.stage === Stage.Done) S.endSeen = true;
    this.carry.arriveAt = arriveAt;
    const ld = $('loading');
    ld.hidden = false; ld.classList.add('between');
    $('load-text').textContent = LEVELS[name].loading;
    $('load-fill').style.width = '0%';
    await new Promise((r) => setTimeout(r, 60));
    this.teardown();
    try { await this.load(name, (t) => { $('load-text').textContent = t; }); }
    catch (e) { fatal(e); return; }
    ld.hidden = true;
    this.mode = 'play';
    if (this.player) this.player.inputLocked = false;
    this.travelling = false;
    // (each level announces itself: the bank job's briefing toast says where you are)
  }

  // ------------------------------------------------------------------------------------------- the frame
  resize() {
    const w = window.innerWidth, h = window.innerHeight;
    this.renderer.setSize(w, h, false);
    const a = w / Math.max(1, h);
    // Unreal's FOV is horizontal (88); three's is vertical
    const vfov = 2 * Math.atan(Math.tan(88 * D2R / 2) / a) / D2R;
    for (const c of [this.camera, this.vmCamera]) { c.aspect = a; c.fov = vfov; c.updateProjectionMatrix(); }
    this.post.resize();
  }

  update(dt) {
    this.time += dt;
    const P = this.player;
    // input -> the janitor
    if (this.mode === 'play' && P) {
      const k = this.keys;
      P.move = [(k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0),
        (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0)];
      P.sprint = k.has('ShiftLeft') || k.has('ShiftRight') || this.pad.sprinting();
      const pm = this.pad.move(); P.move[0] += pm[0]; P.move[1] += pm[1];
    }
    if (P) P.tick(dt);
    this.story.tick(dt);
    if (this.herd) this.herd.tick(dt);
    for (const a of this.tickers.slice()) if (!a.dead) a.tick(dt);
    for (const p of this.people) p.tick(dt);
    for (let i = this.people.length - 1; i >= 0; i--) if (this.people[i].dead) { this.drop(this.people[i]); this.people.splice(i, 1); }
    hook('frame', this, dt);
    if (P) { audio.listener = P.eye.slice(); }
    if (this.mode === 'rps') this.rps.tick(dt);
    if (this.mode === 'laptop') this.laptop.tick(dt);
    for (const u of Object.values(this.uis)) if (u.tick) u.tick(dt);
  }

  render() {
    if (!this.scene || !this.player) return;
    // a feature can take the camera (the quest board): cameraOverride(camera) poses it; the hands are hidden then
    const over = this.cameraOverride;
    if (over) over(this.camera); else this.player.applyCamera(this.camera);
    this.vmCamera.position.copy(this.camera.position); this.vmCamera.quaternion.copy(this.camera.quaternion);
    const s = new THREE.Vector2(); this.renderer.getDrawingBufferSize(s);
    this.post.render(this.scene, this.camera, over ? null : this.vmScene, this.vmCamera, null, s.x, s.y);
    this.hud.update();
  }

  loop() {
    let last = performance.now();
    const frame = (now) => {
      requestAnimationFrame(frame);
      const dt = clamp((now - last) / 1000, 0, 0.05); last = Math.max(last, now);
      if (this.hold) return;
      this.pad.frame(dt);
      if (!this.travelling && this.scene && !this.paused) this.update(dt);
      if (!this.travelling) this.render();
    };
    requestAnimationFrame(frame);
  }

  // ------------------------------------------------------------------------------------------- input
  bindInput() {
    const c = this.renderer.domElement;
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === c;
      if (this.locked) this.showPaused(false);
      else if (this.mode === 'play' && this.started && !this.travelling) this.showPaused(true);
    });
    $('paused').addEventListener('mousedown', (e) => { if (!e.target.closest('#settings')) this.relock(); });
    const sens = $('set-sens'), outline = $('set-outline');
    sens.value = this.settings.sens; outline.checked = this.settings.outline;
    sens.addEventListener('input', () => { this.settings.sens = +sens.value; localStorage.setItem('ns-sens', sens.value); });
    outline.addEventListener('change', () => { this.settings.outline = this.post.outline = outline.checked; localStorage.setItem('ns-outline', outline.checked ? '1' : '0'); });
    document.addEventListener('mousemove', (e) => {
      if (this.locked && this.mode === 'play' && this.player) this.player.look(e.movementX, e.movementY);
    });
    document.addEventListener('mousedown', (e) => {
      if (!this.started || this.mode !== 'play' || !this.player) return;
      if (!this.locked) { if (e.target === c) this.relock(); return; }
      if (e.button === 0) this.player.useStarted();
    });
    document.addEventListener('mouseup', (e) => { if (e.button === 0 && this.player) this.player.useStopped(); });
    document.addEventListener('keydown', (e) => {
      if (!this.started) return;
      if (['Tab', 'Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
      if (this.mode === 'laptop') { this.laptop.key(e); return; }
      if (this.mode === 'rps') { this.rps.key(e); return; }
      const ui = this.uis[this.mode];
      if (ui) { ui.key && ui.key(e); return; }
      if (this.mode !== 'play' || !this.player || e.repeat) { if (e.repeat && this.mode === 'play') this.keys.add(e.code); return; }
      this.keys.add(e.code);
      const P = this.player;
      switch (e.code) {
        case 'KeyE': P.interactPressed(); break;
        case 'Digit1': P.tool(1); break;
        case 'Digit2': P.tool(2); break;
        case 'Digit3': P.tool(3); break;
        case 'Digit4': P.tool(4); break;
        case 'KeyC': case 'ControlLeft': P.toggleCrouch(); break;
        case 'Space': P.jump(); break;
        default: break;
      }
    });
    document.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => { this.keys.clear(); if (this.player) this.player.useStopped(); });
  }
}

// ============================================================================================ boot
const BUILD = '1';
function fatal(e) {
  console.error(e);
  const el = $('error'); el.hidden = false;
  el.textContent = 'Night Shift hit a problem loading.\n\n' + (e && (e.stack || e.message) || e);
}

async function boot() {
  // phones and tablets: no mouse to look with or keys to walk
  if (window.matchMedia && matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches) {
    $('loading').hidden = true; $('touch').hidden = false; return;
  }
  const G = new Game();
  window.ns = makeTestApi(G);
  const fill = $('load-fill'), text = $('load-text');
  loadState.onProgress = (d, t) => { fill.style.width = (100 * d / Math.max(1, t)).toFixed(0) + '%'; };
  try {
    for (const f of FEATURES) { try { await import(f); } catch (e) { console.warn('feature not loaded:', f, e.message); } }
    const manifest = await getJSON('assets/manifest.json?v=' + BUILD);
    for (const [name, lv] of Object.entries(LEVELS)) {
      if (name === 'plant') { lv.available = true; continue; }
      try { lv.available = (await fetch(lv.file, { method: 'HEAD' })).ok; } catch (e) { lv.available = false; }
    }
    text.textContent = 'Loading the plant...';
    await Promise.all([loadModels(manifest.meshes), loadRig(), audio.init([...new Set(SOUNDS.concat(manifest.sounds || []))])]);
    const startLevel = new URLSearchParams(location.search).get('level') || 'plant';
    await G.load(LEVELS[startLevel] ? startLevel : 'plant', (t) => { text.textContent = t; });
  } catch (e) { fatal(e); return; }
  $('loading').hidden = true;
  $('start').hidden = false;
  G.render();
  G.loop();
  $('start-btn').addEventListener('click', () => {
    $('start').hidden = true;
    G.started = true;
    audio.resume();
    audio.play2D('S_Hum', 0.5, 1, true);
    G.relock();
  });
}

// ============================================================================================ test hooks (headless checks)
function makeTestApi(G) {
  return {
    G, Stage, Tool,
    /** Run the simulation for secs of game time in fixed steps (headless browsers draw too slowly to play live). */
    run(secs, dt = 1 / 30) { const n = Math.round(secs / dt); for (let i = 0; i < n; i++) G.update(dt); G.render(); },
    start() { $('start').hidden = true; G.started = true; G.hold = true; },
    tp(x, y, z = 0, yaw = null) { G.player.place(x, y, z, yaw === null ? G.player.yaw : yaw, G.player.pitch); },
    look(x, y, z) {
      const e = G.player.eye, dx = x - e[0], dy = y - e[1], dz = z - e[2];
      G.player.yaw = Math.atan2(dy, dx) / D2R; G.player.pitch = Math.atan2(dz, Math.hypot(dx, dy)) / D2R;
    },
    stage(n) { G.story.setStage(n); },
    give(item, n = 1) { G.story.addItem(item, n); },
    equip(t) { G.story.owned.add(t); G.story.equip(t); },
    use(on) { if (on) G.player.useStarted(); else G.player.useStopped(); },
    interact() { G.player.interactPressed(); },
    photo() { G.player.photoCooldown = 0; G.player.takePhoto(); },
    who(name, dist = 300) {
      const p = G.people.find((q) => q.label === name || q.displayName === name || q.bodyName === name);
      if (!p) return false;
      const f = [Math.cos(p.yaw * D2R), Math.sin(p.yaw * D2R)];
      G.player.place(p.loc[0] + f[0] * dist, p.loc[1] + f[1] * dist, 0, p.yaw + 180);
      this.look(p.loc[0], p.loc[1], p.loc[2] + 130);
      return true;
    },
    cleanAll() { for (const p of G.poops) while (!p.isClean()) p.scrub(0.5); },
    rps(hand) { G.openRps(); if (hand !== undefined) G.rps.pick(hand); },
    laptop(tab) { if (tab === 'close') G.closeLaptop(); else G.openLaptop(tab); },
    travel(name, at) { return G.travel(name, at); },
    state() {
      const S = G.story, P = G.player;
      return { level: G.level, mode: G.mode, stage: S.stage, objective: S.objectiveText(), items: { ...S.items }, owned: [...S.owned], equipped: S.equipped,
        photos: S.photos.length, followers: S.followers, toasts: S.toasts.map((t) => t.text), loc: P.loc.map(Math.round), yaw: Math.round(P.yaw),
        focus: P.focusPrompt, action: P.actionLabel, people: G.people.map((p) => p.label) };
    },
  };
}

boot();
