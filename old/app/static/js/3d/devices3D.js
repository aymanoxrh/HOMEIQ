import * as THREE from 'three';
import { box, makeTextSprite, material } from './houseBuilder.js';

function led(parent, position) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(0.075, 18, 14), material(0x351b1b, { emissive: 0xff2d2d, emissiveIntensity: 0.25 }));
  mesh.position.set(...position);
  parent.add(mesh);
  return mesh;
}

function markClickable(root, action) {
  root.traverse((child) => { child.userData.action = action; });
  return root;
}

function createAvatar() {
  const avatar = new THREE.Group();
  const suit = material(0x72c8ff, { transparent: true, opacity: 0, emissive: 0x1d5f86, emissiveIntensity: 0.35 });
  const skin = material(0xffc9a3, { transparent: true, opacity: 0 });
  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.27, 0.62, 8, 18), suit);
  torso.position.y = 1.08; torso.castShadow = true; avatar.add(torso);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.27, 28, 20), skin);
  head.position.y = 1.83; head.castShadow = true; avatar.add(head);
  const parts = {};
  for (const side of [-1, 1]) {
    const armPivot = new THREE.Group(); armPivot.position.set(side * 0.34, 1.38, 0);
    const arm = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 0.52, 6, 12), suit);
    arm.position.y = -0.34; arm.castShadow = true; armPivot.add(arm); avatar.add(armPivot);
    const legPivot = new THREE.Group(); legPivot.position.set(side * 0.15, 0.72, 0);
    const leg = new THREE.Mesh(new THREE.CapsuleGeometry(0.11, 0.48, 6, 12), material(0x243b52, { transparent: true, opacity: 0 }));
    leg.position.y = -0.34; leg.castShadow = true; legPivot.add(leg); avatar.add(legPivot);
    parts[side < 0 ? 'armL' : 'armR'] = armPivot;
    parts[side < 0 ? 'legL' : 'legR'] = legPivot;
  }
  avatar.position.set(1.3, 0, -2.5);
  avatar.visible = false;
  return { avatar, parts };
}

