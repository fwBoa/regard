"""Toy car: boolean wheel arches, rounded cabin, 17 single-solid parts -> printable STL."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Toy car with wheel arches"
ASSEMBLY = [
    "Press the four wheels onto the two Axles, held by the Chassis glued under the Body; they sit inside the arches with 9 mm clearance.",
    "Glue the rounded Cabin on top of the Body, centred 12 mm behind the arches.",
    "Bond the four Windows onto the cabin faces and clip the two Bumpers on the body ends.",
    "Set the two Headlights into the front face either side of the centre line.",
]

if __name__ == "__main__":
    rl.reset()
    paint = rl.material("BodyPaint", (0.72, 0.20, 0.06), roughness=0.28, metallic=0.15)
    rubber = rl.material("WheelRubber", (0.018, 0.018, 0.020), roughness=0.62)
    glass = rl.material("WindowGlass", (0.010, 0.012, 0.018), roughness=0.06)
    chrome = rl.material("BumperChrome", (0.62, 0.64, 0.66), roughness=0.25, metallic=0.90)
    lamp = rl.material("Headlight", (0.82, 0.76, 0.60), roughness=0.20,
                       emission=(1.0, 0.88, 0.68), strength=2.0)

    body = rl.box("Body", (0.0, 0.0, 0.075), (0.22, 0.10, 0.055), paint)
    for i, (x, y) in enumerate(((0.065, 0.0), (-0.065, 0.0))):
        for j, sy in enumerate((-1.0, 1.0)):
            cut = rl.cylinder("Cut_%d_%d" % (i, j), (x, sy * 0.06, 0.036), 0.045, 0.20,
                              axis="Y", verts=40, mat=None)
            mod = body.modifiers.new("Arch_%d_%d" % (i, j), "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.solver = "EXACT"
            mod.object = cut
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.select_all(action="DESELECT")
            body.select_set(True)
            bpy.ops.object.modifier_apply(modifier=mod.name)
            me = cut.data
            bpy.data.objects.remove(cut, do_unlink=True)
            bpy.data.meshes.remove(me)
    bev = body.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(30)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35.0))

    cabin = rl.box("Cabin", (-0.012, 0.0, 0.125), (0.105, 0.085, 0.045), paint, bevel=0.012)
    parts = [body, cabin]

    parts.append(rl.box("Window_Front", (0.0415, 0.0, 0.126), (0.002, 0.058, 0.018), glass))
    parts.append(rl.box("Window_Rear", (-0.0655, 0.0, 0.126), (0.002, 0.058, 0.018), glass))
    parts.append(rl.box("Window_L", (-0.012, -0.0435, 0.126), (0.060, 0.002, 0.018), glass))
    parts.append(rl.box("Window_R", (-0.012, 0.0435, 0.126), (0.060, 0.002, 0.018), glass))
    parts.append(rl.box("Bumper_Front", (0.1175, 0.0, 0.062), (0.015, 0.095, 0.018), chrome, bevel=0.002))
    parts.append(rl.box("Bumper_Rear", (-0.1175, 0.0, 0.062), (0.015, 0.095, 0.018), chrome, bevel=0.002))
    parts.append(rl.cylinder("Headlight_L", (0.112, -0.032, 0.082), 0.009, 0.004, axis="X",
                              verts=24, mat=lamp))
    parts.append(rl.cylinder("Headlight_R", (0.112, 0.032, 0.082), 0.009, 0.004, axis="X",
                              verts=24, mat=lamp))
    for name, x, y in (("Wheel_FL", 0.065, -0.058), ("Wheel_FR", 0.065, 0.058),
                       ("Wheel_RL", -0.065, -0.058), ("Wheel_RR", -0.065, 0.058)):
        parts.append(rl.cylinder(name, (x, y, 0.036), 0.036, 0.024, axis="Y", verts=40, mat=rubber))
    # The chassis carries the axles: without it the body hovers over the wheels.
    parts.append(rl.box("Chassis", (0.0, 0.0, 0.03775), (0.150, 0.080, 0.0195), rubber))
    for name, x in (("Axle_F", 0.065), ("Axle_R", -0.065)):
        parts.append(rl.cylinder(name, (x, 0.0, 0.036), 0.005, 0.136, axis="Y", verts=24, mat=chrome))
    rl.report(parts)
