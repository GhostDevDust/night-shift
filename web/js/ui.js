// The HUD, the JunkBook laptop and rock-paper-scissors: a port of NSUI.cpp (SNSHud, SNSLaptop, SNSRps) to the DOM.
import { audio, clamp, lerp } from './core.js';
import { Story, Stage, Tool } from './story.js';

const $ = (id) => document.getElementById(id);
const PADK = { 1: '◀', 2: '▲', 3: '▶', 4: '▼' };   // the d-pad picks tools on a controller (gamepad.js)
const lin2s = (c) => Math.round(255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055));
/** An Unreal linear colour [r, g, b] (or a CSS string) as CSS. */
export const css = (c) => (typeof c === 'string' ? c : `rgb(${lin2s(c[0])}, ${lin2s(c[1])}, ${lin2s(c[2])})`);
const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));

function el(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; }
function setText(e, t) { if (e._t !== t) { e._t = t; e.textContent = t; } }
function show(e, on) { if (e._v !== on) { e._v = on; e.hidden = !on; } }
function style(e, k, v) { const key = '_s_' + k; if (e[key] !== v) { e[key] = v; e.style[k] = v; } }

// ============================================================================================ HUD
export class Hud {
  constructor(G) {
    this.G = G;
    this.root = $('hud');
    this.e = {};
    for (const id of ['viewfinder', 'objective-text', 'questnote', 'questnote-text', 'restricted', 'hiddenpill', 'eye', 'eye-mark', 'eye-fill',
      'subtitle', 'sub-who', 'sub-line', 'prompt', 'prompt-key', 'prompt-text', 'meter', 'meter-label', 'meter-fill', 'toasts', 'hotbar',
      'photopop', 'photopop-img', 'photopop-cap', 'flash', 'black', 'black-text', 'jobend', 'jobend-title', 'jobend-line', 'jobend-f',
      'nightend', 'nightend-f', 'nightend-next', 'crosshair', 'objective', 'topleft']) this.e[id] = $(id);
    this.toastEls = [];
    for (let i = 0; i < 4; i++) { const t = el('div', 'toast'); t.hidden = true; this.e.toasts.appendChild(t); this.toastEls.push(t); }
    this.slots = [[Tool.Mop, '1', 'Mop'], [Tool.MopDriver, '1', 'Mop-Driver'], [Tool.Polaroid, '2', 'Polaroid'], [Tool.TapeLight, '3', 'Tape Light'], [Tool.None, '4', 'Hands']]
      .map(([tool, k, n]) => { const s = el('div', 'slot', `<span class="k"><i class="kb-only">${k}</i><i class="pad-only">${PADK[k]}</i></span><span class="n">${n}</span>`); this.e.hotbar.appendChild(s); return { tool, s }; });
    this.visible = true;
  }
  setVisible(on) { this.visible = on; }