export function createDevices(scene) {
  const group = new THREE.Group(); scene.add(group);
  const lamp = new THREE.Group(); lamp.position.set(-3, 0, 0.35); group.add(lamp);
  const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.85, 10), material(0x222222));
  cord.position.y = 3.05; lamp.add(cord);
  const shade = new THREE.Mesh(new THREE.ConeGeometry(0.62, 0.52, 36, 1, true), material(0x2f6f68, { side: THREE.DoubleSide, metalness: 0.25 }));
  shade.position.y = 2.55; shade.castShadow = true; lamp.add(shade);
  const bulbMaterial = material(0x8b8f8c, { emissive: 0xffc36b, emissiveIntensity: 0.12 });
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.24, 28, 20), bulbMaterial);
  bulb.position.y = 2.34; lamp.add(bulb);
  const lampLight = new THREE.PointLight(0xffc36b, 0, 10, 1.55);
  lampLight.position.set(-3, 2.22, 0.35); lampLight.castShadow = true;
  lampLight.shadow.mapSize.set(1024, 1024); group.add(lampLight);
  const lampLed = led(lamp, [0.42, 2.72, 0]);
  markClickable(lamp, 'light');

  const radiator = new THREE.Group(); radiator.position.set(-3, 0, -3.72); group.add(radiator);
  const radiatorMaterial = material(0xd9dee2, { emissive: 0xff5a1f, emissiveIntensity: 0, metalness: 0.35, roughness: 0.42 });
  for (let i = 0; i < 11; i += 1) box(radiator, [0.17, 1.05, 0.18], [-1.15 + i * 0.23, 0.82, 0], radiatorMaterial);
  box(radiator, [2.65, 0.13, 0.22], [0, 1.4, 0], radiatorMaterial);
  box(radiator, [2.65, 0.13, 0.22], [0, 0.24, 0], radiatorMaterial);
  const heatLight = new THREE.PointLight(0xff6b2d, 0, 5.5, 1.8);
  heatLight.position.set(-3, 1, -3.15); group.add(heatLight);
  const radiatorLed = led(radiator, [1.48, 1.42, 0.05]);
  const particleCount = 110;
  const positions = new Float32Array(particleCount * 3);
  for (let i = 0; i < particleCount; i += 1) {
    positions[i * 3] = -4.25 + Math.random() * 2.5;
    positions[i * 3 + 1] = 0.55 + Math.random() * 2.1;
    positions[i * 3 + 2] = -3.48 + Math.random() * 0.28;
  }
  const particleGeometry = new THREE.BufferGeometry();
  particleGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const heatParticles = new THREE.Points(particleGeometry, new THREE.PointsMaterial({ color: 0xffa04d, size: 0.075, transparent: true, opacity: 0, depthWrite: false }));
  group.add(heatParticles);
  markClickable(radiator, 'heating');

  const tempSensor = new THREE.Group(); tempSensor.position.set(-5.72, 1.75, -3.88); group.add(tempSensor);
  box(tempSensor, [0.52, 0.72, 0.14], [0, 0, 0], material(0xf2f5f3));
  box(tempSensor, [0.38, 0.34, 0.03], [0, 0.1, 0.09], material(0x123b31, { emissive: 0x1f9d78, emissiveIntensity: 0.65 }), { castShadow: false });
  const tempLed = led(tempSensor, [0.18, -0.27, 0.1]);
  const tempBadge = makeTextSprite('-- °C\n-- % · -- ppm', [2.35, 0.66]);
  tempBadge.position.set(-4.95, 2.55, -3.45); group.add(tempBadge);

  const motionSensor = new THREE.Group(); motionSensor.position.set(1.3, 2.28, -3.9); group.add(motionSensor);
  box(motionSensor, [0.48, 0.34, 0.16], [0, 0, 0], material(0xf2f5f3));
  const lens = new THREE.Mesh(new THREE.SphereGeometry(0.13, 24, 16), material(0x173f35, { emissive: 0x35d99a, emissiveIntensity: 0.35 }));
  lens.position.set(0, 0, 0.11); motionSensor.add(lens);
  const motionLed = led(motionSensor, [0.31, 0.12, 0.08]);
  const radarMaterial = material(0x35d99a, { transparent: true, opacity: 0.05, emissive: 0x1fae78, emissiveIntensity: 0.8, depthWrite: false, side: THREE.DoubleSide });
  const radar = new THREE.Mesh(new THREE.ConeGeometry(1.35, 3.25, 36, 1, true), radarMaterial);
  radar.position.set(1.3, 1.72, -2.18); radar.rotation.x = -Math.PI / 2 + 0.18; group.add(radar);
  const { avatar, parts: avatarParts } = createAvatar(); group.add(avatar);

  const doorFrame = new THREE.Group(); group.add(doorFrame);
  box(doorFrame, [0.16, 2.35, 0.24], [3.66, 1.18, 4.02], material(0x5d4630));
  box(doorFrame, [0.16, 2.35, 0.24], [4.78, 1.18, 4.02], material(0x5d4630));
  box(doorFrame, [1.28, 0.18, 0.24], [4.22, 2.42, 4.02], material(0x5d4630));
  const doorHinge = new THREE.Group(); doorHinge.position.set(3.72, 0, 4.02); group.add(doorHinge);
  const doorMaterial = material(0x9a5f36, { roughness: 0.62 });
  box(doorHinge, [0.98, 2.24, 0.1], [0.49, 1.13, 0], doorMaterial);
  box(doorHinge, [0.68, 0.78, 0.035], [0.49, 1.62, 0.07], material(0x7d4b2b));
  box(doorHinge, [0.68, 0.78, 0.035], [0.49, 0.62, 0.07], material(0x7d4b2b));
  const handle = new THREE.Mesh(new THREE.SphereGeometry(0.09, 20, 14), material(0xd8b36a, { metalness: 0.75, roughness: 0.25 }));
  handle.position.set(0.84, 1.08, 0.13); handle.castShadow = true; doorHinge.add(handle);
  const doorLed = led(doorFrame, [4.72, 2.62, 4.08]);
  const countdownRing = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.035, 14, 48), material(0xffb454, { emissive: 0xff8a1f, emissiveIntensity: 1.1, transparent: true, opacity: 0.95 }));
  countdownRing.position.set(4.22, 3.02, 4.05); countdownRing.visible = false; group.add(countdownRing);
  const countdownBadge = makeTextSprite('10 s', [1.05, 0.5]);
  countdownBadge.position.set(4.22, 3.02, 4.12); countdownBadge.visible = false; group.add(countdownBadge);
  markClickable(doorHinge, 'door');

  const beaconMaterial = material(0x641d22, { emissive: 0xff2020, emissiveIntensity: 0.08 });
  const beaconBase = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.3, 0.18, 24), material(0x2b2b2b));
  beaconBase.position.set(0, 4.82, 0); group.add(beaconBase);
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.3, 28, 18, 0, Math.PI * 2, 0, Math.PI / 2), beaconMaterial);
  beacon.position.set(0, 4.9, 0); group.add(beacon);
  const alarmLight = new THREE.PointLight(0xff2020, 0, 18, 1.35);
  alarmLight.position.set(0, 4.6, 0); group.add(alarmLight);

  return {
    group, lamp, bulbMaterial, lampLight, lampLed, radiator, radiatorMaterial, heatLight, radiatorLed,
    heatParticles, tempLed, tempBadge, motionLed, radar, radarMaterial, avatar, avatarParts,
    doorHinge, doorLed, countdownRing, countdownBadge, beaconMaterial, alarmLight,
    clickables: [lamp, radiator, doorHinge],
  };
}
