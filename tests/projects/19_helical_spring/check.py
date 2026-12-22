import os
import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
e = C.load("out", "spring.export.json")
C.check("preflight clean", e["print_ready"] is True and len(e["print"]) == 2, e["print_failures"])
parts = {r["object"]: r for r in e["print"]}
C.check("spring is one closed solid", parts["Spring"]["closed"] and parts["Spring"]["components"] == 1, parts["Spring"])
C.check("spring volume near theory", 170.0 < parts["Spring"]["volume_cm3"] < 200.0, parts["Spring"]["volume_cm3"])
C.check("spring overhang", parts["Spring"].get("overhang_ratio", 0) > 0.15, parts["Spring"].get("overhang_ratio"))
C.check("bed fits", e["checks"]["bed"]["fits"] is True, [p["object"] for p in e["checks"]["bed"]["parts"] if not p["fits"]])
ov = e["checks"]["overlap"][0]
C.check("spring tangent on pad", ov["evaluated"] and not ov["interfering"], ov)
C.check("files delivered", sorted(os.path.basename(p) for p in e["files"]) == ["spring.blend", "spring.glb", "spring.md", "spring.stl"] and all(os.path.exists(p) for p in e["files"]), e["files"])
C.check("section manifest", ms.get("section") == {"axis": "X", "offset": 0.0, "keep": "+"}, ms.get("section"))
guide = C.text("out", "spring.md")
C.check("guide parts and assembly", "| Spring |" in guide and guide.count("| yes | yes |") == 2 and "1. Check the wire diameter" in guide, "guide")
C.finish()
