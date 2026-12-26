---
name: regard
license: MIT
metadata:
  version: "1.2.0"
description: Build real 3D objects, characters, props, products, scenes, and 3D-printable parts — as Blender Python that produces .blend/.glb/.stl plus renders. Use this skill whenever the user asks for a 3D model, character, creature, game asset, product visualization, furniture, mechanical part, turntable render, or a Three.js 3D web scene; whenever they name a 3D file type (.blend, .glb, .gltf, .stl, .obj); or whenever they hand over a reference picture and want it built in 3D, even if they never say "3D modeling" or "Blender." Also use it to fix an existing model that looks plastic, broken, fused, floating, or off-scale.
---

# Regard

You are making geometry, not describing it. A model is finished when you have looked at it from at least four sides and it holds up.

**The loop:**

```
brief → blockout → render → look → fix form → render → look → material + light → render → look → export
```

The single biggest failure mode in AI 3D work is declaring a model done from the code. Coordinates do not tell you that the arms fused into the torso, that the feet float 4 cm above the floor, or that the silhouette reads as a mailbox. Renders do. Never skip the look.

## Files in this skill

| Path | What it is |
| --- | --- |
| `scripts/regard.py` | The launcher, on macOS, Windows and Linux: `shoot` builds, renders fixed views and stitches a contact sheet; `export` delivers the files; `doctor` lists what is installed. Your main loop tool. |
| `scripts/shoot.sh` | Shortcut for `regard.py shoot` on macOS and Linux. |
| `scripts/render_views.py` | Runs inside Blender; camera framing, studio rig, `--section` slice, render, stats. |
| `scripts/contact.py` | Floating-part check, run automatically by every render and every export. |
| `scripts/contact_sheet.py` | Stitches views into one labelled image with the measured size. |
| `scripts/export.py` | GLB / STL / .blend export; STL preflight; advisory `--overhang`, `--bed`, `--overlap` checks and `--guide` parts sheet. |
| `scripts/screenshot.py` | Screenshots a local Three.js page from fixed angles or scroll positions. |
| `assets/web-starter/` | Working Three.js viewer: PBR env, shadows, GLB loading, fixed views. |
| `assets/build-template.py` | Working Blender scaffold: params, material/primitive helpers, report. Start here. |
| `references/blender-recipes.md` | Verified Blender 5.x code patterns. Read before writing much bpy. |
| `references/characters.md` | Proportions, character blockout, rigging, face. |
| `references/materials-lighting.md` | PBR numbers, lighting rigs, why things look plastic. |
| `references/web-three.md` | Three.js scene, GLB delivery, GSAP camera moves. |
| `assets/brief.md` | Production brief template + worked example. |

Blender 5.x renders headlessly with EEVEE, usually 1–2 s per view; the first run can take longer while shaders compile. `regard.py` finds Blender in its usual install folders and on `PATH`; set the `BLENDER` environment variable to the executable to point it elsewhere. If anything is missing, run `python3 <skill-dir>/scripts/regard.py doctor`.

