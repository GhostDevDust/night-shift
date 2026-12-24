// The sewer grates and the Underground: a port of ANSGrate (NSGrate.cpp), the crouched-at-a-grate screen SNSGrate
// (NSUI.cpp), and OpenGrate / CloseGrate / TravelTo / PlayerTick / PlaceAtGrate (NSPlayerController.cpp), plus the
// stops part of UNSCarry (the tunnels: fast travel between grates you've been to, in this building or the other one).
// A grate is set into the floor over a real hole (the level's floor is cut round it): a black pit, still water, iron
// bars. When you're near and none of *them* is, a pair of eyes comes up under the bars, follows you and blinks; a
// second, smaller pair pokes up now and then. E crouches you down to talk and pass down what's pinned on your board.
// Unreal units throughout; actor origin = floor level at the middle of the hole.
import { THREE, CM, D2R, R2D, clamp, lerp, smooth, finterp, rand, randInt, setUE, ueMat, flatMat, hexLin, SHAPES, audio } from './core.js';
import { ACTORS, HOOKS } from './registry.js';
import { getQuests, CardState } from './quests.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
const dist2D = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const grates = [];

/** Merge cubes (UE-local transforms) into one mesh per material. */
function mergedBoxes(list) {
  const _m = new THREE.Matrix4(), P = [], N = [], I = [];
  for (const b of list) {
    const g = SHAPES.Cube.clone().applyMatrix4(ueMat(_m, b[0], b[1], b[2], 0, 0, 0, b[3] / 100, b[4] / 100, b[5] / 100));
    const o = P.length / 3;
    P.push(...g.attributes.position.array); N.push(...g.attributes.normal.array);
    for (const i of g.index.array) I.push(i + o);
    g.dispose();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  g.setIndex(I);
  return g;
}
const lam = (r, g, b) => new THREE.MeshLambertMaterial({ color: new THREE.Color(r, g, b) });
const EYE_WHITE = flatMat({ color: 'EFE6C2', glow: 2.2 });
const EYE_DARK = new THREE.MeshPhongMaterial({ color: new THREE.Color(0.008, 0.008, 0.009), specular: 0x666666, shininess: 80 });
const EYE_LID = lam(0.006, 0.007, 0.007);

// ================================================================================================ ANSGrate
class Grate {
  constructor(G, def) {
    this.G = G; this.label = def.label;
    const p = def.props || {};
    this.contact = p.contact || 'underground';
    this.size = p.size || 100;            // the grate: a whole floor tile over an 80 x 80 hole
    this.depth = p.depth || 95;           // down to the water
    this.seeRange = p.see_range || 800;   // they come up when you're this close (and it's the nearest grate)
    this.watchRange = p.watch_range || 420;   // ...and none of them is this close
    this.stopId = p.stop_id || ''; this.stopName = p.stop_name || ''; this.arriveYaw = p.arrive_yaw || 0;
    this.loc = def.loc.slice(); this.yaw = def.rot[1];
    this.talking = false; this.visited = false;
    this.up = 0; this.duckT = 0; this.seenT = 0; this.psstT = 0; this.pipT = 0; this.pipWant = 0; this.T = rand(0, 10); this.wasUp = 0;
    this.speaker = 0; this.sayQ = []; this.sayT = 0; this.duckAfter = false;
    this.objs = [];
    this.build();
    this.focus = { at: [this.loc[0], this.loc[1], this.loc[2] + 1.75], r: this.size * 0.5 };
    grates.push(this);
  }

  // ------------------------------------------------------------------------------------------- building it
  build() {
    const G = this.G, D = this.depth;
    this.root = new THREE.Group();
    setUE(this.root, this.loc[0], this.loc[1], this.loc[2], 0, this.yaw, 0);
    // the pit: black walls lining the hole in the floor, and still, dark water at the bottom
    const H = 38.5, Zc = -D * 0.5 + 0.1;
    const pit = new THREE.Mesh(mergedBoxes([[H, 0, Zc, 1, H * 2 + 1, D + 0.2], [-H, 0, Zc, 1, H * 2 + 1, D + 0.2],
      [0, H, Zc, H * 2 + 1, 1, D + 0.2], [0, -H, Zc, H * 2 + 1, 1, D + 0.2]]), lam(0.006, 0.007, 0.007));
    pit.receiveShadow = true;
    const water = new THREE.Mesh(mergedBoxes([[0, 0, -D + 1, H * 2, H * 2, 2]]), flatMat({ color: '0C1612' }));
    // the grate: a heavy iron frame, slats one way, one bar across
    const S = this.size, F = Math.max(7, (S - 80) * 0.5), In = S - F * 2, N = 6;
    const bars = [[0, S * 0.5 - F * 0.5, 1.75, S, F, 3.5], [0, -S * 0.5 + F * 0.5, 1.75, S, F, 3.5],
      [S * 0.5 - F * 0.5, 0, 1.75, F, S, 3.5], [-S * 0.5 + F * 0.5, 0, 1.75, F, S, 3.5]];
    for (let k = 1; k <= N; k++) bars.push([0, -In * 0.5 + In * k / (N + 1), 1.6, In + 1, 2.4, 3]);
    bars.push([0, 0, 1.1, 2.4, In + 1, 2.2]);
    const iron = new THREE.Mesh(mergedBoxes(bars), flatMat({ color: '3A3430' }));
    iron.castShadow = true; iron.receiveShadow = true;
    this.root.add(pit, water, iron);
    G.scene.add(this.root); this.objs.push(this.root);
    // the eyes: one pair always, a second smaller pair that pokes up now and then
    this.pair = [this.buildEyes([-6, 8, 0], 1.9), this.buildEyes([16, -17, 0], 1.45)];
  }

  buildEyes(home, sc) {
    const E = { home, scale: sc, out: 0, blink: 0, nextBlink: rand(1.5, 4), squint: 0, lids: [], world: this.loc.slice() };
    E.root = new THREE.Group();
    for (let i = 0; i < 2; i++) {
      const Y = (i === 0 ? -3.3 : 3.3) * sc;
      const P = (mat, x, y, z, sx, sy, sz) => { const m = new THREE.Mesh(SHAPES.Sphere, mat); setUE(m, x, y, z, 0, 0, 0, sx, sy, sz); m.castShadow = false; E.root.add(m); return m; };
      P(EYE_WHITE, 0, Y, 0, 0.05 * sc, 0.05 * sc, 0.044 * sc);
      P(EYE_DARK, 1.9 * sc, Y, -0.3 * sc, 0.022 * sc, 0.022 * sc, 0.022 * sc);
      E.lids.push({ m: P(EYE_LID, 0.45 * sc, Y, 4.2 * sc, 0.055 * sc, 0.055 * sc, 0.055 * sc), x: 0.45 * sc, y: Y });
    }
    E.root.visible = false;
    this.G.scene.add(E.root); this.objs.push(E.root);
    return E;
  }

  // ------------------------------------------------------------------------------------------- looking around
  contactIndex() { const Q = this.G.quests; return Q ? Q.findContact(this.contact) : -1; }
  /** Where you stand after coming up through this grate (feet), and which way you face (at the grate). */
  arrivalPoint() { return [this.loc[0] + Math.cos(this.arriveYaw * D2R) * 140, this.loc[1] + Math.sin(this.arriveYaw * D2R) * 140, this.loc[2]]; }
  eyesUp() { return this.up > 0.8; }
  /** Where the first pair of eyes is (to look at while you talk). */
  eyesAt() { return this.pair[0].world.slice(); }
  watched() {
    for (const p of this.G.people) {
      if (p.dead || p.human || p.isGrabbed()) continue;
      if (dist2D(p.loc, this.loc) < this.watchRange) return true;
    }
    return false;
  }
  nearestToPlayer(P) {
    if (!P) return false;
    const mine = dist2D(P.loc, this.loc);
    for (const g of grates) if (g !== this && g.G === this.G && dist2D(P.loc, g.loc) < mine) return false;
    return true;
  }
  /** Sink out of sight for a while. */
  duck(secs) { this.duckT = Math.max(this.duckT, secs); }
  /** Who's talking: 0 the first pair, 1 the second (it comes up to talk). */
  setSpeaker(who) { this.speaker = who; if (who === 1) this.pipWant = 1; }
  /** Say these as subtitles one after another (out in the plant, not in a talk). */
  whisper(lines, thenDuck = false) { this.sayQ = lines.slice(); this.sayT = 0; this.duckAfter = thenDuck; }
  beginTalk() { this.talking = true; this.sayQ = []; this.sayT = 0; this.speaker = 0; }
  endTalk() { this.talking = false; this.pipWant = 0; this.pipT = rand(6, 12); this.psstT = 45; }

  poseEyes(E, dt, lookAt, talkingNow) {
    const show = E.out > 0.02;
    E.root.visible = show;
    if (!show) return;
    // up from the black water to just under the bars, bobbing a little (more when they're the one talking)
    const bob = Math.sin(this.T * 1.7 + E.home[0]) * 0.8 + (talkingNow ? Math.sin(this.T * 9) * 0.5 : 0);
    // lurking a little way down; right up under the bars when they're talking to you
    const top = this.talking ? -1.5 - 2.4 * E.scale : -6 - 4.5 * E.scale;
    const z = lerp(-this.depth + 14, top, smooth(E.out)) + bob;
    const c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R);
    const W = E.world;
    W[0] = this.loc[0] + E.home[0] * c - E.home[1] * s; W[1] = this.loc[1] + E.home[0] * s + E.home[1] * c; W[2] = this.loc[2] + E.home[2] + z;
    // face whoever they're watching, level
    const dx = lookAt[0] - W[0], dy = lookAt[1] - W[1], dz = lookAt[2] - W[2], dl = Math.hypot(dx, dy, dz) || 1;
    setUE(E.root, W[0], W[1], W[2], Math.asin(clamp(dz / dl, -1, 1)) * R2D, Math.atan2(dy, dx) * R2D, 0);
    // blinks, and lids that sit a bit lower when they're wary
    E.nextBlink -= dt;
    if (E.nextBlink <= 0) { E.blink = 1; E.nextBlink = rand(talkingNow ? 1.2 : 2, talkingNow ? 3 : 5.5); }
    E.blink = Math.max(0, E.blink - dt * 7);
    const close = Math.max(Math.sin(E.blink * Math.PI), E.squint), ls = 0.055 * E.scale;
    for (const L of E.lids) setUE(L.m, L.x, L.y, lerp(4.2, 0.2, close) * E.scale, 0, 0, 0, ls, ls, ls);
  }

  tick(dt) {
    const G = this.G, Q = G.quests, S = G.story;
    this.T += dt;
    const CI = this.contactIndex(), K = Q ? Q.contacts[CI] : null;
    const ready = !!(Q && Q.contactReady(CI));
    const P = G.player;
    const cam = P ? P.eye : [this.loc[0], this.loc[1], this.loc[2] + 150];
    const D = P ? dist2D(P.loc, this.loc) : 1e9;
    const watched = this.watched();
    this.duckT = Math.max(0, this.duckT - dt);
    this.psstT = Math.max(0, this.psstT - dt);
    // been here: it's a stop on the tunnels now
    if (!this.visited && P && D < 380 && this.stopId && G.carry) {
      G.carry.visit(this.stopId, this.stopName || this.stopId, G.level);
      this.visited = true;
    }

    // one of them walked up mid-talk: they're gone
    if (this.talking && watched && K) {
      closeGrate(G);
      this.whisper(K.company.length > 0 ? K.company : [{ who: 0, say: 'Company. GO.' }]);
      this.duck(8);
    }

    const want = ready && (this.talking || (P && this.nearestToPlayer(P) && D < this.seeRange && this.duckT <= 0 && !watched));
    this.up = finterp(this.up, want ? 1 : 0, dt, want ? 2.2 : 5);
    if (this.wasUp > 0.6 && this.up <= 0.6) audio.play('S_Bubble', this.loc[0], this.loc[1], this.loc[2] - 60, 0.5, 0.6, 900);
    // the second pair: up while it's in the talk, otherwise a peek now and then
    if (!this.talking && this.up > 0.9) {
      this.pipT -= dt;
      if (this.pipT <= 0) { this.pipWant = this.pipWant > 0.5 ? 0 : 1; this.pipT = this.pipWant > 0.5 ? rand(2, 3.5) : rand(6, 12); }
    }
    const [A, B] = this.pair;
    A.out = this.up;
    B.out = finterp(B.out, this.up > 0.5 && this.pipWant > 0.5 ? 1 : 0, dt, 3);
    A.squint = this.talking ? 0 : clamp((450 - D) / 450, 0, 0.35);     // wary of you up close until they know you
    if (K && K.met) A.squint = 0;
    this.poseEyes(A, dt, cam, this.talking && this.speaker === 0);
    this.poseEyes(B, dt, cam, this.talking && this.speaker === 1);

    // lines said out in the plant
    if (this.sayQ.length > 0 || this.sayT > 0) {
      this.sayT -= dt;
      if (this.sayT <= 0 && this.sayQ.length > 0) {
        const L = this.sayQ.shift();
        this.setSpeaker(L.who);
        const secs = clamp(1.2 + L.say.length * 0.055, 2, 5.5);
        if (Q) Q.subtitle(Q.speakerName(CI, L.who), L.say, secs);
        audio.play('S_Psst', this.loc[0], this.loc[1], this.loc[2], 0.55, L.who === 1 ? rand(1.15, 1.3) : rand(0.85, 1), 1400);
        this.sayT = secs;
      } else if (this.sayT <= 0 && this.sayQ.length === 0) {
        this.sayT = 0;
        if (!this.talking) this.pipWant = 0;
        if (this.duckAfter) { this.duck(6); this.duckAfter = false; }
      }
    }

    if (ready && P && !this.talking && this.up > 0.9 && K) {
      // the first time you actually look at them
      if (!K.spotted) {
        const at = this.eyesAt(), to = [at[0] - cam[0], at[1] - cam[1], at[2] + 14 - cam[2]], dist = Math.hypot(to[0], to[1], to[2]);
        const f = P.forward();
        let looking = dist < 700 && (to[0] * f[0] + to[1] * f[1] + to[2] * f[2]) / dist > 0.9;
        if (looking) looking = G.lineOfSight(cam, [at[0], at[1], at[2] + 16]);
        this.seenT = looking ? this.seenT + dt : 0;
        if (this.seenT > 0.45 && Q.onSeen(CI)) { this.whisper(K.spottedLines, true); this.pipWant = 1; }
      } else if (K.met && this.wasUp <= 0.85 && this.psstT <= 0 && this.sayQ.length === 0 && K.psst.length > 0) {
        // later on, a little hello when you come by
        this.whisper([{ who: 0, say: K.psst[randInt(0, K.psst.length - 1)] }]);
        this.psstT = 45;
      }
    }
    this.wasUp = this.up;
  }

  // ------------------------------------------------------------------------------------------- interact
  prompt() {
    const Q = this.G.quests, K = Q && Q.contacts[this.contactIndex()];
    if (!K || !K.met) return 'Crouch down and talk to the eyes';
    if (Q.cards.some((c) => c.state === CardState.Pinned && !c.passed)) return 'Pass something down the grate';
    return 'Talk to the Underground';
  }
  canInteract() { return this.eyesUp() && !this.talking; }
  interact() { openGrate(this.G, this); }

  destroy() {
    for (const o of this.objs) if (this.G.scene) this.G.scene.remove(o);
    const i = grates.indexOf(this); if (i >= 0) grates.splice(i, 1);
  }
}

