"""Preflight topology edge cases: non-manifold edge, inconsistent winding, loose vertex."""
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Mesh edge cases"
ASSEMBLY = []


def make_object(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    return rl.link(ob)


if __name__ == "__main__":
    rl.reset()
    mat = rl.material("Matte", (0.6, 0.6, 0.6), roughness=0.5)

    bm = bmesh.new()
    geom = bmesh.ops.create_cube(bm, size=0.04)
    bmesh.ops.translate(bm, verts=geom["verts"], vec=(-0.12, 0.0, 0.02))
    bm.edges.ensure_lookup_table()
    edge = bm.edges[0]
    va = bm.verts.new((edge.verts[0].co.x, edge.verts[0].co.y, edge.verts[0].co.z + 0.02))
    vb = bm.verts.new((edge.verts[1].co.x, edge.verts[1].co.y, edge.verts[1].co.z + 0.02))
    bm.faces.new((edge.verts[0], edge.verts[1], vb, va))
    nonmanifold = make_object("NonManifold", bm, mat)

    bm = bmesh.new()
    geom = bmesh.ops.create_cube(bm, size=0.04)
    bmesh.ops.translate(bm, verts=geom["verts"], vec=(-0.04, 0.0, 0.02))
    bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(bm, faces=[bm.faces[0]])
    inconsistent = make_object("Inconsistent", bm, mat)

    bm = bmesh.new()
    geom = bmesh.ops.create_cube(bm, size=0.04)
    bmesh.ops.translate(bm, verts=geom["verts"], vec=(0.04, 0.0, 0.02))
    bm.verts.new((0.04, 0.0, 0.055))
    loose = make_object("LooseVertex", bm, mat)

    good = rl.box("Good", (0.12, 0.0, 0.02), (0.04, 0.04, 0.04), mat)
    rl.report([nonmanifold, inconsistent, loose, good])
