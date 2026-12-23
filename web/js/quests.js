// The quest board's brain: a port of UNSQuests (NSQuests.cpp). Questlines and their cards (notes and photos), the
// conversations you can overhear out on the floor, photo leads, and the contacts you pass what you know to (the
// Underground, behind the sewer grates). Data: web/data/quests/*.json (Data/quests copied by Tools/export_web.py,
// listed in assets/manifest.json; the format is docs/QUESTS.md).
// One Quests lives for the whole session (G.quests) and carries between buildings: what you know stays known.
// Anything bound to a level (who's talking) is looked up again on every levelReady. Unreal units throughout.
import { audio, getJSON, clamp, randInt, D2R } from './core.js';
import { HOOKS } from './registry.js';
import { Stage } from './story.js';

/** Hidden: you don't know it yet. Known: in your head (or your pocket), pin it on the board. Pinned: on the board. */
export const CardState = { Hidden: 0, Known: 1, Pinned: 2 };

const base = (f) => f.split('/').pop().toLowerCase();
const dist2D = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const YELLOW = [1, 0.85, 0.3], GREEN = [0.7, 1, 0.6];

// ------------------------------------------------------------------------------------------------ the data
let DATA = [];
try {
  const man = await getJSON('assets/manifest.json?v=1');
  const files = (man.quests || []).slice().sort((a, b) => (base(a) < base(b) ? -1 : base(a) > base(b) ? 1 : 0));
  DATA = (await Promise.all(files.map((f) => getJSON(f + '?v=1').then((json) => ({ file: f, json }))
    .catch((e) => { console.warn("quests: can't read", f, '(bad JSON?)', e.message); return null; })))).filter(Boolean);
} catch (e) { console.warn('quests: no quest data', e.message); }

const str = (o, k, d = '') => (o && typeof o[k] === 'string' ? o[k] : o && typeof o[k] === 'number' ? String(o[k]) : d);
const num = (o, k, d) => (o && typeof o[k] === 'number' ? o[k] : d);
const strs = (o, k) => (o && Array.isArray(o[k]) ? o[k].map((v) => String(v)) : []);
const objs = (o, k) => (o && Array.isArray(o[k]) ? o[k].filter((v) => v && typeof v === 'object' && !Array.isArray(v)) : []);
const lines = (o, k) => objs(o, k).map((l) => ({ who: Math.trunc(num(l, 'who', 0)), say: str(l, 'say') }));

// ================================================================================================ UNSQuests
export class Quests {
  constructor(G) {
    this.G = G;
    this.cards = []; this.quests = []; this.convos = []; this.contacts = [];
    this.seq = 0;                       // order things were learned in
    this.banner = ''; this.bannerT = 0; // board announcements ("NEW QUEST: Cow 221")
    this.subWho = ''; this.subLine = ''; this.subT = 0;   // subtitle (the HUD shows it)
    this.boardOpen = false;             // conversations don't start while you're at the board
    for (const d of DATA) this.loadFile(d.file, d.json);
    console.log(`quests: ${this.quests.length} questlines, ${this.cards.length} cards, ${this.convos.length} conversations`);
  }