// ================================================================================================ SNSGrate (crouched at the grate)
class GrateScreen {
  constructor(G) {
    this.G = G; this.root = $('grate'); this.grate = null;
    this.queue = []; this.at = -1; this.menu = false; this.tunnels = false; this.intro = false; this.note = '';
    this.known = new Set(); this.menuCards = []; this.tunnelStops = [];
    this.root.innerHTML = '<div class="g-title hand"></div><div class="g-body"></div>';
    this.title = this.root.querySelector('.g-title'); this.body = this.root.querySelector('.g-body');
    this.root.addEventListener('mousedown', (e) => { if (this.grate && !this.menu) { e.preventDefault(); this.next(); } });
    this.root.addEventListener('contextmenu', (e) => e.preventDefault());
  }
  get isOpen() { return !!this.grate; }
  Q() { return this.G.quests; }
  contact() { return this.grate ? this.grate.contactIndex() : -1; }

  open(grate) {
    this.grate = grate; this.root.hidden = false;
    this.menu = false; this.tunnels = false; this.intro = false; this.note = '';
    const Q = this.Q(), C = this.contact();
    this.known = new Set();
    if (Q) Q.cards.forEach((c, i) => { if (c.state !== CardState.Hidden) this.known.add(i); });
    this.updateTitle();
    if (!Q || !Q.contacts[C]) { this.say([{ who: 0, say: '...' }]); return; }
    const K = Q.contacts[C];
    if (!K.met && K.intro.length > 0) { this.intro = true; this.say(K.intro); }
    else this.say([{ who: 0, say: K.hello.length > 0 ? K.hello[randInt(0, K.hello.length - 1)] : 'Got something for us?' }]);
  }
  hide() { this.grate = null; this.root.hidden = true; }
  updateTitle() {
    const Q = this.Q(), K = Q && Q.contacts[this.contact()];
    const t = K && K.met ? 'the Underground' : '...down in the drain';
    if (this.title.textContent !== t) this.title.textContent = t;
  }

