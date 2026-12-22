"""p08 — Preflight failure cases: open tube, inverted winding, twin shells, plus one good part."""
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl

TITLE = "Preflight failure cases"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    mat = rl.material("Matte", (0.6, 0.6, 0.6), roughness=0.5)
    good = rl.box("Good", (0.0, 0.0, 0.02), (0.04, 0.04, 0.04), mat)

    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=24,
                          radius1=0.015, radius2=0.015, depth=0.04,
                          matrix=Matrix.Translation((0.08, 0.0, 0.02)))
    open_tube = rl.object_from_bmesh("OpenTube", bm, mat)

    inverted = rl.box("Inverted", (-0.08, 0.0, 0.02), (0.04, 0.04, 0.04), mat)
    fbm = bmesh.new()
    fbm.from_mesh(inverted.data)
    bmesh.ops.reverse_faces(fbm, faces=fbm.faces[:])
    fbm.to_mesh(inverted.data)
    fbm.free()
    inverted.data.update()

    tbm = bmesh.new()
    bmesh.ops.create_cube(tbm, size=1.0, matrix=Matrix.Translation((0.03, 0.08, 0.02))
                          @ Matrix.Diagonal((0.04, 0.04, 0.04, 1.0)))
    bmesh.ops.create_cube(tbm, size=1.0, matrix=Matrix.Translation((0.09, 0.08, 0.02))
                          @ Matrix.Diagonal((0.04, 0.04, 0.04, 1.0)))
    twin = rl.object_from_bmesh("TwinShells", tbm, mat)
    rl.report([good, open_tube, inverted, twin])