  // ------------------------------------------------------------------------------------------- loading
  loadFile(path, root) {
    if (!root || typeof root !== 'object') { console.warn("quests: can't read", path, '(bad JSON?)'); return; }
    const Q = { id: '', title: '', solvedLine: '', steps: [], started: false, onBoard: false, solved: false, startedAt: 0 };
    Q.id = str(root, 'id', base(path).replace(/\.json$/, ''));
    Q.title = str(root, 'title', Q.id);
    Q.solvedLine = str(root, 'solved');
    for (const s of objs(root, 'objectives')) Q.steps.push({ until: str(s, 'until'), text: str(s, 'text') });

    for (const o of objs(root, 'cards')) {
      const C = {
        id: str(o, 'id'), quest: Q.id, isPhoto: str(o, 'kind', 'note') === 'photo',
        text: str(o, 'text'), detail: str(o, 'detail'), found: str(o, 'found'),
        paper: str(o, 'paper', 'yellow'), ink: str(o, 'ink', 'blue'),
        heard: '', photoOf: '', photoRange: 800, after: '', seen: '', talked: '', passedOf: '',
        at: [0, 0], hasAt: false, tilt: num(o, 'tilt', 0), links: strs(o, 'links'),
        state: CardState.Hidden, photo: -1, knownAt: 0, passed: false,
      };
      if (Array.isArray(o.at) && o.at.length >= 2) { C.at = [+o.at[0] || 0, +o.at[1] || 0]; C.hasAt = true; }
      const L = o.learn && typeof o.learn === 'object' ? o.learn : null;
      if (L) {
        C.heard = str(L, 'heard'); C.photoOf = str(L, 'photo'); C.photoRange = num(L, 'range', C.photoRange);
        C.after = str(L, 'after'); C.seen = str(L, 'seen'); C.talked = str(L, 'talked'); C.passedOf = str(L, 'passed');
      }
      if (!C.id) { console.warn('quests: a card in', path, 'has no id'); continue; }
      this.cards.push(C);
    }

    for (const o of objs(root, 'conversations')) {
      this.convos.push({
        id: str(o, 'id'), quest: Q.id, speakers: strs(o, 'speakers'), names: strs(o, 'names'), requires: strs(o, 'requires'),
        hear: num(o, 'hear', 650), spread: num(o, 'spread', 520), tooClose: str(o, 'too_close', 'Do you MIND, custodian?'),
        lines: lines(o, 'lines'),
        // runtime
        state: 'Waiting', line: -1, lineT: 0, cool: 0, metT: 0, checkT: 0, who: [],
      });
    }

    for (const o of objs(root, 'contacts')) {
      const K = {
        id: str(o, 'id'), quest: Q.id, names: strs(o, 'names'), requires: strs(o, 'requires'),
        spottedLines: lines(o, 'spotted'), intro: lines(o, 'intro'), company: lines(o, 'company'),
        psst: strs(o, 'psst'), hello: strs(o, 'hello'), shrug: strs(o, 'shrug'), empty: strs(o, 'empty'),
        takes: objs(o, 'takes').map((t) => ({ card: str(t, 'card'), lines: lines(t, 'lines') })),
        // reaching out once, up the drains (`call`), and where that and the first talk move the story (`story`)
        call: lines(o, 'call'), story: (o.story && typeof o.story === 'object') ? o.story : {},
        spotted: false, met: false, called: false, callT: 0,
      };
      if (K.names.length === 0) K.names.push('???');
      this.contacts.push(K);
    }
    this.quests.push(Q);
  }

  findCard(id) { return this.cards.findIndex((c) => c.id === id); }
  findQuest(id) { return this.quests.findIndex((q) => q.id === id); }
  /** Index of a contact by id, or -1 (the bank mission reads contacts[i].met). */
  findContact(id) { return this.contacts.findIndex((c) => c.id === id); }
  findConvo(id) { return this.convos.findIndex((c) => c.id === id); }

  /** A new level is up: nothing level-bound carries (who's talking, subtitles, the board banner). */
  levelReady() {
    this.subT = 0; this.subWho = ''; this.subLine = '';
    this.banner = ''; this.bannerT = 0;
    this.boardOpen = false;
    for (const C of this.convos) {
      C.who = [];
      if (C.state !== 'Done') { C.state = 'Waiting'; C.line = -1; C.lineT = 0; C.cool = 0; C.metT = 0; C.checkT = 0; }
    }
  }

  // ------------------------------------------------------------------------------------------- cards
  /** Learned it out in the plant: it's on your mind (or in your pocket) until you pin it on the board. */
  learn(i, photo = -1, quiet = false) {
    const C = this.cards[i];
    if (!C || C.state !== CardState.Hidden) return;
    C.state = CardState.Known;
    C.photo = photo;
    C.knownAt = ++this.seq;
    const Q = this.quests[this.findQuest(C.quest)];
    if (Q && !Q.started) { Q.started = true; Q.startedAt = C.knownAt; }
    if (quiet) return;
    const S = this.G.story;
    if (S) {
      if (C.found) S.toast(C.found, GREEN, 5);
      S.toast(C.isPhoto ? 'Evidence! Pin it on your quest board.' : `Mental note:  "${C.text}"`, YELLOW, 5);
    }
    audio.play2D('S_Sparkle', 0.5, 0.8);
  }

  /** Known but not on the board yet, oldest first (card indices). */
  pending() {
    const out = [];
    this.cards.forEach((c, i) => { if (c.state === CardState.Known) out.push(i); });
    return out.sort((a, b) => this.cards[a].knownAt - this.cards[b].knownAt);
  }
  numPending() { return this.pending().length; }
  numPinned() { return this.cards.reduce((n, c) => n + (c.state === CardState.Pinned ? 1 : 0), 0); }

  /** On the board now (the board calls this as the pin goes in). Cards it makes you think of become Known. */
  pin(i) {
    const C = this.cards[i];
    if (!C || C.state === CardState.Pinned) return;
    C.state = CardState.Pinned;
    // standing back and looking at it: what does it make you think of?
    this.cards.forEach((k, j) => { if (k.state === CardState.Hidden && k.after && k.after === C.id) this.learn(j, -1, true); });
    this.updateQuests();
  }

