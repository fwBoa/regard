# Blender recipes (verified on 5.2 LTS)

Code patterns that work headlessly. Copy these instead of guessing at `bpy`; the
API has enough version drift that guessing costs render cycles.

## Contents
1. [Run headless](#1-run-headless)
2. [Reset, units, collections](#2-reset-units-collections)
3. [Primitives and a box helper](#3-primitives-and-a-box-helper)
4. [Transforms and origins](#4-transforms-and-origins)
5. [Materials](#5-materials)
6. [Bevel, subdivision, shading](#6-bevel-subdivision-shading)
7. [Booleans](#7-booleans)
8. [Mirror and array](#8-mirror-and-array)
9. [Joining and separating](#9-joining-and-separating)
10. [Curves, text, cables](#10-curves-text-cables)
11. [bmesh for direct geometry](#11-bmesh-for-direct-geometry)
12. [Measure, validate, print-check](#12-measure-validate-print-check)
13. [Export](#13-export)
14. [Context errors and their fixes](#14-context-errors-and-their-fixes)

---

## 1. Run headless

```bash
B="${BLENDER:-blender}"                 # `regard.py doctor` prints the path to use on this machine
"$B" -b -P build.py                       # run a build script
"$B" -b model.blend -P script.py          # operate on an existing file
"$B" -b --factory-startup -P build.py     # ignore user prefs/addons (fast, reproducible)
"$B" -b -P build.py -- --arg 1            # your own args after `--`
```

`bpy.ops.wm.save_as_mainfile(filepath=...)` writes the .blend. Always keep the
build script; the .blend is output.

A build script should be idempotent: start from an empty scene, build, save.
Re-running it must reproduce the model exactly.

## 2. Reset, units, collections

```python
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)   # empty scene, no default cube
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0             # 1 BU = 1 m
scene.render.fps = 24

col = bpy.data.collections.new("Model")
scene.collection.children.link(col)
```

Link new objects to `col` yourself rather than relying on the active collection:

```python
def link(obj, collection=col):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    collection.objects.link(obj)
```

## 3. Primitives and a box helper

Primitive ops place the object at the 3D cursor by default. Pass `location=` and
set dimensions explicitly; do not rely on the default 2 m cube.

```python
def box(name, center, dims, col=col):
    """Axis-aligned box: center=(x,y,z) in metres, dims=(w,d,h)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    link(ob)
    return ob

def cyl(name, center, radius, depth, vertices=48, axis="Z"):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, location=center)
    ob = bpy.context.object
    ob.name = name
    if axis == "X":
        ob.rotation_euler = (0, 1.5707963, 0)
    elif axis == "Y":
        ob.rotation_euler = (1.5707963, 0, 0)
    link(ob)
    return ob
```

Other primitives: `primitive_uv_sphere_add(segments=48, ring_count=24, radius=)`,
`primitive_torus_add(major_radius=, minor_radius=)`,
`primitive_cone_add(vertices=, radius1=, radius2=, depth=)`.

**`primitive_capsule_add` is not available in 5.2** even though `hasattr`
reports it; calling it raises "could not be found". Build capsules as a
cylinder plus two end spheres, joined — fine for blockout, and organic finals
get joined and remeshed anyway:

```python
from mathutils import Vector

def capsule(name, a, b, radius, material=None, segs=32):
    a, b = Vector(a), Vector(b)
    d = b - a
    L = max(d.length, 1e-4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=L,
                                        location=(a + b) / 2)
    cyl = bpy.context.object
    cyl.rotation_mode = "QUATERNION"
    cyl.rotation_quaternion = d.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    ends = []
    for p in (a, b):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2,
                                             radius=radius, location=p)
        ends.append(bpy.context.object)

    # Adding a primitive deselects everything else: select the whole set only
    # after all three exist, or join() silently leaves the spheres behind.
    bpy.ops.object.select_all(action="DESELECT")
    for o in [cyl] + ends:
        o.select_set(True)
    bpy.context.view_layer.objects.active = cyl
    bpy.ops.object.join()

    ob = bpy.context.object
    ob.name = name
    if material:
        ob.data.materials.append(material)
    link(ob)
    return ob
```

Use 32–64 segments for round objects that will be seen close up, 12–16 for
background props. Faceting is a choice; unintended faceting is a bug.

## 4. Transforms and origins

```python
ob.location = (x, y, z)
ob.rotation_euler = (0, 0, radians(15))
ob.scale = (1, 1, 1)

# Bake rotation/scale so bevels, booleans and normals behave.
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
```

Set the origin to the base for props, between the feet for characters. With
transforms applied, this moves the object so its lowest point sits on z=0 and
puts the origin there too:

```python
def origin_to_base(ob):
    zmin = min((ob.matrix_world @ v.co).z for v in ob.data.vertices)
    ob.location.z -= zmin
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
```

## 5. Materials

Socket names in 5.x: `Base Color`, `Metallic`, `Roughness`, `IOR`,
`Specular IOR Level`, `Coat Weight`, `Transmission Weight`, `Emission Color`,
`Emission Strength`, `Alpha`.

```python
def material(name, color, roughness=0.5, metallic=0.0, ior=1.45,
             emission=None, emission_strength=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    b.inputs["IOR"].default_value = ior
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m

ob.data.materials.append(material("Shell", (0.88, 0.88, 0.86), 0.42))
```

Base colours are **linear**, not sRGB. A mid-grey you would pick in a colour
picker as `#808080` is about `0.216`, not `0.5`. If a colour looks washed out,
it is probably too bright.

Roughness variation is what makes surfaces look real. A cheap win:

```python
# Noise -> Bump on the Principled normal for micro-surface.
tex = m.node_tree.nodes.new("ShaderNodeTexNoise")
tex.inputs["Scale"].default_value = 120.0
tex.inputs["Detail"].default_value = 4.0
bump = m.node_tree.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.08
m.node_tree.links.new(tex.outputs["Fac"], bump.inputs["Height"])
m.node_tree.links.new(bump.outputs["Normal"], b.inputs["Normal"])
```

Per-face materials (painted details, screens, rubber feet):

```python
ob.data.materials.append(body)
ob.data.materials.append(screen)
for poly in ob.data.polygons:
    if poly.center.z > 0.8:      # local space, after transforms
        poly.material_index = 1
```

## 6. Bevel, subdivision, shading

Bevel first, then subdivision. Width must be smaller than half the smallest
dimension or the bevel self-intersects.

```python
def bevel(ob, width=0.004, segments=3, angle=30):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = radians(angle)
    m.harden_normals = True
    m.use_clamp_overlap = True
    return m

def subsurf(ob, levels=2, render=3):
    m = ob.modifiers.new("Subsurf", "SUBSURF")
    m.levels = levels
    m.render_levels = render
    return m
```

Keep a hard edge under subdivision with a crease:

```python
for e in ob.data.edges:
    e.crease = 0.85        # 0 soft, 1 hard
```

Smooth shading with an angle threshold so mechanical edges stay crisp:

```python
bpy.context.view_layer.objects.active = ob
bpy.ops.object.shade_smooth_by_angle(angle=radians(35))
```

Apply modifiers before export or when a later boolean depends on the result:

```python
bpy.context.view_layer.objects.active = ob
for m in list(ob.modifiers):
    bpy.ops.object.modifier_apply(modifier=m.name)
```

## 7. Booleans

Booleans want manifold, non-coincident solids. Offset the cutter by a hair so
faces do not sit exactly on faces.

```python
def boolean(target, cutter, op="DIFFERENCE"):
    m = target.modifiers.new("Bool", "BOOLEAN")
    m.operation = op
    m.solver = "EXACT"          # FLOAT is faster but sloppier; MANIFOLD needs clean input
    m.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target
```

After a boolean, clean the result:

```python
bpy.ops.object.select_all(action="DESELECT")
target.select_set(True)
bpy.context.view_layer.objects.active = target
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.0001)
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")
```

For holes and slots, a boolean with a slightly longer cutter (0.5 mm each side)
is more reliable than an exactly flush one.

### Verify the cut happened

A boolean can finish with the original geometry. For a difference, compare the
signed volume before and after the operation. Record the face count to help
diagnose the result.

```python
import bmesh

def signed_volume(ob):
    bm = bmesh.new()
    try:
        bm.from_mesh(ob.data)
        return bm.calc_volume(signed=True)
    finally:
        bm.free()

faces_before = len(target.data.polygons)
volume_before = signed_volume(target)
boolean(target, cutter, "DIFFERENCE")
volume_after = signed_volume(target)
tolerance = max(abs(volume_before) * 1e-6, 1e-15)
if volume_before - volume_after <= tolerance:
    faces_after = len(target.data.polygons)
    raise RuntimeError(
        f"Expected the cut to reduce volume ({volume_before:.9g} to "
        f"{volume_after:.9g} m³, {faces_before} to {faces_after} faces)"
    )
```

### When two booleans in a row fail

On degenerate or overlapping input, the solver can leave unchanged or invalid
geometry. For a part with a constant cross-section, draw a simple closed
profile and extrude it. Check the resulting mesh before adding fillets.

```python
def extruded(name, profile_yz, x0, x1, material=None):
    """profile_yz is [(y, z), ...]; extruded along X. Winding is fixed for you."""
    n = len(profile_yz)
    verts = [(x0, y, z) for y, z in profile_yz] + [(x1, y, z) for y, z in profile_yz]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh_from_verts_faces(name, verts, faces, material)
```

The mesh helper in section 11 recalculates the winding. Validate each solid
after extrusion and after the final modifiers.

## 8. Mirror and array

```python
m = ob.modifiers.new("Mirror", "MIRROR")
m.use_axis = (True, False, False)
m.use_clip = True

a = ob.modifiers.new("Array", "ARRAY")
a.count = 5
a.use_relative_offset = False
a.use_constant_offset = True
a.constant_offset_displace = (0.12, 0, 0)
```

Mirror uses the object origin as the mirror plane. If a mirrored arm lands in
the wrong place, the origin is wrong — fix the origin, not the offset.

## 9. Joining and separating

Keep parts separate while modelling. Join at the end, if at all:

```python
bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
```

Do not join before the form is right: you lose the ability to move or re-shade
one part independently.

## 10. Curves, text, cables

```python
curve = bpy.data.curves.new("Cable", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.006
curve.bevel_resolution = 4
spline = curve.splines.new("BEZIER")
spline.bezier_points.add(len(points) - 1)
for bp, co in zip(spline.bezier_points, points):
    bp.co = co
    bp.handle_left_type = bp.handle_right_type = "AUTO"
ob = bpy.data.objects.new("Cable", curve)
col.objects.link(ob)
```

Text is a curve; convert to mesh only if you need to boolean or export:

```python
bpy.ops.object.text_add(location=(0, 0, 1))
t = bpy.context.object
t.data.body = "MADE IN 3D"
t.data.extrude = 0.002
t.data.align_x = "CENTER"
```

Fonts: `t.data.font = bpy.data.fonts.load("/System/Library/Fonts/Helvetica.ttc")`.

## 11. bmesh for direct geometry

Use `bmesh` for anything repetitive or precise; it is faster and does not depend
on operator context.

```python
import bmesh

def mesh_from_verts_faces(name, verts, faces, material=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    # Recalculate the winding of the faces supplied to from_pydata.
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    volume = bm.calc_volume(signed=True)
    bm.to_mesh(me)
    bm.free()
    me.update()
    if volume <= 0:
        print("WARNING %s: signed volume %.6f m3, the vertex list does not bound a solid"
              % (name, volume))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if material is not None:
        me.materials.append(material)
    return ob

# Extrude and inset an existing mesh
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.inset_individual(bm, faces=bm.faces, thickness=0.01)
bmesh.ops.extrude_face_region(bm, geom=bm.faces)
bm.to_mesh(ob.data)
bm.free()
```

Profile-lathe (vase, lampshade, bowl) — build a profile polyline and spin it:

```python
def mesh_from_profile(name, profile):
    """profile is [(radius, z), ...] from bottom to top."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(r, 0.0, z) for r, z in profile],
                   [(i, i + 1) for i in range(len(profile) - 1)], [])
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob

shade = mesh_from_profile("Shade", [(0.06, 0.0), (0.09, 0.02), (0.15, 0.18), (0.15, 0.19)])
s = shade.modifiers.new("Screw", "SCREW")
s.axis = "Z"
s.angle = 6.283185
s.steps = 64
s.use_merge_vertices = True
```

## 12. Measure, validate, print-check

```python
def dims(ob):
    return tuple(round(v, 4) for v in ob.dimensions)

def triangle_count():
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        me = ob.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        ob.evaluated_get(dg).to_mesh_clear()
    return tris
```

Watertight check (for STL/print):

```python
import bmesh

def manifold_report(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    boundary = [e for e in bm.edges if len(e.link_faces) == 1]
    nonmanifold = [e for e in bm.edges if len(e.link_faces) > 2]
    loose = [v for v in bm.verts if not v.link_faces]
    print(ob.name, "boundary:", len(boundary),
          "nonmanifold:", len(nonmanifold), "loose:", len(loose))
    bm.free()
```

For delivery, run the STL preflight in scripts/export.py. Its report covers the
geometry after Blender evaluates the export modifiers and transforms. Compare
the measured volume, solid-PLA estimate and bounding-box fill with the brief.
A high fill ratio can help identify a cut that left the original volume.

Print rules of thumb: walls ≥ 1.2 mm (2 mm safer), no detail under 0.4 mm,
overhangs beyond 45° need supports, and each part must be a separate solid with
a flat mating face. Check wall thickness and fit in the slicer.

## 13. Export

Prefer `scripts/export.py`, which handles scale and reports stats. Direct calls:

```python
bpy.ops.export_scene.gltf(
    filepath="/abs/out/model.glb", export_format="GLB",
    use_selection=True, export_apply=True, export_yup=True,
    export_materials="EXPORT", export_animations=True)

bpy.ops.wm.stl_export(
    filepath="/abs/out/model.stl",
    export_selected_objects=True, apply_modifiers=True,
    global_scale=1000.0,        # metres -> millimetres
    ascii_format=False)
```

GLB wants metres and Y-up; the exporter converts Z-up automatically. STL has no
units — a slicer reads 250 as 250 mm, so scale a metre-based scene by 1000.

## 14. Context errors and their fixes

| Error | Cause | Fix |
| --- | --- | --- |
| `AttributeError: 'NoneType' object has no attribute 'data'` | `bpy.context.object` is None | Set `view_layer.objects.active` and `select_set(True)` first |
| `RuntimeError: Operator bpy.ops.object.mode_set.poll() failed` | No active object, or wrong mode | Ensure an active object in the right mode |
| `Cannot apply modifier` | Modifier disabled/invalid | Apply in object mode, check width/geometry |
| Bevel is huge on one axis | Non-uniform scale not applied | `transform_apply(scale=True)` |
| Boolean produces garbage | Non-manifold input or coplanar faces | Clean mesh, offset cutter by 0.5 mm, use `EXACT` |
| Boolean leaves the original geometry | Solver kept the input geometry | Compare the expected volume change and inspect the resulting shape |
| Printed part exceeds the expected mass | Check scale and failed cuts | Compare the measured volume and bounding-box fill with the brief |
| Surface appearance changes on export | Missing material assignment or linked material factors | Inspect the material warnings and the final GLB |
| Object invisible in render | Hidden, in excluded collection, or no camera | Check `hide_render`, `scene.camera` |
| Lighting looks wrong at any scale | Scene not in metres | Set unit scale and real dimensions |
| `KeyError: 'Principled BSDF'` | Material not using nodes, or locale rename | `use_nodes = True`, fetch by `node.type == 'BSDF_PRINCIPLED'` |

Prefer the data API over operators when you hit context trouble:

```python
me = bpy.data.meshes.new(name)
ob = bpy.data.objects.new(name, me)
col.objects.link(ob)
```

Operators need a valid context; data API does not.

## 15. Import existing meshes and SVG

Use the native import operators; they work headless in Blender 5.x. Drop the imported object into the scene, then measure it (section 12) before modelling around it.

```python
# STL: numbers are read as Blender units. A file exported with --mm is in
# millimetres, so scale by 0.001 to get metres back.
bpy.ops.wm.stl_import(filepath="ref.stl", global_scale=0.001)

# OBJ: declare the axes so a Y-up export lands upright in Blender's Z-up world.
bpy.ops.wm.obj_import(filepath="ref.obj", forward_axis="Y", up_axis="Z")

# SVG: path units land in millimetres (100 user units = 0.1 m). Convert the
# imported curve to a mesh before extruding or beveling it.
before = set(bpy.context.scene.objects)
bpy.ops.import_curve.svg(filepath="panel.svg")
for ob in [o for o in bpy.context.scene.objects if o not in before and o.type == "CURVE"]:
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
```

An SVG fill arrives as an open planar mesh. After converting it to MESH, clean it (merge by distance, delete loose) and check the reported bounding box once it is solidified: a couple of stray vertices can double the height. Curves and text are evaluated as meshes by the render, section and export scripts, but a beveled Text can evaluate with open edges: convert FONT/CURVE objects to MESH and check them before an STL delivery.

STEP and DXF have no built-in importer: ask for an STL or OBJ export instead.

## 16. Chrome text and reflective metal

Chrome is a constant Principled setup — `Base Color` near white, `Metallic 1.0`, `Roughness 0.03–0.08` — plus **something to reflect**. Without an environment, metal renders black. Headless, the reliable trick is emissive softbox panels (large planes with an Emission material, strength 3–5) placed in front of and beside the letters, outside the camera frame; they show up as crisp highlights in the chrome and in any glossy floor. For the web, ship a GLB with constant factors and let the viewer's environment map finish the job.

```python
chrome = material("Chrome", (0.92, 0.94, 0.97), roughness=0.035, metallic=1.0)
# FONT -> MESH, stand it up on its base, smooth shading by angle, then add softboxes
txt = bpy.data.objects["Title"]
bpy.context.view_layer.objects.active = txt
bpy.ops.object.convert(target="MESH")
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35.0))
```

A beveled text converts to an open mesh: fine for `.glb`, `.blend` and renders, but the STL preflight will reject it until it is remeshed or exported only as GLB. See `tests/projects/16_chrome_text` for the full panel layout.

## 17. Inflatable cushions and soft vinyl forms

An inflatable cushion is a closed solid: a top dome and bottom dome that meet at a pinched perimeter at z=0. Parameterise the plan on a grid (u, v in -1..1) and derive the bulge from both axes: `z = h/2 * ((1 - |u|^p) * (1 - |v|^p)) ** e`, with `p ≈ 2.4` and `e ≈ 0.6` for a flat pillow, or `p ≈ 4` and `e ≈ 0.45` for a full furniture cushion. The edges collapse to zero thickness, giving welded-seam corners; a separate rectangular seam flange loop (`w × sw` section, closed around the perimeter at mid-plane) reads as the welded band. Glossy PVC is roughness 0.18–0.28 with a clearcoat.

**Check the winding after `recalc_face_normals`.** On closed pinched shapes the recalc can consistently orient the whole mesh inward, and the STL preflight then reports `non-positive signed volume`. Guard every custom closed mesh:

```python
bm = bmesh.new()
bm.from_mesh(ob.data)
if bm.calc_volume(signed=True) < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    ob.data.update()
bm.free()
```

**Make the cushions touch.** The rim of a pillow is far thinner than its centre, so two cushions placed by their nominal heights leave a gap and the part floats. Press neighbours into each other by a few millimetres. The automatic contact check reports a gap; `--overlap Seat,Backrest` measures the opposite mistake, where more than about 5% of the smaller cushion means a fused part. Confirm in the right and back views.

For a true cloth-pressure simulation (wrinkles, real inflation), add a Cloth modifier with `use_pressure = True` and sew/pin the perimeter vertex group, bake headless (`bpy.ops.ptcache.bake_all(bake=True)`), then apply the evaluated mesh. It is slower and topology-dependent; use the parametric pillow for GLB/STL deliverables. See `tests/projects/17_inflatable`.

## 18. Helical sweeps and springs

Sweep a circular cross-section along a sampled helix with parallel-transport frames: at each sample, carry the frame normal by the rotation between consecutive tangents, then rebuild the binormal with a cross product. Cap both ends; the result is a single closed solid that passes the STL preflight as one piece and cuts into clean wire circles in `--section`. The centreline starts at `wire_radius + pad_height` so the first coil rests on the pad or bed.

```python
centers = [(radius * math.cos(a), radius * math.sin(a), pad_h + wire + t * turns * pitch)
           for i in range(steps + 1)
           for t in [i / steps] for a in [2 * math.pi * turns * t]]
```

Theory check: `L = turns * sqrt((2 * pi * R)^2 + pitch^2)` and `V = L * pi * wire^2`; compare with the reported volume, and keep the signed-volume guard from section 17. See `tests/projects/19_helical_spring`.
