// Controller support (Xbox layout: the browser's "standard" gamepad mapping). Same bindings as the Unreal build
// (NSCharacter.cpp BuildInput), plus the d-pad for tools:
//   left stick move · right stick look · A jump · X use / talk / take (E) · RT mop, snap, stick a light (left click)
//   L3 run (until you stop) · R3 crouch · d-pad ← ↑ → tools 1 2 3, ↓ empty hands · Menu pause
// On the screens (laptop, grate, rock-paper-scissors) the d-pad or left stick moves a highlight between the buttons,
// A presses it, B backs out, LB / RB change the laptop's tab and the right stick scrolls. The board: ← → look closer,
// ↓ step back, A hurry up, B hang it back. Touching the mouse or keyboard hands control back to them.
import { audio } from './core.js';

const B = { A: 0, B: 1, X: 2, Y: 3, LB: 4, RB: 5, LT: 6, RT: 7, VIEW: 8, MENU: 9, LS: 10, RS: 11, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 };
const DEAD = 0.18;
const LOOK = 170;                      // degrees a second at full right stick
const $ = (id) => document.getElementById(id);
const dz = (a) => (Math.abs(a) < DEAD ? 0 : (a - Math.sign(a) * DEAD) / (1 - DEAD));

export class Pad {
  constructor(G) {
    this.G = G;
    this.gp = null; this.cur = []; this.prev = []; this.axes = [0, 0, 0, 0];
    this.active = false;               // the controller is what's being played with (no mouse look, no pointer lock)
    this.run = false;
    this.sel = null; this.selKey = ''; this.selAt = null;
    this.navDir = ''; this.navT = 0;
    // the mouse or keyboard takes over again (only real input: the pad sends its own key events to the screens)
    document.addEventListener('mousemove', (e) => { if (e.isTrusted && Math.abs(e.movementX) + Math.abs(e.movementY) > 3) this.setActive(false); }, true);
    document.addEventListener('mousedown', (e) => { if (e.isTrusted) this.setActive(false); }, true);   // (capture: before main.js relocks)
    document.addEventListener('keydown', (e) => { if (e.isTrusted) this.setActive(false); }, true);
    // browsers don't count a controller button as a click, so sound waits for the first real one
    const wake = () => audio.resume();
    document.addEventListener('pointerdown', wake); document.addEventListener('keydown', wake);
    window.addEventListener('gamepadconnected', () => this.showStartHint());
    window.addEventListener('gamepaddisconnected', () => { if (!this.find()) this.setActive(false); this.showStartHint(); });
  }

  find() { return [...(navigator.getGamepads ? navigator.getGamepads() : [])].find((g) => g && g.connected && g.buttons.length >= 16) || null; }
  held(b) { return !!this.cur[b]; }
  hit(b) { return !!this.cur[b] && !this.prev[b]; }

  setActive(on) {
    if (this.active === on) return;
    this.active = on;
    document.body.classList.toggle('pad', on);
    if (!on) { this.clearSel(); this.run = false; }
  }
  showStartHint() { const h = $('start-pad'); if (h) h.hidden = !this.find(); }

  /** Every frame, paused or not. */
  frame(dt) {
    const gp = this.find();
    this.gp = gp;
    this.prev = this.cur;
    this.cur = gp ? gp.buttons.map((b) => b.pressed || b.value > 0.5) : [];
    this.axes = gp ? [0, 1, 2, 3].map((i) => dz(gp.axes[i] || 0)) : [0, 0, 0, 0];
    if (!gp) return;
    const any = this.cur.some((v, i) => v && !this.prev[i]) || this.axes.some((a) => Math.abs(a) > 0.3);
    if (any) this.setActive(true);
    if (!this.active) return;
    const G = this.G;
    if (!G.started) { if (!$('start').hidden && [B.A, B.MENU].some((b) => this.hit(b))) $('start-btn').click(); return; }
    if (G.travelling) return;
    if (G.mode === 'play') {
      if (G.paused) { if (this.hit(B.MENU) || this.hit(B.A) || this.hit(B.B)) G.showPaused(false); return; }
      if (this.hit(B.MENU)) { if (document.pointerLockElement) document.exitPointerLock(); G.showPaused(true); return; }
      this.play(dt);
      return;
    }
    this.screen(dt);
  }

  // ------------------------------------------------------------------------------------------- walking around
  play(dt) {
    const P = this.G.player;
    if (!P) return;
    const [lx, ly, rx, ry] = this.axes;
    if (this.hit(B.LS)) this.run = true;
    if (Math.hypot(lx, ly) < 0.2) this.run = false;              // run until the stick comes back
    if (rx || ry) {
      const k = this.G.settings.sens || 0.1, curve = (a) => a * Math.abs(a);
      P.look(curve(rx) * LOOK * dt / k, curve(ry) * LOOK * 0.7 * dt / k);
    }
    if (this.hit(B.A)) P.jump();
    if (this.hit(B.X)) P.interactPressed();
    if (this.hit(B.RS)) P.toggleCrouch();
    if (this.hit(B.RT)) P.useStarted();
    else if (!this.held(B.RT) && this.prev[B.RT]) P.useStopped();
    for (const [b, t] of [[B.LEFT, 1], [B.UP, 2], [B.RIGHT, 3], [B.DOWN, 4]]) if (this.hit(b)) P.tool(t);
  }
  /** Added to the keyboard's walk (main.js update). */
  move() { return this.active && this.gp ? [this.axes[0], -this.axes[1]] : [0, 0]; }
  sprinting() { return this.active && this.run; }

