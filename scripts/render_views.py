"""Render fixed camera views of the current Blender scene.

Run inside Blender in background mode:

    blender -b model.blend -P render_views.py -- --out renders
    blender -b -P render_views.py -- --build build.py --out renders --studio

The point of this script is the feedback loop: an agent cannot judge a model
from its coordinates, only from a picture. Every view is rendered from a known
angle at a known distance so successive iterations are comparable.

Everything after `--` is parsed here. Writes <out>/manifest.json.
"""

import argparse
import json
import math
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector

# An object name outside the console's code page must not stop the run (Windows).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contact import contact_report, contact_summary, contact_warnings  # noqa: E402

VIEWS = {
    # name: (azimuth degrees, elevation degrees). Azimuth 0 = camera on -Y (Blender front).
    "front": (0, 0),
    "right": (90, 0),
    "back": (180, 0),
    "left": (-90, 0),
    "three_quarter": (-35, 18),
    "hero": (-40, 12),
    "top": (0, 89.5),
    "bottom": (0, -89.5),
}


def log(*a):
    print("[shoot]", *a, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Render turnaround views of a Blender scene.")
    p.add_argument("--out", default="renders", help="output directory")
    p.add_argument("--build", default=None, help="Python file to execute before rendering")
    p.add_argument("--fresh", action="store_true",
                   help="start from an empty scene (regard.py sets this when no .blend is given)")
    p.add_argument("--views", default="front,three_quarter,right,back,top",
                   help="comma separated: " + ",".join(VIEWS))
    p.add_argument("--res", type=int, default=720, help="long edge in pixels")
    p.add_argument("--aspect", default="1:1", help="width:height, e.g. 1:1 or 4:5")
    p.add_argument("--samples", type=int, default=48, help="EEVEE render samples")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--studio", action="store_true", help="add a 3-point light rig and neutral world")
    p.add_argument("--ground", action="store_true", help="add a floor plane under the subject")
    p.add_argument("--bg", default="dark", choices=["dark", "light", "transparent"])
    p.add_argument("--frame", default=None, help="object name to frame; default: every visible mesh")
    p.add_argument("--ortho", action="store_true", help="orthographic views (technical / blockout)")
    p.add_argument("--margin", type=float, default=1.18)
    p.add_argument("--lens", type=float, default=55.0)
    p.add_argument("--name", default=None, help="label used in filenames")
    p.add_argument("--orbit", type=int, default=0,
                   help="render N frames around the subject instead of still views (turntable)")
    p.add_argument("--orbit-elevation", type=float, default=10.0)
    p.add_argument("--no-sheet", action="store_true", help="skip contact sheet (regard.py stitches it)")
    p.add_argument("--section", default=None, metavar="AXIS:OFFSET[:+|-]",
                   help="slice the model with a plane, e.g. Y:0 or X:120mm. '+' keeps the "
                        "positive side (default), '-' the negative side. Metres, or add mm")
    p.add_argument("--camera", default=None, metavar="X,Y,Z,TX,TY,TZ",
                   help="extra photo-matching view: camera position then look-at target in metres "
                        "(write --camera=-1,0,1,... when the first value is negative); renders as "
                        "camera.png with --lens/--aspect/--res (--views '' renders it alone)")
    return p.parse_args(argv)


def parse_camera(spec):
    parts = [p.strip() for p in spec.split(",")]
    if len(parts) != 6:
        raise SystemExit("--camera wants X,Y,Z,TX,TY,TZ in metres, got: %s" % spec)
    try:
        vals = [float(p) for p in parts]
    except ValueError:
        raise SystemExit("--camera values must be numbers: %s" % spec)
    pos = Vector(vals[:3])
    target = Vector(vals[3:])
    if (target - pos).length < 1e-6:
        raise SystemExit("--camera target equals camera position.")
    return pos, target


def parse_section(spec):
    parts = spec.split(":")
    if len(parts) not in (2, 3):
        raise SystemExit("--section wants AXIS:OFFSET[:+|-], got: %s" % spec)
    axis = parts[0].strip().upper()
    if axis not in ("X", "Y", "Z"):
        raise SystemExit("--section axis must be X, Y or Z, got: %s" % parts[0])
    value = parts[1].strip().lower()
    scale = 1.0
    if value.endswith("mm"):
        value, scale = value[:-2], 0.001
    try:
        offset = float(value) * scale
    except ValueError:
        raise SystemExit("--section offset is not a number: %s" % parts[1])
    keep = "+"
    if len(parts) == 3:
        keep = parts[2].strip()
        if keep not in ("+", "-"):
            raise SystemExit("--section side must be + or -, got: %s" % parts[2])
    return "XYZ".index(axis), offset, keep


def section_material():
    mat = bpy.data.materials.get("RegardSection")
    if mat is None:
        mat = bpy.data.materials.new("RegardSection")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.82, 0.30, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def default_slot_material():
    pad = bpy.data.materials.get("RegardSlot")
    if pad is None:
        pad = bpy.data.materials.new("RegardSlot")
        pad.use_nodes = True
        pad.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.6, 0.6, 0.6, 1.0)
    return pad


