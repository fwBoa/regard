"""Export the scene to delivery formats and report what was produced.

    blender -b model.blend -P export.py -- --out out/model --formats glb,stl --mm
    blender -b -P export.py -- --build build.py --out out/model --formats glb

Conventions:
  * .glb is for the web/engines: metres, Y-up (the exporter converts), origin at
    the base or feet.
  * .stl is for slicing: slicers read unitless numbers as millimetres, so pass
    --mm to scale a metre-based scene by 1000.

STL preflight examines the evaluated geometry before publishing the candidate
file. Topology and winding failures exit with code 2. --allow-broken keeps the
candidate and records the failures. Mass and fill estimates are advisory.

Advisory checks never change the exit code:
  (always)               floating parts, see contact.py
  --overhang             downward faces steeper than --overhang-angle (default 45)
  --bed WxDxH            bounding box of each part against a print bed in mm
  --overlap A,B          interference volume between two named parts (repeatable)
  --guide                write <out>.md: parts list, checks, assembly steps
"""

import argparse
import bmesh
import json
import math
import os
import sys
import tempfile
import traceback
from contextlib import ExitStack

import bpy

# An object name outside the console's code page must not stop the run (Windows).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from contact import contact_report, contact_summary, contact_warnings  # noqa: E402

DENSITY_PLA = 1.24          # g/cm3
FILL_WARN = 0.60            # above this, a printed part is probably an uncut boolean
MASS_WARN_G = 1000.0        # a hand-held part this heavy is usually a filled block
LARGE_M = 1.0               # above this, suspect the units before the geometry
OVERLAP_EPS_MM3 = 1.0       # below 1 mm3 is coplanar contact noise (~nanometre slivers)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, help="output path without extension")
    p.add_argument("--formats", default="glb", help="comma list: glb,stl,blend")
    p.add_argument("--build", default=None)
    p.add_argument("--selected", action="store_true", help="export only selected objects")
    p.add_argument("--mm", action="store_true", help="STL: treat Blender units as metres, write mm")
    p.add_argument("--allow-broken", action="store_true",
                   help="write STL even when the solid checks fail (exit code stays 0)")
    p.add_argument("--apply", action="store_true", default=True, help="apply modifiers on export")
    p.add_argument("--overhang", action="store_true",
                   help="advisory: report downward faces steeper than --overhang-angle")
    p.add_argument("--overhang-angle", type=float, default=45.0,
                   help="overhang threshold in degrees from vertical (default 45)")
    p.add_argument("--bed", default=None, metavar="WxDxH",
                   help="advisory: check each part's bounding box against a bed in mm, e.g. 220x220x250")
    p.add_argument("--overlap", action="append", default=[], metavar="A,B",
                   help="advisory: measure interference between two named parts (repeatable)")
    p.add_argument("--guide", action="store_true",
                   help="write <out>.md: parts list, advisory checks and assembly steps")
    p.add_argument("--title", default=None, help="guide title (default: TITLE or the output name)")
    return p.parse_args(argv)


def socket_is_image_backed(socket):
    """True when the socket is fed directly (or via Separate Color/RGB) by an Image Texture.

    glTF exports image textures as base colour / metallic-roughness maps; procedural
    graphs (noise, ramps, mixes, ...) are silently dropped and fall back to 1.0.
    """
    stack = [link.from_node for link in socket.links]
    seen = set()
    passthrough = {"SEPARATE_COLOR", "SEPRGB", "SEPARATE_RGB"}
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.type == "TEX_IMAGE":
            return True
        if node.type in passthrough:
            for inp in node.inputs:
                if inp.is_linked:
                    stack.extend(link.from_node for link in inp.links)
    return False


def material_warnings():
    """glTF exports image textures and constant factors, not procedural graphs.

    A procedural node linked to these sockets is silently dropped and the importer
    falls back to 1.0, so a model that looks right in Blender can arrive shiny black
    in Three.js. Image textures wired directly (or through Separate Color) are fine.
    """
    warnings = []
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            for socket in ("Base Color", "Metallic", "Roughness"):
                inp = node.inputs[socket]
                if inp.is_linked and not socket_is_image_backed(inp):
                    warnings.append(
                        "%s: %s is linked to a procedural node; glTF exports a constant "
                        "factor instead (often 1.0). Keep it constant, use an Image Texture "
                        "or bake it." % (mat.name, socket))
    return warnings


