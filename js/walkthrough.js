/**
 * First-Person Gallery Walkthrough Controller (Multi-Level: Ground Hall, Floating Stairs & Mezzanine)
 *
 * - True eye-level first-person movement (WASD + Arrow keys, Shift sprint)
 * - Pointer-lock mouse look (click Mouse Look or double-click canvas; Esc releases)
 * - Smooth drag-to-look when pointer is unlocked (desktop & mobile)
 * - Elevation-aware Circle-vs-AABB sliding collision against room walls, plinths & mezzanine railings
 * - Smooth stair climbing & walkable Mezzanine balcony via room.getFloorY(x, z, currentFloorY)
 * - Smooth walk-up glide to any clicked sculpture or Mezzanine overlook
 * - Mobile virtual joystick support
 */

import * as THREE from 'three';

export const PLAYER_EYE_HEIGHT = 1.64;
export const PLAYER_RADIUS = 0.34;
const WALK_SPEED = 2.75;
const SPRINT_MULT = 1.65;
const MIN_PITCH = -1.15;
const MAX_PITCH = 1.08;

/**
 * Push a 2D circle (x, z, r) cleanly out of an AABB [minX, maxX] x [minZ, maxZ].
 * Returns true if a collision occurred.
 */
function resolveCircleAABB(pos, r, box) {
  const closestX = Math.max(box.minX, Math.min(pos.x, box.maxX));
  const closestZ = Math.max(box.minZ, Math.min(pos.z, box.maxZ));
  const dx = pos.x - closestX;
  const dz = pos.z - closestZ;
  const distSq = dx * dx + dz * dz;

  if (distSq >= r * r) return false;

  if (distSq > 1e-8) {
    const dist = Math.sqrt(distSq);
    const push = r - dist;
    pos.x += (dx / dist) * push;
    pos.z += (dz / dist) * push;
  } else {
    const leftPen = pos.x - box.minX + r;
    const rightPen = box.maxX - pos.x + r;
    const backPen = pos.z - box.minZ + r;
    const frontPen = box.maxZ - pos.z + r;
    const minPen = Math.min(leftPen, rightPen, backPen, frontPen);
    if (minPen === leftPen) pos.x = box.minX - r;
    else if (minPen === rightPen) pos.x = box.maxX + r;
    else if (minPen === backPen) pos.z = box.minZ - r;
    else pos.z = box.maxZ + r;
  }
  return true;
}

/**
 * Resolve player position against room interior walls (leaving open stone doorways walkable!)
 * and elevation-matching colliders.
 */
export function resolvePlayerCollisions(pos, bounds, colliders, radius = PLAYER_RADIUS) {
  let hit = false;
  const footY = Math.max(0, pos.y - PLAYER_EYE_HEIGHT);
  const headY = pos.y + 0.14;
  const doorways = Array.isArray(bounds?.doorways) ? bounds.doorways : [];
  const northDoor = doorways.find((d) => d.side === 'north') || null;
  const southDoor = doorways.find((d) => d.side === 'south') || null;

  for (let pass = 0; pass < 3; pass++) {
    const minX = bounds.minX + radius * 0.35;
    const maxX = bounds.maxX - radius * 0.35;
    const minZ = bounds.minZ + radius * 0.35;
    const maxZ = bounds.maxZ - radius * 0.35;

    // North open stone archway: allow unobstructed walking straight through the doorway throat!
    const inNorthOpening = Boolean(northDoor && Math.abs(pos.x - northDoor.centerX) <= northDoor.halfW);
    const inSouthOpening = Boolean(southDoor && Math.abs(pos.x - southDoor.centerX) <= southDoor.halfW);

    if (pos.z < minZ) {
      if (inNorthOpening) {
        const dMinX = northDoor.centerX - northDoor.halfW;
        const dMaxX = northDoor.centerX + northDoor.halfW;
        if (pos.x < dMinX) { pos.x = dMinX; hit = true; }
        if (pos.x > dMaxX) { pos.x = dMaxX; hit = true; }
      } else {
        pos.z = minZ;
        hit = true;
      }
    }
    if (pos.z > maxZ) {
      if (inSouthOpening) {
        const dMinX = southDoor.centerX - southDoor.halfW;
        const dMaxX = southDoor.centerX + southDoor.halfW;
        if (pos.x < dMinX) { pos.x = dMinX; hit = true; }
        if (pos.x > dMaxX) { pos.x = dMaxX; hit = true; }
      } else {
        pos.z = maxZ;
        hit = true;
      }
    }

    if (pos.x < minX) { pos.x = minX; hit = true; }
    if (pos.x > maxX) { pos.x = maxX; hit = true; }

    for (let i = 0; i < colliders.length; i++) {
      const box = colliders[i];
      if (box.disabled) continue;
      const bMinY = box.minY !== undefined ? box.minY : 0;
      const bMaxY = box.maxY !== undefined ? box.maxY : 2.3;
      if (headY <= bMinY || footY >= bMaxY) continue;
      if (resolveCircleAABB(pos, radius, box)) {
        hit = true;
      }
    }
  }
  return hit;
}

