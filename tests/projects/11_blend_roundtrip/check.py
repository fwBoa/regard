import os
import _check as C

e1 = C.load("out", "model.export.json")
m = C.load("renders_blend", "manifest.json")
e2 = C.load("out", "from_blend.export.json")
C.check("blend saved", os.path.exists(os.path.join("out", "model.blend")) and os.path.exists(os.path.join("out", "model.glb")), e1["files"])
C.check("shoot from blend", sorted(v["name"] for v in m["views"]) == ["back", "front", "right", "three_quarter", "top"], [v["name"] for v in m["views"]])
C.check("blend bbox and tris", C.close(m["size"][0], 0.5, 1e-4) and C.close(m["size"][1], 0.51, 1e-4) and C.close(m["size"][2], 0.45, 1e-4) and m["triangles"] == 376, (m["size"], m["triangles"]))
C.check("export from blend", len(e2["print"]) == 2 and e2["stats"]["triangles"] == 376 and not e2["warnings"], (len(e2["print"]), e2["stats"], e2["warnings"]))
guide = C.text("out", "from_blend.md")
C.check("guide from blend basename", guide.startswith("# from_blend"), guide.splitlines()[0])
C.check("guide from blend parts", "| Body |" in guide and "| Detail |" in guide, "missing parts")
sheet = os.path.join("renders_blend", "direct_sheet.png")
C.check("direct image sheet", os.path.exists(sheet) and os.path.getsize(sheet) > 1000, False)
C.finish()