def mesh_instances():
    """Yield (name, evaluated_obj, matrix_world, original) for every visible mesh instance.

    The depsgraph view covers direct meshes, curves/text and collection or
    geometry-nodes instances in one pass. Consumers must use the yielded object
    immediately (call to_mesh, read, to_mesh_clear) before moving on.
    """
    dg = bpy.context.evaluated_depsgraph_get()
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH" or not inst.show_self:
            continue
        orig = ob.original
        if orig is None or orig.hide_render:
            continue
        yield ob.name, ob, inst.matrix_world.copy(), orig


def instance_names():
    return [(name, orig.name) for name, _ev, _matrix, orig in mesh_instances()]


def copy_to_object(name, bm, mats, max_index, cap_mat=None, cap_faces=None):
    me = bpy.data.meshes.new(name)
    slots = list(mats)
    if cap_mat is not None:
        need = max(max_index + 1, len(slots))
        while len(slots) < need:
            slots.append(default_slot_material())
        cap_index = len(slots)
        slots.append(cap_mat)
        for f in cap_faces or []:
            if f.is_valid:
                f.material_index = cap_index
    for m in slots:
        me.materials.append(m)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def section_objects(axis, offset, keep):
    """Cut evaluated copies at the plane; originals stay untouched in the file.

    Handles multi-shell objects, instanced geometry, geometry-nodes instances and
    curves/text alike: every visible mesh instance is classified first, cut/copy
    snapshots are taken while the depsgraph is still untouched, then copies and
    visibility edits are applied and cut caps are painted.
    """
    normal = Vector((0.0, 0.0, 0.0))
    normal[axis] = 1.0
    plane_co = normal * offset
    eps = 1e-5
    cap_mat = section_material()

    entries = []
    groups = {}
    for name, ev, matrix, orig in mesh_instances():
        mesh = ev.to_mesh()
        if mesh is None or not mesh.vertices:
            if mesh is not None:
                ev.to_mesh_clear()
            continue
        vals = [(matrix @ v.co)[axis] for v in mesh.vertices]
        ev.to_mesh_clear()
        lo_v, hi_v = min(vals), max(vals)
        if (keep == "+" and hi_v <= offset + eps) or (keep == "-" and lo_v >= offset - eps):
            state = "removed"
        elif (keep == "+" and lo_v >= offset - eps) or (keep == "-" and hi_v <= offset + eps):
            state = "kept"
        else:
            state = "cut"
        entries.append({"name": name, "orig": orig, "state": state, "snap": None})
        groups.setdefault(id(orig), []).append(state)
    for entry in entries:
        entry["hide_group"] = any(s in ("cut", "removed") for s in groups[id(entry["orig"])])

    # snapshot the meshes that will be copied while the depsgraph is untouched
    idx = 0
    for name, ev, matrix, orig in mesh_instances():
        mesh = ev.to_mesh()
        if mesh is None or not mesh.vertices:
            if mesh is not None:
                ev.to_mesh_clear()
            continue
        entry = entries[idx]
        idx += 1
        state = entry["state"]
        if state == "removed" or (state == "kept" and not entry["hide_group"]):
            ev.to_mesh_clear()
            continue
        mats = list(mesh.materials)
        max_index = max((p.material_index for p in mesh.polygons), default=-1)
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bm.transform(matrix)
            if matrix.to_3x3().determinant() < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        except Exception as exc:
            log("section: %s could not be read (%s)" % (name, exc))
            bm.free()
            bm = None
        finally:
            ev.to_mesh_clear()
        entry["snap"] = (bm, mats, max_index) if bm is not None else None

    cut = removed = untouched = 0
    hidden = set()
    for entry in entries:
        item_name, orig, state, hide_group = entry["name"], entry["orig"], entry["state"], entry["hide_group"]
        if state == "removed":
            if hide_group and id(orig) not in hidden:
                orig.hide_render = True
                hidden.add(id(orig))
            removed += 1
            continue
        if state == "kept" and not hide_group:
            untouched += 1
            continue
        snap = entry["snap"]
        if snap is None or snap[0] is None:
            untouched += 1
            continue
        if hide_group and id(orig) not in hidden:
            orig.hide_render = True
            hidden.add(id(orig))
        bm, mats, max_index = snap
        if state == "kept":
            copy_to_object(item_name + " [copy]", bm, mats, max_index)
            untouched += 1
            continue
        try:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                   plane_co=plane_co, plane_no=normal,
                                   clear_inner=(keep == "+"), clear_outer=(keep == "-"))
            on_plane = lambda v: abs((v.co - plane_co).dot(normal)) < eps
            boundary = [e for e in bm.edges if e.is_boundary
                        and on_plane(e.verts[0]) and on_plane(e.verts[1])]
            cap_faces = []
            if boundary:
                filled = bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
                cap_faces = list(filled.get("faces", []))
                if not cap_faces:
                    try:
                        filled = bmesh.ops.triangle_fill(bm, edges=boundary, use_beauty=True)
                        cap_faces = list(filled.get("faces", []))
                    except Exception:
                        pass
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            copy_to_object(item_name + " [section]", bm, mats, max_index, cap_mat, cap_faces)
            cut += 1
        except Exception as exc:
            log("section: %s could not be cut (%s); left uncut" % (item_name, exc))
            try:
                copy_to_object(item_name + " [copy]", bm, mats, max_index)
            except Exception:
                pass
            untouched += 1
    log("section: keep %s %s %.4f m (%d cut, %d removed, %d untouched)"
        % ("XYZ"[axis].lower(), ">=" if keep == "+" else "<=", offset, cut, removed, untouched))
    if cut == 0 and removed == 0 and untouched == len(entries):
        log("WARNING: the section plane misses every object; nothing was cut.")
    elif entries and removed == len(entries) and cut == 0:
        raise SystemExit("--section removes every object: check the offset and side.")
    return cut, removed, untouched