  say(lines) { this.queue = lines.slice(); this.at = -1; this.menu = false; this.next(); }
  next() {
    if (this.menu || !this.grate) return;
    this.at++;
    if (this.at >= this.queue.length) {
      const Q = this.Q();
      if (this.intro && Q) { this.intro = false; Q.onTalked(this.contact()); }
      this.catchNotes();
      this.showMenu();
      return;
    }
    const L = this.queue[this.at], g = this.grate;
    g.setSpeaker(L.who);
    audio.play('S_Psst', g.loc[0], g.loc[1], g.loc[2], 0.5, L.who === 1 ? rand(1.15, 1.3) : rand(0.85, 1), 1400);
    this.rebuild();
  }
  catchNotes() {
    const Q = this.Q();
    if (!Q) return;
    Q.cards.forEach((c, i) => {
      if (c.state === CardState.Hidden || this.known.has(i)) return;
      this.known.add(i);
      if (c.state === CardState.Known) this.note = `Mental note:  "${c.text}"`;
    });
  }
  showMenu() {
    this.menu = true;
    const Q = this.Q();
    this.menuCards = [];
    if (Q) {
      Q.cards.forEach((c, i) => { if (c.state === CardState.Pinned) this.menuCards.push(i); });
      this.menuCards.sort((a, b) => Q.cards[a].knownAt - Q.cards[b].knownAt);
    }
    this.rebuild();
  }
  passCard(card) {
    const Q = this.Q(), C = Q && Q.cards[card];
    if (!this.menu || !C || C.state !== CardState.Pinned || C.passed) return;
    const r = Q.passAlong(this.contact(), card);
    audio.play2D('S_Pickup', 0.4, r.useful ? 1.1 : 0.8);
    this.note = '';
    this.say(r.lines);
  }
  elsewhere() {
    const C = this.G.carry, here = this.grate ? this.grate.stopId : '';
    return !!(C && C.stops.some((s) => s.id !== here));
  }
  openTunnels() { if (this.menu && this.elsewhere()) { this.tunnels = true; this.rebuild(); } }

