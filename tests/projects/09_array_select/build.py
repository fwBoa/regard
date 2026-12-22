"""Array modifier slats + --selected export, section and overlap probes."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Array slat shelf"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    wood = rl.material("Oak", (0.30, 0.18, 0.09), roughness=0.50)
    shelf = rl.box("Shelf", (0.105, 0.0, 0.010), (0.24, 0.10, 0.02), wood, bevel=0.002)
    slats = rl.box("Slats", (0.0, 0.0, 0.070), (0.016, 0.08, 0.10), wood)
    mod = slats.modifiers.new("Array", "ARRAY")
    mod.count = 8
    mod.use_relative_offset = False
    mod.use_constant_offset = True
    mod.constant_offset_displace = (0.03, 0.0, 0.0)
    post = rl.box("Post", (0.25, 0.0, 0.060), (0.02, 0.04, 0.12), wood, bevel=0.002)
    bpy.ops.object.select_all(action="DESELECT")
    shelf.select_set(True)
    post.select_set(True)
    bpy.context.view_layer.objects.active = shelf
    rl.report([shelf, slats, post])