  update() {
    const G = this.G, S = G.story, J = G.player, Q = G.quests, E = this.e;
    show(this.root, true);
    // an end card up (the bank job's, or night one's): the prompt and the viewfinder get out of its way
    const ending = S.endT > 2 || (S.stage === Stage.Done && S.doneT > 4 && !S.endSeen);
    const playing = this.visible && !ending;
    for (const id of ['topleft', 'crosshair', 'hotbar', 'viewfinder']) style(E[id], 'visibility', playing ? 'visible' : 'hidden');
    show(E.viewfinder, S.equipped === Tool.Polaroid);
    setText(E['objective-text'], S.objectiveText());
    const qo = Q && Q.hudObjective ? Q.hudObjective() : '';
    show(E.questnote, !!qo); if (qo) setText(E['questnote-text'], qo);
    // sneaking
    show(E.restricted, S.trespass); show(E.hiddenpill, S.hiddenNow);
    show(E.eye, S.detect > 0.01);
    if (S.detect > 0.01) {
      const d = S.detect, hot = d > 0.6;
      setText(E['eye-mark'], hot ? '!' : '?'); style(E['eye-mark'], 'color', hot ? 'rgb(255, 149, 149)' : '#ffd166');
      style(E['eye-fill'], 'width', (clamp(d, 0, 1) * 100).toFixed(1) + '%');
      const k = clamp((d - 0.3) / 0.6, 0, 1);
      style(E['eye-fill'], 'background', `rgb(255, ${Math.round(lerp(209, 124, k))}, ${Math.round(lerp(102, 124, k))})`);
    }
    // subtitles (what you overhear)
    const subOn = !!(Q && Q.subT > 0);
    show(E.subtitle, subOn && playing);
    if (subOn) { setText(E['sub-who'], Q.subWho + ':'); setText(E['sub-line'], Q.subLine); style(E.subtitle, 'opacity', String(clamp(Q.subT * 3, 0, 1))); }
    // prompt + action meter
    const hasPrompt = playing && J && !!J.focusPrompt;
    show(E.prompt, hasPrompt && !ending);
    if (hasPrompt) { setText(E['prompt-text'], J.focusPrompt); show(E['prompt-key'], !!J.focus); }
    const meter = playing && J && J.actionProgress >= 0;
    show(E.meter, meter);
    if (meter) { setText(E['meter-label'], this.G.pad && this.G.pad.active ? J.actionLabel.replace('LMB', 'RT') : J.actionLabel); style(E['meter-fill'], 'width', (clamp(J.actionProgress, 0, 1) * 100).toFixed(1) + '%'); }
    // toasts
    for (let i = 0; i < 4; i++) {
      const t = S.toasts[i], e = this.toastEls[i];
      show(e, !!t && playing);
      if (t) { setText(e, t.text); style(e, 'color', css(t.color)); style(e, 'opacity', String(clamp(t.time * 2, 0, 1))); }
    }
    // hotbar
    for (const { tool, s } of this.slots) {
      show(s, tool === Tool.None || S.owned.has(tool));
      const on = S.equipped === tool;
      if (s._on !== on) { s._on = on; s.classList.toggle('on', on); }
    }
    // the photo pop-up: a Polaroid print
    const ph = S.photos[S.showPhoto];
    show(E.photopop, S.showPhoto >= 0 && !!ph && playing);
    if (ph) {
      if (E['photopop-img']._src !== ph.url) { E['photopop-img']._src = ph.url; E['photopop-img'].src = ph.url; }
      setText(E['photopop-cap'], ph.caption || (ph.alien ? '...WHAT is that?!' : 'night shift, aisle 3'));
      const slide = Math.max(0, 1 - (4.5 - S.showPhotoT) * 3) * 300;
      style(E.photopop, 'transform', `translateY(calc(-50% + ${(slide / 12).toFixed(2)}rem)) rotate(4deg)`);
    }
    // flash, blackouts
    style(E.flash, 'opacity', String(S.flashT * S.flashT));
    const black = Math.max(S.blackout, S.travelBlack);
    style(E.black, 'opacity', String(black));
    if (black > 0) {
      const travel = S.travelBlack > S.blackout;
      setText(E['black-text'], travel ? '...through the tunnels...' : 'CAUGHT');
      style(E['black-text'], 'color', travel ? 'rgb(203, 243, 194)' : 'rgb(255, 160, 160)');
    }
    // a job's end card
    const je = S.endT > 2;
    style(E.jobend, 'display', je ? 'flex' : 'none');
    if (je) {
      style(E.jobend, 'opacity', String(clamp((S.endT - 2) / 2, 0, 0.92)));
      setText(E['jobend-title'], S.endTitle); setText(E['jobend-line'], S.endLine);
      setText(E['jobend-f'], `The Underground: ${S.followers} followers`);
      for (const c of E.jobend.children) style(c, 'opacity', String(clamp((S.endT - 3) / 1.5, 0, 1)));
    }
    // night one's end card
    const ne = S.stage === Stage.Done && S.doneT > 4 && !S.endSeen;
    style(E.nightend, 'display', ne ? 'flex' : 'none');
    if (ne) {
      style(E.nightend, 'opacity', String(clamp((S.doneT - 4) / 2, 0, 0.9)));
      setText(E['nightend-f'], `The Underground: ${S.followers} followers`);
      for (const c of E.nightend.children) style(c, 'opacity', String(clamp((S.doneT - 5) / 1.5, 0, 1)));
      show(E['nightend-next'], S.doneT > 8);
    }
  }
}

