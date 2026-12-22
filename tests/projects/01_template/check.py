import os
import _check as C

m = C.load("renders", "manifest.json")
e = C.load("out", "model.export.json")
C.check("default views", sorted(v["name"] for v in m["views"]) == ["back", "front", "right", "three_quarter", "top"], sorted(v["name"] for v in m["views"]))
C.check("bbox size", C.close(m["size"][0], 0.5, 1e-4) and C.close(m["size"][1], 0.51, 1e-4) and C.close(m["size"][2], 0.45, 1e-4), m["size"])
C.check("triangles 376", m["triangles"] == 376, m["triangles"])
C.check("no warnings", m["warnings"] == [], m["warnings"])
C.check("export print_ready", e["print_ready"] is True and e["print_failures"] == [], e["print_failures"])
C.check("export files", sorted(os.path.basename(p) for p in e["files"]) == ["model.blend", "model.glb", "model.stl"], e["files"])
C.check("two solid parts", len(e["print"]) == 2 and all(r["closed"] and r["components"] == 1 for r in e["print"]), [(r["object"], r["closed"], r["components"]) for r in e["print"]])
C.check("stats match", e["stats"]["triangles"] == m["triangles"], (e["stats"]["triangles"], m["triangles"]))
C.CHECKS and C.finish()
