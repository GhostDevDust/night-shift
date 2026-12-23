// The Unreal project's look after lighting: the ink outline (Tools/ns_outline.py: edges where depth jumps or normals
// turn, drawn as a darkened, slightly purple line that fades with distance), then filmic tone mapping.
// The world (and the hands on top of it) render into an HDR target with a depth texture; a normals pass feeds the
// crease lines; one full-screen pass composites, tone maps and writes sRGB (to the screen or a photo).
import { THREE } from './core.js';

const VERT = `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const FRAG = `
precision highp float;
varying vec2 vUv;
uniform sampler2D tColor, tDepth, tNormal;
uniform vec2 uTexel;
uniform float uNear, uFar, uWidth, uStrength, uExposure, uOutline;
uniform vec3 uInk;
float lin(float d) { float z = d * 2.0 - 1.0; return (2.0 * uNear * uFar) / (uFar + uNear - z * (uFar - uNear)); }
vec3 aces(vec3 x) {   // the same filmic curve three.js uses (ACESFilmicToneMapping)
  const mat3 IN = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);
  const mat3 OUT = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
  x = IN * x;
  vec3 a = x * (x + 0.0245786) - 0.000090537;
  vec3 b = x * (0.983729 * x + 0.4329510) + 0.238081;
  return clamp(OUT * (a / b), 0.0, 1.0);
}
vec3 toSRGB(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }
void main() {
  vec3 c = texture2D(tColor, vUv).rgb;
  if (uOutline > 0.5) {
    float d0 = lin(texture2D(tDepth, vUv).r) * 100.0;          // cm, like the Unreal material
    vec3 n0 = texture2D(tNormal, vUv).rgb * 2.0 - 1.0;
    float e = 0.0;
    vec2 o[4]; o[0] = vec2(1.0, 0.0); o[1] = vec2(-1.0, 0.0); o[2] = vec2(0.0, 1.0); o[3] = vec2(0.0, -1.0);
    for (int i = 0; i < 4; i++) {
      vec2 uv2 = vUv + o[i] * uTexel * uWidth;
      float d = lin(texture2D(tDepth, uv2).r) * 100.0;
      vec3 n = texture2D(tNormal, uv2).rgb * 2.0 - 1.0;
      e = max(e, clamp((abs(d - d0) / max(d0, 1.0) - 0.035) * 12.0, 0.0, 1.0));
      e = max(e, clamp((0.82 - dot(normalize(n), normalize(n0))) * 4.0, 0.0, 1.0));
    }
    float fade = clamp(1.0 - (d0 - 900.0) / 5000.0, 0.0, 1.0);
    c = mix(c, c * uInk * 2.2, e * fade * uStrength);
  }
  gl_FragColor = vec4(toSRGB(aces(c * uExposure)), 1.0);
}`;

export class Post {
  constructor(renderer) {
    this.r = renderer;
    this.outline = true;
    this.exposure = 1.0;
    this.normalMat = new THREE.MeshNormalMaterial();
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: FRAG, depthTest: false, depthWrite: false,
      uniforms: {
        tColor: { value: null }, tDepth: { value: null }, tNormal: { value: null }, uTexel: { value: new THREE.Vector2() },
        uNear: { value: 0.05 }, uFar: { value: 400 }, uWidth: { value: 1.2 }, uStrength: { value: 0.75 },
        uInk: { value: new THREE.Vector3(0.10, 0.06, 0.16) }, uExposure: { value: 1 }, uOutline: { value: 1 },
      },
    }));
    this.quad.frustumCulled = false;
    this.qScene = new THREE.Scene(); this.qScene.add(this.quad);
    this.qCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.targets = new Map();
  }

  /** Render targets of one size (the screen, or a 512 photo). */
  set(w, h) {
    const key = w + 'x' + h;
    if (this.targets.has(key)) return this.targets.get(key);
    const depth = new THREE.DepthTexture(w, h); depth.type = THREE.UnsignedIntType;
    const color = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthTexture: depth, samples: 0 });
    const normal = new THREE.WebGLRenderTarget(w, h, { type: THREE.UnsignedByteType });
    const out = { color, normal, w, h };
    this.targets.set(key, out);
    return out;
  }
  resize() { for (const t of this.targets.values()) { t.color.dispose(); t.normal.dispose(); } this.targets.clear(); }

  /** The world with its outline into `dest` (null = the screen), then the hands on top. The hands go last, straight
   *  to the output with three's own (identical) tone mapping, so clearing depth for them can't wipe the world's
   *  depth that the outline reads. */
  render(scene, camera, vmScene, vmCamera, dest = null, w, h) {
    const r = this.r, T = this.set(w, h);
    const prevAuto = r.autoClear;
    r.setRenderTarget(T.color);
    r.autoClear = true;
    r.render(scene, camera);
    if (this.outline) {
      r.setRenderTarget(T.normal);
      r.autoClear = true;
      const bg = scene.background, fog = scene.fog;
      scene.background = null; scene.fog = null;
      // see-through things (decals, blob shadows, speech) aren't in the depth either: keep them out of the normals,
      // or the outline draws a box round every grime patch
      const off = this._off || (this._off = []);
      off.length = 0;
      scene.traverseVisible((o) => {
        const m = o.material;
        if (o.isSprite || (m && !Array.isArray(m) && m.transparent && !m.depthWrite) || o.userData.noOutline) off.push(o);
      });
      for (const o of off) o.visible = false;
      scene.overrideMaterial = this.normalMat;
      r.setClearColor(0x8080ff, 1);
      r.render(scene, camera);
      for (const o of off) o.visible = true;
      scene.overrideMaterial = null; scene.background = bg; scene.fog = fog;
      r.setClearColor(0x000000, 1);
    }
    const u = this.quad.material.uniforms;
    u.tColor.value = T.color.texture; u.tDepth.value = T.color.depthTexture; u.tNormal.value = T.normal.texture;
    u.uTexel.value.set(1 / w, 1 / h);
    u.uNear.value = camera.near; u.uFar.value = camera.far;
    u.uOutline.value = this.outline ? 1 : 0;
    u.uExposure.value = this.exposure;
    r.setRenderTarget(dest);
    r.autoClear = true;
    r.render(this.qScene, this.qCam);
    if (vmScene) {
      const tm = r.toneMapping, te = r.toneMappingExposure;
      r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = this.exposure;
      r.autoClear = false; r.clearDepth();
      r.render(vmScene, vmCamera);
      r.toneMapping = tm; r.toneMappingExposure = te;
    }
    r.autoClear = prevAuto;
  }
}