def stats(selected=False):
    dg = bpy.context.evaluated_depsgraph_get()
    tris = verts = 0
    for instance in dg.object_instances:
        ob = instance.object
        if ob.type != "MESH" or not instance.show_self:
            continue
        orig = ob.original
        if orig is not None and orig.hide_render:
            continue
        owner = instance.parent if instance.is_instance else instance.object
        if selected and not owner.original.select_get():
            continue
        me = ob.to_mesh()
        if me is None:
            continue
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        verts += len(me.vertices)
        ob.to_mesh_clear()
    return {"triangles": tris, "vertices": verts}


def mesh_components(bm):
    """Count edge-connected surfaces, including disconnected shells."""
    seen = set()
    count = 0
    for face in bm.faces:
        if face in seen:
            continue
        count += 1
        stack = [face]
        seen.add(face)
        while stack:
            for edge in stack.pop().edges:
                for neighbor in edge.link_faces:
                    if neighbor not in seen:
                        seen.add(neighbor)
                        stack.append(neighbor)
    return count


def overhang_report(bm, linear, determinant, lo, angle_deg, eps=1e-4):
    """Area of downward faces steeper than angle_deg, excluding the bed contact."""
    try:
        normal_matrix = linear.inverted().transposed()
    except ValueError:
        return None
    limit = math.sin(math.radians(max(0.0, min(90.0, angle_deg))))
    total = 0.0
    steep = 0.0
    for face in bm.faces:
        n = normal_matrix @ face.normal
        length = n.length
        if length == 0.0:
            continue
        area = face.calc_area() * abs(determinant) * length
        total += area
        nz = n.z / length
        if nz >= -limit - 1e-6:
            continue
        # A face resting on the bed is the base, not an overhang.
        if all(abs((linear @ v.co).z - lo[2]) < eps for v in face.verts):
            continue
        steep += area
    return {
        "overhang_angle_deg": angle_deg,
        "overhang_ratio": round(steep / total, 4) if total else 0.0,
        "overhang_area_mm2": round(steep * 1e6, 1),
        "surface_area_mm2": round(total * 1e6, 1),
    }


def solid_report(instance, want_overhang=False):
    """Measure the evaluated mesh in the coordinate system of its STL."""
    ob = instance.object
    mesh = ob.to_mesh()
    if mesh is None:
        raise RuntimeError("Cannot evaluate %s for STL export." % ob.name)

    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        linear = instance.matrix_world.to_3x3()
        # The native STL exporter reverses winding when it mirrors a mesh.
        signed = bm.calc_volume(signed=True) * abs(linear.determinant())
        lo = [math.inf] * 3
        hi = [-math.inf] * 3
        for vertex in bm.verts:
            for axis, coordinate in enumerate(linear @ vertex.co):
                if not math.isfinite(coordinate):
                    raise RuntimeError("%s has a non-finite vertex." % ob.name)
                lo[axis] = min(lo[axis], coordinate)
                hi[axis] = max(hi[axis], coordinate)
        size = [upper - lower for lower, upper in zip(lo, hi)] if bm.verts else [0.0] * 3
        if not math.isfinite(signed):
            raise RuntimeError("%s has a non-finite volume." % ob.name)

        boundary = sum(1 for edge in bm.edges if len(edge.link_faces) == 1)
        nonmanifold = sum(1 for edge in bm.edges if len(edge.link_faces) not in (1, 2))
        inconsistent = sum(1 for edge in bm.edges if edge.is_manifold and not edge.is_contiguous)
        loose = sum(1 for vertex in bm.verts if not vertex.link_faces)
        bare = sum(1 for face in bm.faces
                   if face.material_index >= len(mesh.materials)
                   or mesh.materials[face.material_index] is None)
        volume = abs(signed) * 1e6
        box = math.prod(size)
        mesh.calc_loop_triangles()
        report = {
            "object": ob.name,
            "components": mesh_components(bm),
            "boundary_edges": boundary,
            "nonmanifold_edges": nonmanifold,
            "inconsistent_edges": inconsistent,
            "loose_vertices": loose,
            "volume_signed_m3": signed,
            "volume_cm3": round(volume, 4),
            "mass_pla_g": round(volume * DENSITY_PLA, 3),
            "bbox_mm": [round(value * 1000.0, 1) for value in size],
            "fill_ratio": round(abs(signed) / box, 4) if box else 0.0,
            "faces_without_material": bare,
            "triangles": len(mesh.loop_triangles),
            "closed": bool(bm.faces and not (boundary or nonmanifold or loose)),
        }
        return report
    finally:
        bm.free()
        ob.to_mesh_clear()


