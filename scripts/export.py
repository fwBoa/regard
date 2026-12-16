"""Export the scene to delivery formats and report what was produced.

    blender -b model.blend -P export.py -- --out out/model --formats glb,stl --mm
    blender -b -P export.py -- --build build.py --out out/model --formats glb

Conventions:
  * .glb is for the web/engines: metres, Y-up (the exporter converts), origin at
    the base or feet.
  * .stl is for slicing: slicers read unitless numbers as millimetres, so pass
    --mm to scale a metre-based scene by 1000.
"""

import argparse
import json
import os
import sys
import traceback

import bpy


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, help="output path without extension")
    p.add_argument("--formats", default="glb", help="comma list: glb,stl,blend")
    p.add_argument("--build", default=None)
    p.add_argument("--selected", action="store_true", help="export only selected objects")
    p.add_argument("--mm", action="store_true", help="STL: treat Blender units as metres, write mm")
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


def main():
    a = parse()
    if a.build:
        # Match shoot.sh: a build script owns the whole scene, so start empty
        # and execute it as __main__ so its build() actually runs.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.abspath(a.build)
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), {"__name__": "__main__", "__file__": path})

    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    formats = [f.strip().lower() for f in a.formats.split(",") if f.strip()]
    written = []

    if "glb" in formats:
        p = out + ".glb"
        bpy.ops.export_scene.gltf(
            filepath=p,
            export_format="GLB",
            use_selection=a.selected,
            export_apply=a.apply,
            export_yup=True,
            export_materials="EXPORT",
            export_animations=True,
            export_cameras=False,
            export_lights=False,
        )
        written.append(p)

    if "stl" in formats:
        p = out + ".stl"
        bpy.ops.wm.stl_export(
            filepath=p,
            export_selected_objects=a.selected,
            apply_modifiers=a.apply,
            global_scale=1000.0 if a.mm else 1.0,
            ascii_format=False,
        )
        written.append(p)

    if "blend" in formats:
        p = out + ".blend"
        bpy.ops.wm.save_as_mainfile(filepath=p)
        written.append(p)

    warn = material_warnings()
    info = {"files": written, "stats": stats(), "formats": formats, "warnings": warn}
    with open(out + ".export.json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    for w in warn:
        print("[export] WARNING:", w)
    print("[export]", json.dumps(info))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