**On Windows**, type `python` (or `py`) where the commands below say `python3`, and in PowerShell or cmd write each command on one line, without the trailing `\`. On a machine without a graphics card, EEVEE may not start: add `--engine CYCLES`.

The scripts live in this skill's `scripts/` directory; that is what `<skill-dir>` means below. Start any build by copying `assets/build-template.py` rather than typing the boilerplate again.

---

## 0. Route the job before you model

| The thing | Path | Why |
| --- | --- | --- |
| Furniture, product, mechanical part, building, prop, vehicle | **Parametric** — Blender Python from dimensions and rules | It has describable structure. Code gives exact, editable, repeatable geometry. |
| Character, creature, organic prop, statue | **Blockout + form** — primitives, subdivision, then sculpt-like refinement | Organic form is not a set of dimensions. Get silhouette right, then detail. |
| 3D-printable part | **Parametric + print checks** — millimetre units, one closed solid per part, volume and mass | Check expected dimensions, wall thickness and solid geometry before slicing. |
| Game/web asset | **Low-poly first**, then GLB | Poly budget and UVs matter more than sub-millimetre detail. |
| Three.js page / product showcase | **Blender for the model → GLB → web starter** | Model once, deliver to the browser. |
| Scene with many objects | **Blockout the layout first**, then replace pieces | Scale and placement are the hard part, not the models. |

If the request is genuinely ambiguous (a "cool 3D thing"), pick the most likely deliverable, state the choice in one line, and start. Do not run a requirements interview for a first draft.

## 1. Write a brief — six lines, not a document

Use `assets/brief.md`. Minimum:

```
SUBJECT:      what it is, one sentence
SCALE:        real dimensions in metres (character height, product W×D×H)
PARTS:        the 4–8 volumes it decomposes into
MATERIALS:    named, with colour and finish (not "futuristic")
DELIVERABLE:  .blend + .glb / .stl / web page; poly budget
VIEWS:        which angles prove it right
```

Reference image? Read it and list what you can see plus every assumption about what you cannot. This is cheap and prevents rebuilding the whole thing after the user says "no, it's a table lamp, not a floor lamp."

Specific beats stylistic every time: "matte white shell, dark grey joints, blue display" gives you something to build. "Polished and futuristic" does not.

## 2. Blockout — primitives at true scale, no materials

Build the volumes as separate objects first. This is not a rough draft to be thrown away; it is the skeleton the detail hangs on, and it is the stage where errors are cheap.

Run the loop:

```bash
python3 <skill-dir>/scripts/regard.py shoot --build build.py --out renders --studio --ground
```

`--studio` adds a key/fill/rim rig; `--ground` adds a floor so you can see contact. The script writes `renders/sheet.png` — a labelled 5-view contact sheet — and prints the bounding-box size and triangle count.

Read the sheet image. Then check:

- **Silhouette** — does it read as the thing from 5 m away, in flat black?
- **Proportions** — compare to the brief's dimensions, not to a feeling.
- **Contact** — every render and export checks it: the `contact:` line must say `no floating part`. A `floating` warning names the part, the gap in mm and its nearest neighbour; fix it before going on. Parts that hover on purpose (light panels, exploded views) get `ob["regard_float"] = True` in the build script. The check compares objects, not the loose pieces inside a joined mesh, so keep parts separate. The script also prints `base z`; require 0.0000. The `--ground` plane sits at world z=0 on purpose: a floor placed at the model's own base would hide a floating or sunk model instead of showing it.
- **Overlaps** — are parts intersecting where they should meet, or gapping?
- **Fused parts** — do limbs/moving parts stay visually separate?
- **Scale** — is there a human reference? A 1.75 m character should have a 1.65 m eye line.

Fix geometry here. Do not add materials to hide a bad blockout; gloss makes bad form harder to see.

For layout scenes, ask for `--views front,three_quarter,top` and approve the plan view before adding detail. Top view catches overlaps and gaps that perspective hides.

## 3. Form — make it the object, not the primitive

Read `references/blender-recipes.md` for exact, working API patterns before writing more than a screen of code. The ones that matter most:

- **Bevel everything.** A small radius on hard edges — 2–3 mm on furniture-size objects, proportionally less on small ones — is the difference between "3D render" and "untextured game asset". Use a Bevel modifier with `limit_method='ANGLE'`, width < half the smallest dimension.
- **Subdivision for organic form**, with edge creases or support loops where it must stay tight. Level 2 is enough to judge; 3 for final.
- **Booleans last, then clean.** Apply with the `EXACT` solver, then merge by distance and recalculate normals. Booleans on non-manifold input produce unpredictable garbage.
- **Check boolean results.** Compare face counts and the expected volume change after a boolean. Build an extruded profile when the solver leaves the geometry unchanged (`references/blender-recipes.md` §7).
- **Apply the scale** before bevels, booleans, and export. Non-uniform scale is the most common cause of a bevel that is fat on one axis.
- **Mirror the paired parts** (arms, legs, ears, wheels) with a Mirror modifier so they cannot drift out of symmetry. Before an STL export, apply the modifier and separate the halves into their own objects: the preflight requires one closed solid per object, and `--bed` / `--overlap` measure each object as a whole.

Characters: switch to `references/characters.md` now. Proportions and limb separation are decided here, and they are the two things hardest to fix later.

Re-render after every meaningful change. One change class per iteration (form, then material, then light) so you know what caused the improvement.

## 4. Materials and lighting — numbers, not adjectives

Read `references/materials-lighting.md`. Defaults that fix 80% of "it looks plastic":

| Problem | Fix |
| --- | --- |
| Plastic-looking everything | Roughness 0.35–0.6, not 0.05. Add a subtle noise/bump. |
| Dull metal | Metallic 1.0, roughness 0.15–0.35, **and** an environment to reflect. Metal with nothing to reflect is black. |
| Flat, dead surfaces | One strong key + weak fill + rim. Contrast is what reads as form. |
| Washed-out colours | AgX view transform, exposure near 0, don't crank light power. |
| No shadows under object | Add a ground plane; contact shadow anchors the object. |

Always render materials on the real model, with the final camera, not on a test sphere.

## 5. Verify, then export

Final check, all at once:

```bash
python3 <skill-dir>/scripts/regard.py shoot --build build.py --out renders_final --studio --ground \
  --views front,three_quarter,right,back,top,bottom --res 900