  updateQuests() {
    for (const Q of this.quests) {
      let any = false, all = true;
      for (const C of this.cards) {
        if (C.quest !== Q.id) continue;
        any = any || C.state === CardState.Pinned;
        all = all && C.state === CardState.Pinned;
      }
      if (any && !Q.onBoard) { Q.onBoard = true; this.banner = `NEW QUEST:  ${Q.title}`; this.bannerT = 3.5; }
      if (any && all && !Q.solved) { Q.solved = true; this.banner = `SOLVED:  ${Q.title}`; this.bannerT = 4; }
    }
  }

  /** Things a quest can ask to photograph: actors tagged like the Unreal ones (every cow is "cow:<ear tag>"). */
  tagged(tag) {
    const G = this.G, out = [];
    const has = (a) => a && !a.dead && a.tags && a.tags.includes(tag) && !out.includes(a);
    if (G.herd) for (const c of G.herd.cows) if (has(c)) out.push(c);
    if (G.actors) for (const a of G.actors.values()) if (has(a)) out.push(a);
    for (const p of G.people || []) if (has(p)) out.push(p);
    return out;
  }

  /** The Polaroid just took photo n from eye looking along fwd: is anything a quest wants in it? */
  onPhoto(photo, eye, fwd) {
    const G = this.G, S = G.story;
    const cone = Math.cos(31 * D2R);
    this.cards.forEach((C, i) => {
      if (C.state !== CardState.Hidden || !C.photoOf) return;
      let got = false;
      for (const A of this.tagged(C.photoOf)) {
        const b = A.bounds ? A.bounds() : { origin: [A.loc[0], A.loc[1], (A.loc[2] || 0) + 60], ext: [60, 60, 60] };
        // the middle and the top of it: either one in plain view counts
        for (const P of [b.origin, [b.origin[0], b.origin[1], b.origin[2] + b.ext[2] * 0.6]]) {
          const to = [P[0] - eye[0], P[1] - eye[1], P[2] - eye[2]], d = Math.hypot(to[0], to[1], to[2]);
          if (d > C.photoRange || d < 1 || (to[0] * fwd[0] + to[1] * fwd[1] + to[2] * fwd[2]) / d < cone) continue;
          if (!G.lineOfSight(eye, P)) continue;
          got = true;
          break;
        }
        if (got) break;
      }
      if (!got) return;
      this.learn(i, photo);
      const ph = S && S.photos[photo];
      if (ph) {
        ph.caption = C.found || C.text;
        S.showPhotoT = Math.max(S.showPhotoT, 4.5);
        S.changed++;
      }
    });
  }

  /** The current objective of one questline ('' when every step is known). */
  stepText(qi) {
    const Q = this.quests[qi];
    if (!Q) return '';
    for (const St of Q.steps) {
      const C = this.cards[this.findCard(St.until)];
      if (C && C.state === CardState.Hidden) return St.text;
    }
    return '';
  }

  /** HUD: what the quest board wants you to do next ('' = nothing). */
  hudObjective() {
    const P = this.pending();
    if (P.length > 0) {
      const C = this.cards[P[0]];
      const what = C.isPhoto ? 'the photo' : `"${C.text}"`;
      return P.length > 1 ? `Pin ${what} (+${P.length - 1} more) on your quest board: the painting in your closet`
        : `Pin ${what} on your quest board: the painting in your closet`;
    }
    // the questline you most recently got into
    let best = -1;
    this.quests.forEach((Q, i) => {
      if (!Q.onBoard || Q.solved) return;
      if (best < 0 || Q.startedAt > this.quests[best].startedAt) best = i;
    });
    if (best < 0) return '';
    const step = this.stepText(best);
    return step ? `${this.quests[best].title}:  ${step}` : '';
  }

  // ------------------------------------------------------------------------------------------- conversations
  tick(dt) {
    this.subT = Math.max(0, this.subT - dt);
    this.bannerT = Math.max(0, this.bannerT - dt);
    // queued subtitles (a contact's call) play one after another
    if (this.subT <= 0 && this.subQ && this.subQ.length) { const L = this.subQ.shift(); this.subtitle(L.who, L.say, L.secs); }
    for (const C of this.convos) this.tickConvo(C, dt);
    // a contact reaching out: once, 4 s after their requirements are first met, wherever you are
    this.contacts.forEach((K) => {
      if (!K.call.length || K.called) return;
      if (!this.metAll(K.requires)) { K.callT = 0; return; }
      K.callT += dt;
      if (K.callT < 4) return;
      K.called = true;
      this.subQ = (this.subQ || []).concat(K.call.map((L) => ({ who: K.names[L.who] !== undefined ? K.names[L.who] : K.names[0], say: L.say, secs: Math.max(2.5, 0.055 * L.say.length + 1.2) })));
      audio.play2D('S_Psst', 0.45, 0.95);
      this.storyTo(K.story.called);
    });
  }