def run_build(path):
    path = os.path.abspath(path)
    log("build:", path)
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()
    env = {"__name__": "__main__", "__file__": path}
    exec(compile(code, path, "exec"), env)


def world_bbox(frame=None):
    """World-space bounds of evaluated meshes (modifiers, instances included)."""
    lo = Vector((math.inf, math.inf, math.inf))
    hi = Vector((-math.inf, -math.inf, -math.inf))
    found = False
    for name, ev, matrix, orig in mesh_instances():
        if frame is not None and name != frame and orig.name != frame:
            continue
        mesh = ev.to_mesh()
        if mesh is None:
            continue
        for v in mesh.vertices:
            w = matrix @ v.co
            lo.x, lo.y, lo.z = min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)
            hi.x, hi.y, hi.z = max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)
            found = True
        ev.to_mesh_clear()
    if not found:
        raise RuntimeError("No mesh geometry found to frame.")
    return lo, hi


def ensure_world(bg):
    scn = bpy.context.scene
    if scn.world is None:
        scn.world = bpy.data.worlds.new("World")
    world = scn.world
    world.use_nodes = True
    tree = world.node_tree
    bg_node = tree.nodes.get("Background")
    if bg_node is None:
        bg_node = tree.nodes.new("ShaderNodeBackground")
        out = tree.nodes.get("World Output") or tree.nodes.new("ShaderNodeOutputWorld")
        tree.links.new(bg_node.outputs["Background"], out.inputs["Surface"])
    color = (0.045, 0.048, 0.055, 1.0) if bg == "dark" else (0.78, 0.78, 0.78, 1.0)
    bg_node.inputs["Color"].default_value = color
    bg_node.inputs["Strength"].default_value = 0.45 if bg == "dark" else 0.9
    return bg_node