def print_reports(depsgraph, selected, want_overhang=False, overhang_angle=45.0):
    reports = []
    for instance in depsgraph.object_instances:
        if instance.object.type != "MESH" or not instance.show_self:
            continue
        orig = instance.object.original
        if orig is not None and orig.hide_render:
            continue
        owner = instance.parent if instance.is_instance else instance.object
        if selected and not owner.original.select_get():
            continue
        probe = instance.object.to_mesh()
        if probe is None:
            continue
        has_faces = len(probe.polygons) > 0
        instance.object.to_mesh_clear()
        if not has_faces:
            continue
        report = solid_report(instance)
        if want_overhang:
            ob = instance.object
            mesh = ob.to_mesh()
            if mesh is not None:
                bm = bmesh.new()
                try:
                    bm.from_mesh(mesh)
                    linear = instance.matrix_world.to_3x3()
                    lo = [min((linear @ v.co)[a] for v in bm.verts) for a in range(3)] if bm.verts else [0.0] * 3
                    over = overhang_report(bm, linear, linear.determinant(), lo, overhang_angle)
                    if over:
                        report.update(over)
                except Exception as exc:
                    print("[overhang] WARNING: %s could not be analysed (%s)" % (ob.name, exc))
                finally:
                    bm.free()
                    ob.to_mesh_clear()
        if (instance.is_instance and instance.parent is not None
                and instance.parent.name != instance.object.name):
            report["instance"] = instance.parent.name
        reports.append(report)
    counts = {}
    for report in reports:
        counts[report["object"]] = counts.get(report["object"], 0) + 1
    seen = {}
    for report in reports:
        if counts[report["object"]] > 1:
            key = report.get("instance") or report["object"]
            seen[key] = seen.get(key, 0) + 1
            if report.get("instance"):
                if seen[key] > 1:
                    report["instance"] = "%s #%d" % (key, seen[key])
            else:
                report["instance"] = "#%d" % seen[key]
    return reports


def parse_bed(spec):
    parts = spec.lower().replace("×", "x").replace("*", "x").replace(",", "x").split("x")
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) != 3:
        raise SystemExit("--bed wants WxDxH in mm, e.g. 220x220x250, got: %s" % spec)
    try:
        bed = [float(p) for p in parts]
    except ValueError:
        raise SystemExit("--bed values must be numbers: %s" % spec)
    if any(v <= 0 for v in bed):
        raise SystemExit("--bed values must be positive: %s" % spec)
    return bed


def bed_check(reports, bed):
    parts = []
    fits_all = True
    for report in reports:
        bbox = report["bbox_mm"]
        over = [round(max(0.0, b - s), 1) for b, s in zip(bbox, bed)]
        fits = not any(o > 0 for o in over)
        fits_all = fits_all and fits
        parts.append({"object": report["object"], "bbox_mm": bbox, "fits": fits, "over_mm": over})
        if fits:
            print("[bed] %-18s fits (%.1f x %.1f x %.1f mm)" % (report["object"], *bbox))
        else:
            print("[bed] %-18s does not fit %.0f x %.0f x %.0f mm (over: X %.1f, Y %.1f, Z %.1f mm)"
                  % (report["object"], bed[0], bed[1], bed[2], over[0], over[1], over[2]))
    return {"size_mm": bed, "fits": fits_all, "parts": parts,
            "advisory": "world-axis bounding box only; parts are not re-oriented or laid out"}


