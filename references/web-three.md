# Three.js web scenes

For product pages, 3D showcases, and interactive scenes: model in Blender,
export GLB, present with Three.js. The starter in `assets/web-starter/` already
has the parts that are easy to get wrong (colour space, tone mapping, shadows,
environment, resize, GLB fitting).

## Start from the starter

```bash
cp -r <skill-dir>/assets/web-starter ./scene
cp out/model.glb ./scene/model.glb
python3 <skill-dir>/scripts/screenshot.py ./scene --out shots --views 4
```

`index.html` loads Three.js and GSAP from a pinned CDN via import map. `scene.js`
loads `model.glb`, centres it, scales it to a ~1.8 unit footprint, and grounds
it. `window.setView(az, el, dist)` moves the camera to a fixed angle, which is
what the screenshot script uses.

If the page is a full site rather than a viewer, copy the renderer/scene setup
and drop the OrbitControls.

## Non-negotiables for a scene that looks right

```js
renderer.outputColorSpace = THREE.SRGBColorSpace;   // else everything is dark
renderer.toneMapping = THREE.ACESFilmicToneMapping; // or AgXToneMapping
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
```

- **Environment for PBR.** `scene.environment = pmrem.fromScene(new RoomEnvironment()).texture`
  gives metal something to reflect. Without it, metal is near-black. For a real
  location, load an HDRI with `RGBELoader` + `PMREMGenerator`.
- **One shadow-casting light**, not five. Shadow quality comes from the shadow
  camera frustum being tight around the subject, not from map size alone.
- **Contact shadow** under the subject. A cheap transparent circle does more for
  grounding than a perfect directional shadow.
- **Units**: glTF is metres. A 1.75 m character is 1.75 units. Do not scale by
  100 in Three.js; fix it in Blender.
- **Y-up**: the glTF exporter handles the conversion. If a model lies on its
  side, it was exported with `export_yup=False` or built sideways.
- **Facing**: Blender's front is `-Y`; on export that becomes `+Z`. Models face
  `+Z` in Three.js. Put a front camera at `+Z` — a camera at `-Z` looks at the
  back of every glTF character. The starter's `setView(0)` accounts for this.
- **Fog and background**: a near-black background with fog is the safe default.
  Pure `#000` looks like a void; `#0a0b0d` with fog reads as depth.

## Loading a GLB

```js
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

new GLTFLoader().load("./model.glb", (gltf) => {
  gltf.scene.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      if (o.material) o.material.envMapIntensity = 1.0;
    }
  });
  scene.add(gltf.scene);

  // Fit to a known size and sit on the floor
  const box = new THREE.Box3().setFromObject(gltf.scene);
  const size = box.getSize(new THREE.Vector3());
  const s = 1.8 / Math.max(size.x, size.y, size.z);
  gltf.scene.scale.setScalar(s);
  gltf.scene.position.y = -box.min.y * s;
});
```

Export with `export_apply=True` so modifiers are baked; do not rely on the
loader to handle an un-applied bevel.

## Scroll-driven camera with GSAP

The reliable pattern: one timeline, a camera path, and labels for text beats.
Pin the canvas in a tall section; scrub the timeline with scroll.

```js
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
gsap.registerPlugin(ScrollTrigger);

const tl = gsap.timeline({
  scrollTrigger: {
    trigger: ".stage",
    start: "top top",
    end: "+=3000",
    scrub: 1,
    pin: true,
  },
});

tl.to(camera.position, { x: 2.4, y: 1.4, z: 2.2, ease: "none" }, 0)
  .to(controls.target, { y: 1.1, ease: "none" }, 0)
  .to(".caption-1", { opacity: 1, y: 0 }, 0.15)
  .to(".caption-1", { opacity: 0, y: -20 }, 0.45);
```

Rules: animate the camera and a target object, never recreate the renderer;
call `ScrollTrigger.refresh()` after fonts load or the DOM height changes; keep
one pinned section rather than several competing ones.