  rebuild() {
    const Q = this.Q(), C = this.contact();
    const kp = (k, what) => `<span class="kp"><span class="key light">${esc(k)}</span>${esc(what)}</span>`;
    let h = '';
    this.updateTitle();
    if (!this.menu && this.queue[this.at]) {
      const L = this.queue[this.at];
      h = `<div class="g-who">${esc(Q ? Q.speakerName(C, L.who) : '???')}</div><div class="g-say">${esc(L.say)}</div>
        <div class="g-keys">${kp('Click / Space', 'go on')}${kp('Esc', 'leave')}</div>`;
    } else if (this.tunnels) {
      // the Underground's tunnels: every grate you've been to, in either building
      const here = this.grate ? this.grate.stopId : '', stops = this.G.carry ? this.G.carry.stops : [];
      this.tunnelStops = [];
      let btns = '';
      stops.forEach((st) => {
        const isHere = st.id === here, n = this.tunnelStops.push(st.id);
        btns += `<button class="btn" data-stop="${esc(st.id)}" ${isHere ? 'disabled' : ''}><span class="n">${n}</span><span class="t">${esc(st.name)}</span>${isHere ? '<span class="h">you\'re here</span>' : ''}</button>`;
      });
      h = `<div class="g-who">${esc(Q ? Q.speakerName(C, 0) : 'Mole')}</div>
        <div class="g-say small g-where">Where to? Down here it's all one place. Stay close and mind the drop.</div>
        <div class="g-cards">${btns}</div>
        <div class="g-btns"><button class="btn grey" data-back>Never mind.&nbsp;&nbsp; <span class="kb-only">[Esc]</span><span class="pad-only">[B]</span></button></div>`;
    } else {
      if (this.note) h += `<div class="g-note hand">${esc(this.note)}</div>`;
      if (this.menuCards.length === 0) {
        const K = Q && Q.contacts[C];
        const empty = K && K.empty.length > 0 ? K.empty[0] : 'Nothing written down? Pin it on your board first, then bring it here.';
        h += `<div class="g-who">${esc(Q ? Q.speakerName(C, 0) : '???')}</div><div class="g-say small">${esc(empty)}</div>`;
      } else {
        h += '<div class="g-ask">Pass something down the grate:</div><div class="g-cards">';
        this.menuCards.forEach((card, k) => {
          const cd = Q.cards[card];
          h += `<button class="btn" data-card="${card}" ${cd.passed ? 'disabled' : ''}><span class="n">${k + 1}</span><span class="t">${esc(cd.isPhoto ? `Photo: ${cd.text}` : cd.text)}</span>${cd.passed ? '<span class="p">passed down</span>' : ''}</button>`;
        });
        h += '</div>';
      }
      // the tunnels, once there's somewhere else to go
      h += `<div class="g-btns">${this.elsewhere() ? '<button class="btn sewer" data-tunnels>Take the tunnels...&nbsp;&nbsp; <span class="kb-only">[T]</span></button>' : ''}
        <button class="btn grey" data-close>That's all. Back to work.&nbsp;&nbsp; <span class="kb-only">[Esc]</span><span class="pad-only">[B]</span></button></div>`;
    }
    this.body.innerHTML = h;
    const on = (sel, fn) => this.body.querySelectorAll(sel).forEach((b) => { b.onclick = (e) => { e.stopPropagation(); fn(b); }; });
    on('[data-card]', (b) => this.passCard(+b.dataset.card));
    on('[data-stop]', (b) => travelTo(this.G, b.dataset.stop));
    on('[data-back]', () => { this.tunnels = false; this.rebuild(); });
    on('[data-tunnels]', () => this.openTunnels());
    on('[data-close]', () => closeGrate(this.G));
  }