def add_area(name, loc, target, energy, size, color):
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    direction = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return ob


def add_studio_rig(center, radius):
    c = Vector(center)
    r = max(radius, 0.15)
    # Key: big, soft, slightly warm, high and to the side so planes separate.
    add_area("Key", c + Vector((-2.1, -1.2, 1.9)) * r, c, 170 * r * r, 2.2 * r, (1.0, 0.96, 0.9))
    # Fill: cool, opposite side, weaker, keeps shadow detail readable.
    add_area("Fill", c + Vector((2.2, -1.0, 0.5)) * r, c, 55 * r * r, 2.6 * r, (0.85, 0.9, 1.0))
    # Rim: behind and high, separates the silhouette from the background.
    add_area("Rim", c + Vector((0.8, 2.2, 1.7)) * r, c, 130 * r * r, 1.4 * r, (1.0, 0.98, 0.95))
    log("studio rig added")


def add_ground(z, radius):
    size = max(radius * 80, 40.0)
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    plane = bpy.context.object
    plane.name = "StudioGround"
    mat = bpy.data.materials.new("StudioGround")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.22, 0.22, 0.23, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    plane.data.materials.append(mat)
    log("ground added at z=%.4f" % z)
    return plane


def setup_render(args, transparent):
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE" if args.engine == "EEVEE" else "CYCLES"
    scn.render.resolution_percentage = 100
    w, h = [int(x) for x in args.aspect.split(":")]
    long_edge = args.res
    if w >= h:
        scn.render.resolution_x, scn.render.resolution_y = long_edge, max(1, round(long_edge * h / w))
    else:
        scn.render.resolution_x, scn.render.resolution_y = max(1, round(long_edge * w / h)), long_edge
    scn.render.image_settings.file_format = "PNG"
    scn.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scn.render.film_transparent = transparent
    if args.engine == "EEVEE":
        try:
            scn.eevee.taa_render_samples = args.samples
        except Exception:
            pass
        for attr, val in (("use_raytracing", True), ("use_shadows", True)):
            try:
                setattr(scn.eevee, attr, val)
            except Exception:
                pass
    else:
        scn.cycles.samples = args.samples
        scn.cycles.use_denoising = True
    try:
        scn.view_settings.view_transform = "AgX"
        scn.view_settings.look = "Medium High Contrast"
    except Exception:
        pass
    scn.view_settings.exposure = 0.0


