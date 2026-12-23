// The janitor, first person: a port of ANSCharacter (NSCharacter.cpp). Unreal units throughout (cm, X forward, Z up).
// loc = the capsule's middle, like GetActorLocation(); eye = the camera.
import { THREE, CM, D2R, R2D, clamp, lerp, smooth, finterp, angInterp, normAngle, yawOf, rand, randInt, setUE, v3, ueQuat,
  mesh, flatMat, hexLin, SHAPES, audio } from './core.js';
import { Stage, Tool } from './story.js';
import { hook } from './registry.js';

const RADIUS = 34, HALF = 88, HALF_CROUCH = 34;
const WALK = 360, SPRINT = 580, CROUCH = 170, ACCEL = 2048, FRICTION = 9, BRAKE = 1800, JUMP = 420, GRAVITY = 980;
const EYE_STAND = HALF + 66, EYE_CROUCH = HALF_CROUCH + 20;     // feet to eye

const _v = new THREE.Vector3();

export class Player {
  constructor(G) {
    this.G = G;
    this.loc = [0, 0, HALF]; this.vel = [0, 0, 0]; this.yaw = 0; this.pitch = 0;
    this.half = HALF; this.crouched = false; this.wantCrouch = false; this.onGround = true;
    this.eyeH = EYE_STAND; this.eye = [0, 0, EYE_STAND];
    this.move = [0, 0];                // input: right, forward
    this.sprint = false; this.useHeld = false; this.inputLocked = false;
    this.focus = null; this.focusPrompt = ''; this.scrubTarget = null; this.scrubbing = false;
    this.reachVent = null; this.unscrewing = false; this.actionLabel = ''; this.actionProgress = -1;
    this.cineT = 0; this.cineTarget = null;
    this.kneeling = false; this.kneelLook = [0, 0, 0]; this.kneelAmt = 0; this.kneelLean = 0;
    this.hideSpot = null;
    this.walkT = 0; this.walkIn = [0, 0];
    this.photoCooldown = 0;
    // view model state
    this.bobT = 0; this.bobAmt = 0; this.scrubT = 0; this.scrubAmt = 0; this.pickupDip = 0; this.snap = 0;
    this.shownTool = Tool.None; this.swapDown = 0; this.reachAmt = 0; this.twistT = 0; this.lowerAmt = 1; this.sway = [0, 0];
    this.buildViewModel();
    // the held Tape Light and the camera flash light the world (made once: adding lights later recompiles every shader)
    this.heldLight = new THREE.SpotLight(new THREE.Color(1, 0.93, 0.78), 0, 15, 28 * D2R, 0.6, 2);
    this.flash = new THREE.PointLight(new THREE.Color(1, 0.97, 0.9), 0, 25, 2);
    G.scene.add(this.heldLight, this.heldLight.target, this.flash);
    this.flashI = 0;
  }

  get feetZ() { return this.loc[2] - this.half; }

  /** Put the feet here, facing yaw. */
  place(x, y, z, yaw, pitch = 0) {
    this.loc = [x, y, z + this.half]; this.vel = [0, 0, 0]; this.yaw = yaw; this.pitch = pitch;
    this.updateEye(0);
  }