// ============================================================================================ laptop
export class LaptopUI {
  constructor(G) {
    this.G = G; this.root = $('laptop'); this.tab = 0; this.mail = 0; this.selPhoto = -1; this.selCaption = 0; this.sig = '';
    this.root.addEventListener('mousedown', (e) => { if (e.target === this.root) this.G.closeLaptop(); });
  }
  open(tab = -1) {
    this.tab = tab >= 0 ? tab : 0;
    this.root.hidden = false;
    audio.play2D('S_Laptop', 0.7);
    this.rebuild();
  }
  close() { this.root.hidden = true; }
  get isOpen() { return !this.root.hidden; }
  key(e) {
    if (e.code === 'Escape' || e.code === 'Tab' || e.code === 'KeyE') { this.G.closeLaptop(); return true; }
    return false;
  }
  setTab(t) { this.tab = t; this.rebuild(); }
  tick() {
    // the feed's likes and followers keep counting while it's open
    const S = this.G.story;
    if (this.tab === 1) {
      const f = this.root.querySelector('.feed-head .f'); if (f) setText(f, `${S.followers} followers`);
      this.root.querySelectorAll('.feed-post .l').forEach((e, i) => { const p = S.posts[i]; if (p) setText(e, `♥ ${p.likes}   ·   shared by anon`); });
    }
  }
  rebuild() {
    const S = this.G.story;
    const names = ['Inbox', 'Post', 'Craft', 'Gear'];
    const u = S.unread();
    let side = names.map((n, i) => `<button class="btn ${this.tab === i ? 'sun' : ''}" data-tab="${i}">${n}${i === 0 && u > 0 ? `  (${u})` : ''}</button>`).join('');
    side += `<div class="spacer"></div><button class="btn close" data-close>Close  <span class="kb-only">[Esc]</span><span class="pad-only">[B]</span></button>`;
    let main = '';
    if (this.tab === 0) main = this.inbox();
    else if (this.tab === 1) main = this.post();
    else if (this.tab === 2) main = this.craft();
    else main = this.gear();
    // the side list was built before inbox() marked the mail read: rebuild its unread count
    const u2 = S.unread();
    if (u2 !== u) side = side.replace(/>Inbox[^<]*</, `>Inbox${u2 > 0 ? `  (${u2})` : ''}<`);
    this.root.innerHTML = `<div class="lt"><div class="lt-screen">
      <div class="lt-bar"><span class="os">JunkBook OS</span><span class="wifi">custodian@happyacres  ·  broom closet wi-fi (1 bar)</span><span class="clock">3:12 AM</span></div>
      <div class="lt-body"><div class="lt-side">${side}</div><div class="lt-main">${main}</div></div></div></div>`;
    this.root.querySelectorAll('[data-tab]').forEach((b) => b.onclick = () => this.setTab(+b.dataset.tab));
    this.root.querySelector('[data-close]').onclick = () => this.G.closeLaptop();
    this.root.querySelectorAll('[data-mail]').forEach((b) => b.onclick = () => { this.mail = +b.dataset.mail; this.rebuild(); });
    this.root.querySelectorAll('[data-photo]').forEach((b) => b.onclick = () => { this.selPhoto = +b.dataset.photo; this.selCaption = 0; this.rebuild(); });
    this.root.querySelectorAll('[data-cap]').forEach((b) => b.onclick = () => { this.selCaption = +b.dataset.cap; this.rebuild(); });
    const postBtn = this.root.querySelector('[data-post]');
    if (postBtn) postBtn.onclick = () => { const caps = Story.captions(S.photos[this.selPhoto].alien); S.post(this.selPhoto, caps[this.selCaption]); this.rebuild(); };
    this.root.querySelectorAll('[data-craft]').forEach((b) => b.onclick = () => { S.craft(+b.dataset.craft); this.rebuild(); });
    this.root.querySelectorAll('[data-equip]').forEach((b) => b.onclick = () => { S.equip(b.dataset.equip); this.rebuild(); });
  }
  inbox() {
    const S = this.G.story;
    if (!S.inbox.length) return `<div class="empty">No mail.</div>`;
    this.mail = clamp(this.mail, 0, S.inbox.length - 1);
    const E = S.inbox[this.mail];
    E.read = true;
    if (S.stage === Stage.CheckLaptop) S.setStage(Stage.RockPaper);
    const list = S.inbox.map((m, i) => `<button class="btn ${i === this.mail ? 'mint' : ''}" data-mail="${i}">
      <div class="from ${m.read ? '' : 'unread'}">${m.read ? '' : '● '}${esc(m.from)}</div><div class="subj">${esc(m.subject)}</div></button>`).join('');
    return `<div class="mail-list scroll">${list}</div>
      <div class="mail-read"><h2>${esc(E.subject)}</h2><div class="meta">from: ${esc(E.from)}</div><div class="body scroll">${esc(E.body)}</div></div>`;
  }
  post() {
    const S = this.G.story;
    const feed = `<div class="feed-head"><div class="t">THE UNDERGROUND</div><div class="f">${S.followers} followers</div></div>` +
      S.posts.map((p) => `<div class="feed-post"><img src="${S.photos[p.photo].url}" alt=""><div class="c">${esc(p.caption)}<div class="l">♥ ${p.likes}   ·   shared by anon</div></div></div>`).join('');
    let left;
    if (!S.photos.length) left = `<div class="nophotos">No photos yet.\nYou'll need a camera.</div>`;
    else {
      if (!S.photos[this.selPhoto]) this.selPhoto = S.photos.length - 1;
      let strip = '';
      for (let i = S.photos.length - 1; i >= 0; i--) strip += `<button class="btn ${i === this.selPhoto ? 'sun' : ''}" data-photo="${i}"><img src="${S.photos[i].url}" alt=""></button>`;
      const ph = S.photos[this.selPhoto], caps = Story.captions(ph.alien);
      const capBtns = caps.map((c, i) => `<button class="btn ${i === this.selCaption ? 'mint' : ''}" data-cap="${i}">${esc(c)}</button>`).join('');
      left = `<div class="post-left"><div class="strip">${strip}</div><div class="post-sel">
        <div class="print"><img src="${ph.url}" alt=""></div>
        <div class="caps"><div class="lbl">Caption</div>${capBtns}
        <button class="btn pink post" data-post ${ph.posted ? 'disabled' : ''}>${ph.posted ? 'Posted' : 'Post anonymously'}</button></div></div></div>`;
    }
    return `${left}<div class="feed scroll">${feed}</div>`;
  }
  craft() {
    const S = this.G.story;
    const inv = Object.entries(S.items).filter(([, n]) => n > 0).map(([k, n]) => `<div class="inv-row">${esc(Story.itemName(k))}<span class="x">x${n}</span></div>`).join('')
      || `<div style="font-size:1.44rem;color:rgb(188,188,194)">Empty pockets.</div>`;
    const recs = S.recipes.map((r, i) => {
      let chips = '';
      if (r.needTool !== Tool.None) { const h = S.owned.has(r.needTool); chips += `<span class="chip ${h ? 'tool' : ''}">${h ? '✓ ' : 'needs '}${Story.toolName(r.needTool)}</span>`; }
      for (const k of r.in) { const h = (S.items[k] || 0) > 0; chips += `<span class="chip ${h ? 'have' : ''}">${h ? '✓ ' : ''}${esc(Story.itemName(k))}</span>`; }
      const made = r.tool !== Tool.None && S.owned.has(r.tool);
      return `<div class="recipe"><div class="out">${esc(Story.itemName(r.out))}</div><div class="blurb">${esc(r.blurb)}</div>
        <div class="row"><div class="ins">${chips}</div><button class="btn pink" data-craft="${i}" ${S.canCraft(i) ? '' : 'disabled'}>${made ? 'Made' : 'Craft'}</button></div></div>`;
    }).join('');
    return `<div class="inv scroll"><h3>Your stuff</h3>${inv}</div><div class="bench scroll"><h3>Workbench</h3>${recs}</div>`;
  }
  gear() {
    const S = this.G.story;
    const gear = [
      [Tool.Mop, 'Mop', '1', 'Your oldest friend. Hold LMB near a mess.'],
      [Tool.MopDriver, 'Mop-Driver', '1', 'Mop + screwdriver + tape. Still mops; hold LMB on screws way up high.'],
      [Tool.Polaroid, 'Polaroid', '2', 'Taped together. LMB to snap. The lens sees through things.'],
      [Tool.TapeLight, 'Tape Light', '3', 'A flashlight in hand. LMB sticks it to a wall or floor; people come look. E to peel it back off.'],
      [Tool.None, 'Empty hands', '4', 'Look innocent.'],
    ];
    const rows = gear.map(([t, n, k, b]) => {
      const owned = t === Tool.None || S.owned.has(t), on = S.equipped === t;
      return `<button class="btn ${on ? 'sun' : ''}" data-equip="${t}" ${owned ? '' : 'disabled'}><span class="gk">${k}</span>
        <span><div class="gn">${n}${owned ? '' : '   (locked)'}</div><div class="gb">${esc(b)}</div></span><span class="ge">${on ? 'EQUIPPED' : ''}</span></button>`;
    }).join('');
    return `<div class="gear scroll"><h3>Equip</h3>${rows}</div>`;
  }
}

