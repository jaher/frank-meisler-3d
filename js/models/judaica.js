/**
 * Shared temporary stylized figure helper (still used by remaining procedural universal.js rooms;
 * all 6 JUDAICA rooms are now 100% Blender GLBs!).
 */

import * as THREE from 'three';

/* ============================================================================
   4. STYLIZED FRANK MEISLER HUMAN FIGURES (Jewish Figures & Klezmer Musicians)
   ============================================================================ */
export function buildStylizedPerson(mats, opts = {}) {
  const {
    hasHat = true,
    hasCrown = false,
    tilt = 0,
    coatMat = mats.primary,
    accentMat = mats.gold,
    armPose = 'normal',
  } = opts;

  const fig = new THREE.Group();

  // Boots / stance
  for (const dir of [-1, 1]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.016, 0.095, 10), mats.obsidianBack);
    leg.position.set(dir * 0.022, 0.048, 0);
    fig.add(leg);
  }

  // Flowing Frank Meisler sculpted coat / kaftan (faceted conical cylinder)
  const coat = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.052, 0.145, 12), coatMat);
  coat.position.y = 0.145;
  coat.castShadow = true;
  fig.add(coat);

  // Golden sash / collar waistcoat detail
  const sash = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.041, 0.022, 12), accentMat);
  sash.position.y = 0.135;
  fig.add(sash);

  // Sculpted shoulders & head
  const shoulders = new THREE.Mesh(new THREE.CapsuleGeometry(0.018, 0.056, 6, 10), coatMat);
  shoulders.rotation.z = Math.PI / 2;
  shoulders.position.y = 0.215;
  fig.add(shoulders);

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.026, 14, 12), mats.secondary);
  head.scale.set(0.92, 1.08, 0.95);
  head.position.set(0, 0.256, 0.004);
  head.castShadow = true;
  fig.add(head);

  if (hasCrown) {
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.021, 0.022, 8), mats.gold);
    crown.position.set(0, 0.285, 0.004);
    fig.add(crown);
  } else if (hasHat) {
    // Classic wide-brimmed Hasidic / Klezmer hat
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.046, 0.046, 0.005, 16), mats.obsidianBack);
    brim.position.set(0, 0.275, 0.002);
    fig.add(brim);
    const hatTop = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.028, 0.026, 14), mats.obsidianBack);
    hatTop.position.set(0, 0.290, 0.002);
    fig.add(hatTop);
  }

  // Arms positioned for expressive pose
  const leftArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.011, 0.068, 6, 8), coatMat);
  const rightArm = new THREE.Mesh(new THREE.CapsuleGeometry(0.011, 0.068, 6, 8), coatMat);
  if (armPose === 'raised') {
    leftArm.position.set(-0.046, 0.232, 0.018);
    leftArm.rotation.z = 0.72;
    rightArm.position.set(0.046, 0.232, 0.018);
    rightArm.rotation.z = -0.72;
  } else if (armPose === 'instrument') {
    leftArm.position.set(-0.042, 0.195, 0.032);
    leftArm.rotation.x = -0.75;
    leftArm.rotation.z = 0.22;
    rightArm.position.set(0.042, 0.195, 0.032);
    rightArm.rotation.x = -0.68;
    rightArm.rotation.z = -0.22;
  } else {
    leftArm.position.set(-0.048, 0.175, 0.008);
    leftArm.rotation.z = 0.18;
    rightArm.position.set(0.048, 0.175, 0.012);
    rightArm.rotation.z = -0.25;
    rightArm.rotation.x = -0.35;
  }
  fig.add(leftArm, rightArm);

  fig.rotation.z = tilt;
  return fig;
}
