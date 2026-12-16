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

DENSITY_PLA = 1.24          # g/cm3
FILL_WARN = 0.60            # above this, a printed part is probably an uncut boolean
MASS_WARN_G = 1000.0        # a hand-held part this heavy is usually a filled block
LARGE_M = 1.0               # above this, suspect the units before the geometry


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
    return p.parse_args(argv)


def material_warnings():
    """glTF can only export constant factors, not procedural roughness/metallic.

    A linked socket is silently dropped and the importer falls back to 1.0, so a
    model that looks right in Blender can arrive shiny black in Three.js.
    """
    warnings = []
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            for socket in ("Base Color", "Metallic", "Roughness"):
                if node.inputs[socket].is_linked:
                    warnings.append(
                        "%s: %s is linked to a node; glTF exports a constant factor "
                        "instead (often 1.0). Keep it constant or bake it." % (mat.name, socket))
    return warnings


def stats():
    dg = bpy.context.evaluated_depsgraph_get()
    tris = verts = 0
    for ob in bpy.context.view_layer.objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if me is None:
            continue
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        verts += len(me.vertices)
        ev.to_mesh_clear()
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


def solid_report(instance):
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
        return {
            "object": ob.name,
            "components": mesh_components(bm),
            "boundary_edges": boundary,
            "nonmanifold_edges": nonmanifold,
            "inconsistent_edges": inconsistent,
            "loose_vertices": loose,
            "volume_signed_m3": signed,
            "volume_cm3": round(volume, 2),
            "mass_pla_g": round(volume * DENSITY_PLA, 1),
            "bbox_mm": [round(value * 1000.0, 1) for value in size],
            "fill_ratio": round(abs(signed) / box, 4) if box else 0.0,
            "faces_without_material": bare,
            "triangles": len(mesh.loop_triangles),
            "closed": bool(bm.faces and not (boundary or nonmanifold or loose)),
        }
    finally:
        bm.free()
        ob.to_mesh_clear()


def print_reports(depsgraph, selected):
    reports = []
    for instance in depsgraph.object_instances:
        if instance.object.type != "MESH" or not instance.show_self:
            continue
        owner = instance.parent if instance.is_instance else instance.object
        if not selected or owner.original.select_get():
            reports.append(solid_report(instance))
    return reports


def stage_stl(path, args):
    """Write a private candidate and inspect the same dependency graph as Blender."""
    operator = bpy.ops.wm.stl_export
    mode = operator.get_rna_type().properties.get("evaluation_mode")
    render_mode = mode is not None and mode.default == "DAG_EVAL_RENDER"
    snapshots = []

    def capture(_scene, depsgraph):
        if depsgraph.mode == "RENDER" and not snapshots:
            snapshots.append(print_reports(depsgraph, args.selected))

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
        bpy.context.evaluated_depsgraph_get(), args.selected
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


def check_print(reports):
    """Report topology failures and advisory measurements."""
    failures = []
    if not reports:
        failures.append("No visible mesh is available for STL export.")

    for report in reports:
        name = report["object"]
        part_failures = []
        if not report["closed"]:
            part_failures.append(
                "%s is not closed (%d boundary edges, %d non-manifold edges, %d loose vertices)."
                % (name, report["boundary_edges"], report["nonmanifold_edges"], report["loose_vertices"])
            )
        if report["components"] != 1:
            part_failures.append("%s has %d face components; each part needs one solid."
                                 % (name, report["components"]))
        if report["inconsistent_edges"]:
            part_failures.append("%s has inconsistent winding at %d edges."
                                 % (name, report["inconsistent_edges"]))
        if report["volume_signed_m3"] <= 0:
            part_failures.append("%s has non-positive signed volume." % name)
        failures.extend(part_failures)
        verdict = "REJECTED" if part_failures else "solid"
        print("[print] %-18s %-8s %9.1f cm3  %7.1f g PLA  %d component(s)  %.0f%% of bbox"
              % (name, verdict, report["volume_cm3"], report["mass_pla_g"], report["components"],
                 report["fill_ratio"] * 100))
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


def main():
    args = parse()
    if args.build:
        # Match shoot.sh: a build script owns the whole scene.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.abspath(args.build)
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), {"__name__": "__main__", "__file__": path})
    bpy.context.view_layer.update()

    out = os.path.abspath(args.out)
    directory = os.path.dirname(out)
    os.makedirs(directory, exist_ok=True)
    formats = [format.strip().lower() for format in args.formats.split(",") if format.strip()]
    warnings = material_warnings()
    reports = []
    failures = []
    written = []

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

        if not failures or args.allow_broken:
            if failures:
                print("[print] --allow-broken accepted the STL preflight failures.")
            written = deliver(args, formats, out, staged_stl)

    info = {
        "files": written,
        "stats": stats(),
        "formats": formats,
        "warnings": warnings,
        "print": reports,
        "print_failures": failures,
        "print_ready": not failures if "stl" in formats else None,
    }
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
