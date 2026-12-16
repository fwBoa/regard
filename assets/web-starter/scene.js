// Web starter for 3D models and product/character scenes.
//
// Drop a `model.glb` next to this file and it loads, auto-centres on the
// ground, and scales to a ~1.8 unit footprint. Without a model it shows a
// knot so the page still renders. `window.setView(az, el, dist)` exists so a
// screenshot script can capture fixed angles; `window.__ready` flips true
// once the first frames are drawn.
//
// Lighting is deliberately neutral: a studio environment for reflections and
// a key light for a readable shadow. Change the look here, not in the model.

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const TARGET = new THREE.Vector3(0, 0.9, 0);

// ---------- renderer ----------
const canvas = document.createElement("canvas");
document.body.appendChild(canvas);

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;

// ---------- scene ----------
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a0b0d);
scene.fog = new THREE.Fog(0x0a0b0d, 12, 30);

const camera = new THREE.PerspectiveCamera(32, innerWidth / innerHeight, 0.05, 200);
camera.position.set(2.0, 1.55, 2.9);

const controls = new OrbitControls(camera, canvas);
controls.target.copy(TARGET);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.minDistance = 0.6;
controls.maxDistance = 24;
controls.maxPolarAngle = Math.PI * 0.495;
controls.update();

// Studio IBL: gives metal and glossy surfaces something to reflect without
// downloading an HDRI. Swap for an HDRI if the scene needs a real location.
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.85;

// ---------- lights ----------
const key = new THREE.DirectionalLight(0xfff4e6, 2.1);
key.position.set(3.2, 5.0, 2.4);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.near = 0.5;
key.shadow.camera.far = 20;
key.shadow.camera.left = -5;
key.shadow.camera.right = 5;
key.shadow.camera.top = 5;
key.shadow.camera.bottom = -5;
key.shadow.bias = -0.0004;
key.shadow.normalBias = 0.02;
scene.add(key);

const rim = new THREE.DirectionalLight(0xbcd4ff, 1.1);
rim.position.set(-3.4, 2.6, -3.0);
scene.add(rim);

// ---------- ground ----------
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(16, 96),
  new THREE.MeshStandardMaterial({ color: 0x14161a, roughness: 0.92, metalness: 0.0 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

// A soft contact shadow under the subject reads as "sitting on the floor"
// even where the directional shadow is faint.
const shadow = new THREE.Mesh(
  new THREE.CircleGeometry(1, 64),
  new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.28, depthWrite: false })
);
shadow.rotation.x = -Math.PI / 2;
shadow.position.y = 0.001;
shadow.scale.setScalar(1.1);
scene.add(shadow);

// ---------- subject ----------
const subject = new THREE.Group();
scene.add(subject);
const hud = document.getElementById("hud");

function fit(object) {
  const box = new THREE.Box3().setFromObject(object);
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  const scale = 1.8 / Math.max(size.x, size.y, size.z);
  object.scale.setScalar(scale);
  object.position.set(-centre.x * scale, -box.min.y * scale, -centre.z * scale);
  shadow.scale.setScalar(Math.max(size.x, size.z) * scale * 0.62);
}

function placeholder() {
  const mesh = new THREE.Mesh(
    new THREE.TorusKnotGeometry(0.55, 0.17, 220, 32),
    new THREE.MeshStandardMaterial({ color: 0xc8ccd4, roughness: 0.22, metalness: 0.9 })
  );
  mesh.position.y = 1.0;
  mesh.castShadow = mesh.receiveShadow = true;
  subject.add(mesh);
  hud.textContent = "placeholder — add model.glb";
}

new GLTFLoader().load(
  "./model.glb",
  (gltf) => {
    gltf.scene.traverse((o) => {
      if (o.isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        if (o.material) o.material.envMapIntensity = 1.0;
      }
    });
    subject.add(gltf.scene);
    fit(gltf.scene);
    hud.textContent = "model.glb";
    window.__model = gltf.scene;
  },
  undefined,
  () => placeholder()
);

// ---------- fixed views (for screenshots) ----------
window.setView = (azimuth = -35, elevation = 12, distance = 3.4) => {
  const az = THREE.MathUtils.degToRad(azimuth);
  const el = THREE.MathUtils.degToRad(elevation);
  // glTF models face +Z (Blender's -Y becomes +Z on export), so azimuth 0
  // places the camera in front at +Z.
  camera.position.set(
    Math.sin(az) * Math.cos(el) * distance,
    TARGET.y + Math.sin(el) * distance,
    Math.cos(az) * Math.cos(el) * distance
  );
  camera.lookAt(TARGET);
  controls.target.copy(TARGET);
  controls.update();
  renderer.render(scene, camera);
};

// ---------- loop ----------
addEventListener("resize", () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

let frames = 0;
renderer.setAnimationLoop(() => {
  controls.update();
  renderer.render(scene, camera);
  if (++frames === 3) window.__ready = true;
});

window.__app = { scene, camera, renderer, controls, subject, THREE };
