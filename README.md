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

Every step ends in a render. `scripts/shoot.sh` is the loop tool: it builds the scene, renders fixed views and stitches them into one labelled contact sheet, so a single image tells you whether the last change helped or hurt.

Three builds that used this skill:

| Project | Model |
| --- | --- |
| [PIXO MK-01](https://pixo-mk-01.vercel.app/) | Interactive desk robot |
| [FILTER 02](https://filter-02.vercel.app/) | Ceramic pour-over set |
| [JD Studio](https://jd-studio.vercel.app/) | Portfolio with a room to explore |

The long version — why the second pass matters more than the first prompt — is in [the note that goes with it](https://zamblezie.fr/blog/la-3d-en-trois-projets).

## Features

- **Parametric first.** Furniture, products, mechanical parts, props and scenes are built from dimensions and rules, so proportions stay editable instead of baked into a mesh.
- **Fixed views.** Five angles are rendered by default. Add `bottom` to the view list to inspect the underside.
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
| `scripts/shoot.sh` | Build + render fixed views + stitch a contact sheet. The main loop tool. |
| `scripts/render_views.py` | Runs inside Blender: camera framing, studio rig, render, stats. |
| `scripts/contact_sheet.py` | Stitches views into one labelled image. |
| `scripts/export.py` | GLB / STL / .blend export with polygon stats. |
| `scripts/screenshot.py` | Screenshots a local Three.js page from fixed angles or scroll positions. |
| `assets/build-template.py` | Working Blender scaffold: parameters, material and primitive helpers. Start here. |
| `assets/web-starter/` | Working Three.js viewer: PBR environment, shadows, GLB loading, fixed views. |
| `assets/brief.md` | Production brief template with a worked example. |
| `references/blender-recipes.md` | Verified Blender 5.x code patterns. Read before writing much `bpy`. |
| `references/characters.md` | Proportions, character blockout, rigging, face. |
| `references/materials-lighting.md` | PBR values, lighting rigs, why things look plastic. |
| `references/web-three.md` | Three.js scene, GLB delivery, GSAP camera moves. |

## Requirements

Blender 5.x, plus Python 3 for the two helper scripts.

```bash
pip install pillow playwright
playwright install chromium   # only needed for screenshot.py
```

`shoot.sh` looks for Blender in the macOS app path, then on `PATH`. Set `BLENDER=/path/to/blender` to point it elsewhere.

Install FFmpeg to encode turntable frames as MP4. The PNG frames are available with or without FFmpeg.

For STL, add `--mm` to export a scene modelled in metres to millimetres. Use `--allow-broken` to keep an STL for inspection when preflight flags the geometry.

> [!NOTE]
> `assets/web-starter/index.html` loads three.js and GSAP from unpkg. Opening the starter needs network access; the Blender side does not.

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