  // ------------------------------------------------------------------------------------------- input
  look(dx, dy) {
    if (this.inputLocked || this.cineT > 0) return;
    const k = this.G.settings.sens;
    this.yaw = normAngle(this.yaw + dx * k);
    this.pitch = clamp(this.pitch - dy * k, -88, 88);
    this.sway[0] += dx * 0.05 * k * 8; this.sway[1] += dy * 0.05 * k * 8;
  }
  interactPressed() {
    if (this.inputLocked) return;
    if (this.hideSpot) { this.hideSpot.leave(this); return; }
    const f = this.focus;
    if (f && (!f.canInteract || f.canInteract(this))) f.interact(this);
  }
  useStarted() {
    if (this.inputLocked) return;
    this.useHeld = true;
    const S = this.G.story;
    if (S.equipped === Tool.Polaroid) this.takePhoto();
    if (S.equipped === Tool.TapeLight) this.placeTapeLight();
  }
  useStopped() { this.useHeld = false; }
  tool(n) {
    const S = this.G.story;
    if (n === 1) S.equip(S.owned.has(Tool.MopDriver) ? Tool.MopDriver : Tool.Mop);
    else if (n === 2) S.equip(Tool.Polaroid);
    else if (n === 3) S.equip(Tool.TapeLight);
    else S.equip(Tool.None);
  }
  toggleCrouch() {
    if (this.inputLocked || this.hideSpot) return;
    this.wantCrouch = !(this.crouched || this.wantCrouch);
  }
  jump() {
    if (this.inputLocked || this.cineT > 0 || this.hideSpot || !this.onGround || this.crouched) return;
    this.vel[2] = JUMP; this.onGround = false;
  }
  playPickup() { this.pickupDip = 1; }
  cinematic(target, secs) { this.cineTarget = target; this.cineT = secs; }
  inCinematic() { return this.cineT > 0; }
  kneel(lookAt) { this.kneeling = true; this.kneelLook = lookAt.slice(); }
  standUp() { this.kneeling = false; }
  scriptWalk(secs, fwd, right) { this.walkT = secs; this.walkIn = [right, fwd]; }

  // --- sneaking
  isHiddenFromGuards() {
    if (this.hideSpot) return true;
    const M = this.G.mission;
    return !!(M && M.isInDuct && M.isInDuct(this.loc));
  }
  hideIn(spot) { this.hideSpot = spot; this.G.story.toast('Hidden. E to step out.', [0.6, 1, 0.8], 2.5); }
  leaveHide() { this.hideSpot = null; }
  isInLocker() { return !!this.hideSpot; }

  // ------------------------------------------------------------------------------------------- view model
  buildViewModel() {
    const G = this.G;
    this.vmRoot = new THREE.Group();          // the camera, in Unreal terms (children use setUE: X forward, Y right, Z up)
    this.viewRoot = new THREE.Group(); this.vmRoot.add(this.viewRoot);
    this.mopRoot = new THREE.Group(); this.camRoot = new THREE.Group(); this.lightRoot = new THREE.Group();
    this.viewRoot.add(this.mopRoot, this.camRoot, this.lightRoot);
    G.vmScene.add(this.vmRoot);
    const part = (parent, model, x, y, z, p, yw, r, sx, sy = sx, sz = sx) => {
      const m = mesh(model, false); m.castShadow = false; setUE(m, x, y, z, p, yw, r, sx, sy, sz); parent.add(m); return m;
    };
    // Mop: held diagonally, grip in the right glove low on the right, head out ahead on the floor
    part(this.mopRoot, 'SM_Mop', 0, 0, -95, 0, 0, 0, 1);
    part(this.mopRoot, 'SM_Glove', 0, 0, 0, 0, 0, 0, 0.75);
    part(this.mopRoot, 'SM_Glove', 0, 0, -34, 0, 0, 0, 0.75, -0.75, 0.75);
    // Mop-Driver: a screwdriver taped to the mop head end, pointing out past it
    this.driver = new THREE.Group(); this.mopRoot.add(this.driver);
    part(this.driver, 'SM_Screwdriver', 0, 0, -158, -90, 0, 0, 1.3);
    const tape = new THREE.Mesh(SHAPES.Cylinder, flatMat({ color: 'A9B0B8' })); setUE(tape, 0, 0, -140, 0, 0, 0, 0.07, 0.07, 0.09); this.driver.add(tape);
    // Tape Light: the taped flashlight in the right glove
    part(this.lightRoot, 'SM_TapeLight', 4, 0, 0, 0, 0, 0, 1.2);
    part(this.lightRoot, 'SM_Glove', -2, 0, 0, 0, 0, 90, 0.75);
    // Polaroid: built from shapes, held in both hands at chest height
    const box = (shape, x, y, z, sx, sy, sz, col, p = 0, yw = 0, r = 0, glow = 0) => {
      const m = new THREE.Mesh(SHAPES[shape], flatMat({ color: col, glow })); setUE(m, x, y, z, p, yw, r, sx, sy, sz); this.camRoot.add(m); return m;
    };
    box('Cube', 0, 0, 0, 0.14, 0.22, 0.15, 'F3EBDD');
    box('Cube', 0.5, 0, -3.5, 0.142, 0.222, 0.03, '2B2B35');
    box('Cube', 7.1, -6, 4, 0.005, 0.03, 0.06, 'FF5A5A');
    box('Cube', 7.1, -3, 4, 0.005, 0.03, 0.06, 'FFC43D');
    box('Cube', 7.1, 0, 4, 0.005, 0.03, 0.06, '4CC9F0');
    box('Cylinder', 8, 2, 0, 0.09, 0.09, 0.05, '2B2B35', 90);
    box('Cylinder', 10.6, 2, 0, 0.06, 0.06, 0.01, '5AA7D6', 90, 0, 0, 0.4);
    box('Cube', 7.2, 7.5, 5, 0.01, 0.05, 0.03, 'FFFFFF', 0, 0, 0, 0.6);
    box('Cube', 0, -6, 0, 0.145, 0.035, 0.155, 'A9B0B8', 0, 0, 12);
    part(this.camRoot, 'SM_Glove', -2, 12, -2, 0, 0, 0, 0.6);
    part(this.camRoot, 'SM_Glove', -2, -12, -2, 0, 0, 0, 0.6, -0.6, 0.6);
    this.mopRoot.visible = this.camRoot.visible = this.lightRoot.visible = false;
  }