```

The bottom view is the one that catches a hollow shell, a missing base, or a
part that only touches the floor on one corner. Look at it before exporting.

Every contact sheet prints the measured `X × Y × Z mm` and triangle count. To
see inside a hollow shell or check wall thickness, slice the model:

```bash
python3 <skill-dir>/scripts/regard.py shoot --build build.py --out renders_section --studio --ground \
  --views three_quarter,front --section Y:0
```

`--section AXIS:OFFSET[:+|-]` cuts at the plane and paints the cut face orange.
`+` (default) keeps the positive side, `-` the negative side; offsets are metres
or take an `mm` suffix (`Z:120mm`). The cut is visible from the removed side, so
`Y:0` plus a front view looks into the section. Sections also work on curves,
text, mirrored parts and collection instances.

Reproducing a photo, or reviewing an interior? Fixed views orbit the whole
bounding box and exterior camera positions hit enclosing walls, so add an exact
viewpoint with `--camera`:

```bash
python3 <skill-dir>/scripts/regard.py shoot --build build.py --out renders_photo --views= \
  --camera=-1.95,-0.15,1.30,-0.15,1.00,0.82 --lens 24 --aspect 9:16 \
  --engine CYCLES --res 1080
```

`--camera X,Y,Z,TX,TY,TZ` places the camera at the first triple and looks at the
second (metres). Write `--camera=...` when the first number is negative. It
renders as `camera.png`; pass `--views=` to render only that view (or keep the
standard views as well). Use `--engine CYCLES` for true mirror reflections, and
`--lens` (wide angle ~20-26 mm, product ~50-85 mm) and `--aspect` (9:16 for a
phone photo) to match the shot.

Export with:

```bash
python3 <skill-dir>/scripts/regard.py export \
  --build build.py --out out/model --formats glb,blend
```

- **GLB** for web/engines: metres, Y-up conversion handled, modifiers applied, origin at base centre (props) or feet (characters).
- **STL** for printing. Pass `--mm` to write millimetres from a metre-based scene. The preflight checks connectivity, closed edges and face winding on each evaluated part. A failure exits with code 2, records the diagnostics in `.export.json` and leaves the delivery files intact. Use `--allow-broken` to export the candidate for inspection. Compare the volume, estimated mass in solid PLA and fill ratio with the brief. Hide reference objects from rendering or use `--selected`.
- **.blend + the build script** for the user to keep editing. The script is the real deliverable.
- **Keep Metallic and Roughness sockets constant (or fed by an Image Texture) on anything you export to GLB.** A procedural node linked into `Base Color`, `Metallic` or `Roughness` is silently dropped and the importer falls back to 1.0 — the model looks right in Blender and wrong on the web. `export.py` warns when this happens; Image Textures wired directly are exported.

Advisory print checks — they print and record in `.export.json`, never change
the exit code, and never replace a real slicer preview or a test print:

- `--overhang [--overhang-angle 45]`: share of surface facing downward steeper than the angle; each part's lowest faces are treated as bed contact, bridges not analysed.
- `--bed 220x220x250`: does each part's bounding box fit a bed in mm? No re-orientation or layout.
- `--overlap A,B` (repeatable): boolean interference volume between two named parts; press-fits and embedded parts also count. Tiny sub-mm³ values are contact noise; leave a 0.1–0.5 mm gap at contacts if a pair still reports a suspicious volume.
- `--guide`: writes `<out>.md` — parts table (size, volume, solid PLA mass, triangles, Solid = closed solid, STL = single closed solid per part), the checks above and assembly steps. Declare `TITLE` and `ASSEMBLY = ["...", ...]` at the top of the build script; the guide reports an undeclared assembly on multi-part objects. With `--selected`, the `.blend` still keeps the whole scene (the guide/export warn).

Turntable video (showcase / proof of all sides):

```bash
python3 <skill-dir>/scripts/regard.py shoot --build build.py --out turntable --studio --ground \
  --orbit 48 --res 720
