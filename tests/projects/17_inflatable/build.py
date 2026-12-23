"""Inflatable kids armchair: pinched-seam pillows + welded seam frames, glTF/STL ready."""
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

TITLE = "Inflatable kids armchair"
ASSEMBLY = [
    "Inflate Seat, Backrest, Arm_L and Arm_R to firm pressure through their valves.",
    "Weld or glue Seam_Seat around the seat perimeter, Seam_Back on the backrest and the arm seams.",
    "Stand the backrest on the floor at the 78 degree recline and weld it to the rear seam of the seat.",
    "Bond the arm cushions along the seat sides and against the backrest.",
]


def ensure_outward(ob):
    """recalc_face_normals can leave a closed pinched shape wound inward; check signed volume."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(ob.data)
        ob.data.update()
    bm.free()
    return ob


def pillow(name, w, d, h, mat, nx=44, ny=32, transform=None, power=4.0, exponent=0.45):
    """Closed inflated cushion: pinched perimeter at z=0, plump dome above and below."""
    bm = bmesh.new()

    def place(x, y, z):
        p = Vector((x, y, z))
        return transform @ p if transform is not None else p

    grid = {}
    for i in range(nx + 1):
        u = -1.0 + 2.0 * i / nx
        au = max(0.0, 1.0 - abs(u) ** power)
        for j in range(ny + 1):
            v = -1.0 + 2.0 * j / ny
            av = max(0.0, 1.0 - abs(v) ** power)
            f = au * av
            z = (h / 2.0) * (f ** exponent) if f > 1e-6 else 0.0
            x, y = u * w / 2.0, v * d / 2.0
            on_edge = i == 0 or i == nx or j == 0 or j == ny
            vt = bm.verts.new(place(x, y, z))
            if on_edge or z <= 1e-6:
                grid[(i, j)] = (vt, vt)
            else:
                grid[(i, j)] = (vt, bm.verts.new(place(x, y, -z)))
    for i in range(nx):
        for j in range(ny):
            t = [grid[(i, j)][0], grid[(i + 1, j)][0], grid[(i + 1, j + 1)][0], grid[(i, j + 1)][0]]
            b = [grid[(i, j)][1], grid[(i, j + 1)][1], grid[(i + 1, j + 1)][1], grid[(i + 1, j)][1]]
            if len(set(t)) == 4:
                bm.faces.new(t)
            if len(set(b)) == 4:
                bm.faces.new(b)
    return ensure_outward(rl.object_from_bmesh(name, bm, mat))


def seam_frame(name, w, d, mat, sw=0.010, st=0.006, transform=None):
    """Rectangular welded seam flange around a pillow boundary at mid-plane."""
    bm = bmesh.new()

    def rect(hw, hd, z):
        corners = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
        out = []
        for x, y in corners:
            p = Vector((x, y, z))
            if transform is not None:
                p = transform @ p
            out.append(bm.verts.new(p))
        return out

    it = rect(w / 2.0, d / 2.0, st / 2.0)
    ib = rect(w / 2.0, d / 2.0, -st / 2.0)
    ot = rect(w / 2.0 + sw, d / 2.0 + sw, st / 2.0)
    ob = rect(w / 2.0 + sw, d / 2.0 + sw, -st / 2.0)
    for k in range(4):
        k2 = (k + 1) % 4
        bm.faces.new((it[k], ot[k], ot[k2], it[k2]))
        bm.faces.new((ib[k2], ob[k2], ob[k], ib[k]))
        bm.faces.new((ot[k], ob[k], ob[k2], ot[k2]))
        bm.faces.new((it[k2], ib[k2], ib[k], it[k]))
    return ensure_outward(rl.object_from_bmesh(name, bm, mat))


if __name__ == "__main__":
    rl.reset()
    teal = rl.material("VinylTeal", (0.05, 0.40, 0.36), roughness=0.20)
    seam_teal = rl.material("SeamTeal", (0.03, 0.22, 0.21), roughness=0.38)
    cream = rl.material("VinylCream", (0.76, 0.70, 0.56), roughness=0.22)
    seam_cream = rl.material("SeamCream", (0.52, 0.46, 0.34), roughness=0.40)

    # Cushions press into each other by a few millimetres: a gap here reads as a floating part.
    seat_t = Matrix.Translation((0.0, 0.0, 0.090))
    seat = pillow("Seat", 0.44, 0.40, 0.18, teal, transform=seat_t)
    seam_seat = seam_frame("Seam_Seat", 0.44, 0.40, seam_teal, transform=seat_t)

    back_t = Matrix.Translation((0.0, 0.275, 0.2455)) @ Matrix.Rotation(math.radians(78.0), 4, "X")
    back = pillow("Backrest", 0.44, 0.48, 0.14, teal, ny=44, transform=back_t)
    seam_back = seam_frame("Seam_Back", 0.44, 0.48, seam_teal, transform=back_t)

    parts = [seat, back]
    seams = [seam_seat, seam_back]
    for side, name in ((-1.0, "L"), (1.0, "R")):
        arm_t = Matrix.Translation((side * 0.285, 0.045, 0.140))
        parts.append(pillow("Arm_" + name, 0.15, 0.47, 0.28, cream, nx=24, ny=40, transform=arm_t))
        seams.append(seam_frame("Seam_Arm" + name, 0.15, 0.47, seam_cream, transform=arm_t))
    rl.report(parts + seams)