  updateViewModel(dt) {
    const S = this.G.story, tool = S.equipped;
    const speed = Math.hypot(this.vel[0], this.vel[1]);
    this.bobAmt = finterp(this.bobAmt, this.onGround ? clamp(speed / 400, 0, 1.4) : 0, dt, 8);
    const prevBob = this.bobT;
    this.bobT += dt * (speed > 10 ? (this.sprint ? 13 : 9.5) : 2);
    if (speed > 40 && this.onGround && Math.floor(prevBob / Math.PI) !== Math.floor(this.bobT / Math.PI)) {
      audio.play2D(['S_Step0', 'S_Step1', 'S_Step2'][randInt(0, 2)], 0.35, rand(0.9, 1.1));
    }
    this.scrubAmt = finterp(this.scrubAmt, this.scrubbing ? 1 : 0, dt, 10);
    this.scrubT += dt * 9 * this.scrubAmt;
    this.pickupDip = Math.max(0, this.pickupDip - dt * 2.5);
    this.snap = Math.max(0, this.snap - dt * 3);
    this.sway[0] = finterp(this.sway[0], 0, dt, 7); this.sway[1] = finterp(this.sway[1], 0, dt, 7);
    // swapping tools: the old one dips out of view, the new one comes up
    if (tool !== this.shownTool) {
      this.swapDown = finterp(this.swapDown, 1, dt, 14);
      if (this.swapDown > 0.93 || this.shownTool === Tool.None) this.shownTool = tool;
    } else this.swapDown = finterp(this.swapDown, 0, dt, 10);
    const mopShown = this.shownTool === Tool.Mop || this.shownTool === Tool.MopDriver;
    this.lowerAmt = finterp(this.lowerAmt, this.shownTool === Tool.None || this.kneelAmt > 0.1 ? 1 : 0, dt, 9);
    const up = this.lowerAmt < 0.95;
    this.mopRoot.visible = mopShown && up;
    this.driver.visible = this.shownTool === Tool.MopDriver;
    this.camRoot.visible = this.shownTool === Tool.Polaroid && up;
    this.lightRoot.visible = this.shownTool === Tool.TapeLight && up;
    const lightOn = this.shownTool === Tool.TapeLight && up;

    const down = this.lowerAmt + this.swapDown * 0.9 + this.pickupDip * 0.5;
    const bobY = Math.sin(this.bobT) * 1.2 * this.bobAmt, bobZ = -Math.abs(Math.cos(this.bobT)) * 1.4 * this.bobAmt;
    setUE(this.viewRoot, 0, bobY - this.sway[0] * 2, bobZ - this.sway[1] * 2 - 45 * down, -this.sway[1] * 2, this.sway[0] * 2, 0);
    const sx = Math.sin(this.scrubT) * this.scrubAmt;
    this.reachAmt = finterp(this.reachAmt, this.reachVent && this.shownTool === Tool.MopDriver ? 1 : 0, dt, 6);
    this.twistT += dt * (this.unscrewing ? 9 : 0);
    const twist = this.unscrewing ? Math.sin(this.twistT) * 35 : 0, R = this.reachAmt;
    setUE(this.mopRoot, lerp(42 + 8 * this.scrubAmt, 30, R), lerp(24 + sx * 6, 18, R), lerp(-16, -34, R),
      lerp(79 - this.scrubAmt * 2, 122, R), lerp(-8 + sx * 12, -6, R), lerp(sx * 8, twist, R));
    setUE(this.lightRoot, 40, 20, -22, 2, -4, 0);
    setUE(this.camRoot, 58 - this.snap * 5, 14, -34 + this.snap * 2, this.snap * 6, 0, 0);

    // the vm root follows the eye; the held light shines along the view from the flashlight
    setUE(this.vmRoot, this.eye[0], this.eye[1], this.eye[2], this.pitch, this.yaw, 0);
    this.heldLight.intensity = lightOn ? 70 : 0;
    if (lightOn) {
      this.vmRoot.updateMatrixWorld(true);
      this.lightRoot.localToWorld(v3(16, 0, 0, _v));
      this.heldLight.position.copy(_v);
      this.lightRoot.localToWorld(v3(600, 0, 0, _v));
      this.heldLight.target.position.copy(_v);
    }
  }

