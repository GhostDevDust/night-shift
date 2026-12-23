// Night Shift web build: Unreal <-> three.js conventions, asset loading, materials, sound.
// Game logic is written in Unreal units (cm, X forward, Y right, Z up, yaw in degrees) like the C++ it mirrors;
// three.js draws in metres with Y up. UE (x, y, z) cm -> three (x, z, y) * 0.01.
import * as THREE from '../vendor/three.module.js';

export const CM = 0.01;
export const D2R = Math.PI / 180;
export const R2D = 180 / Math.PI;
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
export const back = (t) => { const c = 1.70158; t = clamp(t, 0, 1) - 1; return 1 + (c + 1) * t * t * t + c * t * t; };
export const finterp = (cur, target, dt, speed) => cur + (target - cur) * clamp(dt * speed, 0, 1);
export const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
export const randInt = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
export const normAngle = (a) => { a = ((a + 180) % 360 + 360) % 360 - 180; return a; };
export const angInterp = (cur, target, dt, speed) => cur + normAngle(target - cur) * clamp(dt * speed, 0, 1);
export const yawOf = (dx, dy) => Math.atan2(dy, dx) * R2D;
export function randInCircle(r) {
  const a = Math.random() * Math.PI * 2, d = Math.sqrt(Math.random()) * r;
  return [Math.cos(a) * d, Math.sin(a) * d];
}

/** UE position (cm) -> three Vector3 (m). */
export function v3(x, y, z, out = new THREE.Vector3()) { return out.set(x * CM, z * CM, y * CM); }

const _bx = new THREE.Vector3(), _by = new THREE.Vector3(), _bz = new THREE.Vector3(), _bm = new THREE.Matrix4();
/** UE FRotator (degrees) -> three quaternion. */
export function ueQuat(pitch, yaw, roll, out = new THREE.Quaternion()) {
  const p = pitch * D2R, y = yaw * D2R, r = roll * D2R;
  const CP = Math.cos(p), SP = Math.sin(p), CY = Math.cos(y), SY = Math.sin(y), CR = Math.cos(r), SR = Math.sin(r);
  // UE axes (X, Y, Z) with y/z swapped per vector, and UE Z becomes three Y
  _bx.set(CP * CY, SP, CP * SY);
  _bz.set(SR * SP * CY - CR * SY, -SR * CP, SR * SP * SY + CR * CY);
  _by.set(-(CR * SP * CY + SR * SY), CR * CP, CY * SR - CR * SP * SY);
  _bm.makeBasis(_bx, _by, _bz);
  return out.setFromRotationMatrix(_bm);
}

/** Place a three object with a UE transform: loc cm, rot [pitch, yaw, roll] degrees, scale. */
export function setUE(obj, x, y, z, pitch = 0, yaw = 0, roll = 0, sx = 1, sy = sx, sz = sx) {
  obj.position.set(x * CM, z * CM, y * CM);
  ueQuat(pitch, yaw, roll, obj.quaternion);
  obj.scale.set(sx, sz, sy);
  return obj;
}

const _p = new THREE.Vector3(), _q = new THREE.Quaternion(), _s = new THREE.Vector3();
/** A three Matrix4 from a UE transform. */
export function ueMat(out, x, y, z, pitch = 0, yaw = 0, roll = 0, sx = 1, sy = sx, sz = sx) {
  _p.set(x * CM, z * CM, y * CM);
  ueQuat(pitch, yaw, roll, _q);
  _s.set(sx, sz, sy);
  return out.compose(_p, _q, _s);
}

export function hexLin(h) { return new THREE.Color(h.startsWith('#') ? h : '#' + h); }   // sRGB hex -> linear working colour

// ------------------------------------------------------------------------------------------------ fetch helpers
export const loadState = { total: 0, done: 0, onProgress: null };
async function track(p) {
  loadState.total++;
  try { return await p; } finally { loadState.done++; if (loadState.onProgress) loadState.onProgress(loadState.done, loadState.total); }
}
export const getJSON = (url) => track(fetch(url).then((r) => { if (!r.ok) throw new Error(url + ' ' + r.status); return r.json(); }));
export const getBuf = (url) => track(fetch(url).then((r) => { if (!r.ok) throw new Error(url + ' ' + r.status); return r.arrayBuffer(); }));

