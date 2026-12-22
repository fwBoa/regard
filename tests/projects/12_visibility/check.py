import os
import _check as C

m = C.load("renders", "manifest.json")
e = C.load("out", "part.export.json")
C.check("render bbox ignores hidden", C.close(m["size"][0], 0.05, 1e-4) and C.close(m["size"][2], 0.05, 1e-4), m["size"])
C.check("render triangles hidden ignored", m["triangles"] == 12, m["triangles"])
names = [r["object"] for r in e["print"]]
C.check("export ignores hidden", names == ["Part"], names)
C.check("export clean", e["print_ready"] is True and e["stats"]["triangles"] == 12, (e["print_failures"], e["stats"]))
ov = e["checks"]["overlap"][0]
C.check("overlap hidden not found", ov["evaluated"] is False and "no visible mesh named Reference" in ov["reason"], ov)
guide = C.text("out", "part.md")
C.check("guide parts hide reference", "| Part |" in guide and "| Reference |" not in guide, "Reference leaked")
e2 = C.load("out", "part_glb.export.json")
C.check("glb-only report ignores hidden", [r["object"] for r in e2["print"]] == ["Part"] and e2["stats"]["triangles"] == 12, [r["object"] for r in e2["print"]])
C.check("STL delivered", os.path.exists(os.path.join("out", "part.stl")), e["files"])
C.finish()