  // ------------------------------------------------------------------------------------------- per frame
  forward() {
    const cp = Math.cos(this.pitch * D2R);
    return [Math.cos(this.yaw * D2R) * cp, Math.sin(this.yaw * D2R) * cp, Math.sin(this.pitch * D2R)];
  }

  updateFocus() {
    const G = this.G, S = G.story, From = this.eye, Dir = this.forward();
    this.focus = null; this.focusPrompt = ''; this.scrubTarget = null; this.reachVent = null;
    const wall = G.raycast(From, Dir, 480);
    const wallT = wall ? wall.t : 1e9;
    let best = 260, hit = null;
    for (const a of G.interactables) {
      if (!a.focus || a.dead) continue;
      const at = typeof a.focus.at === 'function' ? a.focus.at() : a.focus.at;
      const t = raySphere(From, Dir, at, a.focus.r + 6);
      if (t === null || t > best || t > wallT + 2) continue;
      if (a.canInteract && !a.canInteract(this)) continue;
      best = t; hit = a;
    }
    if (hit) { this.focus = hit; this.focusPrompt = hit.prompt(this); }
    // high things: vents are out of arm's reach, but not out of Mop-Driver reach
    if (!this.focus) {
      let vbest = 480, vent = null;
      for (const v of G.vents) {
        const t = raySphere(From, Dir, v.reach.at, v.reach.r);
        if (t !== null && t < vbest && t < wallT + 30) { vbest = t; vent = v; }
      }
      if (vent && !vent.isOpen()) {
        if (S.equipped === Tool.MopDriver) this.reachVent = vent;
        else if ((S.items.Screwdriver || 0) > 0 && S.hasMop()) this.focusPrompt = 'Way up there. A screwdriver on a long handle would reach...';
        else this.focusPrompt = 'A vent. The screws are way out of reach.';
      }
    }
    // the mop reaches the floor ahead: any mess within reach in front of us
    if (S.mopInHand()) {
      let b = 1e9;
      const d2 = Math.hypot(Dir[0], Dir[1]) || 1;
      for (const p of G.poops) {
        if (p.isClean()) continue;
        const tx = p.loc[0] - this.loc[0], ty = p.loc[1] - this.loc[1], d = Math.hypot(tx, ty);
        if (d > 230) continue;
        if ((tx * Dir[0] + ty * Dir[1]) / (d * d2 || 1) < 0.55) continue;
        if (d < b) { b = d; this.scrubTarget = p; }
      }
    }
  }

