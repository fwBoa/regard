"""p05 — Gear plate: clearance shaft (0.2 mm gap) and press-fit shaft (0.2 mm overlap).

Expected: Plate/ShaftLo 0; Plate/ShaftHi = pi*(6.2^2 - 6.0^2)*10 mm3 = 76.65 mm3 = 0.0767 cm3.
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl

TITLE = "Press-fit and clearance plate"
ASSEMBLY = [
    "Press ShaftHi into the right hole from the top until it seats flush with the underside.",
    "Drop ShaftLo into the left hole: 0.2 mm radial clearance, it turns freely.",
]

if __name__ == "__main__":
    rl.reset()
    steel = rl.material("Steel", (0.55, 0.57, 0.60), roughness=0.32, metallic=0.85)
    plate = rl.box("Plate", (0.0, 0.0, 0.005), (0.080, 0.040, 0.010), steel)
    for name, x in (("HoleLo", -0.020), ("HoleHi", 0.020)):
        cut = rl.cylinder("Cut_" + name, (x, 0.0, 0.005), 0.006, 0.04, mat=None)
        mod = plate.modifiers.new("Cut_" + name, "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cut
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.select_all(action="DESELECT")
        plate.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        me = cut.data
        bpy.data.objects.remove(cut, do_unlink=True)
        bpy.data.meshes.remove(me)
    s_lo = rl.cylinder("ShaftLo", (-0.020, 0.0, 0.015), 0.0058, 0.030, mat=steel)
    s_hi = rl.cylinder("ShaftHi", (0.020, 0.0, 0.015), 0.0062, 0.030, mat=steel)
    rl.report([plate, s_lo, s_hi])
