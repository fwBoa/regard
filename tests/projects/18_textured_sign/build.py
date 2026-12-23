"""Textured sign: UV-mapped Image Texture base colour next to a procedural roughness material."""
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Textured REGARD sign"
ASSEMBLY = []


def uv_panel(name, w, h, t, mat):
    bm = bmesh.new()
    x0, x1 = -w / 2, w / 2
    z0, z1 = -h / 2, h / 2
    y0, y1 = -t / 2, t / 2
    v = [bm.verts.new((x, y, z)) for y in (y0, y1) for z in (z0, z1) for x in (x0, x1)]
    # 0=(x0,z0,y0) 1=(x1,z0,y0) 2=(x0,z1,y0) 3=(x1,z1,y0) then same y1: 4..7
    faces = [
        (v[0], v[2], v[3], v[1]),   # front -Y
        (v[4], v[5], v[7], v[6]),   # back +Y
        (v[0], v[1], v[5], v[4]),   # z0
        (v[1], v[3], v[7], v[5]),   # x1
        (v[3], v[2], v[6], v[7]),   # z1
        (v[2], v[0], v[4], v[6]),   # x0
    ]
    for f in faces:
        bm.faces.new(f)
    uv = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        for loop in face.loops:
            co = loop.vert.co
            loop[uv].uv = ((co.x - x0) / w, (co.z - z0) / h)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return rl.object_from_bmesh(name, bm, mat)


if __name__ == "__main__":
    rl.reset()
    steel = rl.material("FrameSteel", (0.045, 0.048, 0.052), roughness=0.42, metallic=0.55)

    image = bpy.data.images.load(os.path.join(HERE, "sign.png"))
    img_mat = bpy.data.materials.new("ImageMat")
    img_mat.use_nodes = True
    bsdf = img_mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Metallic"].default_value = 0.0
    tex = img_mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    img_mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    proc = rl.material("ProceduralMat", (0.30, 0.32, 0.34), roughness=0.50, metallic=0.3)
    noise = proc.node_tree.nodes.new("ShaderNodeTexNoise")
    proc.node_tree.links.new(noise.outputs["Fac"], proc.node_tree.nodes["Principled BSDF"].inputs["Roughness"])

    base = rl.box("Base", (0.0, 0.0, 0.010), (0.56, 0.18, 0.02), steel, bevel=0.004)
    parts = [base]
    for sx in (-0.18, 0.18):
        parts.append(rl.cylinder("Post_%s" % ("L" if sx < 0 else "R"), (sx, 0.0, 0.075), 0.010, 0.11,
                                 mat=steel, verts=24))
    frame = rl.box("Backboard", (0.0, 0.0, 0.270), (0.52, 0.015, 0.28), steel, bevel=0.006)
    parts.append(frame)
    panel = uv_panel("ImagePanel", 0.48, 0.24, 0.004, img_mat)
    panel.location = (0.0, -0.0095, 0.270)
    rl.link(panel)
    parts.append(panel)
    trim = rl.box("ProceduralTrim", (0.0, -0.0125, 0.140), (0.30, 0.010, 0.012), proc, bevel=0.002)
    parts.append(trim)
    rl.report(parts)