def snapshot_world(instance):
    """Copy an evaluated instance into a world-space mesh datablock."""
    ob = instance.object
    mesh = ob.to_mesh()
    if mesh is None:
        return None
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(instance.matrix_world)
        if instance.matrix_world.to_3x3().determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        boundary = sum(1 for edge in bm.edges if len(edge.link_faces) == 1)
        nonmanifold = sum(1 for edge in bm.edges if len(edge.link_faces) not in (1, 2))
        loose = sum(1 for vertex in bm.verts if not vertex.link_faces)
        closed = bool(bm.faces and not (boundary or nonmanifold or loose))
        out = bpy.data.meshes.new("RegardSnap")
        bm.to_mesh(out)
    finally:
        bm.free()
        ob.to_mesh_clear()
    return out, closed


def snapshot_named(depsgraph, names, selected):
    """World-space snapshots for the requested object names, made in one pass."""
    found = {}
    for instance in depsgraph.object_instances:
        if instance.object.type != "MESH" or not instance.show_self:
            continue
        orig = instance.object.original
        if orig is not None and orig.hide_render:
            continue
        owner = instance.parent if instance.is_instance else instance.object
        if selected and not owner.original.select_get():
            continue
        name = instance.object.name
        if name in names:
            snap = snapshot_world(instance)
            if snap is not None:
                if len(snap[0].polygons):
                    found.setdefault(name, []).append(snap)
                else:
                    bpy.data.meshes.remove(snap[0])
    return found


def boolean_solvers():
    """Prefer MANIFOLD: EXACT reports bogus volumes on large coplanar tangent faces."""
    try:
        available = [i.identifier for i in
                     bpy.types.BooleanModifier.bl_rna.properties["solver"].enum_items]
    except Exception:
        available = []
    order = [name for name in ("MANIFOLD", "EXACT") if name in available]
    return order or ["EXACT"]


def pair_interference_m3(name_a, name_b, selected):
    """Boolean intersection volume between two named parts; returns (m3, error)."""
    if selected:
        for name in (name_a, name_b):
            obj = bpy.data.objects.get(name)
            if obj is not None and not obj.select_get():
                return None, "%s is not selected" % name
    depsgraph = bpy.context.evaluated_depsgraph_get()
    found = snapshot_named(depsgraph, {name_a, name_b}, selected)
    try:
        for name in (name_a, name_b):
            if name not in found:
                return None, "no visible mesh named %s" % name
            if not all(closed for _, closed in found[name]):
                return None, "%s is not a closed solid" % name
        total = 0.0
        solvers = boolean_solvers()
        for mesh_a, _ in found[name_a]:
            for mesh_b, _ in found[name_b]:
                volume = None
                for solver in solvers:
                    tmp_a = bpy.data.objects.new("RegardOverlapA", mesh_a)
                    tmp_b = bpy.data.objects.new("RegardOverlapB", mesh_b)
                    bpy.context.scene.collection.objects.link(tmp_a)
                    bpy.context.scene.collection.objects.link(tmp_b)
                    try:
                        mod = tmp_a.modifiers.new("RegardOverlap", "BOOLEAN")
                        mod.operation = "INTERSECT"
                        mod.solver = solver
                        mod.object = tmp_b
                        bpy.context.view_layer.update()
                        edg = bpy.context.evaluated_depsgraph_get()
                        ev = tmp_a.evaluated_get(edg)
                        mesh = ev.to_mesh()
                        if mesh is not None:
                            bm = bmesh.new()
                            try:
                                bm.from_mesh(mesh)
                                volume = abs(bm.calc_volume(signed=True))
                            finally:
                                bm.free()
                                ev.to_mesh_clear()
                    except Exception:
                        volume = None
                    finally:
                        for tmp in (tmp_a, tmp_b):
                            bpy.data.objects.remove(tmp, do_unlink=True)
                    if volume is not None:
                        break
                if volume is None:
                    return None, "boolean intersection failed"
                total += volume
        return total, None
    finally:
        for snaps in found.values():
            for mesh_data, _ in snaps:
                bpy.data.meshes.remove(mesh_data)


