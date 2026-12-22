"""Material edge cases: linked roughness factor and faces without material."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Material warnings"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    linked = rl.material("LinkedMat", (0.60, 0.30, 0.20), roughness=0.50)
    nt = linked.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(noise.outputs["Fac"], bsdf.inputs["Roughness"])
    good = rl.material("GoodMat", (0.20, 0.50, 0.30), roughness=0.40, metallic=0.20)
    a = rl.box("LinkedCube", (-0.05, 0.0, 0.02), (0.04, 0.04, 0.04), linked)
    b = rl.box("BareCube", (0.0, 0.0, 0.02), (0.04, 0.04, 0.04), None)
    c = rl.box("GoodCube", (0.05, 0.0, 0.02), (0.04, 0.04, 0.04), good)
    rl.report([a, b, c])
