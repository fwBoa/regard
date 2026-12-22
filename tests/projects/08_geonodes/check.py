import os
import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
e = C.load("out", "plate.export.json")
C.check("bbox includes GN instances", C.close(m["size"][0], 0.12, 5e-4) and C.close(m["size"][1], 0.06, 5e-4) and C.close(m["size"][2], 0.03, 5e-4), m["size"])
names = [r["object"] for r in e["print"]]
C.check("five studs reported", names.count("Studs") == 5 and "Plate" in names and len(names) == 6, names)
C.check("STL preflight clean", e["print_ready"] is True, e["print_failures"])
C.check("stats match reported parts", e["stats"]["triangles"] == sum(r["triangles"] for r in e["print"]) and e["stats"]["triangles"] > 600, (e["stats"], sum(r["triangles"] for r in e["print"])))
C.check("section ran", ms.get("section") == {"axis": "X", "offset": 0.0, "keep": "+"}, ms.get("section"))
log = C.text("logs", "section.log")
C.check("section cuts plate and middle stud", "keep x >= 0.0000 m (2 cut, 2 removed, 2 untouched)" in log,
        [l for l in log.splitlines() if "section:" in l])
C.check("section render written", os.path.exists(os.path.join("renders_section", "three_quarter.png")), False)
C.check("guide lists five studs", C.text("out", "plate.md").count("| Studs (#") == 5 and "Studs (#1)" in C.text("out", "plate.md"), C.text("out", "plate.md").count("| Studs"))
ov = {tuple(o["pair"]): o for o in e["checks"]["overlap"]}
C.check("multi-instance overlap evaluated", ov[("Plate", "Studs")]["evaluated"] and not ov[("Plate", "Studs")]["interfering"], ov[("Plate", "Studs")])
C.finish()