def make_camera(center, radius, args):
    cam_data = bpy.data.cameras.new("ShotCam")
    cam_data.lens = args.lens
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "AUTO"
    cam_data.clip_start = max(radius / 1000.0, 0.001)
    cam_data.clip_end = radius * 200 + 100
    cam = bpy.data.objects.new("ShotCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    if args.ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = radius * 2.0 * args.margin
    else:
        fov = 2.0 * math.atan(cam_data.sensor_width / (2.0 * cam_data.lens))
        # radius is half the bbox diagonal-ish; fit the larger of width/height.
        dist = (radius / math.tan(fov / 2.0)) * args.margin
        cam_data["distance"] = dist
    return cam


def place_camera(cam, center, radius, azimuth_deg, elevation_deg, args):
    if cam.data.type == "ORTHO":
        dist = radius * 4.0 + 1.0
    else:
        dist = cam.data.get("distance", radius * 4.0)
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    # Azimuth 0 sits on -Y; positive azimuth swings toward +X.
    x = math.sin(az) * math.cos(el) * dist
    y = -math.cos(az) * math.cos(el) * dist
    z = math.sin(el) * dist
    cam.location = Vector(center) + Vector((x, y, z))
    direction = (Vector(center) - cam.location).normalized()
    # 'Y' up is well defined for every direction: front views land upright and
    # top views put world +Y up the image.
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def scene_stats(frame=None):
    tris = 0
    for name, ev, matrix, orig in mesh_instances():
        if frame is not None and name != frame and orig.name != frame:
            continue
        me = ev.to_mesh()
        if me is None:
            continue
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        ev.to_mesh_clear()
    return tris


def material_report(frame=None):
    """Count faces without an assigned material in the evaluated mesh."""
    missing = []
    for name, ev, matrix, orig in mesh_instances():
        if frame is not None and name != frame and orig.name != frame:
            continue
        me = ev.to_mesh()
        if me is None:
            continue
        slots = len(me.materials)
        bare = sum(1 for p in me.polygons
                   if slots == 0 or p.material_index >= slots
                   or me.materials[p.material_index] is None)
        if bare:
            missing.append((name, bare, len(me.polygons)))
        ev.to_mesh_clear()
    return missing


def main():
    args = parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    tag = args.name or ""

    if args.fresh:
        bpy.ops.wm.read_factory_settings(use_empty=True)

    if args.build:
        try:
            run_build(args.build)
        except Exception:
            traceback.print_exc()
            raise SystemExit("build script failed")

    bpy.context.view_layer.update()
    names = instance_names()
    if not names:
        raise SystemExit("No visible mesh objects in scene.")
    frame = None
    if args.frame:
        target = bpy.data.objects.get(args.frame)
        if target is None:
            raise SystemExit("--frame object not found: %s" % args.frame)
        frame = args.frame
        if not any(frame in pair for pair in names):
            raise SystemExit("--frame object has no renderable mesh: %s" % args.frame)

    lo, hi = world_bbox(frame)
    center = (lo + hi) / 2.0
    size = hi - lo
    radius = max(size.length / 2.0, 0.05)
    log("bbox min=%s max=%s size=%s" % (tuple(round(v, 3) for v in lo),
                                        tuple(round(v, 3) for v in hi),
                                        tuple(round(v, 3) for v in size)))

    warnings = []
    if max(size) > 1.0:
        warnings.append("The model spans %.2f m. Check the input dimensions and units." % max(size))
    bare = material_report(frame)
    triangles = scene_stats(frame)
    for name, count, total in bare:
        warnings.append("%s: %d of %d faces without an assigned material." % (name, count, total))
    contact = contact_report()          # before --section: a cut would open false gaps
    log("contact:", contact_summary(contact))
    warnings += contact_warnings(contact)
    for w in warnings:
        log("WARNING:", w)

    section_info = None
    if args.section:
        axis, offset, keep = parse_section(args.section)
        section_objects(axis, offset, keep)
        section_info = {"axis": "XYZ"[axis], "offset": offset, "keep": keep}

    transparent = args.bg == "transparent"
    if not transparent:
        ensure_world(args.bg)
    else:
        ensure_world("dark")
    if args.studio:
        add_studio_rig(center, radius)
    ground = None
    if args.ground:
        # Always at world z=0, not at the model's own minimum: a floor placed at
        # the model's base can never reveal a model that floats or sinks.
        ground = add_ground(0.0, radius)
    log("base z=%.4f (0.0000 means it sits on the floor)" % lo.z)

    setup_render(args, transparent)
    cam = make_camera(center, radius, args)

    views = [v.strip() for v in args.views.split(",") if v.strip()]
    unknown = [v for v in views if v not in VIEWS]
    if unknown:
        raise SystemExit("Unknown view(s): %s. Valid: %s" % (",".join(unknown), ",".join(VIEWS)))
    if not views and not args.camera and args.orbit <= 0:
        raise SystemExit("No views requested: pass --views or --camera.")

    paths = []
    if args.orbit > 0:
        # Turntable: even spacing around Z, fixed elevation, no per-view labels.
        frame_dir = os.path.join(out, "frames")
        os.makedirs(frame_dir, exist_ok=True)
        for i in range(args.orbit):
            az = i * 360.0 / args.orbit
            place_camera(cam, center, radius, az, args.orbit_elevation, args)
            path = os.path.join(frame_dir, "frame_%03d.png" % i)
            bpy.context.scene.render.filepath = path
            log("orbit frame %d/%d" % (i + 1, args.orbit))
            bpy.ops.render.render(write_still=True)
            paths.append({"name": "frame_%03d" % i, "path": path, "azimuth": az,
                          "elevation": args.orbit_elevation})
    else:
        for v in views:
            az, el = VIEWS[v]
            place_camera(cam, center, radius, az, el, args)
            base = ("%s_%s" % (tag, v)) if tag else v
            path = os.path.join(out, base + ".png")
            bpy.context.scene.render.filepath = path
            log("rendering", v)
            floor = ground if v == "bottom" else None
            floor_was_hidden = floor.hide_render if floor is not None else False
            bounce = None
            try:
                if floor is not None:
                    floor.hide_render = True
                if v == "bottom" and args.studio:
                    bounce = add_area("Bounce", center + Vector((0, 0, -2 * radius)),
                                      center, 90 * radius * radius, 2.4 * radius, (1.0, 0.98, 0.95))
                bpy.ops.render.render(write_still=True)
            finally:
                if bounce is not None:
                    bpy.data.objects.remove(bounce, do_unlink=True)
                if floor is not None:
                    floor.hide_render = floor_was_hidden
            paths.append({"name": v, "path": path, "azimuth": az, "elevation": el})
        if args.camera:
            cam_pos, cam_target = parse_camera(args.camera)
            cam.data.type = "PERSP"
            cam.location = cam_pos
            cam.rotation_euler = (cam_target - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()
            cam.data.clip_start = max((cam_target - cam_pos).length / 1000.0, 0.001)
            cam.data.clip_end = max((cam_target - cam_pos).length * 500.0, 500.0)
            if ground is not None:
                ground.hide_render = True
            path = os.path.join(out, (("%s_camera" % tag) if tag else "camera") + ".png")
            bpy.context.scene.render.filepath = path
            log("rendering camera view")
            bpy.ops.render.render(write_still=True)
            if ground is not None:
                ground.hide_render = False
            paths.append({"name": "camera", "path": path, "camera": [round(v, 4) for v in cam_pos],
                          "target": [round(v, 4) for v in cam_target]})

    stats = {
        "bbox_min": [round(v, 5) for v in lo],
        "bbox_max": [round(v, 5) for v in hi],
        "size": [round(v, 5) for v in size],
        "triangles": triangles,
        "faces_without_material": {name: count for name, count, _ in bare},
        "contact": contact,
        "warnings": warnings,
        "orbit": args.orbit,
        "views": paths,
        "out": out,
        "tag": tag,
    }
    if section_info is not None:
        stats["section"] = section_info
    if frame is not None:
        stats["frame"] = frame
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    log("size(m)=%.3f x %.3f x %.3f  tris=%d" % (size.x, size.y, size.z, stats["triangles"]))
    log("wrote", os.path.join(out, "manifest.json"))


if __name__ == "__main__":
    main()
