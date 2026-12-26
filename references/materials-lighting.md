# Materials and lighting

The form is the model. Materials and light decide whether anyone believes it.
Most "CG look" complaints are one of three things: uniform roughness, no
environment to reflect, or flat frontal lighting.

## PBR starting values

Metallic is 0 or 1 for physically plausible surfaces. Values in between are for
dirt, wear, and painted metal — not for a clean material.

| Material | Base colour (linear) | Roughness | Metallic | Extras |
| --- | --- | --- | --- | --- |
| Matte plastic | 0.8 / 0.8 / 0.8 | 0.45–0.60 | 0 | — |
| Gloss plastic | 0.8 / 0.8 / 0.8 | 0.15–0.25 | 0 | Coat 0.3 |
| Rubber | 0.02 / 0.02 / 0.02 | 0.75–0.90 | 0 | — |
| Polished chrome | 0.9 / 0.9 / 0.9 | 0.05–0.12 | 1 | Needs reflections |
| Brushed aluminium | 0.85 / 0.87 / 0.9 | 0.28–0.40 | 1 | Anisotropic 0.4 |
| Gold | 1.0 / 0.77 / 0.34 | 0.15–0.30 | 1 | — |
| Copper | 0.95 / 0.64 / 0.54 | 0.20–0.35 | 1 | — |
| Car paint | Colour | 0.25 | 0.6 | Coat 1.0, coat rough 0.03 |
| Oak / walnut | 0.09–0.32 / 0.05–0.18 / 0.02–0.08 | 0.50–0.70 | 0 | Grain texture + bump |
| Fabric | Colour, slightly darker | 0.85–1.0 | 0 | Sheen 0.3 |
| Leather | 0.05 / 0.03 / 0.02 | 0.40–0.55 | 0 | Bump from noise |
| Skin | 0.55 / 0.36 / 0.27 | 0.35–0.50 | 0 | Subsurface 0.08–0.15 |
| Ceramic | 0.9 / 0.9 / 0.88 | 0.20–0.35 | 0 | Coat 0.3 |
| Glass | 1 / 1 / 1 | 0.0–0.05 | 0 | Transmission 1, IOR 1.45 |
| Concrete | 0.20 / 0.20 / 0.19 | 0.80–0.95 | 0 | Noise bump |

Two reminders:

- **Base colours are linear.** `#808080` in a colour picker is ~0.216 linear.
  Using 0.5 for mid-grey gives a washed-out, chalky look under AgX.
- **Roughness is never perfectly uniform** on a real object. Add a Noise texture
  into a Bump node (strength 0.02–0.1, scale 50–300) and, for hero objects, a
  second noise into Roughness via a Map Range (0 ± 0.08).

## Lighting: three lights and an environment

```
        RIM (behind, high, small)
                 \
   KEY (45° front-left, 30–45° up) ---- subject ---- FILL (opposite, big, weak)
```

- **Key**: the only light that casts a visible shadow. Power 1.0.
- **Fill**: same side as camera opposite the key, 2–3× larger, power 0.2–0.35.
  Its job is to keep shadow detail, not to be seen.
- **Rim**: behind the subject, aimed at the back edge, power 0.7–1.5, small
  source. This is what separates a dark object from a dark background.
- **Environment**: an HDRI or a studio environment at 0.3–0.8 strength. It
  supplies the reflections that make metal and gloss read as metal and gloss.

Contrast ratios: 4:1 (key:fill) for drama and character shots, 2:1 for product
and technical views.

Use `--studio` in `regard.py shoot` for this rig with sane values relative to the
object's size. For final renders, an HDRI from Poly Haven usually beats it: it
gives every angle something believable to reflect.

`references/web-three.md` covers the browser equivalent (RoomEnvironment +
directional key).

## Colour management

Defaults for Blender 5:

```python
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "Medium High Contrast"
scene.view_settings.exposure = 0.0
scene.render.image_settings.file_format = "PNG"
```

- **AgX** handles highlights gracefully; Standard clips them. If colours look
  desaturated, raise exposure slightly or raise the material's saturation — do
  not switch to Standard to "fix" it.
- Exposure near 0. If you are pushing ±2 stops, the lights are wrong.
- If the background is transparent (`--bg transparent`), the RGB channels still
  carry the render; the alpha is for compositing.

## Why it looks plastic — checklist

| Symptom | Cause | Fix |
| --- | --- | --- |
| Uniform sheen everywhere | Roughness too low and constant | 0.35–0.6 + noise variation |
| Surface looks like vinyl | No micro-bump | Noise → Bump, strength 0.03–0.08 |
| Metal is black or muddy | Nothing to reflect | Environment/HDRI, or a visible floor and lights |
| Object floats | No ground contact shadow | Ground plane + key light shadow |
| Flat, no volume | Frontal lighting, key near camera axis | Move key 40–60° to the side |
| Washed-out highlights | Overexposure, or Standard transform | AgX, exposure 0, lower light power |
| Edges look razor-sharp/CG | No bevels | 1–3 mm bevel, 2–3 segments |
| Colours look chalky | Linear base colour too bright | Halve the value, resaturate |
| Everything is grey | No material variation | Vary roughness and colour per part |

## Render settings

EEVEE is the loop engine — fast enough to re-render on every change:

```python
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 48      # 32 preview, 64–128 final
scene.eevee.use_raytracing = True        # screen-space GI/reflections
scene.eevee.use_shadows = True
```

Cycles for final stills where reflections and GI must be exact:

```python
scene.render.engine = "CYCLES"
scene.cycles.samples = 128
scene.cycles.use_denoising = True
```

Use EEVEE for blockout and form iterations, Cycles only for the final beauty
shot. A 10× slower render does not help you decide whether an arm is too short.

## Texture sources

- **Poly Haven** — CC0 HDRIs, PBR texture sets (albedo, roughness, normal,
  displacement). Best default for realism.
- **ambientCG** — CC0 PBR materials, large library.
- Procedural (noise, voronoi, wave) is often better for a first pass: no UVs,
  no download, and it scales with the object.

For a texture set, wire the maps correctly: base colour to Base Color, the
roughness map to Roughness, the normal map through a Normal Map node to Normal.
Do not plug a colour texture into Roughness and assume it works.

## Materials that survive a GLB export

glTF stores one constant factor per material. Anything procedural — Noise,
Wave, Map Range, a texture into Roughness — is **silently dropped**, and the
importer falls back to 1.0. A model that looked like brushed steel in Blender
arrives shiny black in Three.js.

So for anything bound for the web or a game engine:

- Keep `Metallic`, `Roughness`, and `Base Color` as constant sockets.
- Put variation in a normal map or a baked texture, not in a live node tree.
- If you need per-part variation, split materials, not nodes.
- `scripts/export.py` reports a warning for every linked socket so this does not
  pass unnoticed. Read its output, not just the render.

Procedural roughness is fine for offline renders; bake it to a texture before
exporting if the web look matters.
