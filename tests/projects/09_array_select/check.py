import os
import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
e = C.load("out", "all.export.json")
es = C.load("out", "sel.export.json")
C.check("bbox includes array", C.close(m["size"][0], 0.275, 5e-4) and C.close(m["size"][1], 0.10, 5e-4) and C.close(m["size"][2], 0.12, 5e-4), m["size"])
names = sorted(r["object"] for r in e["print"])
C.check("full export reports 3 parts", names == ["Post", "Shelf", "Slats"], names)
slats = [r for r in e["print"] if r["object"] == "Slats"][0]
C.check("array evaluated as 8 components", slats["components"] == 8 and slats["closed"], (slats["components"], slats["closed"]))
ov = {tuple(o["pair"]): o for o in e["checks"]["overlap"]}
C.check("slats tangent on shelf", ov[("Shelf", "Slats")]["evaluated"] and not ov[("Shelf", "Slats")]["interfering"], ov[("Shelf", "Slats")])
C.check("section manifest", ms.get("section") == {"axis": "X", "offset": 0.1, "keep": "+"}, ms.get("section"))
sel_names = sorted(r["object"] for r in es["print"])
C.check("--selected exports only selected", sel_names == ["Post", "Shelf"] and es["print_ready"] is True, (sel_names, es["print_failures"]))
C.check("--selected delivers STL", any(p.endswith("sel.stl") for p in es["files"]) and os.path.exists(os.path.join("out", "sel.stl")), es["files"])
guide = C.text("out", "sel.md")
C.check("selected guide has 2 parts", "| Shelf |" in guide and "| Post |" in guide and "| Slats |" not in guide, "rows")
part_tris = sum(r["triangles"] for r in es["print"])
C.check("selected stats match printed parts", es["stats"]["triangles"] == part_tris, (es["stats"]["triangles"], part_tris))
eo = C.load("out", "sel_ov.export.json")
ov_sel = eo["checks"]["overlap"][0]
C.check("selected overlap skips unselected", ov_sel["evaluated"] is False and ov_sel["reason"] == "Slats is not selected", ov_sel)
C.check("selected overlap guide reason", "Slats is not selected" in C.text("out", "sel_ov.md"), "missing reason")
eb = C.load("out", "sel_blend.export.json")
C.check("selected blend warning", any("the .blend keeps the whole scene" in w for w in eb["warnings"]), eb["warnings"])
C.check("selected blend parts filtered", sorted(r["object"] for r in eb["print"]) == ["Post", "Shelf"], [r["object"] for r in eb["print"]])
C.check("selected blend files", any(p.endswith("sel_blend.blend") for p in eb["files"]) and os.path.exists(os.path.join("out", "sel_blend.blend")), eb["files"])
C.finish()