  /** Move the story on to a stage named in the data (never back). */
  storyTo(name) {
    const S = this.G.story, target = name ? Stage[name] : undefined;
    if (S && target !== undefined && S.stage < target) S.setStage(target);
  }

  metAll(requires) {
    for (const R of requires) {
      if (R === 'opening') { if (!this.G.story || !this.G.story.gusGone) return false; }
      else if (R === 'mop') { if (!this.G.story || !this.G.story.hasMop()) return false; }
      else if (R.startsWith('known:') || R.startsWith('pinned:')) {
        const pin = R.startsWith('pinned:');
        const C = this.cards[this.findCard(R.slice(pin ? 7 : 6))];
        if (!C || C.state === CardState.Hidden) return false;
        if (pin && C.state !== CardState.Pinned) return false;
      }
    }
    return true;
  }

  resolveSpeakers(C) {
    let all = C.who.length === C.speakers.length && C.speakers.length > 0;
    for (const W of C.who) all = all && W && !W.dead && !W.isGrabbed();
    if (all) return true;
    C.who = [];
    for (const N of C.speakers) {
      const n = N.toLowerCase();
      const found = (this.G.people || []).find((p) => !p.dead && ((p.bodyName || '').toLowerCase() === n || (p.displayName || '').toLowerCase() === n));
      if (!found || found.isGrabbed()) { C.who = []; return false; }
      C.who.push(found);
    }
    return C.who.length > 0;
  }

  centre(C) {
    if (C.who.length === 0) return null;
    const mid = [0, 0, 0];
    for (const W of C.who) { if (!W || W.dead) return null; mid[0] += W.loc[0]; mid[1] += W.loc[1]; mid[2] += W.loc[2]; }
    mid[0] /= C.who.length; mid[1] /= C.who.length; mid[2] /= C.who.length;
    let spread = 0;
    for (const W of C.who) spread = Math.max(spread, dist2D(W.loc, mid));
    return { mid, spread };
  }

  /** Play it now, wherever they are (testing). */
  startConvo(i) {
    const C = this.convos[i];
    if (!C) return;
    if (!this.resolveSpeakers(C)) { console.warn("quests: can't find the speakers for", C.id); return; }
    C.state = 'Playing'; C.line = -1; C.lineT = 0; C.cool = 0;
  }
  /** As if you heard every word (testing). */
  finishConvo(i) { if (this.convos[i]) this.endConvo(this.convos[i], true); }

  tickConvo(C, dt) {
    if (C.state === 'Done') return;
    if (C.cool > 0) { C.cool -= dt; return; }
    const P = this.G.player;
    if (!P) return;
    if (C.state === 'Waiting') {
      C.checkT -= dt;
      if (C.checkT > 0) return;
      C.checkT = 0.25;
      if (!this.metAll(C.requires)) { C.metT = 0; return; }
      C.metT += 0.25;
      if (C.metT < 4 || this.boardOpen) return;          // let whatever just happened finish first
      if (!this.resolveSpeakers(C)) return;
      const c = this.centre(C);
      if (!c || c.spread > C.spread) return;
      if (dist2D(P.loc, c.mid) > C.hear) return;
      C.state = 'Playing'; C.line = -1; C.lineT = 0;
      return;
    }
    // playing
    const c = this.resolveSpeakers(C) ? this.centre(C) : null;
    if (!c) { this.endConvo(C, false); return; }
    const D = dist2D(P.loc, c.mid);
    if (D > C.hear * 1.5) { this.endConvo(C, false, '...too far away to hear the rest.'); return; }
    // right up in their faces: they clam up
    const Lead = C.who[0];
    if (Lead) {
      const tx = P.loc[0] - Lead.loc[0], ty = P.loc[1] - Lead.loc[1], tl = Math.hypot(tx, ty) || 1;
      const fx = Math.cos(Lead.yaw * D2R), fy = Math.sin(Lead.yaw * D2R);
      if (D < 230 && (fx * tx + fy * ty) / tl > 0.2) {
        Lead.say(C.tooClose, 3);
        Lead.hold(2, P.loc.slice());
        this.endConvo(C, false, 'They clammed up. Listen from a bit further off.');
        C.cool = 15;
        return;
      }
    }
    C.lineT -= dt;
    if (C.lineT <= 0) this.sayLine(C);
  }