def overlap_checks(pairs, selected):
    results = []
    for spec in pairs:
        names = [n.strip() for n in spec.split(",") if n.strip()]
        if len(names) != 2:
            raise SystemExit("--overlap wants A,B (two object names), got: %s" % spec)
        a, b = names
        if a == b:
            reason = "needs two different parts"
            print("[overlap] %s / %s: not evaluated (%s)" % (a, b, reason))
            results.append({"pair": [a, b], "evaluated": False, "reason": reason})
            continue
        volume, error = pair_interference_m3(a, b, selected)
        if error:
            print("[overlap] %s / %s: not evaluated (%s)" % (a, b, error))
            results.append({"pair": [a, b], "evaluated": False, "reason": error})
            continue
        mm3 = volume * 1e9
        interfering = mm3 > OVERLAP_EPS_MM3
        results.append({"pair": [a, b], "evaluated": True, "interfering": interfering,
                        "overlap_mm3": round(mm3, 1), "overlap_cm3": round(mm3 / 1000.0, 3)})
        if interfering:
            print("[overlap] %s / %s: interfere by %.3f cm3 / %.1f mm3 (advisory; intentional "
                  "press-fits and embedded parts also count)" % (a, b, mm3 / 1000.0, mm3))
        else:
            print("[overlap] %s / %s: no interference" % (a, b))
    return results


def stage_stl(path, args):
    """Write a private candidate and inspect the same dependency graph as Blender."""
    operator = bpy.ops.wm.stl_export
    mode = operator.get_rna_type().properties.get("evaluation_mode")
    render_mode = mode is not None and mode.default == "DAG_EVAL_RENDER"
    snapshots = []

    def capture(_scene, depsgraph):
        if depsgraph.mode == "RENDER" and not snapshots:
            snapshots.append(print_reports(depsgraph, args.selected,
                                           args.overhang, args.overhang_angle))

    # Render evaluation respects render visibility and render-time modifiers.
    # Older exporters use the current viewport graph.
    if render_mode:
        bpy.app.handlers.depsgraph_update_post.append(capture)
    try:
        result = operator(
            filepath=path,
            export_selected_objects=args.selected,
            apply_modifiers=args.apply,
            global_scale=1000.0 if args.mm else 1.0,
            ascii_format=False,
        )
    finally:
        if render_mode:
            bpy.app.handlers.depsgraph_update_post.remove(capture)

    if "FINISHED" not in result:
        raise RuntimeError("Blender did not finish writing the STL candidate.")
    if render_mode and not snapshots:
        raise RuntimeError("Could not inspect the STL render dependency graph.")

    reports = snapshots[0] if render_mode else print_reports(
        bpy.context.evaluated_depsgraph_get(), args.selected,
        args.overhang, args.overhang_angle
    )
    with open(path, "rb") as f:
        header = f.read(84)
    if len(header) != 84:
        raise RuntimeError("Blender wrote an incomplete STL header.")
    triangles = int.from_bytes(header[80:84], "little")
    if os.path.getsize(path) != 84 + 50 * triangles:
        raise RuntimeError("Blender wrote an incomplete STL.")
    if triangles != sum(report["triangles"] for report in reports):
        raise RuntimeError("The STL triangle count differs from the evaluated mesh reports.")
    return reports


def fmt_cm3(value):
    if value >= 100.0:
        return "%.1f" % value
    if value >= 1.0:
        return "%.2f" % value
    if value >= 0.01:
        return "%.3f" % value
    return "%.4f" % value


def fmt_mass(value):
    if value >= 1.0:
        return "%.1f" % value
    if value >= 0.01:
        return "%.2f" % value
    return "%.4f" % value


def fmt_area_cm2(value):
    if value >= 0.1:
        return "%.1f" % value
    if value >= 0.01:
        return "%.2f" % value
    return "%.3f" % value


def report_geometry_ok(report):
    """Closed, consistently wound and positively oriented solid (one or more shells)."""
    return bool(report["closed"] and report["inconsistent_edges"] == 0
                and report["volume_signed_m3"] > 0)


