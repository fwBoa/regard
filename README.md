<div align="center">

<img src="media/mark.svg" width="72" height="72" alt="">

# Regard

**A 3D skill that looks at what it makes.**

[Live demo](https://regard-3d.vercel.app/) · [Install](#install) · [How it works](#how-it-works) · [What is inside](#what-is-inside) · [En français](#en-français)

</div>

Regard guides your agent through a Blender Python workflow. It builds the model, renders fixed views and uses them to check the shape before export.

### Quick start

```bash
npx skills add fwBoa/regard
```

Then ask for the object you want — *"a matte white ceramic pour-over dripper, product page"* — and the agent writes the Blender script, renders five standard views, looks at the contact sheet, and fixes what it sees before exporting.

## How it works

```
brief → blockout → render → look → fix form → render → look → material + light → render → look → export
```

Every step ends in a render. `regard.py shoot` is the loop tool: it builds the scene, renders fixed views and stitches them into one labelled contact sheet, so a single image tells you whether the last change helped or hurt.

Three builds that used this skill:

| Project | Model |
| --- | --- |
| [PIXO MK-01](https://pixo-mk-01.vercel.app/) | Interactive desk robot |
| [FILTER 02](https://filter-02.vercel.app/) | Ceramic pour-over set |
| [JD Studio](https://jd-studio.vercel.app/) | Portfolio with a room to explore |

The long version — why the second pass matters more than the first prompt — is in [the note that goes with it](https://zamblezie.fr/blog/la-3d-en-trois-projets).

## Features

- **Parametric first.** Furniture, products, mechanical parts, props and scenes are built from dimensions and rules, so proportions stay editable instead of baked into a mesh.
- **Fixed views.** Five angles are rendered by default. Add `bottom` to the view list to inspect the underside. Every contact sheet prints the measured `X × Y × Z mm` and triangle count.
- **Section slices.** `--section AXIS:OFFSET[:+|-]` cuts the model at a plane and paints the cut face orange, to look inside hollow shells and check wall thickness. Works on curves, text, mirrored parts and collection instances.
- **Photo-matching camera.** `--camera=X,Y,Z,TX,TY,TZ` renders an extra view from an exact world position looking at a target, with `--lens` and `--aspect` (portrait 9:16 for a phone photo). Use `--engine CYCLES` for true mirror reflections in interior scenes.
- **Advisory print checks.** `--overhang`, `--bed 220x220x250` and `--overlap A,B` report overhangs, bed fit and interference between named parts. They never change the exit code or block delivery.
- **Parts sheet.** `--guide` writes `<out>.md` with the parts table (size, volume, solid PLA mass, Solid = closed volume, STL = single closed solid per part), the checks above and the `ASSEMBLY` steps declared in the build script. Instances are labelled, and `--selected` is filtered everywhere except the `.blend` (warned).
- **STL preflight.** Checks connectivity, closed edges and face winding on the evaluated geometry. Failed checks exit with code 2 before delivery. The report includes dimensions, volume, estimated solid-PLA mass and fill ratio.
- **Export that survives the trip.** GLB with polygon stats, plus a warning when a procedural material will be silently dropped by the glTF importer.
- **Web delivery included.** A Three.js starter with a PBR environment, shadows and fixed camera views.
- **Brief template.** Six lines — subject, scale, parts, materials, deliverable, views — before any geometry.

## Install

Run the quick start command from your project folder to select an agent interactively. To target an agent directly, use its command below.

| Agent | Command |
| --- | --- |
| Claude Code | `npx skills add fwBoa/regard -a claude-code` |
| Codex | `npx skills add fwBoa/regard -a codex` |
| Cursor | `npx skills add fwBoa/regard -a cursor` |
| OpenCode | `npx skills add fwBoa/regard -a opencode` |

Use `npx skills add fwBoa/regard --list` to see which skill the CLI finds. For manual installation, copy the folder containing `SKILL.md` into your agent’s skills directory.

## What is inside

| Path | What it is |
| --- | --- |
| `scripts/regard.py` | The launcher, on macOS, Windows and Linux: `shoot` renders the fixed views and stitches the contact sheet, `export` delivers the files, `doctor` lists what is installed. |
| `scripts/shoot.sh` | Shortcut for `regard.py shoot` on macOS and Linux. |
| `scripts/render_views.py` | Runs inside Blender: camera framing, studio rig, render, stats. |
| `scripts/contact_sheet.py` | Stitches views into one labelled image. |
| `scripts/export.py` | GLB / STL / .blend export with polygon stats. |
| `scripts/screenshot.py` | Screenshots a local Three.js page from fixed angles or scroll positions. |
| `assets/build-template.py` | Working Blender scaffold: parameters, material and primitive helpers. Start here. |
| `assets/web-starter/` | Working Three.js viewer: PBR environment, shadows, GLB loading, fixed views. |
| `assets/brief.md` | Production brief template with a worked example. |
| `tests/smoke.sh` | Regression smoke test: runs the public commands on the build template in a temp folder. |
| `tests/evaluate.py` | Version evaluation harness: runs the project corpus against this checkout or `--skill DIR`, scores every check and diffs `--baseline`. |
| `tests/projects/` | Project corpus: 21 projects, each with `build.py`, `commands.json` and `check.py`. |
| `references/blender-recipes.md` | Verified Blender 5.x code patterns. Read before writing much `bpy`. |
| `references/characters.md` | Proportions, character blockout, rigging, face. |
| `references/materials-lighting.md` | PBR values, lighting rigs, why things look plastic. |
| `references/web-three.md` | Three.js scene, GLB delivery, GSAP camera moves. |

## Requirements

Blender 5.x and Python 3, on macOS, Windows or Linux. Every push runs the project corpus on the three systems.

```bash
pip install pillow playwright
playwright install chromium   # only needed for screenshot.py
```

`regard.py` finds Blender in its usual install folders and on `PATH`. Set the `BLENDER` environment variable to the executable to point it elsewhere. Check your machine with:

```bash
python3 scripts/regard.py doctor
```

**On Windows**, type `python` (or `py`) instead of `python3`. In PowerShell or cmd, write each command on one line, without the trailing `\`.

EEVEE needs a graphics card. Without one, add `--engine CYCLES` to the render commands; it is slower but runs on the processor.

Install FFmpeg to encode turntable frames as MP4. The PNG frames are available with or without FFmpeg.

For STL, add `--mm` to export a scene modelled in metres to millimetres. Use `--allow-broken` to keep an STL for inspection when preflight flags the geometry.

> [!NOTE]
> `assets/web-starter/index.html` loads three.js and GSAP from unpkg. Opening the starter needs network access; the Blender side does not.

## Commands

The agent runs these for you. To run them by hand, start from the skill folder and copy `assets/build-template.py` to `build.py` as your scene script.

Build the scene and render the five views into `renders/sheet.png`:

```bash
python3 scripts/regard.py shoot --build build.py --out renders --studio --ground
```

Every render and every export also checks contact: a part that nothing links to the floor is reported with its gap and nearest neighbour. Set `ob["regard_float"] = True` in the build script for a part that hovers on purpose.

Add the underside before delivery:

```bash
python3 scripts/regard.py shoot --build build.py --out renders_final --studio --ground \
  --views front,three_quarter,right,back,top,bottom --res 900
```

Render a turntable to `turntable/orbit.mp4`:

```bash
python3 scripts/regard.py shoot --build build.py --out turntable --studio --ground --orbit 48 --res 720
```

Export the model:

```bash
python3 scripts/regard.py export --build build.py --out out/model --formats glb,stl,blend --mm
```

Slice the model at a plane and render the cut (orange cap):

```bash
python3 scripts/regard.py shoot --build build.py --out renders_section --studio --ground \
  --views three_quarter,front --section Y:0
```

Run the advisory print checks and write the parts sheet (`out/model.md`):

```bash
python3 scripts/regard.py export --build build.py --out out/model --formats glb,stl --mm \
  --overhang --bed 220x220x250 --overlap Body,Detail --guide
```

Render a photo-matching view (portrait phone framing, Cycles for a mirror wall):

```bash
python3 scripts/regard.py shoot --build build.py --out renders_photo --views= --no-sheet \
  --camera=-1.95,-0.15,1.30,-0.15,1.00,0.82 --lens 24 --aspect 9:16 \
  --engine CYCLES --res 1080 --samples 48
```

Capture a Three.js page from four fixed angles:

```bash
python3 scripts/screenshot.py assets/web-starter --views 4 --out shots
```

Run the regression smoke test on macOS or Linux (temporary folder, nothing written into the skill):

```bash
tests/smoke.sh --json summary.json
```

Set `REGARD_PYTHON=/path/to/python` when `python3` lacks Pillow or Playwright.

### Evaluate a version

`tests/evaluate.py` runs the project corpus in temporary folders, checks every project's
`check.py` assertions and prints a scorecard. Use it to score a checkout, compare two
versions, or catch a regression before publishing:

```bash
python3 tests/evaluate.py --json report.json              # score this checkout
python3 tests/evaluate.py --skill /path/to/old --json old.json
python3 tests/evaluate.py --baseline old.json --md diff.md  # regressions and fixes
python3 tests/evaluate.py --only 07_toy_car,08_geonodes
python3 tests/evaluate.py --samples 4                   # faster, for machines without a graphics card
python3 tests/evaluate.py --list
```

A project is a folder in `tests/projects/` with `build.py` (Blender scene, may
`import _lib`), `commands.json` (`shoot`, `export`, `contact` steps, optional
`expect_exit`), `check.py` (`import _check as C`, call `C.check(...)` then
`C.finish()`) and any assets. The corpus covers the default template, overhang
calibration, clearance and press-fit interference, curves/text + collection
instances + `--camera`, STL preflight failures and guide verdicts, tiny parts
and narrow sheets, a toy car with boolean wheel arches, a geometry-nodes stud
scatter, an Array-modifier shelf with `--selected` export, `--orbit` / `--name`,
the `--blend` round trip, hidden reference objects, un-applied / negative scales
and rotated parts, linked material sockets and bare faces, mesh edge cases
(non-manifold, inconsistent winding, loose vertex), chrome lettering with
softbox reflections, a pinched-seam inflatable armchair with welded seams, a
UV-textured sign (image texture vs procedural material warnings) and a swept
helical spring, floating-part detection, and names and folders
with spaces, accents and non-Latin characters. `--baseline` prints every check that flipped from pass to fail
(regression) or fail to pass (fixed), and exits non-zero on regressions.

## What it touches

- Writes renders, contact sheets and `.blend` / `.glb` / `.stl` exports into your project folder, nowhere else.
- Runs Blender locally and headlessly. No upload, no telemetry, no API keys.
- `screenshot.py` serves the local folder on `127.0.0.1` only, to capture it.

> [!IMPORTANT]
> Build commands execute the supplied Python script inside Blender with your account's permissions. Use build scripts from sources you trust.

## Where it stops

Parametric work — furniture, products, mechanical parts, props, scenes — is where this skill earns its keep. An expressive character still needs hand modelling and much more time than a geometric object. The loop makes the iteration cheaper, not the craft unnecessary.

## En français

Regard aide un agent à modéliser dans Blender, à examiner cinq vues par défaut et à corriger ce qu’il observe avant l’export. La vitrine présente les quatre passes du cube de contrôle et les commandes d’installation par agent. [Ouvrir la vitrine](https://regard-3d.vercel.app/)

Trois projets sont nés de ce workflow : [PIXO](https://pixo-mk-01.vercel.app), [FILTER 02](https://filter-02.vercel.app) et [JD Studio](https://jd-studio.vercel.app). Le récit complet est dans [cette note](https://zamblezie.fr/blog/la-3d-en-trois-projets).

```bash
npx skills add fwBoa/regard
```

---

Built by [Jean-David Zamblezie](https://zamblezie.fr) · [Notes](https://zamblezie.fr/blog)