  sayLine(C) {
    C.line++;
    if (C.line >= C.lines.length) { this.endConvo(C, true); return; }
    const L = C.lines[C.line];
    const Who = C.who[L.who] || null;
    const secs = clamp(1.4 + L.say.length * 0.058, 2.6, 6.5);
    if (Who) Who.say(L.say, secs - 0.15);
    this.subWho = C.names[L.who] !== undefined ? C.names[L.who] : (Who ? Who.displayName : '');
    this.subLine = L.say;
    this.subT = secs;
    C.lineT = secs;
    // everyone stops and faces whoever's talking; the talker faces the others
    const c = this.centre(C) || { mid: [0, 0, 0] }, M = c.mid;
    C.who.forEach((S, k) => {
      if (!S) return;
      const look = (k === L.who || !Who) ? [M[0] + (M[0] - S.loc[0]), M[1] + (M[1] - S.loc[1]), M[2] + (M[2] - S.loc[2])] : Who.loc.slice();
      S.hold(secs + 1.5, look);
    });
  }

  endConvo(C, heard, why = '') {
    for (const W of C.who) {
      if (W && !W.dead) W.hold(0.8, [W.loc[0] + Math.cos(W.yaw * D2R) * 100, W.loc[1] + Math.sin(W.yaw * D2R) * 100, W.loc[2]]);
    }
    this.subT = Math.min(this.subT, 1.2);
    if (!heard) {
      C.state = 'Waiting'; C.line = -1; C.cool = 10;
      if (why && this.G.story) this.G.story.toast(why, [1, 1, 1], 3.5);
      return;
    }
    C.state = 'Done';
    this.cards.forEach((K, i) => { if (K.heard === C.id) this.learn(i); });
  }

  // ------------------------------------------------------------------------------------------- contacts (the Underground)
  contactReady(c) { return !!this.contacts[c] && this.metAll(this.contacts[c].requires); }

  /** You spotted them: true the first time (cards with learn.seen become mental notes). */
  onSeen(c) {
    const K = this.contacts[c];
    if (!K || K.spotted) return false;
    K.spotted = true;
    this.cards.forEach((C, i) => { if (C.seen === K.id) this.learn(i); });
    return true;
  }

  /** Your first real talk is over (cards with learn.talked). */
  onTalked(c) {
    const K = this.contacts[c];
    if (!K) return;
    const first = !K.met;
    K.met = true; K.spotted = true;
    // talking to them counts as seeing them too
    this.cards.forEach((C, i) => { if (C.talked === K.id || C.seen === K.id) this.learn(i); });
    if (first) this.storyTo(K.story.met);
  }

  /** Hand a pinned card down the grate: { lines, useful }. Cards with learn.passed = that card come to mind. */
  passAlong(c, card) {
    const K = this.contacts[c], C = this.cards[card];
    if (!K || !C) return { lines: [], useful: false };
    const T = K.takes.find((x) => x.card === C.id);
    if (!T) return { lines: [{ who: 0, say: K.shrug.length > 0 ? K.shrug[randInt(0, K.shrug.length - 1)] : 'Hm.' }], useful: false };
    if (!C.passed) {
      C.passed = true;
      // word gets around
      if (this.G.story) this.G.story.followerAccum += 4;
    }
    this.cards.forEach((X, i) => { if (X.passedOf === C.id) this.learn(i); });
    return { lines: T.lines.slice(), useful: true };
  }

  speakerName(c, who) {
    const K = this.contacts[c];
    if (!K) return '???';
    return K.names[who] !== undefined ? K.names[who] : (K.names.length > 0 ? K.names[0] : '???');
  }

  /** Subtitles from anything (grates, cutscenes). */
  subtitle(who, line, secs) { this.subWho = who; this.subLine = line; this.subT = secs; }

  // ------------------------------------------------------------------------------------------- testing (ns.Hear, ns.Learn)
  hear(id) { this.startConvo(this.findConvo(id)); }
  heardAll(id) { this.finishConvo(this.findConvo(id)); }
  learnId(id, quiet = false) { this.learn(this.findCard(id), -1, quiet); }
}

/** The session's quest state (made the first time anything asks). */
export function getQuests(G) {
  if (!G.quests) G.quests = new Quests(G);
  return G.quests;
}

HOOKS.levelReady.push((G) => getQuests(G).levelReady());
HOOKS.photo.push((G, info) => { if (G.quests) G.quests.onPhoto(info.index, info.eye, info.fwd); });
HOOKS.frame.push((G, dt) => { if (G.quests) G.quests.tick(dt); });