def report_failures(report):
    """Reasons a part fails the STL preflight (empty when it is a clean solid)."""
    name = report["object"]
    fails = []
    if not report["closed"]:
        fails.append(
            "%s is not closed (%d boundary edges, %d non-manifold edges, %d loose vertices)."
            % (name, report["boundary_edges"], report["nonmanifold_edges"], report["loose_vertices"])
        )
    if report["components"] != 1:
        fails.append("%s has %d face components; each part needs one solid."
                     % (name, report["components"]))
    if report["inconsistent_edges"]:
        fails.append("%s has inconsistent winding at %d edges."
                     % (name, report["inconsistent_edges"]))
    if report["volume_signed_m3"] <= 0:
        fails.append("%s has non-positive signed volume." % name)
    return fails


def check_print(reports):
    """Report topology failures and advisory measurements."""
    failures = []
    if not reports:
        failures.append("No visible mesh is available for STL export.")

    for report in reports:
        name = report["object"]
        part_failures = report_failures(report)
        failures.extend(part_failures)
        verdict = "REJECTED" if part_failures else "solid"
        print("[print] %-18s %-8s %10s cm3  %9s g PLA  %d component(s)  %.0f%% of bbox"
              % (name, verdict, fmt_cm3(report["volume_cm3"]), fmt_mass(report["mass_pla_g"]),
                 report["components"], report["fill_ratio"] * 100))
        if report["fill_ratio"] > FILL_WARN:
            print("[print] WARNING: %s fills %.0f%% of its bounding box. Verify the intended geometry."
                  % (name, report["fill_ratio"] * 100))
        if report["mass_pla_g"] > MASS_WARN_G:
            print("[print] WARNING: %s would weigh about %.0f g in solid PLA."
                  % (name, report["mass_pla_g"]))
        if report["faces_without_material"]:
            print("[print] WARNING: %s has %d faces without an assigned material."
                  % (name, report["faces_without_material"]))

    for failure in failures:
        print("[print]", failure)
    return failures


def deliver(args, formats, out, staged_stl):
    written = []
    if "glb" in formats:
        path = out + ".glb"
        bpy.ops.export_scene.gltf(
            filepath=path,
            export_format="GLB",
            use_selection=args.selected,
            export_apply=args.apply,
            export_yup=True,
            export_materials="EXPORT",
            export_animations=True,
            export_cameras=False,
            export_lights=False,
        )
        written.append(path)

    if staged_stl is not None:
        path = out + ".stl"
        os.replace(staged_stl, path)
        written.append(path)

    if "blend" in formats:
        path = out + ".blend"
        bpy.ops.wm.save_as_mainfile(filepath=path)
        written.append(path)
    return written