  key(e) {
    if (!this.grate || e.repeat) return;
    const k = e.code;
    if (this.tunnels && k === 'Escape') { this.tunnels = false; this.rebuild(); return; }
    if (k === 'Escape' || k === 'Tab' || k === 'KeyE') { closeGrate(this.G); return; }
    if (this.menu && !this.tunnels && k === 'KeyT') { this.openTunnels(); return; }
    const n = /^Digit([1-9])$/.exec(k);
    if (this.tunnels) { if (n && this.tunnelStops[+n[1] - 1]) travelTo(this.G, this.tunnelStops[+n[1] - 1]); return; }
    if (!this.menu && (k === 'Space' || k === 'Enter')) { this.next(); return; }
    if (n && this.menu && this.menuCards[+n[1] - 1] !== undefined) this.passCard(this.menuCards[+n[1] - 1]);
  }
  tick() { if (this.grate) this.updateTitle(); }
}

// ================================================================================================ OpenGrate / CloseGrate
let screen = null;
function getScreen(G) {
  if (!screen) { screen = new GrateScreen(G); G.uis.grate = screen; }
  return screen;
}

export function openGrate(G, grate) {
  if (!grate || G.mode !== 'play' || travel.phase !== 0) return;
  grate.beginTalk();
  G.enterUI('grate');
  const P = G.player;
  if (P) { P.inputLocked = true; const a = grate.eyesAt(); P.kneel([a[0], a[1], a[2] + 10]); }
  if (G.story) { G.story.pauseToasts = true; G.story.showPhoto = -1; G.story.showPhotoT = 0; }   // the whole HUD goes (SetHudVisible)
  if (G.hud) G.hud.setVisible(false);
  getScreen(G).open(grate);
}

