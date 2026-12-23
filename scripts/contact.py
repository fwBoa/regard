"""Find parts that float: visible meshes that no chain of contacts links to the floor.

Imported by render_views.py and export.py, so every render and every export runs it.
The result is advisory. A joined object counts as one part; objects are compared with
each other, never with their own loose pieces.

Anchors are the parts that reach z=0 (or the model's lowest point). From there contact
spreads from part to part. Two parts touch when their surfaces cross, come within the
tolerance, or one sits inside the solid of the other.

A part that floats on purpose is declared in the build script: ob["regard_float"] = True
"""

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MAX_PARTS = 1500            # beyond this (scatter, grass) the check is skipped, and says so
MAX_PAIRS = 20000000        # triangle pairs compared for one couple of parts
MAX_WARNINGS = 8
RAYS = (Vector((0.31, 0.52, 0.79)).normalized(), Vector((-0.67, 0.21, 0.71)).normalized(),
        Vector((0.12, -0.83, 0.54)).normalized())


class Part:
    def __init__(self, name, verts, tris, allowed):
        self.name, self.verts, self.tris, self.allowed = name, verts, tris, allowed
        self.lo, self.hi = verts.min(0), verts.max(0)
        self._tree = None

    @property
    def tree(self):
        if self._tree is None:
            self._tree = BVHTree.FromPolygons(self.verts.tolist(), self.tris.tolist(), all_triangles=True)
        return self._tree


def visible_parts(selected=False):
    parts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH" or not inst.show_self or ob.original.hide_render:
            continue
        owner = (inst.parent if inst.is_instance else ob).original
        if selected and not owner.select_get():
            continue
        name, matrix = ob.original.name, np.array(inst.matrix_world)
        allowed = bool(ob.original.get("regard_float") or owner.get("regard_float"))
        mesh = ob.to_mesh()
        if mesh is None:
            continue
        mesh.calc_loop_triangles()
        if len(mesh.loop_triangles):
            co = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", co)
            tris = np.empty(len(mesh.loop_triangles) * 3, np.int32)
            mesh.loop_triangles.foreach_get("vertices", tris)
            tris = tris.reshape(-1, 3)
            # Loose vertices are not a surface: they must not anchor a part.
            used, flat = np.unique(tris, return_inverse=True)
            world = co.reshape(-1, 3)[used] @ matrix[:3, :3].T + matrix[:3, 3]
            parts.append(Part(name, world, flat.reshape(-1, 3), allowed))
        ob.to_mesh_clear()
    seen = {}
    for part in parts:                      # instances share a name: number the repeats
        seen[part.name] = seen.get(part.name, 0) + 1
        if seen[part.name] > 1:
            part.name = "%s #%d" % (part.name, seen[part.name])
    return parts


def near_box(points, other, margin):
    return points[((points >= other.lo - margin) & (points <= other.hi + margin)).all(1)]


def segment_distances(p, d1, q, d2):
    """Shortest distance between segments p+s*d1 and q+t*d2, row by row."""
    r = p - q
    a, e = (d1 * d1).sum(1), (d2 * d2).sum(1)
    b, c, f = (d1 * d2).sum(1), (d1 * r).sum(1), (d2 * r).sum(1)
    a, e = np.maximum(a, 1e-18), np.maximum(e, 1e-18)
    denom = a * e - b * b
    s = np.where(denom > 1e-9 * a * e, np.clip((b * f - c * e) / np.maximum(denom, 1e-30), 0, 1), 0)
    t = np.clip((b * s + f) / e, 0, 1)
    s = np.clip((b * t - c) / a, 0, 1)
    return np.linalg.norm(r + s[:, None] * d1 - t[:, None] * d2, axis=1)


def edges_meet(a, b, tol):
    """Crossed bars touch without any vertex near the contact: compare the edges."""
    ta, tb = a.verts[a.tris], b.verts[b.tris]
    ta = ta[((ta.min(1) <= b.hi + tol) & (ta.max(1) >= b.lo - tol)).all(1)]
    tb = tb[((tb.min(1) <= a.hi + tol) & (tb.max(1) >= a.lo - tol)).all(1)]
    # Dense meshes always have a vertex near the contact, already tested by touch().
    if not 0 < len(ta) * len(tb) <= MAX_PAIRS:
        return False
    lo, hi = tb.min(1) - tol, tb.max(1) + tol
    for i in range(0, len(ta), 256):
        chunk = ta[i:i + 256]
        ia, ib = np.nonzero(((chunk.min(1)[:, None] <= hi) & (chunk.max(1)[:, None] >= lo)).all(2))
        for m in range(3):
            for n in range(3):
                p, q = chunk[ia, m], tb[ib, n]
                if len(p) and segment_distances(p, chunk[ia, (m + 1) % 3] - p,
                                                q, tb[ib, (n + 1) % 3] - q).min() <= tol:
                    return True
    return False


