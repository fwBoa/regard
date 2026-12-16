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

import bpy
from mathutils import Vector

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
                   help="start from an empty scene (shoot.sh sets this when no .blend is given)")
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
    p.add_argument("--no-sheet", action="store_true", help="skip contact sheet (the shell does it)")
    return p.parse_args(argv)


def run_build(path):
    path = os.path.abspath(path)
    log("build:", path)
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()
    env = {"__name__": "__main__", "__file__": path}
    exec(compile(code, path, "exec"), env)


def visible_meshes():
    out = []
    for ob in bpy.context.view_layer.objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        out.append(ob)
    return out


def world_bbox(objs):
    """World-space bounds of evaluated objects (modifiers included)."""
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((math.inf, math.inf, math.inf))
    hi = Vector((-math.inf, -math.inf, -math.inf))
    found = False
    for ob in objs:
        ev = ob.evaluated_get(dg)
        try:
            mesh = ev.to_mesh()
        except Exception:
            continue
        if mesh is None:
            continue
        for v in mesh.vertices:
            w = ev.matrix_world @ v.co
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


def scene_stats(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for ob in objs:
        ev = ob.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except Exception:
            continue
        if me is None:
            continue
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        ev.to_mesh_clear()
    return tris


def material_report(objs):
    """Count faces without an assigned material in the evaluated mesh."""
    missing = []
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        ev = ob.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except Exception:
            continue
        if me is None:
            continue
        slots = len(me.materials)
        bare = sum(1 for p in me.polygons
                   if slots == 0 or p.material_index >= slots
                   or me.materials[p.material_index] is None)
        if bare:
            missing.append((ob.name, bare, len(me.polygons)))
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
    objs = visible_meshes()
    if not objs:
        raise SystemExit("No visible mesh objects in scene.")

    if args.frame:
        target = bpy.data.objects.get(args.frame)
        if target is None:
            raise SystemExit("--frame object not found: %s" % args.frame)
        objs = [target]

    lo, hi = world_bbox(objs)
    center = (lo + hi) / 2.0
    size = hi - lo
    radius = max(size.length / 2.0, 0.05)
    log("bbox min=%s max=%s size=%s" % (tuple(round(v, 3) for v in lo),
                                        tuple(round(v, 3) for v in hi),
                                        tuple(round(v, 3) for v in size)))

    warnings = []
    if max(size) > 1.0:
        warnings.append("The model spans %.2f m. Check the input dimensions and units." % max(size))
    bare = material_report(objs)
    for name, count, total in bare:
        warnings.append("%s: %d of %d faces without an assigned material." % (name, count, total))
    for w in warnings:
        log("WARNING:", w)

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

    stats = {
        "bbox_min": [round(v, 5) for v in lo],
        "bbox_max": [round(v, 5) for v in hi],
        "size": [round(v, 5) for v in size],
        "triangles": scene_stats(objs),
        "faces_without_material": {name: count for name, count, _ in bare},
        "warnings": warnings,
        "orbit": args.orbit,
        "views": paths,
        "out": out,
        "tag": tag,
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    log("size(m)=%.3f x %.3f x %.3f  tris=%d" % (size.x, size.y, size.z, stats["triangles"]))
    log("wrote", os.path.join(out, "manifest.json"))


if __name__ == "__main__":
    main()
