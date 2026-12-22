"""Small shared helper library for the Regard stress-test projects."""
import math

import bmesh
import bpy
from mathutils import Vector

COL = None


def mm(value):
    return value / 1000.0


def reset():
    global COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.unit_settings.system = "METRIC"
    scn.unit_settings.scale_length = 1.0
    COL = bpy.data.collections.new("Model")
    scn.collection.children.link(COL)


def link(ob):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    COL.objects.link(ob)
    return ob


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


def finish(ob, mat=None, bevel_width=0.0, smooth_angle=35.0, segments=3):
    if mat is not None:
        ob.data.materials.append(mat)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    if bevel_width > 0:
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width = bevel_width
        m.segments = segments
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(30)
        m.harden_normals = True
        m.use_clamp_overlap = True
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_angle))
    return link(ob)


def box(name, center, dims, mat=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, mat, bevel)


def cylinder(name, center, radius, depth, axis="Z", verts=48, mat=None, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=center)
    ob = bpy.context.object
    ob.name = name
    if axis == "X":
        ob.rotation_euler = (0, math.radians(90), 0)
    elif axis == "Y":
        ob.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return finish(ob, mat, bevel)


def sphere(name, center, radius, mat=None, squash=(1, 1, 1), segs=32, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=center)
    ob = bpy.context.object
    ob.name = name
    ob.scale = squash
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob, mat)


def object_from_bmesh(name, bm, mat=None, bevel_width=0.0, smooth_angle=35.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return finish(ob, mat, bevel_width, smooth_angle)


def lathe(name, profile, mat=None, segs=64):
    """Revolve a closed (r, z) profile around Z. r == 0 points become poles."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-9:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / segs),
                                        r * math.sin(2 * math.pi * k / segs), z))
                          for k in range(segs)])
    n = len(rings)
    for i in range(n):
        a = rings[i]
        b = rings[(i + 1) % n]
        if len(a) == 1 and len(b) == 1:
            continue
        for k in range(segs):
            k2 = (k + 1) % segs
            if len(a) == 1:
                bm.faces.new((a[0], b[k2], b[k]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[k2], b[0]))
            else:
                bm.faces.new((a[k], a[k2], b[k2], b[k]))
    return object_from_bmesh(name, bm, mat)


def prism_y(name, pts_xz, y0, y1, mat=None):
    """Extrude a closed XZ polygon along Y."""
    bm = bmesh.new()
    front = [bm.verts.new((x, y0, z)) for x, z in pts_xz]
    back = [bm.verts.new((x, y1, z)) for x, z in pts_xz]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    return object_from_bmesh(name, bm, mat)


def report(parts):
    lo = Vector((math.inf, math.inf, math.inf))
    hi = Vector((-math.inf, -math.inf, -math.inf))
    tris = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in parts:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if me is None:
            continue
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            for a in range(3):
                lo[a] = min(lo[a], w[a])
                hi[a] = max(hi[a], w[a])
        ev.to_mesh_clear()
    if not math.isfinite(lo.x):
        raise ValueError("No mesh vertices to report.")
    size = hi - lo
    print("[build] size mm: %.2f x %.2f x %.2f" % (size.x * 1000, size.y * 1000, size.z * 1000))
    print("[build] base z: %.4f  tris: %d  parts: %d" % (lo.z, tris, len(parts)))
    return lo, hi


def rounded_rect_2d(w, d, radius, segs=8, radii=None):
    if radii is None:
        radii = [radius] * 4
    order = [((w / 2, d / 2), 0, 90), ((-w / 2, d / 2), 90, 180),
             ((-w / 2, -d / 2), 180, 270), ((w / 2, -d / 2), 270, 360)]
    pts = []
    for (corner, a0, a1), r in zip(order, radii):
        if r <= 0:
            pts.append(corner)
            continue
        sx = 1.0 if corner[0] > 0 else -1.0
        sy = 1.0 if corner[1] > 0 else -1.0
        cx, cy = corner[0] - sx * r, corner[1] - sy * r
        for k in range(segs + 1):
            a = math.radians(a0 + (a1 - a0) * k / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def add_rounded_prism(bm, cx, cy, z0, w, d, h, radius, segs=8, radii=None, matrix=None):
    pts = rounded_rect_2d(w, d, radius, segs, radii)
    def put(x, y, z):
        p = Vector((cx + x, cy + y, z))
        if matrix is not None:
            p = matrix @ p
        return bm.verts.new(p)
    bottom = [put(x, y, z0) for x, y in pts]
    top = [put(x, y, z0 + h) for x, y in pts]
    bm.faces.new(list(reversed(bottom)))
    bm.faces.new(top)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))


def add_box_matrix(bm, matrix, dims):
    geom = bmesh.ops.create_cube(bm, size=1.0)
    for v in geom["verts"]:
        v.co.x = v.co.x * dims[0]
        v.co.y = v.co.y * dims[1]
        v.co.z = v.co.z * dims[2]
        v.co = matrix @ v.co


def add_cylinder_between(bm, p0, p1, r0, r1=None, segs=24, caps=True):
    from mathutils import Matrix, Vector as V
    p0, p1 = V(p0), V(p1)
    d = p1 - p0
    quat = d.to_track_quat("Z", "Y")
    mat = Matrix.Translation((p0 + p1) / 2.0) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=segs,
                          radius1=r0, radius2=r0 if r1 is None else r1, depth=d.length, matrix=mat)