export function closeGrate(G) {
  const sc = getScreen(G), g = sc.grate;
  if (!g) return;
  sc.hide();
  g.endTalk();
  if (G.story) G.story.pauseToasts = false;
  if (G.player) G.player.standUp();
  if (G.hud) G.hud.setVisible(true);
  G.leaveUI(0.45);
}

// ================================================================================================ the tunnels
const travel = { phase: 0, t: 0, stop: '', place: false };

/** Down through the grate to another stop (this building or the other one). */
export function travelTo(G, stopId) {
  const C = G.carry;
  if (!C || travel.phase !== 0 || !C.findStop(stopId)) return;
  closeGrate(G);
  travel.stop = stopId; travel.phase = 1; travel.t = 0;
  if (G.player) G.player.inputLocked = true;
  audio.play2D('S_Bubble', 0.6, 0.55);
}

/** Put the janitor next to grate stopId (true: done, or there's no such grate here and he stays put). */
function placeAtGrate(G, stopId) {
  const P = G.player;
  if (!P) return false;
  const g = grates.find((x) => x.G === G && x.stopId === stopId);
  if (!g) return true;
  const a = g.arrivalPoint();
  P.place(a[0], a[1], a[2], g.arriveYaw + 180, -30);
  g.duck(0);
  return true;
}