def inside(point, solid):
    """Odd number of crossings along most rays: the point is in the material."""
    votes = 0
    for ray in RAYS:
        origin, hits = Vector(point), 0
        while hits < 200:
            hit = solid.tree.ray_cast(origin, ray)
            if hit[0] is None:
                break
            hits += 1
            origin = hit[0] + ray * 1e-6
        votes += hits % 2
    return votes >= 2


def touch(a, b, tol):
    """Expects two parts whose bounding boxes already meet."""
    for one, two in ((a, b), (b, a)):
        for point in near_box(one.verts, two, tol):
            if two.tree.find_nearest(Vector(point), tol)[0] is not None:
                return True
    if a.tree.overlap(b.tree) or edges_meet(a, b, tol):
        return True
    return any((one.lo >= two.lo).all() and (one.hi <= two.hi).all() and inside(one.verts[0], two)
               for one, two in ((a, b), (b, a)))


def gap(group, others):
    """Approximate gap (vertex to surface) from a floating group to its nearest neighbour."""
    best, name = float("inf"), None
    lo, hi = np.array([o.lo for o in others]), np.array([o.hi for o in others])
    boxes = np.min([np.linalg.norm(np.maximum(0, np.maximum(p.lo - hi, lo - p.hi)), axis=1) for p in group], 0)
    for i in np.argsort(boxes):
        floor = boxes[i]
        if floor >= best:
            break
        for p in group:
            for one, two in ((p, others[i]), (others[i], p)):
                for point in one.verts[::max(1, len(one.verts) // 1500)]:
                    hit = two.tree.find_nearest(Vector(point))
                    if hit[0] is not None and hit[3] < best:
                        best, name = hit[3], others[i].name
    return best, name


def contact_report(selected=False):
    """{"parts", "tolerance_mm", "floating": [{"parts", "gap_mm", "nearest"}]}, plus "floor_gap_mm" when lifted."""
    parts = visible_parts(selected)
    report = {"parts": len(parts), "evaluated": True, "floating": []}
    if len(parts) > MAX_PARTS:
        report.update(evaluated=False, reason="more than %d parts" % MAX_PARTS)
        return report
    if not parts:
        return report
    lo, hi = np.min([p.lo for p in parts], 0), np.max([p.hi for p in parts], 0)
    # 0.5 mm covers printing clearances; 2 mm is the most a large scene may hide.
    tol = float(np.clip(0.002 * np.linalg.norm(hi - lo), 0.0005, 0.002))
    report["tolerance_mm"] = round(tol * 1000, 2)
    anchors = [p for p in parts if p.lo[2] <= max(0.0, lo[2]) + tol]
    if lo[2] > tol and not any(p.allowed for p in anchors):
        report["floor_gap_mm"] = round(float(lo[2]) * 1000, 1)

    def spread(start, pool):
        front, group = list(start), list(start)
        while front:
            current = front.pop()
            if not pool:
                break
            low, high = np.array([p.lo for p in pool]), np.array([p.hi for p in pool])
            near = ((low <= current.hi + tol) & (high >= current.lo - tol)).all(1)
            found = [p for p, close in zip(pool, near) if close and touch(current, p, tol)]
            reached = set(map(id, found))
            pool = [p for p in pool if id(p) not in reached]
            front += found
            group += found
        return group, pool

    _, left = spread(anchors, [p for p in parts if p not in anchors])
    while left:
        group, left = spread(left[:1], left[1:])
        if any(p.allowed for p in group):
            continue
        members = set(map(id, group))
        distance, nearest = gap(group, [p for p in parts if id(p) not in members])
        report["floating"].append({"parts": [p.name for p in group],
                                   "gap_mm": round(distance * 1000, 1), "nearest": nearest})
    return report


def contact_warnings(report):
    out = []
    if report.get("floor_gap_mm"):
        out.append("The model starts %.1f mm above the floor (z=0)." % report["floor_gap_mm"])
    for item in report["floating"][:MAX_WARNINGS]:
        names = ", ".join(item["parts"][:4]) + (" +%d" % (len(item["parts"]) - 4) if len(item["parts"]) > 4 else "")
        out.append("%s: floating, about %.1f mm from %s. Move it into contact, or set "
                   "ob[\"regard_float\"] = True if intended." % (names, item["gap_mm"], item["nearest"]))
    if len(report["floating"]) > MAX_WARNINGS:
        out.append("%d more floating groups are listed in the JSON report."
                   % (len(report["floating"]) - MAX_WARNINGS))
    return out


def contact_summary(report):
    if not report["evaluated"]:
        return "not checked (%s)" % report["reason"]
    if report["parts"] < 2:
        return "single part, nothing to compare"
    if report["floating"]:
        return "%d floating group(s) among %d parts" % (len(report["floating"]), report["parts"])
    return "no floating part among %d (tolerance %.2f mm)" % (report["parts"], report["tolerance_mm"])