  tick(dt) {
    const G = this.G;
    this.updateFocus();
    if (this.cineT > 0) {
      this.cineT -= dt;
      const T = this.cineTarget;
      if (T && !T.dead) {
        const at = T.cineAt ? T.cineAt() : [T.loc[0], T.loc[1], (T.loc[2] || 0) + 120];
        const dx = at[0] - this.eye[0], dy = at[1] - this.eye[1], dz = at[2] - this.eye[2];
        const wy = yawOf(dx, dy), wp = Math.atan2(dz, Math.hypot(dx, dy)) * R2D;
        this.yaw = angInterp(this.yaw, wy, dt, 3.5); this.pitch = finterp(this.pitch, wp, dt, 3.5);
      }
    }
    if (this.kneeling) {
      const dx = this.kneelLook[0] - this.eye[0], dy = this.kneelLook[1] - this.eye[1], dz = this.kneelLook[2] - this.eye[2];
      this.yaw = angInterp(this.yaw, yawOf(dx, dy), dt, 5);
      this.pitch = finterp(this.pitch, Math.atan2(dz, Math.hypot(dx, dy)) * R2D, dt, 5);
    }
    this.physics(dt);
    this.updateEye(dt);
    const S = G.story;
    this.scrubbing = this.useHeld && !!this.scrubTarget && !this.inputLocked;
    if (this.scrubbing) this.scrubTarget.scrub(dt);
    this.unscrewing = this.useHeld && !!this.reachVent && !this.inputLocked && !this.scrubbing;
    if (this.unscrewing) this.reachVent.unscrew(dt);
    this.actionProgress = -1;
    if (this.reachVent) { this.actionProgress = this.reachVent.progress; this.actionLabel = this.unscrewing ? 'Unscrewing...' : 'Hold  LMB  to unscrew'; }
    else if (this.scrubTarget && !this.focus) { this.actionProgress = 1 - this.scrubTarget.dirt; this.actionLabel = this.scrubbing ? 'Scrub scrub scrub...' : 'Hold  LMB  to mop'; }
    this.updateViewModel(dt);
    this.photoCooldown = Math.max(0, this.photoCooldown - dt);
    this.flashI = Math.max(0, this.flashI - dt * 260);
    this.flash.intensity = this.flashI;
    if (this.flashI > 0) { const f = this.forward(); this.flash.position.copy(v3(this.eye[0] + f[0] * 30, this.eye[1] + f[1] * 30, this.eye[2] + f[2] * 30)); }
  }

