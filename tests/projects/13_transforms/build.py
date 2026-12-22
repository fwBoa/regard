"""Un-applied non-uniform scale, negative scale mirror, rotated object and overlap volume."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Transform edge cases"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    steel = rl.material("Steel", (0.55, 0.57, 0.60), roughness=0.35, metallic=0.80)

    # BoxA: unit cube mesh with an un-applied non-uniform object scale (0.04 x 0.02 x 0.06)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.03))
    box_a = bpy.context.object
    box_a.name = "BoxA"
    box_a.scale = (0.04, 0.02, 0.06)
    box_a.data.materials.append(steel)
    rl.link(box_a)

    # MirrorWedge: Wedge30 mirrored with a negative X scale and translated
    length = 0.06
    height = length * math.tan(math.radians(30.0))
    mirror = rl.prism_y("MirrorWedge", [(0.0, 0.0), (0.0, height), (length, height)],
                        0.0, 0.05, steel)
    mirror.scale = (-1.0, 1.0, 1.0)
    mirror.location.x = 0.18

    # RotBox: box rotated 30 degrees about Z around its own centre
    rot = rl.box("RotBox", (-0.15, 0.0, 0.01), (0.05, 0.04, 0.02), steel)
    rot.rotation_euler = (0.0, 0.0, math.radians(30.0))

    # Rail overlaps BoxA by 0.015 x 0.020 x 0.020 m = 6000 mm3
    rail = rl.box("Rail", (0.015, 0.0, 0.01), (0.02, 0.04, 0.02), steel)
    rl.report([box_a, mirror, rot, rail])