  // ------------------------------------------------------------------------------------------- the screens
  key(code) { document.dispatchEvent(new KeyboardEvent('keydown', { code, bubbles: true })); }
  root() {
    const m = this.G.mode;
    if (m === 'laptop') return $('laptop');
    if (m === 'rps') return $('rps');
    const ui = this.G.uis[m];
    return ui && ui.root;
  }
  buttons(root) {
    return root ? [...root.querySelectorAll('button')].filter((b) => !b.disabled && b.offsetParent !== null && b.getClientRects().length) : [];
  }
  clearSel() { if (this.sel) this.sel.classList.remove('pad-sel'); this.sel = null; }
  sig(b) { return [...b.attributes].filter((a) => a.name.startsWith('data-')).map((a) => a.name + '=' + a.value).join('&'); }
  center(b) { const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }
  select(b) {
    if (this.sel === b) return;
    this.clearSel();
    this.sel = b;
    if (!b) return;
    b.classList.add('pad-sel'); this.selKey = this.sig(b); this.selAt = this.center(b);
    b.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  /** The screens rebuild their buttons on every change: find the same one again (or the nearest). */
  keepSel(list) {
    if (this.sel && list.includes(this.sel)) return;
    const same = this.selKey && list.find((b) => this.sig(b) === this.selKey);
    if (same) { this.sel = null; this.select(same); return; }
    this.sel = null;
    if (!list.length) return;
    if (!this.selAt) { this.select(list[0]); return; }
    let best = list[0], bd = Infinity;
    for (const b of list) { const c = this.center(b), d = Math.hypot(c[0] - this.selAt[0], c[1] - this.selAt[1]); if (d < bd) { bd = d; best = b; } }
    this.select(best);
  }
  step(list, dx, dy) {
    if (!this.sel) { this.select(list[0]); return; }
    const [x0, y0] = this.center(this.sel);
    let best = null, bd = Infinity;
    for (const b of list) {
      if (b === this.sel) continue;
      const [x, y] = this.center(b), ax = x - x0, ay = y - y0;
      const along = ax * dx + ay * dy, across = Math.abs(ax * dy - ay * dx);
      if (along <= 4) continue;
      const d = along + across * 2.5;
      if (d < bd) { bd = d; best = b; }
    }
    if (best) this.select(best);
  }
  /** Which way the d-pad or stick points, with key-repeat when held. */
  nav(dt) {
    const [lx, ly] = this.axes;
    const dir = this.held(B.UP) ? 'U' : this.held(B.DOWN) ? 'D' : this.held(B.LEFT) ? 'L' : this.held(B.RIGHT) ? 'R'
      : Math.abs(lx) > 0.6 && Math.abs(lx) > Math.abs(ly) ? (lx > 0 ? 'R' : 'L') : Math.abs(ly) > 0.6 ? (ly > 0 ? 'D' : 'U') : '';
    if (dir !== this.navDir) { this.navDir = dir; this.navT = 0.38; return dir; }
    if (!dir) return '';
    this.navT -= dt;
    if (this.navT <= 0) { this.navT = 0.14; return dir; }
    return '';
  }

  screen(dt) {
    const G = this.G, mode = G.mode, dir = this.nav(dt);
    if (mode === 'board') {
      if (dir === 'L') this.key('ArrowLeft'); else if (dir === 'R') this.key('ArrowRight'); else if (dir === 'D') this.key('ArrowDown');
      if (this.hit(B.A)) this.key('Space');
      if (this.hit(B.B) || this.hit(B.MENU)) this.key('Escape');
      return;
    }
    const root = this.root(), list = this.buttons(root);
    this.keepSel(list);
    if (dir) this.step(list, { L: -1, R: 1 }[dir] || 0, { U: -1, D: 1 }[dir] || 0);
    // the laptop's tabs on the bumpers
    if (this.hit(B.LB) || this.hit(B.RB)) {
      const tabs = list.filter((b) => b.dataset.tab !== undefined);
      if (tabs.length) {
        const on = Math.max(0, tabs.findIndex((b) => b.classList.contains('sun')));
        const t = tabs[(on + (this.hit(B.RB) ? 1 : tabs.length - 1)) % tabs.length];
        this.selKey = this.sig(t); this.sel = null;
        t.click();
      }
    }
    const ry = this.axes[3];
    if (ry && root) { const sc = (this.sel && this.sel.closest('.scroll')) || root.querySelector('.scroll'); if (sc) sc.scrollTop += ry * 900 * dt; }
    if (this.hit(B.A)) { if (this.sel && list.includes(this.sel)) this.sel.click(); else this.key('Space'); }
    if (this.hit(B.B) || this.hit(B.MENU)) this.key('Escape');
  }
}
