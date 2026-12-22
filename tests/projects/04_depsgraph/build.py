"""Curves/text, collection instances and a mesh in one scene; camera view check."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Depsgraph mix"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    silver = rl.material("Silver", (0.62, 0.64, 0.66), roughness=0.30, metallic=0.80)
    gold = rl.material("Gold", (0.80, 0.55, 0.15), roughness=0.25, metallic=1.0)
    plate = rl.box("Plate", (0.0, 0.0, 0.004), (0.20, 0.06, 0.008), silver, bevel=0.001)

    bpy.ops.object.text_add(location=(0.012, 0.0, 0.008))
    txt = bpy.context.object
    txt.name = "Label"
    txt.data.body = "HI"
    txt.data.size = 0.020
    txt.data.extrude = 0.0015
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.materials.append(gold)

    bpy.ops.curve.primitive_bezier_circle_add(radius=0.008, location=(-0.075, 0.0, 0.008))
    ring = bpy.context.object
    ring.name = "Ring"
    ring.data.extrude = 0.002
    ring.data.bevel_depth = 0.0004
    ring.data.materials.append(gold)

    src = bpy.data.collections.new("PegSource")
    bpy.context.scene.collection.children.link(src)
    peg = rl.cylinder("PegMesh", (0.0, 0.0, 0.010), 0.006, 0.020, mat=silver)
    for c in list(peg.users_collection):
        c.objects.unlink(peg)
    src.objects.link(peg)
    bpy.context.scene.collection.children.unlink(src)
    for name, x in (("Peg_A", 0.065), ("Peg_B", 0.085)):
        inst = bpy.data.objects.new(name, None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = src
        inst.location = (x, 0.0, 0.008)
        bpy.context.scene.collection.objects.link(inst)
    rl.report([plate])
