"""Helical compression spring swept with parallel transport, on a base pad."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Helical compression spring"
ASSEMBLY = [
    "Check the wire diameter and 45 mm outer radius against the bore before fitting.",
    "Seat the spring on the BasePad; the ground coil end sits flat on the pad.",
]


def add_tube(bm, centers, radius, segs=12):
    centers = [Vector(c) for c in centers]
    n = len(centers)
    tangents = []
    for i in range(n):
        if i == 0:
            t = centers[1] - centers[0]
        elif i == n - 1:
            t = centers[-1] - centers[-2]
        else:
            t = centers[i + 1] - centers[i - 1]
        tangents.append(t.normalized())
    t0 = tangents[0]
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    n1 = t0.cross(ref).normalized()
    prev = t0
    rings = []
    for i, t in enumerate(tangents):
        if i > 0:
            axis = prev.cross(t)
            if axis.length > 1e-9:
                n1 = Matrix.Rotation(prev.angle(t), 3, axis.normalized()) @ n1
            n1 = (n1 - t * n1.dot(t)).normalized()
        n2 = t.cross(n1).normalized()
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new(centers[i] + (n1 * math.cos(a) + n2 * math.sin(a)) * radius))
        rings.append(ring)
        prev = t
    for i in range(n - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def ensure_outward(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(ob.data)
        ob.data.update()
    bm.free()
    return ob


if __name__ == "__main__":
    rl.reset()
    steel = rl.material("SpringSteel", (0.58, 0.60, 0.63), roughness=0.28, metallic=0.90)
    pad_mat = rl.material("PadSteel", (0.10, 0.11, 0.12), roughness=0.40, metallic=0.60)
    pad_h = 0.006
    pad = rl.cylinder("BasePad", (0.0, 0.0, pad_h / 2.0), 0.070, pad_h, mat=pad_mat, bevel=0.002)

    radius = 0.045
    wire = 0.006
    turns = 6
    pitch = 0.020
    steps = turns * 32
    centers = []
    for i in range(steps + 1):
        t = i / float(steps)
        ang = 2.0 * math.pi * turns * t
        centers.append((radius * math.cos(ang), radius * math.sin(ang),
                        pad_h + wire + t * turns * pitch))
    bm = bmesh.new()
    add_tube(bm, centers, wire, segs=12)
    spring = ensure_outward(rl.object_from_bmesh("Spring", bm, steel))
    rl.report([pad, spring])