For a turnkey orbit instead, animate azimuth on `requestAnimationFrame` and keep
`controls.enabled = false`.

## Performance

| Budget | Mobile | Desktop |
| --- | --- | --- |
| Triangles | < 100k | < 500k |
| Draw calls | < 60 | < 300 |
| Texture size | 1k | 2k–4k |
| Lights with shadows | 1 | 1–2 |

- Merge static meshes that share a material (`BufferGeometryUtils.mergeGeometries`).
- Use `InstancedMesh` for repeated objects (trees, bolts, crowd).
- Draco-compress large GLBs (`gltf-transform` or Blender's exporter option).
- `renderer.setPixelRatio(Math.min(devicePixelRatio, 2))` — 3× retina triples
  the fill cost for no visible gain.
- Stop the render loop when the canvas is offscreen (`IntersectionObserver`).

## Common failures

| Symptom | Cause | Fix |
| --- | --- | --- |
| Black canvas | No lights/env, or WebGL context failed | Environment + a directional light; read console |
| Everything too dark | Missing `outputColorSpace` | Set SRGB and re-check tone mapping |
| Model invisible | Wrong path, or scale 0.001 | Check network tab; log the bounding box |
| Model on its side | Z-up export | `export_yup=True` |
| Washed out | Exposure/tone mapping too high | Exposure ~1.0, ACES |
| Textures missing | GLB exported without materials | `export_materials="EXPORT"` |
| CORS error on load | Opened via `file://` | Serve over HTTP (screenshot.py does) |
| Scroll animation jumps | Pin/refresh timing | `ScrollTrigger.refresh()` after load |

## Scroll-driven product pages

A fixed canvas plus scroll progress is more robust than pinning a section. The
page scrolls normally; the camera interpolates between keyframes from
`scrollY / (scrollHeight - innerHeight)`.

- **Fixed canvas, no pin.** `canvas { position: fixed; inset: 0; z-index: 0; }`
  and content above it. Pinning adds layout jank and breaks on mobile URL-bar
  resize.
- **Time-based damping**, not per-frame: `p += (target - p) * (1 - Math.exp(-dt * 7))`.
  A fixed `* 0.075` per frame lags for seconds when the renderer runs at 10 fps.
- **Screen-space framing.** Offsetting the look target in world space shifts the
  product in a different direction at every azimuth. Use `camera.filmOffset`
  (millimetres of a 35 mm gauge) instead: `filmOffset = -ndcShift / 0.0571`.
- **One scrim.** A fixed gradient declared on every section stacks once per
  section and turns the model black. Put it on `main::before` or a single div.
- **Capture the beats**, not just the hero:
  `screenshot.py web --scroll 0,0.26,0.5,0.76,1 --width 1280 --height 800 --scale 1`.
  Check mobile at 390 × 844 too; the composition usually needs a different
  camera distance and text position.

## Glass on a dark set

- **Do not set `transparent` or `depthWrite = false` on a transmission material.**
  Three.js renders transmission in its own pass; forcing transparency blends the
  environment over the object and turns a clear server into a milky cylinder.
- Transmission has almost nothing to show on a black background. Add a warm
  point light behind the glass so the edges and the liquid pick up a glow.
- Alpha-blended glass (`opacity` ~0.25) tints whatever is behind it and reads as
  smoked plastic. Prefer real transmission.
- A dark liquid inside a double-walled transmissive vessel can render as a pale
  flat band regardless of its base colour. If it fights you, remove the liquid
  rather than shipping a fake.

## Verify it visually

```bash
python3 <skill-dir>/scripts/screenshot.py ./scene --out shots --views 4 --width 1440 --height 900
```

Read `shots/sheet.png`. Four angles catch the things a single hero shot hides:
a hollow back, a floating base, a model that only works from the camera you
happened to open first.