  physics(dt) {
    const G = this.G;
    // crouch: stand back up only where there's headroom
    if (this.wantCrouch && !this.crouched) { this.crouched = true; this.half = HALF_CROUCH; this.loc[2] -= HALF - HALF_CROUCH; }
    else if (!this.wantCrouch && this.crouched) {
      const room = G.headroom(this.loc[0], this.loc[1], this.feetZ);
      if (room >= HALF * 2 + 2) { this.crouched = false; this.half = HALF; this.loc[2] += HALF - HALF_CROUCH; }
    }
    let ix = this.move[0], iy = this.move[1];
    if (this.walkT > 0 && !this.hideSpot) { this.walkT -= dt; ix = this.walkIn[0]; iy = this.walkIn[1]; }
    if (this.inputLocked || this.cineT > 0 || this.hideSpot) { ix = 0; iy = 0; }
    const il = Math.hypot(ix, iy); if (il > 1) { ix /= il; iy /= il; }
    const c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R);
    const ax = (c * iy - s * ix), ay = (s * iy + c * ix);
    const max = this.crouched ? CROUCH : this.sprint ? SPRINT : WALK;
    const V = this.vel;
    if (this.onGround) {
      if (il > 0.01) {
        // UE CalcVelocity: friction pulls the velocity toward the input direction, then acceleration, capped
        const sp = Math.hypot(V[0], V[1]), k = Math.min(1, FRICTION * dt);
        const al = Math.hypot(ax, ay) || 1;
        V[0] -= (V[0] - ax / al * sp) * k; V[1] -= (V[1] - ay / al * sp) * k;
        V[0] += ax * ACCEL * dt; V[1] += ay * ACCEL * dt;
        const ns = Math.hypot(V[0], V[1]);
        if (ns > max) { V[0] *= max / ns; V[1] *= max / ns; }
      } else {
        const sp = Math.hypot(V[0], V[1]);
        if (sp > 0) { const ns = Math.max(0, sp - (BRAKE + 2 * FRICTION * sp) * dt); V[0] *= ns / sp; V[1] *= ns / sp; }
      }
    } else {
      V[0] += ax * ACCEL * 0.4 * dt; V[1] += ay * ACCEL * 0.4 * dt;
      const ns = Math.hypot(V[0], V[1]); if (ns > max) { V[0] *= max / ns; V[1] *= max / ns; }
      V[2] -= GRAVITY * dt;
    }
    // move and slide against the walls (a few small steps so fast movement doesn't tunnel)
    const steps = Math.max(1, Math.ceil(Math.hypot(V[0], V[1]) * dt / 15));
    for (let i = 0; i < steps; i++) {
      this.loc[0] += V[0] * dt / steps; this.loc[1] += V[1] * dt / steps;
      G.collide(this.loc, RADIUS, this.feetZ, this.half * 2, this);
    }
    // ground
    const ground = G.groundAt(this.loc[0], this.loc[1], this.feetZ);
    this.loc[2] += V[2] * dt;
    if (this.feetZ <= ground + 0.5 && V[2] <= 0) { this.loc[2] = ground + this.half; V[2] = 0; this.onGround = true; }
    else if (this.feetZ > ground + 2) this.onGround = false;
    if (this.hideSpot && this.hideSpot.hold) this.hideSpot.hold(this);
  }

  updateEye(dt) {
    this.kneelAmt = finterp(this.kneelAmt, this.kneeling ? 1 : 0, dt, this.kneeling ? 4 : 6);
    const lean = this.kneeling ? clamp(Math.hypot(this.loc[0] - this.kneelLook[0], this.loc[1] - this.kneelLook[1]) - 105, 0, 95) : this.kneelLean;
    this.kneelLean = lean;
    this.eyeH = dt > 0 ? finterp(this.eyeH, this.crouched ? EYE_CROUCH : EYE_STAND, dt, 9) : (this.crouched ? EYE_CROUCH : EYE_STAND);
    const k = smooth(this.kneelAmt), c = Math.cos(this.yaw * D2R), s = Math.sin(this.yaw * D2R);
    this.eye[0] = this.loc[0] + c * lean * k; this.eye[1] = this.loc[1] + s * lean * k;
    this.eye[2] = this.feetZ + this.eyeH - (this.crouched ? 20 : 74) * k;
  }

  applyCamera(cam) {
    v3(this.eye[0], this.eye[1], this.eye[2], cam.position);
    ueQuat(this.pitch, this.yaw, 0, cam.quaternion).multiply(CAM_FIX);
  }

  // ------------------------------------------------------------------------------------------- the Tape Light
  placeTapeLight() {
    const G = this.G, S = G.story, f = this.forward();
    const h = G.raycast(this.eye, f, 320);
    if (!h) { S.toast('Nothing to stick it to. Get closer to a wall or the floor.', [1, 1, 1], 2); return; }
    const at = [h.point[0] + h.normal[0] * 3, h.point[1] + h.normal[1] * 3, h.point[2] + h.normal[2] * 3];
    if (G.spawnTapeLight(at, h.normal)) {
      S.owned.delete(Tool.TapeLight);
      S.equip(Tool.None);
      S.toast("Stuck it up. Somebody's going to wonder who did that.", [0.8, 1, 0.8], 3);
    }
  }

  // ------------------------------------------------------------------------------------------- photos
  takePhoto() {
    const G = this.G, S = G.story;
    if (this.photoCooldown > 0) return;
    this.photoCooldown = 1.2;
    this.snap = 1;
    audio.play2D('S_Shutter', 0.9);
    // the flash lights the scene for the capture. From cover (a duct, a locker) nobody sees it, and it's a soft fill
    // that starts past the bars in front of you
    const fromCover = this.isHiddenFromGuards();
    const f = this.forward(), off = fromCover ? 130 : 30;
    this.flash.position.copy(v3(this.eye[0] + f[0] * off, this.eye[1] + f[1] * off, this.eye[2] + f[2] * off));
    this.flash.intensity = this.flashI = fromCover ? 40 : 110;
    const url = G.capturePhoto(this);
    // is the boss in the picture?
    let alien = false, boss = false;
    const eye = this.eye.slice(), cosMax = Math.cos(34 * D2R);
    for (const p of G.people) {
      if (p.dead || !p.loco) continue;
      const chest = [p.loc[0], p.loc[1], p.loc[2] + 90];
      const tx = chest[0] - eye[0], ty = chest[1] - eye[1], tz = chest[2] - eye[2], d = Math.hypot(tx, ty, tz);
      if (d > 3200) continue;
      if ((tx * f[0] + ty * f[1] + tz * f[2]) / d < cosMax) continue;
      if (!G.lineOfSight(eye, chest)) continue;
      alien = true;
      boss = boss || p.boss;
      p.onPhotographed(this);
    }
    S.photos.push({ url, alien, posted: false, caption: '' });
    S.changed++;
    S.flashT = fromCover ? 0.2 : 1;
    S.showPhoto = S.photos.length - 1;
    S.showPhotoT = alien ? 4.5 : 2.5;
    // anything a quest is after in this one? (it goes on the quest board)
    const Q = G.quests, before = Q ? Q.numPending() : 0;
    hook('photo', G, { index: S.showPhoto, eye, fwd: f, fromCover, boss, alien });
    const evidence = Q && Q.numPending() > before;
    const M = G.mission;
    if (M) { if (boss && M.onBossPhoto) M.onBossPhoto(); if (!fromCover && M.onFlash) M.onFlash(eye, this); }
    if (boss && S.stage === Stage.PhotoBoss) S.setStage(Stage.PostIt);
    else if (alien && !boss) S.toast('...them TOO?!', [0.7, 1, 0.6], 3);
    else if (!alien && !evidence) S.toast('*click*', [1, 1, 1], 1.5);
  }
}

// three cameras look down -Z: turn the Unreal-style frame (X forward) into a camera frame
const CAM_FIX = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -Math.PI / 2);

/** Distance along a unit-ish ray to a sphere (UE vectors), or null. */
export function raySphere(o, d, c, r) {
  const dl = Math.hypot(d[0], d[1], d[2]) || 1;
  const dx = d[0] / dl, dy = d[1] / dl, dz = d[2] / dl;
  const ox = o[0] - c[0], oy = o[1] - c[1], oz = o[2] - c[2];
  const b = ox * dx + oy * dy + oz * dz, cc = ox * ox + oy * oy + oz * oz - r * r;
  const disc = b * b - cc;
  if (disc < 0) return null;
  const t = -b - Math.sqrt(disc);
  if (t >= 0) return t;
  return cc <= 0 ? 0 : null;
}
