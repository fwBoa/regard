"""Small turntable prop to test --orbit frames and --name tagging."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Turntable prop"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    a = rl.material("Orange", (0.72, 0.22, 0.05), roughness=0.35, metallic=0.2)
    b = rl.material("Cream", (0.70, 0.67, 0.58), roughness=0.45)
    rl.box("Base", (0.0, 0.0, 0.015), (0.10, 0.10, 0.03), a, bevel=0.004)
    rl.cylinder("Column", (0.0, 0.0, 0.08), 0.015, 0.10, mat=b, bevel=0.002)
    rl.sphere("Head", (0.0, 0.0, 0.16), 0.035, a, squash=(1.0, 0.7, 1.0), segs=32, rings=16)
    rl.report([bpy.data.objects.get(n) for n in ("Base", "Column", "Head")])
