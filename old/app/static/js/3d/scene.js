import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import { buildHouse } from './houseBuilder.js';
import { createDevices } from './devices3D.js';
import { createStateSync } from './syncState.js';

const panel = document.getElementById('twinPanel');
const viewport = document.getElementById('twinViewport');
const container = document.getElementById('twinCanvas');
const status = document.getElementById('twinStatus');
const alertBanner = document.getElementById('twinAlert');
let lastState = window.homeState || null;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
container.append(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a1514);
scene.fog = new THREE.Fog(0x0a1514, 24, 46);
const camera = new THREE.PerspectiveCamera(46, 1, 0.1, 100);
camera.position.set(10.5, 9.2, 13.5);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0.85, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.065;
controls.minDistance = 4.5;
controls.maxDistance = 30;
controls.maxPolarAngle = Math.PI * 0.49;

const ambient = new THREE.HemisphereLight(0xcfe8ff, 0x24352f, 0.32);
scene.add(ambient);
const sun = new THREE.DirectionalLight(0xffffff, 1.05);
sun.position.set(7, 12, 7);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -10; sun.shadow.camera.right = 10;
sun.shadow.camera.top = 10; sun.shadow.camera.bottom = -10;
sun.shadow.camera.far = 32;
scene.add(sun);
const ground = new THREE.Mesh(new THREE.CircleGeometry(15, 72), new THREE.MeshStandardMaterial({ color: 0x10211e, roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -0.32; ground.receiveShadow = true; scene.add(ground);
const grid = new THREE.GridHelper(28, 28, 0x2a4a44, 0x1b332f);
grid.position.y = -0.3; grid.material.transparent = true; grid.material.opacity = 0.38; scene.add(grid);

const house = buildHouse(scene);
const refs = createDevices(scene);
refs.ambient = ambient;
refs.sun = sun;
const sync = createStateSync(refs);

function applyState(state) {
  if (!state) return;
  lastState = state;
  sync.apply(state);
  const devices = Object.values(state.devices || {});
  const online = devices.filter((device) => device.online).length;
  const intrusion = sync.target.alarm;
  alertBanner.hidden = !intrusion;
  status.textContent = intrusion ? 'INTRUSION!' : `${online}/${devices.length} appareils online · ${state.mode === 'absence' ? 'Absence' : 'Maison'}`;
  status.className = `badge ${intrusion || online === 0 ? 'offline' : 'online'}`;
}
window.addEventListener('homeiq:state', (event) => applyState(event.detail));
if (lastState) applyState(lastState);

async function sendCommand(path, body, success) {
  if (window.HomeIQDashboard?.command) return window.HomeIQDashboard.command(path, body, success);
  try { await window.HomeIQApi.post(path, body); } catch (error) { console.error(error); }
}
function toggleDevice(action) {
  const devices = lastState?.devices || {};
  if (action === 'light') {
    const next = devices.room_light?.state === 'ON' ? 'OFF' : 'ON';
    sendCommand('/api/controls/light', { state: next }, `Lumière ${next} envoyée depuis la 3D.`);
  } else if (action === 'heating') {
    const next = devices.heating_room?.state === 'ON' ? 'OFF' : 'ON';
    sendCommand('/api/controls/heating', { state: next }, `Chauffage ${next} envoyé depuis la 3D.`);
  } else if (action === 'door') {
    const next = devices.door_entree?.door === 'open' ? 'closed' : 'open';
    sendCommand('/api/door', { door: next }, next === 'open' ? 'Ouverture envoyée depuis la 3D.' : 'Fermeture envoyée depuis la 3D.');
  } else if (action === 'presence') {
    sendCommand('/api/motion/simulate', {}, 'Présence simulée depuis la 3D.');
  } else if (action === 'mode') {
    const next = lastState?.mode === 'absence' ? 'presence' : 'absence';
    sendCommand('/api/mode', { mode: next }, next === 'absence' ? 'Mode absence activé.' : 'Mode maison activé.');
  }
}

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let pointerDown = null;
renderer.domElement.addEventListener('pointerdown', (event) => { pointerDown = { x: event.clientX, y: event.clientY, time: performance.now() }; });
renderer.domElement.addEventListener('pointerup', (event) => {
  if (!pointerDown) return;
  const moved = Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y);
  const elapsed = performance.now() - pointerDown.time;
  pointerDown = null;
  if (moved > 7 || elapsed > 450) return;
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects(refs.clickables, true)[0];
  if (hit?.object.userData.action) toggleDevice(hit.object.userData.action);
});
renderer.domElement.addEventListener('pointermove', (event) => {
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  renderer.domElement.style.cursor = raycaster.intersectObjects(refs.clickables, true).length ? 'pointer' : 'grab';
});

document.querySelectorAll('[data-hud]').forEach((button) => button.addEventListener('click', () => toggleDevice(button.dataset.hud)));
const views = {
  global: { position: [10.5, 9.2, 13.5], target: [0, 0.85, 0] },
  room: { position: [-3.1, 6.8, 8.6], target: [-3.1, 0.75, -0.7] },
  corridor: { position: [1.3, 6.2, 8.2], target: [1.3, 0.7, -0.6] },
  entry: { position: [5.4, 5.6, 9.4], target: [4.25, 1, 1.4] },
};
let cameraAnimation = null;
function goToView(name) {
  const view = views[name]; if (!view) return;
  cameraAnimation = {
    start: performance.now(), duration: 950,
    fromPosition: camera.position.clone(), toPosition: new THREE.Vector3(...view.position),
    fromTarget: controls.target.clone(), toTarget: new THREE.Vector3(...view.target),
  };
  document.querySelectorAll('.camera-btn').forEach((button) => button.classList.toggle('active', button.dataset.camera === name));
}
document.querySelectorAll('.camera-btn').forEach((button) => button.addEventListener('click', () => goToView(button.dataset.camera)));
const roofButton = document.getElementById('roofToggleBtn');
roofButton.addEventListener('click', () => {
  house.roof.visible = !house.roof.visible;
  roofButton.textContent = house.roof.visible ? 'Masquer le toit' : 'Afficher le toit';
  roofButton.classList.toggle('active', !house.roof.visible);
});
const splitButton = document.getElementById('splitToggleBtn');
splitButton.addEventListener('click', () => {
  const enabled = document.body.classList.toggle('split-mode');
  splitButton.textContent = enabled ? 'Quitter le Split-Screen' : 'Vue Split-Screen';
  splitButton.classList.toggle('active', enabled);
  requestAnimationFrame(resize);
});
document.getElementById('twinFullscreenBtn').addEventListener('click', async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await panel.requestFullscreen();
  } catch (_) {
    panel.classList.toggle('twin-fullscreen');
  }
  requestAnimationFrame(resize);
});
document.addEventListener('fullscreenchange', () => requestAnimationFrame(resize));

function resize() {
  const width = Math.max(320, viewport.clientWidth);
  const height = Math.max(320, viewport.clientHeight);
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(viewport);
window.addEventListener('resize', resize);
resize();

const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const delta = Math.min(clock.getDelta(), 0.05);
  const time = clock.elapsedTime;
  if (cameraAnimation) {
    const progress = Math.min(1, (performance.now() - cameraAnimation.start) / cameraAnimation.duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    camera.position.lerpVectors(cameraAnimation.fromPosition, cameraAnimation.toPosition, eased);
    controls.target.lerpVectors(cameraAnimation.fromTarget, cameraAnimation.toTarget, eased);
    if (progress >= 1) cameraAnimation = null;
  }
  sync.tick(time, delta);
  controls.update();
  renderer.render(scene, camera);
}
animate();
