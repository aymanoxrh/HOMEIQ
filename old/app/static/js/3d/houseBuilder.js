import * as THREE from 'three';

export const material = (color, options = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.82, metalness: 0.04, ...options });

export function box(parent, size, position, mat, options = {}) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), mat);
  mesh.position.set(...position);
  mesh.castShadow = options.castShadow !== false;
  mesh.receiveShadow = true;
  if (options.rotation) mesh.rotation.set(...options.rotation);
  parent.add(mesh);
  return mesh;
}

export function makeTextSprite(text, scale = [2.2, 0.62]) {
  const canvas = document.createElement('canvas');
  canvas.width = 512; canvas.height = 144;
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false }));
  sprite.scale.set(scale[0], scale[1], 1);
  sprite.renderOrder = 20;
  sprite.userData.setText = (value, accent = '#5ee0b8') => {
    if (sprite.userData.text === value) return;
    sprite.userData.text = value;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = 'rgba(7,20,18,.88)';
    ctx.strokeStyle = accent; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.roundRect(8, 8, 496, 128, 34); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#eef7f3'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const lines = String(value).split('\n');
    ctx.font = lines.length > 1 ? '700 43px Avenir Next, Segoe UI, sans-serif' : '800 54px Avenir Next, Segoe UI, sans-serif';
    lines.forEach((line, index) => ctx.fillText(line, 256, lines.length === 1 ? 74 : 48 + index * 52));
    texture.needsUpdate = true;
  };
  sprite.userData.setText(text);
  return sprite;
}

function zone(group, width, centerX, color) {
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(width, 8), material(color, { roughness: 0.95 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(centerX, 0.012, 0);
  floor.receiveShadow = true;
  group.add(floor);
}

function label(group, text, position) {
  const sprite = makeTextSprite(text, [1.9, 0.54]);
  sprite.position.set(...position);
  group.add(sprite);
}

export function buildHouse(scene) {
  const group = new THREE.Group();
  scene.add(group);
  const wall = material(0xd8cfc0);
  const wallDark = material(0xb9ac99);
  const wood = material(0x8a6844);
  box(group, [12.5, 0.28, 8.5], [0, -0.16, 0], material(0x243b36));
  zone(group, 6, -3, 0x405a50);
  zone(group, 2.6, 1.3, 0x596052);
  zone(group, 3.4, 4.3, 0x66584a);
  box(group, [12.2, 2.75, 0.18], [0, 1.38, -4.05], wall);
  box(group, [0.18, 2.75, 8.2], [-6.05, 1.38, 0], wall);
  box(group, [0.18, 2.75, 8.2], [6.05, 1.38, 0], wall);
  box(group, [9.72, 1.08, 0.18], [-1.19, 0.54, 4.05], wallDark);
  box(group, [1.28, 1.08, 0.18], [5.41, 0.54, 4.05], wallDark);
  for (const x of [0, 2.6]) {
    box(group, [0.16, 2.25, 3.3], [x, 1.13, -2.35], wall);
    box(group, [0.16, 2.25, 3.1], [x, 1.13, 2.45], wall);
    box(group, [0.2, 0.18, 1.65], [x, 2.28, 0.1], wood);
  }
  const windowGlow = material(0x9fd8ff, { emissive: 0x2d6f91, emissiveIntensity: 0.55, roughness: 0.25 });
  box(group, [2.5, 1.25, 0.06], [-3.2, 1.75, -3.93], windowGlow, { castShadow: false });
  box(group, [2.66, 0.1, 0.1], [-3.2, 2.42, -3.9], wood);
  box(group, [2.66, 0.1, 0.1], [-3.2, 1.08, -3.9], wood);
  box(group, [0.09, 1.35, 0.1], [-3.2, 1.75, -3.89], wood);
  const rug = new THREE.Mesh(new THREE.CircleGeometry(1.55, 48), material(0x7c4f43));
  rug.rotation.x = -Math.PI / 2; rug.position.set(-3.1, 0.035, 1.15); rug.receiveShadow = true; group.add(rug);
  box(group, [2.7, 0.55, 1.05], [-3.2, 0.42, 2.65], material(0x315f5a));
  box(group, [2.7, 0.85, 0.28], [-3.2, 0.82, 3.08], material(0x284f4b));
  box(group, [0.35, 0.72, 1.05], [-4.65, 0.55, 2.65], material(0x284f4b));
  box(group, [0.35, 0.72, 1.05], [-1.75, 0.55, 2.65], material(0x284f4b));
  const table = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.72, 0.12, 36), wood);
  table.position.set(-3.15, 0.48, 0.95); table.castShadow = true; table.receiveShadow = true; group.add(table);
  const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.13, 0.45, 20), material(0x3b2d22));
  leg.position.set(-3.15, 0.23, 0.95); leg.castShadow = true; group.add(leg);
  box(group, [1.55, 0.18, 0.55], [1.3, 0.12, -3.55], wood);
  box(group, [1.25, 0.75, 0.42], [5.25, 0.42, -3.55], wood);
  const plantPot = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.27, 0.55, 24), material(0xa65f3d));
  plantPot.position.set(5.35, 0.3, 2.9); plantPot.castShadow = true; group.add(plantPot);
  for (let i = 0; i < 7; i += 1) {
    const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.16, 1.05, 10), material(0x3f8f62));
    const angle = (i / 7) * Math.PI * 2;
    leaf.position.set(5.35 + Math.cos(angle) * 0.18, 1.05, 2.9 + Math.sin(angle) * 0.18);
    leaf.rotation.z = Math.cos(angle) * 0.38; leaf.rotation.x = -Math.sin(angle) * 0.38;
    leaf.castShadow = true; group.add(leaf);
  }
  label(group, 'Chambre', [-3, 3.08, -3.35]);
  label(group, 'Couloir', [1.3, 3.08, -3.35]);
  label(group, 'Entrée', [4.3, 3.08, -3.35]);
  const roof = new THREE.Group();
  const roofMat = material(0x2f7f78, { transparent: true, opacity: 0.3, roughness: 0.35, side: THREE.DoubleSide, depthWrite: false });
  box(roof, [12.9, 0.13, 4.85], [0, 3.62, -2.02], roofMat, { rotation: [0.47, 0, 0], castShadow: false });
  box(roof, [12.9, 0.13, 4.85], [0, 3.62, 2.02], roofMat, { rotation: [-0.47, 0, 0], castShadow: false });
  const ridge = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 12.95, 18), material(0x1f5c57, { transparent: true, opacity: 0.72 }));
  ridge.rotation.z = Math.PI / 2; ridge.position.set(0, 4.68, 0); roof.add(ridge);
  group.add(roof);
  return { group, roof };
}