def write_guide(path, title, reports, info, checks, assembly):
    lines = ["# %s" % title, ""]
    lines.append("Generated by Regard from the evaluated geometry. Dimensions in millimetres; "
                 "masses assume solid PLA (%.2f g/cm3) and are an upper bound — walls and infill "
                 "reduce the real print mass." % DENSITY_PLA)
    lines.append("")
    failures = info.get("print_failures") or []
    files = [os.path.basename(p) for p in info.get("files", [])]
    if failures:
        delivered = any(name.endswith(".stl") for name in files)
        if delivered:
            lines.append("> STL preflight failures were accepted with `--allow-broken`:")
        else:
            lines.append("> **STL preflight rejected this export — no files were delivered.**")
        lines.append("")
        lines.extend("- %s" % failure for failure in failures)
        lines.append("")
    if files:
        lines.append("## Files")
        lines.append("")
        lines.extend("- `%s`" % name for name in files)
        lines.append("")
    lines.append("## Parts")
    lines.append("")
    if reports:
        lines.append("| Part | Size X × Y × Z (mm) | Volume (cm³) | Solid PLA (g) | Triangles | Solid | STL |")
        lines.append("| --- | --- | ---: | ---: | ---: | --- | --- |")
        total_cm3 = total_g = 0.0
        for r in reports:
            total_cm3 += r["volume_cm3"]
            total_g += r["mass_pla_g"]
            size = " × ".join(mm_text(v) for v in r["bbox_mm"])
            display = r["object"]
            if r.get("instance"):
                display = "%s (%s)" % (display, r["instance"])
            lines.append("| %s | %s | %s | %s | %d | %s | %s |"
                         % (display, size, fmt_cm3(r["volume_cm3"]), fmt_mass(r["mass_pla_g"]),
                            r["triangles"], "yes" if report_geometry_ok(r) else "no",
                            "no" if report_failures(r) else "yes"))
        lines.append("")
        lines.append("Solid = closed, consistently wound positive volume; STL = single closed solid per part (preflight).")
        lines.append("")
        lines.append("Total: %d part(s), %s cm³, %s g solid PLA, %d triangles."
                     % (len(reports), fmt_cm3(total_cm3), fmt_mass(total_g),
                        info["stats"]["triangles"]))
    else:
        lines.append("No parts were measured (STL or --guide with a visible mesh is needed).")
    lines.append("")

    if info["contact"]["floating"]:
        lines.append("## Floating parts")
        lines.append("")
        for warning in contact_warnings(info["contact"]):
            lines.append("- " + warning)
        lines.append("")
    has_checks = False
    if checks.get("overhang"):
        over = checks["overhang"]
        lines.append("## Print checks (advisory)")
        lines.append("")
        lines.append("### Overhang")
        lines.append("")
        lines.append("| Part | Surface steeper than %s° | Area (cm²) |" % mm_text(over["angle_deg"]))
        lines.append("| --- | ---: | ---: |")
        for p in over["parts"]:
            lines.append("| %s | %.1f%% | %s |"
                         % (p["object"], p["overhang_ratio"] * 100.0,
                            fmt_area_cm2(p["overhang_area_mm2"] / 100.0)))
        lines.append("")
        lines.append("Downward faces only; the lowest faces of each part are treated as bed contact. "
                     "Bridges and per-printer support rules are not analysed; a real slicer preview "
                     "is the reference.")
        lines.append("")
        has_checks = True
    if checks.get("bed"):
        bed = checks["bed"]
        lines.append("### Print bed")
        lines.append("")
        lines.append("Bed: %s mm. %s." % (" × ".join(mm_text(v) for v in bed["size_mm"]),
                                         bed["advisory"][0].upper() + bed["advisory"][1:]))
        lines.append("")
        lines.append("| Part | Size (mm) | Fits | Over (mm) |")
        lines.append("| --- | --- | --- | --- |")
        for p in bed["parts"]:
            over = ", ".join("%s +%s" % (axis, mm_text(v)) for axis, v in zip("XYZ", p["over_mm"]) if v > 0)
            lines.append("| %s | %s | %s | %s |"
                         % (p["object"], " × ".join(mm_text(v) for v in p["bbox_mm"]),
                            "yes" if p["fits"] else "no", over or "—"))
        lines.append("")
        has_checks = True
    if checks.get("overlap"):
        lines.append("### Interference")
        lines.append("")
        lines.append("| Pair | Interference | Verdict |")
        lines.append("| --- | ---: | --- |")
        for o in checks["overlap"]:
            if not o.get("evaluated"):
                lines.append("| %s / %s | — | not evaluated: %s |" % (o["pair"][0], o["pair"][1], o["reason"]))
            else:
                amount = ("%.3f cm³" % o["overlap_cm3"]) if o["overlap_cm3"] >= 0.01 \
                    else ("%.1f mm³" % o["overlap_mm3"])
                lines.append("| %s / %s | %s | %s |"
                             % (o["pair"][0], o["pair"][1], amount,
                                "interfere" if o["interfering"] else "no interference"))
        lines.append("")
        lines.append("Intentional press-fits and embedded parts also show up as interference.")
        lines.append("")
        has_checks = True
    if has_checks:
        lines.append("These checks are estimates, not a certification. Try load-bearing or safety-relevant "
                     "parts in the real world before relying on them.")
        lines.append("")

    lines.append("## Assembly")
    lines.append("")
    if assembly:
        for index, step in enumerate(assembly, 1):
            lines.append("%d. %s" % (index, str(step).strip()))
    elif len(reports) == 1:
        lines.append("Single part: no assembly.")
    else:
        lines.append("No assembly steps declared. Add `ASSEMBLY = [...]` to the build script "
                     "(or ask the agent to fill them in) and export with `--guide` again.")
    lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def mm_text(value):
    value = round(float(value), 1)
    return ("%d" % value) if value == int(value) else ("%.1f" % value)


