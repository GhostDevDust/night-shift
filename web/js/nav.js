// Where people can walk: a grid over each level's floors with the obstacles (machines, walls, props) grown by a
// person's radius, A* routes on it, and keeping people out of obstacles as they walk. The web counterpart of the
// Unreal build's navmesh (UNavigationSystemV1::FindPathToLocationSynchronously in ANSSupervisor).
// Colliders with `npc: false` (the cow pens: Gus climbs into a stall) don't count for people. Unreal cm.
import { clamp } from './core.js';
import { HOOKS } from './registry.js';

const CELL = 25, RADIUS = 32, LO = 20, HI = 160;      // grid cell, a person's radius, the height band that blocks

export class NavGrid {
  constructor(G) {
    this.G = G;
    // the floors: solid slabs whose top is at the walking surface
    const floors = G.solids.filter((b) => b.z1 <= 1 && b.z1 >= -5 && (b.x1 - b.x0) > 1 && (b.y1 - b.y0) > 1);
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const f of floors) { x0 = Math.min(x0, f.x0); x1 = Math.max(x1, f.x1); y0 = Math.min(y0, f.y0); y1 = Math.max(y1, f.y1); }
    if (x0 > x1) { x0 = -3000; x1 = 3000; y0 = -3000; y1 = 3000; }
    this.x0 = x0; this.y0 = y0;
    this.nx = Math.max(1, Math.ceil((x1 - x0) / CELL)); this.ny = Math.max(1, Math.ceil((y1 - y0) / CELL));
    const n = this.nx * this.ny;
    this.free = new Uint8Array(n);
    // floor cells (the middle of the cell over a slab)
    for (const f of floors) this.eachCell(f.x0, f.x1, f.y0, f.y1, 0, (i) => { this.free[i] = 1; }, true);
    // obstacles, grown by a person's radius
    for (const b of G.colliders.boxes) {
      if (b.npc === false) continue;
      const z0 = b.z0 === undefined ? 0 : b.z0, z1 = b.z1 === undefined ? 160 : b.z1;
      if (z1 <= LO || z0 >= HI) continue;
      this.eachCell(b.x0, b.x1, b.y0, b.y1, RADIUS, (i, cx, cy) => {
        const dx = cx - clamp(cx, b.x0, b.x1), dy = cy - clamp(cy, b.y0, b.y1);
        if (dx * dx + dy * dy < RADIUS * RADIUS) this.free[i] = 0;
      });
    }
    for (const c of G.colliders.circles) {
      if (c.npc === false) continue;
      if (c.z1 !== undefined && (c.z1 <= LO || c.z0 >= HI)) continue;
      const r = c.r + RADIUS;
      this.eachCell(c.x - c.r, c.x + c.r, c.y - c.r, c.y + c.r, RADIUS, (i, cx, cy) => { if ((cx - c.x) ** 2 + (cy - c.y) ** 2 < r * r) this.free[i] = 0; });
    }
  }

  /** Call fn(index, centreX, centreY) for the cells overlapping a rectangle grown by m (centres inside it if strict). */
  eachCell(ax, bx, ay, by, m, fn, strict = false) {
    const i0 = Math.max(0, Math.floor((ax - m - this.x0) / CELL)), i1 = Math.min(this.nx - 1, Math.floor((bx + m - this.x0) / CELL));
    const j0 = Math.max(0, Math.floor((ay - m - this.y0) / CELL)), j1 = Math.min(this.ny - 1, Math.floor((by + m - this.y0) / CELL));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const cx = this.x0 + (i + 0.5) * CELL, cy = this.y0 + (j + 0.5) * CELL;
      if (strict && (cx < ax || cx > bx || cy < ay || cy > by)) continue;
      fn(j * this.nx + i, cx, cy);
    }
  }
  cellOf(x, y) {
    const i = Math.floor((x - this.x0) / CELL), j = Math.floor((y - this.y0) / CELL);
    return i < 0 || j < 0 || i >= this.nx || j >= this.ny ? -1 : j * this.nx + i;
  }
  isFree(x, y) { const c = this.cellOf(x, y); return c >= 0 && this.free[c] === 1; }
  centre(c) { return [this.x0 + (c % this.nx + 0.5) * CELL, this.y0 + (Math.floor(c / this.nx) + 0.5) * CELL]; }

  /** Nothing in the way along a straight walk from a to b. */
  clear(a, b) {
    const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy), n = Math.max(1, Math.ceil(L / (CELL * 0.5)));
    for (let k = 1; k <= n; k++) if (!this.isFree(a[0] + dx * k / n, a[1] + dy * k / n)) return false;
    return true;
  }

  /** The nearest free cell to a point (searching outwards a few metres), or -1. */
  nearestFree(x, y) {
    const c = this.cellOf(x, y);
    if (c >= 0 && this.free[c]) return c;
    const i0 = Math.floor((x - this.x0) / CELL), j0 = Math.floor((y - this.y0) / CELL);
    for (let r = 1; r < 16; r++) {
      let best = -1, bd = 1e9;
      for (let j = j0 - r; j <= j0 + r; j++) for (let i = i0 - r; i <= i0 + r; i++) {
        if (Math.max(Math.abs(i - i0), Math.abs(j - j0)) !== r || i < 0 || j < 0 || i >= this.nx || j >= this.ny) continue;
        const k = j * this.nx + i;
        if (!this.free[k]) continue;
        const [cx, cy] = this.centre(k), d = (cx - x) ** 2 + (cy - y) ** 2;
        if (d < bd) { bd = d; best = k; }
      }
      if (best >= 0) return best;
    }
    return -1;
  }

  /** A walkable route from a to b as points [x, y] (straightened), or null when there isn't one. */
  path(a, b) {
    const s = this.nearestFree(a[0], a[1]), g = this.nearestFree(b[0], b[1]);
    if (s < 0 || g < 0) return null;
    if (s === g) return [[b[0], b[1]]];
    const nx = this.nx, n = this.free.length;
    const gS = new Float32Array(n).fill(Infinity), from = new Int32Array(n).fill(-1), closed = new Uint8Array(n);
    const [gx, gy] = [g % nx, Math.floor(g / nx)];
    const h = (k) => { const dx = Math.abs(k % nx - gx), dy = Math.abs(Math.floor(k / nx) - gy); return (dx + dy + (Math.SQRT2 - 2) * Math.min(dx, dy)) * CELL; };
    const heap = [];        // binary heap of [f, k]
    const push = (f, k) => { heap.push([f, k]); let i = heap.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
    const pop = () => { const top = heap[0], last = heap.pop(); if (heap.length) { heap[0] = last; let i = 0; for (;;) { const l = i * 2 + 1, r = l + 1; let m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; i = m; } } return top; };
    gS[s] = 0; push(h(s), s);
    const D = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [-1, -1, Math.SQRT2]];
    let found = false, guard = 0;
    while (heap.length && guard++ < 200000) {
      const [, k] = pop();
      if (closed[k]) continue;
      if (k === g) { found = true; break; }
      closed[k] = 1;
      const ki = k % nx, kj = Math.floor(k / nx);
      for (const [di, dj, w] of D) {
        const i = ki + di, j = kj + dj;
        if (i < 0 || j < 0 || i >= nx || j >= this.ny) continue;
        const m = j * nx + i;
        if (!this.free[m] || closed[m]) continue;
        // no cutting corners between two blocked cells
        if (di && dj && (!this.free[kj * nx + i] || !this.free[j * nx + ki])) continue;
        const ng = gS[k] + w * CELL;
        if (ng < gS[m]) { gS[m] = ng; from[m] = k; push(ng + h(m), m); }
      }
    }
    if (!found) return null;
    const cells = [];
    for (let k = g; k >= 0 && k !== s; k = from[k]) cells.push(k);
    cells.reverse();
    // straighten: from where we are, jump to the furthest point we can walk to directly
    const pts = cells.map((k) => this.centre(k));
    pts[pts.length - 1] = [b[0], b[1]];
    const out = [];
    let at = [a[0], a[1]], i = 0;
    while (i < pts.length) {
      let j = pts.length - 1;
      while (j > i && !this.clear(at, pts[j])) j--;
      out.push(pts[j]); at = pts[j]; i = j + 1;
    }
    return out;
  }

  /** Push a walking person (radius r) out of obstacles (the same ones the grid knows, live). */
  pushOut(loc, r) {
    const G = this.G;
    for (const b of G.colliders.boxes) {
      if (b.npc === false) continue;
      const z0 = b.z0 === undefined ? 0 : b.z0, z1 = b.z1 === undefined ? 160 : b.z1;
      if (z1 <= LO || z0 >= HI) continue;
      const cx = clamp(loc[0], b.x0, b.x1), cy = clamp(loc[1], b.y0, b.y1);
      const dx = loc[0] - cx, dy = loc[1] - cy, d = Math.hypot(dx, dy);
      if (d >= r) continue;
      if (d < 1e-4) {
        const o = [loc[0] - b.x0, b.x1 - loc[0], loc[1] - b.y0, b.y1 - loc[1]], m = Math.min(...o);
        if (m === o[0]) loc[0] = b.x0 - r; else if (m === o[1]) loc[0] = b.x1 + r; else if (m === o[2]) loc[1] = b.y0 - r; else loc[1] = b.y1 + r;
      } else { loc[0] = cx + dx / d * r; loc[1] = cy + dy / d * r; }
    }
    for (const c of G.colliders.circles) {
      if (c.npc === false) continue;
      if (c.z1 !== undefined && (c.z1 <= LO || c.z0 >= HI)) continue;
      const dx = loc[0] - c.x, dy = loc[1] - c.y, d = Math.hypot(dx, dy), m = r + c.r;
      if (d >= m) continue;
      if (d < 1e-4) loc[0] = c.x + m; else { loc[0] = c.x + dx / d * m; loc[1] = c.y + dy / d * m; }
    }
  }
}

HOOKS.levelReady.unshift((G) => { G.nav = new NavGrid(G); });
