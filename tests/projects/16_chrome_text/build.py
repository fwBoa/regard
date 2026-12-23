"""Chrome REGARD letters on a glossy dark floor, lit by studio softbox panels."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Chrome REGARD lettering"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    chrome = rl.material("Chrome", (0.92, 0.94, 0.97), roughness=0.035, metallic=1.0)
    floor_mat = rl.material("GlossFloor", (0.012, 0.013, 0.016), roughness=0.16, metallic=0.35)
    back_mat = rl.material("Backdrop", (0.022, 0.023, 0.028), roughness=0.55)
    warm = rl.material("SoftboxWarm", (0.0, 0.0, 0.0), emission=(1.0, 0.95, 0.88), strength=4.0)
    cool = rl.material("SoftboxCool", (0.0, 0.0, 0.0), emission=(0.72, 0.86, 1.0), strength=3.0)
    teal = rl.material("SoftboxTeal", (0.0, 0.0, 0.0), emission=(0.35, 0.92, 0.82), strength=3.0)
    amber = rl.material("SoftboxAmber", (0.0, 0.0, 0.0), emission=(1.0, 0.55, 0.22), strength=3.0)

    floor = rl.box("Floor", (0.0, 0.0, -0.025), (9.0, 9.0, 0.05), floor_mat)
    backdrop = rl.box("Backdrop", (0.0, 2.2, 2.0), (9.0, 0.10, 4.0), back_mat)

    font = None
    for path in ("/System/Library/Fonts/Supplemental/Arial Black.ttf",
                 "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                 "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(path):
            try:
                font = bpy.data.fonts.load(path)
                break
            except Exception:
                pass
    bpy.ops.object.text_add(location=(0.0, 0.0, 0.0))
    txt = bpy.context.object
    txt.data.body = "REGARD"
    txt.data.size = 0.46
    txt.data.extrude = 0.11
    txt.data.bevel_depth = 0.010
    txt.data.bevel_resolution = 3
    txt.data.space_character = 1.02
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    if font is not None:
        txt.data.font = font
    txt.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")
    txt.select_set(True)
    bpy.context.view_layer.objects.active = txt
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    txt.name = "ChromeText"
    txt.data.materials.append(chrome)
    xs = [v.co.x for v in txt.data.vertices]
    ys = [v.co.y for v in txt.data.vertices]
    zs = [v.co.z for v in txt.data.vertices]
    for v in txt.data.vertices:
        v.co.x -= (min(xs) + max(xs)) / 2.0
        v.co.y -= (min(ys) + max(ys)) / 2.0
        v.co.z -= min(zs)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35.0))
    rl.link(txt)

    pbm = bmesh.new()
    rl.add_box_matrix(pbm, Matrix.Translation((0.0, -0.35, 2.05)), (3.2, 1.5, 0.04))
    top_panel = rl.object_from_bmesh("SoftboxTop", pbm, warm)
    sbm = bmesh.new()
    rl.add_box_matrix(sbm, Matrix.Translation((-2.45, -1.0, 1.35)), (0.50, 1.3, 1.8))
    rl.add_box_matrix(sbm, Matrix.Translation((2.45, -1.2, 1.35)), (0.50, 1.3, 1.8))
    side_panels = rl.object_from_bmesh("SoftboxSides", sbm, cool)
    abm = bmesh.new()
    rl.add_box_matrix(abm, Matrix.Translation((-1.90, -2.2, 0.80)), (0.12, 0.04, 1.0))
    teal_panel = rl.object_from_bmesh("SoftboxTeal", abm, teal)
    bbm = bmesh.new()
    rl.add_box_matrix(bbm, Matrix.Translation((2.20, -2.4, 0.70)), (0.12, 0.04, 0.9))
    amber_panel = rl.object_from_bmesh("SoftboxAmber", bbm, amber)

    for panel in (top_panel, side_panels, teal_panel, amber_panel):
        panel["regard_float"] = True      # studio lights hang in the air on purpose

    rl.report([txt, floor, backdrop])