function tickTravel(G, dt) {
  if (travel.phase === 0) return;
  const S = G.story, C = G.carry, P = G.player;
  travel.t += dt;
  if (P) P.inputLocked = true;
  if (travel.phase === 1) {
    // down through the grate: fade out, a squelch or two in the dark
    S.travelBlack = clamp(travel.t / 0.7, 0, 1);
    if (travel.t > 0.45 && travel.t - dt <= 0.45) audio.play2D('S_Step1', 0.5, 0.6);
    if (travel.t >= 1.4) {
      const stop = C && C.findStop(travel.stop);
      if (stop && stop.level && stop.level !== G.level) {
        // the other building: it loads, and comes up at this grate (see levelReady)
        travel.phase = 0;
        G.travel(stop.level, travel.stop);
        return;
      }
      travel.place = true; travel.phase = 2; travel.t = 0;
    }
  }
  if (travel.phase === 2) {
    if (travel.place && P) { travel.place = !placeAtGrate(G, travel.stop); audio.play2D('S_Clank', 0.35, 1.4); }
    S.travelBlack = clamp(1 - (travel.t - 0.5) / 0.8, 0, 1);
    if (travel.t >= 1.3 && !travel.place) {
      travel.phase = 0;
      S.travelBlack = 0; S.pauseToasts = false;
      if (P) P.inputLocked = false;
      const stop = C && C.findStop(travel.stop);
      if (stop) S.toast(`Up through the grate: ${stop.name}`, [0.6, 1, 0.7], 4);
    }
  }
}

// ================================================================================================ registration
ACTORS.NSGrate = (G, def) => { getQuests(G); getScreen(G); return new Grate(G, def); };

HOOKS.frame.push((G, dt) => tickTravel(G, dt));
HOOKS.levelReady.push((G) => {
  // came up out of the tunnels: start black, find the grate, fade in
  const C = G.carry;
  if (C && C.arriveAt) {
    travel.stop = C.arriveAt; C.arriveAt = '';
    travel.phase = 2; travel.t = 0; travel.place = true;
    if (G.story) { G.story.travelBlack = 1; G.story.pauseToasts = true; }
    placeAtGrate(G, travel.stop);
    audio.play2D('S_Clank', 0.35, 1.4);
    travel.place = false;
    if (G.player) G.player.inputLocked = true;
  }
});
HOOKS.levelGone.push((G) => {
  if (screen && screen.grate) { screen.hide(); G.mode = 'play'; if (G.story) G.story.pauseToasts = false; if (G.hud) G.hud.setVisible(true); }
  for (const g of grates.slice()) if (g.G === G) g.destroy();
});

/** For tests: the grates in this level (west to east), open one, the screen, the tunnels. */
if (typeof window !== 'undefined') {
  window.nsGrate = {
    list: () => grates.slice().sort((a, b) => a.loc[0] - b.loc[0]),
    open: (G, g) => openGrate(G, g), close: (G) => closeGrate(G), screen: () => screen,
    travelTo: (G, id) => travelTo(G, id), travel,
    visitAll: (G) => { for (const g of grates) if (g.stopId) G.carry.visit(g.stopId, g.stopName || g.stopId, G.level); },
  };
}
