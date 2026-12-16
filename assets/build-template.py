"""Build script template — copy, rename, replace build().

Everything that a later change might touch goes in PARAMS. Rerunning this file
must reproduce the model from an empty scene, so never depend on a .blend.

    <skill-dir>/scripts/shoot.sh --build build.py --out renders --studio --ground
    /Applications/Blender.app/Contents/MacOS/Blender -b -P <skill-dir>/scripts/export.py \
        -- --build build.py --out out/model --formats glb,blend
"""

import math

import bpy
from mathutils import Vector

# ---------------------------------------------------------------- parameters
PARAMS = {
    "width": 0.50,       # m
    "depth": 0.50,       # m
    "height": 0.45,      # m
    "bevel": 0.006,      # m
    "shell": (0.72, 0.72, 0.68),   # linear RGB
    "accent": (0.02, 0.28, 0.55),
}
COL = None


# ---------------------------------------------------------------- scene setup
def reset():
    global COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.unit_settings.system = "METRIC"
    scn.unit_settings.scale_length = 1.0
    COL = bpy.data.collections.new("Model")
    scn.collection.children.link(COL)


def link(ob):
    for c in ob.users_collection:
        c.objects.unlink(ob)
    COL.objects.link(ob)
    return ob


# ---------------------------------------------------------------- materials
def material(name, color, roughness=0.5, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ---------------------------------------------------------------- geometry
def finish(ob, material=None, bevel_width=0.0, smooth_angle=35):
    if material:
        ob.data.materials.append(material)
    if bevel_width > 0:
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width = bevel_width
        m.segments = 3
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(30)
        m.harden_normals = True
        m.use_clamp_overlap = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_angle))
    link(ob)
    return ob


def box(name, center, dims, material=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, material, bevel)


def cylinder(name, center, radius, depth, axis="Z", verts=48, material=None, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=depth, location=center)
    ob = bpy.context.object
    ob.name = name
    if axis == "X":
        ob.rotation_euler = (0, math.radians(90), 0)
    elif axis == "Y":
        ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return finish(ob, material, bevel)


def sphere(name, center, radius, material=None, squash=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24,
                                         radius=radius, location=center)
    ob = bpy.context.object
    ob.name = name
    ob.scale = squash
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, material)


def capsule(name, a, b, radius, material=None, verts=32):
    """Cylinder with sphere ends. Fine for blockout; organic finals get remeshed."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=max(d.length, 1e-4), location=(a + b) / 2)
    cyl = bpy.context.object
    cyl.rotation_mode = "QUATERNION"
    cyl.rotation_quaternion = d.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    ends = []
    for p in (a, b):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=verts, ring_count=verts // 2,
                                             radius=radius, location=p)
        ends.append(bpy.context.object)

    # Adding a primitive deselects everything else, so select the full set only
    # after all three exist. Selecting as you go leaves stray spheres behind.
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [cyl] + ends:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = cyl
    bpy.ops.object.join()

    ob = bpy.context.object
    ob.name = name
    return finish(ob, material)


# ---------------------------------------------------------------- build
def build():
    shell = material("Shell", PARAMS["shell"], roughness=0.42)
    accent = material("Accent", PARAMS["accent"], roughness=0.3)

    w, d, h = PARAMS["width"], PARAMS["depth"], PARAMS["height"]
    # PLACEHOLDER: replace with the real part composition.
    body = box("Body", (0, 0, h / 2), (w, d, h), shell, PARAMS["bevel"])
    box("Detail", (0, -d / 2, h * 0.62), (w * 0.4, 0.02, h * 0.18), accent, 0.003)
    return [body]


def report(parts):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for ob in parts:
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
    size = hi - lo
    print("[build] size m: %.3f x %.3f x %.3f" % (size.x, size.y, size.z))
    print("[build] base z: %.4f (should be 0.0000)" % lo.z)
    return lo, hi


if __name__ == "__main__":
    reset()
    parts = build()
    report(parts)