def main():
    args = parse()
    build_meta = {}
    if args.build:
        # Match shoot.sh: a build script owns the whole scene.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.abspath(args.build)
        with open(path, encoding="utf-8") as f:
            env = {"__name__": "__main__", "__file__": path}
            exec(compile(f.read(), path, "exec"), env)
        build_meta["title"] = env.get("TITLE")
        build_meta["assembly"] = list(env.get("ASSEMBLY") or [])
    bpy.context.view_layer.update()

    out = os.path.abspath(args.out)
    directory = os.path.dirname(out)
    os.makedirs(directory, exist_ok=True)
    formats = [format.strip().lower() for format in args.formats.split(",") if format.strip()]
    warnings = material_warnings()
    if args.selected and "blend" in formats:
        warnings.append("--selected: the .blend keeps the whole scene (unselected objects included); "
                        "only the GLB, STL and checks use the selection.")
    contact = contact_report(args.selected)
    print("[contact]", contact_summary(contact))
    warnings += contact_warnings(contact)
    reports = []
    failures = []
    written = []
    checks = {}

    with ExitStack() as cleanup:
        staged_stl = None
        if "stl" in formats:
            staging = cleanup.enter_context(tempfile.TemporaryDirectory(prefix=".regard-stl-", dir=directory))
            staged_stl = os.path.join(staging, "candidate.stl")
            reports = stage_stl(staged_stl, args)
            failures = check_print(reports)
            for report in reports:
                if max(report["bbox_mm"]) > LARGE_M * 1000:
                    warnings.append("%s spans %.0f mm. Check the input dimensions and units."
                                    % (report["object"], max(report["bbox_mm"])))

        need_reports = ("stl" in formats) or args.overhang or args.bed or args.overlap or args.guide
        if need_reports and not reports:
            reports = print_reports(bpy.context.evaluated_depsgraph_get(), args.selected,
                                    args.overhang, args.overhang_angle)

        if args.overhang:
            over_parts = []
            for report in reports:
                if "overhang_ratio" not in report:
                    continue
                print("[overhang] %-18s %.1f%% of surface (%s cm2) steeper than %.0f deg from "
                      "vertical (advisory; lowest faces treated as bed contact)"
                      % (report["object"], report["overhang_ratio"] * 100.0,
                         fmt_area_cm2(report["overhang_area_mm2"] / 100.0), args.overhang_angle))
                over_parts.append({k: report[k] for k in
                                   ("object", "overhang_angle_deg", "overhang_ratio",
                                    "overhang_area_mm2", "surface_area_mm2")})
            checks["overhang"] = {
                "angle_deg": args.overhang_angle,
                "parts": over_parts,
                "advisory": "downward faces only, bed contact excluded; bridges and per-printer "
                            "support rules are not analysed",
            }
        if args.bed:
            checks["bed"] = bed_check(reports, parse_bed(args.bed))
        if args.overlap:
            checks["overlap"] = overlap_checks(args.overlap, args.selected)

        if not failures or args.allow_broken:
            if failures:
                print("[print] --allow-broken accepted the STL preflight failures.")
            written = deliver(args, formats, out, staged_stl)

    info = {
        "files": written,
        "stats": stats(args.selected),
        "formats": formats,
        "contact": contact,
        "warnings": warnings,
        "print": reports,
        "print_failures": failures,
        "print_ready": not failures if "stl" in formats else None,
    }
    if checks:
        info["checks"] = checks
    if args.guide:
        title = args.title or build_meta.get("title") or os.path.basename(out)
        guide_path = out + ".md"
        write_guide(guide_path, title, reports, info, checks, build_meta.get("assembly") or [])
        info["files"] = list(written) + [guide_path]
        info["guide"] = guide_path
        print("[guide]", guide_path)
    with open(out + ".export.json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    for warning in warnings:
        print("[export] WARNING:", warning)
    print("[export]", json.dumps(info))

    if failures and not args.allow_broken:
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