// ------------------------------------------------------------------------------------------------ materials
// The vertex-colour master material of the Unreal project (M_VC): colour * baked AO, a soft fresnel rim, optional
// glow, per-pixel hazard stripes (object space) and cow patches (UV0.x thresholded, UV0.y masks).
const VC_DEFS = {
  matte: { rim: 0.12, hazard: false },
  gloss: { rim: 0.10, hazard: false, shine: 1 },
  glow: { glow: true },
  hazard: { rim: 0.12, hazard: true },
  skin: { rim: 0.2 },
  cloth: { rim: 0.3 },
};
export const AO_FLOOR = { matte: 0.45, gloss: 0.45, glow: 1.0, hazard: 0.45, skin: 0.55, cloth: 0.5 };
export const PEOPLE_MATS = ['matte', 'gloss', 'glow', 'hazard', 'skin', 'cloth'];

function patchVC(mat, def) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uRim = { value: def.rim || 0 };
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vNsLocal;\nvarying vec2 vNsUv;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvNsLocal = position;\nvNsUv = uv;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vNsLocal;\nvarying vec2 vNsUv;\nuniform float uRim;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        {
          float w = clamp(fwidth(vNsUv.x) * 1.2, 0.002, 0.05);
          float sp = vNsUv.y * smoothstep(0.6 - w, 0.6 + w, vNsUv.x);
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.022, 0.018, 0.018), sp);
        }
        ${def.hazard ? `{
          vec3 P = vec3(vNsLocal.x, vNsLocal.z, vNsLocal.y) * 100.0;
          float s = (atan(P.y, P.x) * length(P.xy) + P.z) / 22.0;
          float w = clamp(fwidth(s) * 1.5, 1e-4, 0.5);
          float tri = abs(fract(s) - 0.5) * 2.0;
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.018, 0.018, 0.024), smoothstep(0.5 - w, 0.5 + w, tri));
        }` : ''}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += diffuseColor.rgb * uRim * pow(1.0 - clamp(dot(normalize(vNormal), normalize(vViewPosition)), 0.0, 1.0), 3.0);`);
  };
  mat.customProgramCacheKey = () => 'nsvc' + (def.hazard ? 'h' : '') + (def.rim || 0);
}

const _vcCache = new Map();
/** Shared vertex-colour material by slot name (matte, gloss, glow, hazard, skin, cloth). */
export function vcMat(kind) {
  if (_vcCache.has(kind)) return _vcCache.get(kind);
  const def = VC_DEFS[kind] || VC_DEFS.matte;
  let m;
  if (def.glow) {
    m = new THREE.MeshBasicMaterial({ vertexColors: true, color: new THREE.Color(1.9, 1.9, 1.9) });
  } else if (def.shine) {
    m = new THREE.MeshPhongMaterial({ vertexColors: true, specular: 0x30302c, shininess: 38 });
    patchVC(m, def);
  } else {
    m = new THREE.MeshLambertMaterial({ vertexColors: true });
    patchVC(m, def);
  }
  m.name = 'vc_' + kind;
  _vcCache.set(kind, m);
  return m;
}

const _flatCache = new Map();
/** M_Flat: a plain colour, optional world-space tile grid with grout lines, optional glow. */
export function flatMat(o) {
  const ck = o.color instanceof THREE.Color ? o.color.toArray().join(',') : o.color;     // (a Color stringifies as [object Object])
  const key = [ck, o.grid || 0, o.line || 0, o.grout ? o.grout.join(',') : '', o.glow || 0, o.side || 0, o.grime || 0].join('|');
  if (_flatCache.has(key)) return _flatCache.get(key);
  const col = o.color instanceof THREE.Color ? o.color : hexLin(o.color);
  const m = new THREE.MeshLambertMaterial({ color: col });
  if (o.side) m.side = o.side;
  if (o.glow) { m.emissive = col.clone(); m.emissiveIntensity = o.glow; }
  if (o.grid || o.grime) {
    const grout = o.grout ? new THREE.Color(o.grout[0], o.grout[1], o.grout[2]) : new THREE.Color(0.2, 0.2, 0.2);
    m.onBeforeCompile = (sh) => {
      sh.uniforms.uGrid = { value: o.grid || 0 };
      sh.uniforms.uLine = { value: o.line || 1.2 };
      sh.uniforms.uGrout = { value: grout };
      sh.uniforms.uGrime = { value: o.grime || 0 };
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vNsW;\nvarying vec3 vNsN;')
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          vec4 nsW = modelMatrix * vec4(position, 1.0);
          vNsW = vec3(nsW.x, nsW.z, nsW.y) * 100.0;
          vec3 nsN = normalize(mat3(modelMatrix) * normal);
          vNsN = vec3(nsN.x, nsN.z, nsN.y);`);
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', `#include <common>
          varying vec3 vNsW; varying vec3 vNsN;
          uniform float uGrid; uniform float uLine; uniform vec3 uGrout; uniform float uGrime;
          float nsHash(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
          float nsNoise(vec3 q) {
            vec3 i = floor(q), f = fract(q); f = f * f * (3.0 - 2.0 * f);
            return mix(mix(mix(nsHash(i), nsHash(i + vec3(1,0,0)), f.x), mix(nsHash(i + vec3(0,1,0)), nsHash(i + vec3(1,1,0)), f.x), f.y),
                       mix(mix(nsHash(i + vec3(0,0,1)), nsHash(i + vec3(1,0,1)), f.x), mix(nsHash(i + vec3(0,1,1)), nsHash(i + vec3(1,1,1)), f.x), f.y), f.z);
          }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          {
            vec3 a = abs(vNsN);
            if (uGrid > 0.0) {
              vec2 uv = a.z > 0.6 ? vNsW.xy : (a.x > a.y ? vNsW.yz : vNsW.xz);
              vec2 g = abs(fract(uv / uGrid + 0.5) - 0.5) * uGrid;
              float d = min(g.x, g.y);
              float aa = max(fwidth(uv.x), fwidth(uv.y));
              float k = 1.0 - smoothstep(uLine * 0.5, uLine + aa, d);
              k *= clamp(uLine * 1.6 / max(aa, 1e-4), 0.0, 1.0);
              diffuseColor.rgb = mix(diffuseColor.rgb, uGrout, k);
            }
            if (uGrime > 0.0) {
              float n = nsNoise(vNsW / 120.0) * 0.72 + nsNoise(vNsW / 44.0) * 0.28;
              float wall = 1.0 - clamp(a.z * 1.5, 0.0, 1.0);
              float low = 1.0 - 0.25 * wall * (1.0 - smoothstep(2.0, 60.0, vNsW.z));
              diffuseColor.rgb *= mix(1.0, mix(0.92, 1.08, n) * low, uGrime);
            }
          }`);
    };
    m.customProgramCacheKey = () => 'nsflat';
  }
  _flatCache.set(key, m);
  return m;
}

// ------------------------------------------------------------------------------------------------ models (.glb)
// The .glb files are written by Tools/sdf.py with one fixed layout (POSITION, NORMAL, COLOR_0 = linear RGB + AO in
// alpha, TEXCOORD_0, one index list per material), so a tiny reader is enough: no GLTFLoader needed.
const models = new Map();
export function model(name) { const m = models.get(name); if (!m) throw new Error('model not loaded: ' + name); return m; }

function parseGlb(buf, name) {
  const dv = new DataView(buf);
  const jl = dv.getUint32(12, true);
  const js = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl)));
  const binOff = 20 + jl + 8;
  const view = (acc, T, n) => {
    const a = js.accessors[acc], bv = js.bufferViews[a.bufferView];
    return new T(buf.slice(binOff + bv.byteOffset, binOff + bv.byteOffset + a.count * n * T.BYTES_PER_ELEMENT));
  };
  const prims = js.meshes[0].primitives;
  const at = prims[0].attributes;
  const pos = view(at.POSITION, Float32Array, 3), nrm = view(at.NORMAL, Float32Array, 3);
  const col4 = view(at.COLOR_0, Float32Array, 4), uv = view(at.TEXCOORD_0, Float32Array, 2);
  const nv = pos.length / 3;
  const floor = new Float32Array(nv).fill(0.45);
  const parts = prims.map((p) => ({ idx: view(p.indices, Uint32Array, 1), mat: js.materials[p.material].name }));
  for (const p of parts) if (AO_FLOOR[p.mat] !== 0.45) for (let i = 0; i < p.idx.length; i++) floor[p.idx[i]] = AO_FLOOR[p.mat];
  const col = new Float32Array(nv * 3);
  for (let i = 0; i < nv; i++) {
    const k = floor[i] + (1 - floor[i]) * col4[i * 4 + 3];
    col[i * 3] = col4[i * 4] * k; col[i * 3 + 1] = col4[i * 4 + 1] * k; col[i * 3 + 2] = col4[i * 4 + 2] * k;
  }
  // winding: make counter-clockwise triangles face along the stored normals
  let vote = 0;
  const idx0 = parts[0].idx;
  for (let t = 0; t < Math.min(idx0.length / 3, 200); t++) {
    const a = idx0[t * 3] * 3, b = idx0[t * 3 + 1] * 3, c = idx0[t * 3 + 2] * 3;
    const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
    const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    vote += Math.sign(nx * nrm[a] + ny * nrm[a + 1] + nz * nrm[a + 2]);
  }
  let total = 0;
  for (const p of parts) total += p.idx.length;
  const index = nv < 65536 ? new Uint16Array(total) : new Uint32Array(total);
  const g = new THREE.BufferGeometry();
  const mats = [];
  let o = 0;
  for (const p of parts) {
    if (vote < 0) for (let i = 0; i < p.idx.length; i += 3) { const t = p.idx[i + 1]; p.idx[i + 1] = p.idx[i + 2]; p.idx[i + 2] = t; }
    index.set(p.idx, o);
    g.addGroup(o, p.idx.length, mats.length);
    mats.push(vcMat(p.mat));
    o += p.idx.length;
  }
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.computeBoundingSphere();
  g.computeBoundingBox();
  return { name, geometry: g, materials: mats };
}

export async function loadModels(names) {
  await Promise.all(names.map(async (n) => { models.set(n, parseGlb(await getBuf('assets/meshes/' + n + '.glb'), n)); }));
}

/** A Mesh of a loaded model. */
export function mesh(name, shadow = true) {
  const m = model(name);
  const o = new THREE.Mesh(m.geometry, m.materials.length === 1 ? m.materials[0] : m.materials);
  o.castShadow = shadow; o.receiveShadow = true;
  return o;
}
/** An InstancedMesh of a loaded model. */
export function instanced(name, count, shadow = true) {
  const m = model(name);
  const o = new THREE.InstancedMesh(m.geometry, m.materials.length === 1 ? m.materials[0] : m.materials, count);
  o.castShadow = shadow; o.receiveShadow = true;
  o.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  o.frustumCulled = false;
  return o;
}

// Unreal's basic shapes are 100 cm across: here 1 m.
export const SHAPES = {
  Cube: new THREE.BoxGeometry(1, 1, 1),
  Cylinder: new THREE.CylinderGeometry(0.5, 0.5, 1, 20),
  Sphere: new THREE.SphereGeometry(0.5, 16, 12),
  Plane: new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2),     // Unreal's Plane: 100 x 100, facing up
};

const texLoader = new THREE.TextureLoader();
const _tex = new Map();
export function texture(name) {
  if (_tex.has(name)) return _tex.get(name);
  loadState.total++;
  const t = texLoader.load('assets/textures/' + name + '.png', () => { loadState.done++; }, undefined, () => { loadState.done++; });
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  _tex.set(name, t);
  return t;
}

// ------------------------------------------------------------------------------------------------ sound
export const audio = {
  ctx: null, buffers: new Map(), master: null, listener: [0, 0, 0], muted: false,
  async init(names) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx = new AC();
    this.master = this.ctx.createGain();
    this.master.gain.value = 0.9;
    this.master.connect(this.ctx.destination);
    await Promise.all(names.map(async (n) => {
      try {
        const b = await getBuf('assets/sounds/' + n + '.wav');
        this.buffers.set(n, await this.ctx.decodeAudioData(b));
      } catch (e) { console.warn('sound failed', n, e.message); }
    }));
  },
  resume() { if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume().catch(() => {}); },
  /** 2D sound. */
  play2D(name, vol = 1, pitch = 1, loop = false) {
    const b = this.ctx && this.buffers.get(name);
    if (!b) return null;
    const s = this.ctx.createBufferSource();
    s.buffer = b; s.playbackRate.value = pitch; s.loop = loop;
    const g = this.ctx.createGain();
    g.gain.value = vol;
    s.connect(g); g.connect(this.master);
    s.start();
    return s;
  },
  /** Sound at a UE world position with a soft falloff over `range` cm. */
  play(name, x, y, z, vol = 1, pitch = 1, range = 2500) {
    const dx = x - this.listener[0], dy = y - this.listener[1], dz = z - this.listener[2];
    const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
    const inner = range * 0.15;
    const k = d <= inner ? 1 : clamp(1 - (d - inner) / range, 0, 1);
    if (k <= 0.01) return null;
    return this.play2D(name, vol * k * k, pitch);
  },
};
export const SOUNDS = ['S_Bubble', 'S_Clank', 'S_Grind', 'S_Hum', 'S_Laptop', 'S_Moo0', 'S_Moo1', 'S_Moo2', 'S_MooPanic', 'S_Pickup',
  'S_Pour', 'S_Scrub', 'S_Shutter', 'S_Sparkle', 'S_Step0', 'S_Step1', 'S_Step2', 'S_Whir'];

export { THREE };
