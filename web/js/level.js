// The static plant: shell, props, signs, decals and lights from level.json (exported by Tools/export_web.py).
import { THREE, CM, v3, ueMat, setUE, flatMat, SHAPES, instanced, model, texture, hexLin, D2R } from './core.js';

const _m = new THREE.Matrix4();

function mergeGeoms(list) {
  let nv = 0, ni = 0;
  for (const g of list) { nv += g.attributes.position.count; ni += g.index.count; }
  const pos = new Float32Array(nv * 3), nrm = new Float32Array(nv * 3);
  const idx = nv < 65536 ? new Uint16Array(ni) : new Uint32Array(ni);
  let vo = 0, io = 0;
  for (const g of list) {
    pos.set(g.attributes.position.array, vo * 3);
    nrm.set(g.attributes.normal.array, vo * 3);
    const a = g.index.array;
    for (let i = 0; i < a.length; i++) idx[io + i] = a[i] + vo;
    vo += g.attributes.position.count; io += a.length;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  out.setIndex(new THREE.BufferAttribute(idx, 1));
  return out;
}


export function buildLevel(G, L) {
  const scene = G.scene;
  const col = G.colliders;      // { boxes: [{x0,x1,y0,y1}], circles: [{x,y,r}] }

  // ---------------------------------------------------------------- shell boxes, merged per material
  const groups = new Map();
  for (const b of L.boxes) {
    const isShell = b.label === 'Ceiling' || b.label === 'Floor' || b.label === 'ClosetFloor' || b.label === 'FloorTop' || b.shape === 'Plane';
    const cast = b.shadow && !isShell && b.label !== 'Beam' && b.label !== 'Seam' && b.label !== 'Line' && b.label !== 'Hazard';
    const key = [b.color, b.grid || 0, b.line || 0, b.grout ? b.grout.join(',') : '', b.glow, b.grime || 0, cast ? 1 : 0, b.shape === 'Sphere' ? 's' : ''].join('|');
    if (!groups.has(key)) groups.set(key, { b, cast, list: [] });
    const g = SHAPES[b.shape].clone();
    ueMat(_m, b.loc[0], b.loc[1], b.loc[2], b.rot[0], b.rot[1], b.rot[2], b.scale[0], b.scale[1], b.scale[2]);
    g.applyMatrix4(_m);
    groups.get(key).list.push(g);
    // collision: upright boxes (any quarter turn). Walls stop a walking person where they overlap the capsule's
    // height (G.collide); every solid box also blocks sight lines, photos and the Tape Light (G.raycast)
    const quarter = b.rot[0] === 0 && b.rot[2] === 0 && Math.abs(b.rot[1] / 90 - Math.round(b.rot[1] / 90)) < 1e-3;
    if (b.collide && quarter) {
      const turned = Math.abs(Math.round(b.rot[1] / 90)) % 2 === 1;
      const hx = b.scale[turned ? 1 : 0] * 50, hy = b.scale[turned ? 0 : 1] * 50, hz = b.scale[2] * 50;
      const box = { x0: b.loc[0] - hx, x1: b.loc[0] + hx, y0: b.loc[1] - hy, y1: b.loc[1] + hy, z0: b.loc[2] - hz, z1: b.loc[2] + hz };
      G.solids.push(box);
      if (!isShell && (box.z1 - box.z0) > 20 && b.label !== 'Seam') col.boxes.push(box);
    }
  }
  for (const { b, cast, list } of groups.values()) {
    const mesh = new THREE.Mesh(mergeGeoms(list), flatMat({ color: b.color, grid: b.grid, line: b.line, grout: b.grout, glow: b.glow, grime: b.grime }));
    mesh.castShadow = cast; mesh.receiveShadow = true;
    mesh.name = 'shell_' + b.label;
    scene.add(mesh);
    for (const g of list) g.dispose();
  }

  // ---------------------------------------------------------------- props (instanced per model)
  const byMesh = new Map();
  for (const m of L.meshes) { if (!byMesh.has(m.mesh)) byMesh.set(m.mesh, []); byMesh.get(m.mesh).push(m); }
  for (const [name, list] of byMesh) {
    const small = /Conduit|Baseboard|Bracket|Outlet|Switch|Junction|Drain|Clamp/.test(name);
    const im = instanced(name, list.length, !small);
    im.instanceMatrix.setUsage(THREE.StaticDrawUsage);
    list.forEach((m, i) => {
      const s = m.scale || [1, 1, 1];
      im.setMatrixAt(i, ueMat(_m, m.loc[0], m.loc[1], m.loc[2], m.rot[0], m.rot[1], m.rot[2], s[0], s[1], s[2]));
      // anything placed with collision blocks walkers: its model's own box (Unreal gives each mesh a simple box
      // collision too), turned with it. Wall-mounted and overhead things are placed without collision.
      if (m.collide && m.loc[2] < 150) {
        const bb = model(name).geometry.boundingBox;
        // model space is three's (metres, Y up): x = Unreal X, z = Unreal Y, y = Unreal Z
        const ax0 = bb.min.x * 100 * s[0], ax1 = bb.max.x * 100 * s[0], ay0 = bb.min.z * 100 * s[1], ay1 = bb.max.z * 100 * s[1];
        const z0 = m.loc[2] + bb.min.y * 100 * s[2], z1 = m.loc[2] + bb.max.y * 100 * s[2];
        if (Math.max(ax1 - ax0, ay1 - ay0) >= 12 && z1 - z0 >= 8) {
          const yaw = m.rot[1] * D2R, c = Math.cos(yaw), sn = Math.sin(yaw);
          let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
          for (const [px, py] of [[ax0, ay0], [ax1, ay0], [ax1, ay1], [ax0, ay1]]) {
            const wx = px * c - py * sn, wy = px * sn + py * c;
            x0 = Math.min(x0, wx); x1 = Math.max(x1, wx); y0 = Math.min(y0, wy); y1 = Math.max(y1, wy);
          }
          // not a quarter turn: the turned box's bounds overstate it, so trim them toward its middle
          const quarter = Math.abs(m.rot[1] / 90 - Math.round(m.rot[1] / 90)) < 0.02;
          const k = quarter ? 1 : 0.82, mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
          col.boxes.push({ x0: m.loc[0] + mx + (x0 - mx) * k, x1: m.loc[0] + mx + (x1 - mx) * k, y0: m.loc[1] + my + (y0 - my) * k, y1: m.loc[1] + my + (y1 - my) * k, z0, z1, prop: name });
        }
      }
    });
    im.name = name;
    scene.add(im);
  }

  // ---------------------------------------------------------------- pictures: posters, signs, the big screen, the sky
  const quad = (c, ax, ay, hw, hh) => {
    // c centre, ax = right, ay = down (UE vectors); returns positions (three) for a 2-triangle quad + uvs
    const P = [];
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      P.push((c[0] + ax[0] * a * hw + ay[0] * b * hh) * CM, (c[2] + ax[2] * a * hw + ay[2] * b * hh) * CM, (c[1] + ax[1] * a * hw + ay[1] * b * hh) * CM);
    }
    return P;
  };
  const QUAD_UV = [0, 1, 1, 1, 1, 0, 0, 0], QUAD_IDX = [0, 1, 2, 0, 2, 3];
  for (const im of L.images) {
    const z = im.axes.z, x = im.axes.x;
    const y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]];
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(quad(im.loc, x, y, im.scale[0] * 50, im.scale[1] * 50), 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(QUAD_UV, 2));
    g.setIndex(QUAD_IDX);
    const bright = im.glow >= 1 ? 1.25 : 0.55 + im.glow * 1.5;
    const mat = new THREE.MeshBasicMaterial({ map: texture(im.tex), side: THREE.DoubleSide, color: new THREE.Color(bright, bright, bright) });
    if (im.tex === 'T_NightSky') mat.fog = false;
    const mesh = new THREE.Mesh(g, mat);
    mesh.name = im.tex;
    scene.add(mesh);
  }

  // ---------------------------------------------------------------- decals: flat cards just off the surface
  const dec = new Map();
  const ax = new THREE.Vector3(), ay = new THREE.Vector3(), az = new THREE.Vector3(), q = new THREE.Quaternion();
  for (const d of L.decals) {
    if (!dec.has(d.tex)) dec.set(d.tex, { pos: [], uv: [], idx: [] });
    const D = dec.get(d.tex);
    // the decal projects along its local X; its card spans local Y (half = size[1]) and local Z (half = size[2])
    _m.identity();
    ueMat(_m, 0, 0, 0, d.rot[0], d.rot[1], d.rot[2]);
    ax.set(1, 0, 0).applyMatrix4(_m); ay.set(0, 0, 1).applyMatrix4(_m); az.set(0, 1, 0).applyMatrix4(_m);
    const c = v3(d.loc[0], d.loc[1], d.loc[2]).addScaledVector(ax, -(0.4 + (D.pos.length / 12 % 5) * 0.08) * CM);
    const base = D.pos.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      D.pos.push(c.x + ay.x * a * d.size[1] * CM + az.x * b * d.size[2] * CM, c.y + ay.y * a * d.size[1] * CM + az.y * b * d.size[2] * CM, c.z + ay.z * a * d.size[1] * CM + az.z * b * d.size[2] * CM);
    }
    D.uv.push(0, 0, 1, 0, 1, 1, 0, 1);
    D.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }
  for (const [tex, D] of dec) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(D.pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(D.uv, 2));
    g.setIndex(D.idx);
    const mat = new THREE.MeshBasicMaterial({ map: texture(tex), transparent: true, depthWrite: false, side: THREE.DoubleSide,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, color: 0xb8b4ac, opacity: 0.85 });
    const mesh = new THREE.Mesh(g, mat);
    mesh.renderOrder = 2;
    mesh.name = 'decal_' + tex;
    scene.add(mesh);
  }

  // ---------------------------------------------------------------- lights
  // Unreal: candela point lights under manual exposure. Here the same lamps with the same colours; one soft
  // overhead light stands in for the lamps' shadows (a shadow map per lamp is too much for a laptop).
  const K = 1.0;
  G.lights = { lamps: [] };
  for (const l of L.lights) {
    const c = l.light_color ? new THREE.Color().setRGB(l.light_color[0], l.light_color[1], l.light_color[2], THREE.SRGBColorSpace) : new THREE.Color(1, 1, 1);
    if (l.type === 'PointLight') {
      const pl = new THREE.PointLight(c, l.intensity * K * (l.label === 'LampLight' ? 0.55 : 1), l.attenuation_radius * CM, 2);
      v3(l.loc[0], l.loc[1], l.loc[2], pl.position);
      pl.name = l.label;
      scene.add(pl);
      if (l.label === 'LampLight') G.lights.lamps.push(pl);
      G.lights[l.label] = pl;
    } else if (l.type === 'SpotLight') {
      const sl = new THREE.SpotLight(c, l.intensity * K * 0.6, l.attenuation_radius * CM, l.outer_cone_angle * D2R, 0.5, 2);
      v3(l.loc[0], l.loc[1], l.loc[2], sl.position);
      // aimed along its rotation (the plant's spots all point straight down; the bank's office wash doesn't)
      const sp = l.rot[0] * D2R, sy = l.rot[1] * D2R;
      v3(l.loc[0] + Math.cos(sp) * Math.cos(sy) * 100, l.loc[1] + Math.cos(sp) * Math.sin(sy) * 100, l.loc[2] + Math.sin(sp) * 100, sl.target.position);
      scene.add(sl, sl.target);
      G.lights[l.label] = sl;
    }
  }
  // the soft overhead light's shadow box fits the level's floor slabs (the plant: about 48 x 38 m round (22, -2);
  // the bank: its marble and its carpet)
  let fx0 = 1e9, fx1 = -1e9, fy0 = 1e9, fy1 = -1e9, floorM2 = 0;
  for (const b of L.boxes) {
    const hx = b.scale[0] * 50, hy = b.scale[1] * 50, hz = b.scale[2] * 50;
    if (b.shape !== 'Cube' || b.rot[0] || b.rot[1] || b.rot[2] || b.loc[2] + hz > 0.5 || b.loc[2] - hz > -5) continue;
    fx0 = Math.min(fx0, b.loc[0] - hx); fx1 = Math.max(fx1, b.loc[0] + hx); fy0 = Math.min(fy0, b.loc[1] - hy); fy1 = Math.max(fy1, b.loc[1] + hy);
    floorM2 += b.scale[0] * b.scale[1];
  }
  // the fill below (sky bounce, soft overhead) is tuned on the plant: about 2.8 cd of lamps per square metre of floor.
  // A level lit more dimly (the bank: about 0.8) gets proportionally less, so its lamps make pools in the dark
  const lampCd = L.lights.reduce((s, l) => s + (l.type === 'PointLight' || l.type === 'SpotLight' ? l.intensity : 0), 0);
  const fill = floorM2 > 0 ? Math.min(1, Math.max(0.1, lampCd / floorM2 / 2.8)) : 1;
  G.lights.fill = fill;
  // the moonlit night outside + bounce: a cool sky / warm floor ambient
  const hemi = new THREE.HemisphereLight(new THREE.Color(0.62, 0.60, 0.80), new THREE.Color(0.55, 0.47, 0.38), 0.75 * fill);
  scene.add(hemi);
  G.lights.hemi = hemi;
  if (fx0 > fx1) { fx0 = -2000; fx1 = 2000; fy0 = -2000; fy1 = 2000; }
  const cx = (fx0 + fx1) * 0.5 * CM, cz = (fy0 + fy1) * 0.5 * CM, ex = (fx1 - fx0) * 0.5 * CM + 1, ez = (fy1 - fy0) * 0.5 * CM + 1;
  G.bounds = { x0: fx0, x1: fx1, y0: fy0, y1: fy1 };
  const sun = new THREE.DirectionalLight(new THREE.Color(1.0, 0.86, 0.68), 1.35 * fill);
  sun.position.set(cx + 3, 30, cz - 4);
  sun.target.position.set(cx, 0, cz);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const sc = sun.shadow.camera;
  sc.left = -ex; sc.right = ex; sc.top = ez; sc.bottom = -ez; sc.near = 5; sc.far = 40;
  sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03; sun.shadow.radius = 5;
  scene.add(sun, sun.target);
  G.lights.sun = sun;

  // haze
  scene.fog = new THREE.FogExp2(new THREE.Color(0.10, 0.10, 0.17), 0.009);
  scene.background = new THREE.Color(0.01, 0.012, 0.03);
}

/** A flat text card (door sign, speech). Returns {mesh, set(text)}. */
export function textCard(text, opts = {}) {
  const cv = document.createElement('canvas');
  cv.width = opts.w || 512; cv.height = opts.h || 128;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const draw = (t) => {
    const c = cv.getContext('2d');
    c.clearRect(0, 0, cv.width, cv.height);
    c.font = `bold ${opts.px || 84}px "Trebuchet MS", "Segoe UI", sans-serif`;
    c.textAlign = 'center'; c.textBaseline = 'middle';
    if (opts.stroke) { c.lineWidth = opts.px ? opts.px / 6 : 12; c.strokeStyle = opts.stroke; c.lineJoin = 'round'; c.strokeText(t, cv.width / 2, cv.height / 2, cv.width - 20); }
    c.fillStyle = opts.color || '#fffaeb';
    c.fillText(t, cv.width / 2, cv.height / 2, cv.width - 20);
    tex.needsUpdate = true;
  };
  draw(text);
  return { tex, draw, aspect: cv.width / cv.height };
}
export { setUE, hexLin };