// ============================================================================================ rock, paper, scissors
const HAND = ['ROCK', 'PAPER', 'SCISSORS'];
export class RpsUI {
  constructor(G) { this.G = G; this.root = $('rps'); }
  open() {
    this.mine = -1; this.his = -1; this.revealT = 0;
    this.root.hidden = false;
    audio.play2D('S_Laptop', 0.6, 0.8);
    this.root.innerHTML = `<div class="rps"><h1>WHO MOPS?</h1>
      <div class="gus">Gus: "Rock, paper, scissors. Loser mops, winner walks the cow."</div>
      <div class="hands">${HAND.map((h, i) => `<button class="btn ${['sun', 'mint', 'sky'][i]}" data-hand="${i}"><div class="hn">${h}</div><div class="hk">key ${i + 1}</div></button>`).join('')}</div>
      <div class="res" hidden></div><div class="why" hidden></div></div>`;
    this.root.querySelectorAll('[data-hand]').forEach((b) => b.onclick = () => this.pick(+b.dataset.hand));
  }
  get isOpen() { return !this.root.hidden; }
  pick(h) {
    if (this.mine >= 0 || this.mine === -2) return;
    this.mine = clamp(h, 0, 2);
    this.his = (this.mine + 1) % 3;          // Gus always has the answer
    this.revealT = 0;
    this.root.querySelector('.hands').hidden = true;
    this.root.querySelector('.res').hidden = false; this.root.querySelector('.why').hidden = false;
  }
  key(e) {
    const n = { Digit1: 0, Digit2: 1, Digit3: 2 }[e.code];
    if (n !== undefined) { this.pick(n); return true; }
    return false;
  }
  tick(dt) {
    if (this.mine < 0) return;
    this.revealT += dt;
    const res = this.root.querySelector('.res'), why = this.root.querySelector('.why');
    if (this.revealT < 1.2) { setText(res, ['Rock...', 'Paper...', 'Scissors...'][clamp(Math.floor(this.revealT / 0.4), 0, 2)]); setText(why, ''); }
    else {
      setText(res, `You: ${HAND[this.mine]}    vs    Gus: ${HAND[this.his]}`);
      setText(why, `${['Paper covers rock.', 'Scissors cut paper.', 'Rock smashes scissors.'][this.mine]}  You lose. Mop duty.`);
    }
    if (this.revealT > 4.2) { this.mine = -2; this.G.rpsDone(); }
  }
  close() { this.root.hidden = true; }
}