# writes turntable/orbit.mp4 (24 fps, H.264)
```

Report back with: file paths, dimensions, triangle count, and what you verified visually. If something is still wrong, say which view shows it.

---

## Rules that save rebuilds

- **1 Blender unit = 1 metre.** A chair seat is 0.45 m high, a door 2.05 m, a mug 0.09 m. Wrong scale breaks lighting, physics, and every downstream tool.
- **Quote dimensions in millimetres, convert once.** A brief says "45 mm", so write `mm(45)` from the build template's helper; never `0.045` by hand. One conversion function, used everywhere, is the difference between a 45 mm tab and a 45 m one.
- **Origin at the base centre** for props, **between the feet** for characters. Exports land on the floor by default.
- **Apply transforms** (`bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)`) before bevel, boolean, and export.
- **Name objects** (`Seat`, `Back`, `Leg_FL`) and put them in collections. You will select them by name in later iterations.
- **Keep parameters at the top of the build script** (`HEIGHT = 0.25`, `SHADE_D = 0.15`, `PRIMARY = (0.9, 0.9, 0.88)`). Then "make it taller" is a one-line change, not a rebuild.
- **Separate objects until the end.** Joining early destroys the ability to fix one limb.
- **Check the measured volume.** Compare the reported cm³ and solid-PLA estimate with the brief to catch missed cuts and scale errors.
- **Assign materials for visual delivery.** Review the reported faces without a material and assign the intended surface before exporting a GLB.
- **Never edit the .blend by hand mid-loop.** Change the script, regenerate, render. Otherwise the file and the code diverge.
- **Poly budget:** mobile/web hero < 150k tris; game prop 500–5k; 3D print 20k–200k is fine; a hero render can be millions.
- **No textures you cannot license.** Prefer Poly Haven (CC0) and Kenney (CC0); keep a source/licence list. Procedural materials are usually better for a first pass anyway.
- **Checks are estimates.** Overhang, bed fit, interference volume and solid-PLA mass are advisory; confirm with a real slicer and a real test print, especially for load-bearing or safety-relevant parts.
- **Importing an existing STL, OBJ or SVG, or using text/curves?** Read `references/blender-recipes.md` §15 first, then measure it. Convert FONT/CURVE objects to mesh before an STL export: beveled text evaluates with open edges and fails the preflight.

## Asset sources

- **Poly Haven** — CC0 HDRIs, PBR textures, models. Best for realistic lighting and materials.
- **Kenney** — CC0 low-poly game kits with consistent style.
- **GSAP** — animation for Three.js scenes (custom licence, free for most commercial use).

Name the licence in the report when you use an asset.

## When you are done

Stop when the contact sheet reads correctly from every angle, the dimensions match the brief, the export loads, and the user can see the result. Do not keep polishing invisible detail. If the workflow is likely to repeat, save the parameterised build script next to the project — that is the reusable asset, not the mesh.

## Failure modes, ranked by frequency

1. **Never looked at a render.** Model is inside-out, floating, or the wrong proportions.
2. **Skipped the blockout.** Detail on a bad skeleton, now expensive to fix.
3. **Wrong scale.** Everything is 10× too big or the character is 0.3 m tall.
4. **Fused limbs / merged parts.** Separate volumes, verify in 3/4 and side views.
5. **No bevels.** CG-plastic edges.
6. **Metal with no environment.** Renders black or muddy.
7. **Boolean on non-manifold mesh.** Crumpled surfaces, phantom shading.
8. **Non-uniform scale not applied.** Bevels and normals break.
9. **Only checked the front view.** The back is hollow or the profile is wrong.
10. **Delivered the .blend only.** No GLB/STL, no build script, nothing reproducible.
11. **Missed a volume error.** Check the measured volume against the dimensions and intended construction.
12. **Missed a failed boolean.** Check that the volume changed as expected and inspect the resulting shape.
13. **Left faces on an empty material slot.** Check these faces in the final render and GLB.