/** Compute shortest angular delta between two angles in radians. */
function shortestAngleDelta(from, to) {
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

/** Compute yaw & pitch looking from eyePos toward targetPos (camera faces -Z when yaw=0). */
export function computeLookAngles(eyePos, targetPos) {
  const dx = targetPos.x - eyePos.x;
  const dy = targetPos.y - eyePos.y;
  const dz = targetPos.z - eyePos.z;
  const horiz = Math.hypot(dx, dz) || 1e-5;
  const yaw = Math.atan2(-dx, -dz);
  const pitch = Math.max(MIN_PITCH, Math.min(MAX_PITCH, Math.atan2(dy, horiz)));
  return { yaw, pitch };
}

export class FirstPersonWalkthrough {
  constructor(camera, canvas, callbacks = {}) {
    this.camera = camera;
    this.canvas = canvas;
    this.onPointerLockChange = callbacks.onPointerLockChange || (() => {});
    this.onManualMove = callbacks.onManualMove || (() => {});
    this.canDblClickLock = callbacks.canDblClickLock || (() => true);

    this.camera.rotation.order = 'YXZ';

    this.pos = new THREE.Vector3(0, PLAYER_EYE_HEIGHT, 4);
    this.yaw = 0;
    this.pitch = -0.05;
    this.velocity = new THREE.Vector3();

    this.bounds = { minX: -5, maxX: 5, minY: 0.3, maxY: 6.0, minZ: -5, maxZ: 5 };
    this.colliders = [];
    this.getFloorY = null;

    this.keys = new Set();
    this.joyVec = { x: 0, y: 0 };
    this.isPointerLocked = false;
    this.isDraggingLook = false;
    this.dragPointerId = null;
    this.lastPointer = { x: 0, y: 0 };
    this.dragDistance = 0;
    this.enabled = true;

    this.glide = null;
    this.savedView = null;

    this._bindEvents();
  }

  setRoom(room, { preservePose = false } = {}) {
    this.bounds = room.bounds;
    this.colliders = room.colliders || [];
    this.interactables = room.interactables || [];
    this.getFloorY = typeof room.getFloorY === 'function' ? room.getFloorY : null;
    if (preservePose) {
      this.savedView = null;
      return;
    }
    this.glide = null;
    this.savedView = null;
    const spawn = room.entranceSpawn || {
      pos: new THREE.Vector3(0, PLAYER_EYE_HEIGHT, room.depth * 0.5 - 1.15),
      target: new THREE.Vector3(0, 1.38, -room.depth * 0.25),
    };
    this.teleportTo(spawn.pos, spawn.target);
  }

  /**
   * Translate player & any active glide cleanly into a promoted neighbor room's coordinate origin
   * (0.000 m visual jump, 0.000 deg rotation jump — continuous uninterrupted walking!).
   */
  shiftOrigin(dx, dy, dz) {
    this.pos.x -= dx;
    this.pos.y -= dy;
    this.pos.z -= dz;
    if (this.savedView) {
      this.savedView.pos.x -= dx;
      this.savedView.pos.y -= dy;
      this.savedView.pos.z -= dz;
    }
    if (this.glide) {
      this.glide.startPos.x -= dx;
      this.glide.startPos.y -= dy;
      this.glide.startPos.z -= dz;
      this.glide.endPos.x -= dx;
      this.glide.endPos.y -= dy;
      this.glide.endPos.z -= dz;
      if (this.glide.curve) {
        for (const pt of this.glide.curve.points) {
          pt.x -= dx;
          pt.y -= dy;
          pt.z -= dz;
        }
        this.glide.curve.updateArcLengths();
      }
      if (this.glide.lookTarget) {
        this.glide.lookTarget.x -= dx;
        this.glide.lookTarget.y -= dy;
        this.glide.lookTarget.z -= dz;
      }
    }
    this.syncCamera();
  }

  /**
   * Smooth centripetal Catmull-Rom walk-through path passing EXACTLY through the center of the
   * open stone archway (`approachPos -> thresholdPos -> endPos`) straight into the real adjoining
   * room — zero wall/jamb clipping from any angle, zero teleport, zero cut!
   */
  walkThroughPortal(approachPos, thresholdPos, endPos, lookTarget, duration = 1.05, onArrive = null) {
    const startP = this.pos.clone();
    const pts = [startP.clone()];
    if (startP.distanceTo(approachPos) > 0.35) {
      pts.push(approachPos.clone());
    }
    pts.push(thresholdPos.clone(), endPos.clone());
    const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
    const { yaw: endYaw, pitch: endPitch } = computeLookAngles(endPos, lookTarget);

    this.glide = {
      isPortalGlide: true,
      startPos: startP,
      endPos: endPos.clone(),
      curve,
      lookTarget: lookTarget.clone(),
      startYaw: this.yaw,
      deltaYaw: shortestAngleDelta(this.yaw, endYaw),
      startPitch: this.pitch,
      endPitch,
      t: 0,
      duration: Math.max(0.55, duration),
      onArrive,
    };
  }

  resolveEndPosition(pos, glide) {
    const end = pos.clone();
    if (glide) end.y = Math.max(0.82, Math.min(this.bounds.maxY - 0.15, end.y));
    resolvePlayerCollisions(end, this.bounds, this.colliders, glide ? PLAYER_RADIUS * 0.88 : PLAYER_RADIUS);
    return end;
  }

  teleportTo(pos, lookTarget) {
    this.glide = null;
    this.pos.copy(this.resolveEndPosition(pos, false));
    const { yaw, pitch } = computeLookAngles(this.pos, lookTarget);
    this.yaw = yaw;
    this.pitch = pitch;
    this.syncCamera();
  }

  resolveCurrentCollisions() {
    if (resolvePlayerCollisions(this.pos, this.bounds, this.colliders)) {
      this.syncCamera();
    }
  }

  // Some focus paths cross an occupied island. Lift the eye over the
  // intervening artwork instead of passing through it. The parabolic
  // offset vanishes at both ends and leaves the settled pose unchanged.
  focusLift(end, target) {
    if (!this.interactables?.some(e => e.focusTarget === target)) return 0;
    const path = new THREE.Line3(this.pos, end);
    if (path.distanceSq() < 0.01) return 0;
    const box = new THREE.Box3();
    const center = new THREE.Vector3();
    const point = new THREE.Vector3();
    let peak = 0;
    for (const entry of this.interactables) {
      if (entry.priceHidden || entry.focusTarget === target) continue;
      box.setFromObject(entry.sculpture);
      if (box.isEmpty()) continue;
      box.expandByScalar(0.16);
      box.getCenter(center);
      center.y = (this.pos.y + end.y) * 0.5;
      const t = path.closestPointToPointParameter(center, false);
      if (t <= 0 || t >= 1 || !box.containsPoint(path.at(t, point))) continue;
      peak = Math.max(peak, (box.max.y - point.y) / (4 * t * (1 - t)));
    }
    return Math.min(peak, 0.55);
  }

  /**
   * Smoothly walk/glide the camera to a target position & look target.
   * Calls onArrive once the glide finishes.
   */
  walkTo(endPos, lookTarget, duration = 0.85, onArrive = null) {
    const safeEnd = this.resolveEndPosition(endPos, true);
    const { yaw: endYaw, pitch: endPitch } = computeLookAngles(safeEnd, lookTarget);
    const lift = this.focusLift(safeEnd, lookTarget);

    this.glide = {
      startPos: this.pos.clone(),
      endPos: safeEnd,
      lift,
      startYaw: this.yaw,
      deltaYaw: shortestAngleDelta(this.yaw, endYaw),
      startPitch: this.pitch,
      endPitch,
      t: 0,
      duration: Math.max(lift > 0 ? 1 : 0.25, duration),
      onArrive,
    };
  }

  saveCurrentView() {
    this.savedView = {
      pos: this.pos.clone(),
      yaw: this.yaw,
      pitch: this.pitch,
    };
  }

  restoreSavedView(duration = 0.65) {
    if (!this.savedView) return;
    const sv = this.savedView;
    this.savedView = null;
    this.glide = {
      startPos: this.pos.clone(),
      endPos: sv.pos.clone(),
      startYaw: this.yaw,
      deltaYaw: shortestAngleDelta(this.yaw, sv.yaw),
      startPitch: this.pitch,
      endPitch: sv.pitch,
      t: 0,
      duration,
      onArrive: null,
    };
  }

  requestPointerLock() {
    if (this.canvas.requestPointerLock) {
      try {
        const res = this.canvas.requestPointerLock();
        if (res && typeof res.catch === 'function') res.catch(() => {});
      } catch (_) {}
    }
  }

  exitPointerLock() {
    if (document.pointerLockElement && document.exitPointerLock) {
      document.exitPointerLock();
    }
  }

  setJoystick(nx, ny) {
    this.joyVec.x = Math.max(-1, Math.min(1, nx));
    this.joyVec.y = Math.max(-1, Math.min(1, ny));
    if (Math.hypot(this.joyVec.x, this.joyVec.y) > 0.05) {
      this.glide = null;
    }
  }

  /** Step player directly (supports ground hall, climbing stairs & walking the mezzanine). */
  moveByInput(forwardAmt, rightAmt, dt, sprint = false) {
    const speed = WALK_SPEED * (sprint ? SPRINT_MULT : 1.0);
    const sinY = Math.sin(this.yaw);
    const cosY = Math.cos(this.yaw);

    let mx = -sinY * forwardAmt + cosY * rightAmt;
    let mz = -cosY * forwardAmt - sinY * rightAmt;
    const mag = Math.hypot(mx, mz);
    if (mag > 1.0) {
      mx /= mag;
      mz /= mag;
    }

    this.pos.x += mx * speed * dt;
    this.pos.z += mz * speed * dt;

    const collided = resolvePlayerCollisions(this.pos, this.bounds, this.colliders);

    // Smooth elevation tracking for stairs & mezzanine deck
    const curFloorY = Math.max(0, this.pos.y - PLAYER_EYE_HEIGHT);
    const targetFloorY = this.getFloorY ? this.getFloorY(this.pos.x, this.pos.z, curFloorY) : 0;
    const targetEyeY = targetFloorY + PLAYER_EYE_HEIGHT;
    this.pos.y += (targetEyeY - this.pos.y) * Math.min(1, dt * 10.0);

    this.syncCamera();
    return collided;
  }

  syncCamera() {
    this.camera.position.copy(this.pos);
    this.camera.rotation.y = this.yaw;
    this.camera.rotation.x = this.pitch;
    this.camera.rotation.z = 0;
  }

  update(dt) {
    if (this.glide) {
      this.glide.t += dt / this.glide.duration;
      const raw = Math.min(1, this.glide.t);
      // Reduce peak speed where foreground artwork passes close to the eye.
      const ease = this.glide.lift
        ? THREE.MathUtils.smoothstep(raw, 0, 1)
        : raw < 0.5 ? 4 * raw * raw * raw : 1 - Math.pow(-2 * raw + 2, 3) / 2;
      if (this.glide.curve) {
        const pt = this.glide.curve.getPoint(ease);
        this.pos.copy(pt);
        // Look naturally ahead along the walking path through the stone archway, blending smoothly onto final room lookTarget
        const ahead = this.glide.curve.getPoint(Math.min(1, ease + 0.18));
        const blendTarget = ahead.clone().lerp(this.glide.lookTarget, Math.pow(ease, 1.4));
        const desired = computeLookAngles(this.pos, blendTarget);
        const turnStep = Math.min(1, dt * 6.5);
        this.yaw += shortestAngleDelta(this.yaw, desired.yaw) * turnStep;
        this.pitch += (desired.pitch - this.pitch) * turnStep;
      } else {
        this.pos.lerpVectors(this.glide.startPos, this.glide.endPos, ease);
        if (this.glide.lift) this.pos.y += this.glide.lift * 4 * ease * (1 - ease);
        this.yaw = this.glide.startYaw + this.glide.deltaYaw * ease;
        this.pitch = this.glide.startPitch + (this.glide.endPitch - this.glide.startPitch) * ease;
      }
      this.syncCamera();
      if (raw >= 1) {
        const cb = this.glide.onArrive;
        this.glide = null;
        if (cb) cb();
      }
      return;
    }

    if (!this.enabled) return;

    let fwd = 0;
    let right = 0;
    if (this.keys.has('w') || this.keys.has('arrowup')) fwd += 1;
    if (this.keys.has('s') || this.keys.has('arrowdown')) fwd -= 1;
    if (this.keys.has('d') || this.keys.has('arrowright')) right += 1;
    if (this.keys.has('a') || this.keys.has('arrowleft')) right -= 1;

    fwd -= this.joyVec.y;
    right += this.joyVec.x;

    if (this.keys.has('q')) this.yaw += 1.55 * dt;
    if (this.keys.has('e')) this.yaw -= 1.55 * dt;

    if (Math.abs(fwd) > 0.01 || Math.abs(right) > 0.01) {
      const sprint = this.keys.has('shift');
      this.moveByInput(fwd, right, dt, sprint);
      this.onManualMove();
    } else {
      this.syncCamera();
    }
  }

  _bindEvents() {
    document.addEventListener('pointerlockchange', () => {
      this.isPointerLocked = document.pointerLockElement === this.canvas;
      this.onPointerLockChange(this.isPointerLocked);
    });

    document.addEventListener('mousemove', (e) => {
      if (!this.isPointerLocked || !this.enabled) return;
      const sens = 0.0022;
      this.yaw -= e.movementX * sens;
      this.pitch = Math.max(MIN_PITCH, Math.min(MAX_PITCH, this.pitch - e.movementY * sens));
      this.glide = null;
      this.syncCamera();
    });

    this.canvas.addEventListener('pointerdown', (e) => {
      if (this.isPointerLocked || !this.enabled) return;
      if (e.button !== 0 && e.pointerType === 'mouse') return;
      this.isDraggingLook = true;
      this.dragPointerId = e.pointerId;
      this.lastPointer = { x: e.clientX, y: e.clientY };
      this.dragDistance = 0;
    });

    window.addEventListener('pointermove', (e) => {
      if (!this.isDraggingLook || e.pointerId !== this.dragPointerId || this.isPointerLocked) return;
      const dx = e.clientX - this.lastPointer.x;
      const dy = e.clientY - this.lastPointer.y;
      this.lastPointer = { x: e.clientX, y: e.clientY };
      this.dragDistance += Math.hypot(dx, dy);

      if (this.dragDistance > 4) {
        this.glide = null;
        const sens = e.pointerType === 'touch' ? 0.0046 : 0.0032;
        this.yaw -= dx * sens;
        this.pitch = Math.max(MIN_PITCH, Math.min(MAX_PITCH, this.pitch - dy * sens));
        this.syncCamera();
      }
    });

    const endDrag = (e) => {
      if (e.pointerId === this.dragPointerId) {
        this.isDraggingLook = false;
        this.dragPointerId = null;
      }
    };
    window.addEventListener('pointerup', endDrag);
    window.addEventListener('pointercancel', endDrag);

    this.canvas.addEventListener('dblclick', (e) => {
      if (!this.enabled) return;
      if (!this.canDblClickLock(e)) return;
      if (this.isPointerLocked) this.exitPointerLock();
      else this.requestPointerLock();
    });

    this.canvas.addEventListener('wheel', (e) => {
      if (!this.enabled) return;
      e.preventDefault();
      this.glide = null;
      const step = -Math.sign(e.deltaY) * 0.42;
      this.moveByInput(step, 0, 1.0 / 3.0, false);
      this.onManualMove();
    }, { passive: false });

    window.addEventListener('keydown', (e) => {
      const tag = e.target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'q', 'e', 'shift', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
        this.keys.add(k);
        if (this.enabled && ['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
          this.glide = null;
        }
      }
    });

    window.addEventListener('keyup', (e) => {
      this.keys.delete(e.key.toLowerCase());
    });

    window.addEventListener('blur', () => {
      this.keys.clear();
      this.joyVec = { x: 0, y: 0 };
      this.isDraggingLook = false;
    });
  }
}
