import os
import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
e = C.load("out", "car.export.json")
C.check("bbox", C.close(m["size"][0], 0.25, 0.01) and C.close(m["size"][1], 0.14, 0.01) and C.close(m["size"][2], 0.1475, 0.01), m["size"])
C.check("17 solid printable parts", e["print_ready"] is True and len(e["print"]) == 17 and all(r["closed"] and r["components"] == 1 for r in e["print"]), e["print_failures"])
files = sorted(os.path.basename(p) for p in e["files"])
C.check("delivers glb stl blend and guide", files == ["car.blend", "car.glb", "car.md", "car.stl"] and all(os.path.exists(p) for p in e["files"]), files)
parts = {r["object"]: r for r in e["print"]}
C.check("wheel overhang 10%", C.close(parts["Wheel_FL"]["overhang_ratio"], 0.10, 0.004), parts["Wheel_FL"].get("overhang_ratio"))
C.check("body arches create overhang", parts["Body"]["overhang_ratio"] > 0.05, parts["Body"].get("overhang_ratio"))
bed = {p["object"]: p for p in e["checks"]["bed"]["parts"]}
C.check("all parts fit 220 bed", e["checks"]["bed"]["fits"] is True, [k for k, v in bed.items() if not v["fits"]])
ov = {tuple(o["pair"]): o for o in e["checks"]["overlap"]}
for pair in (("Body", "Wheel_FL"), ("Body", "Wheel_RL"), ("Cabin", "Body")):
    C.check("no interference %s/%s" % pair, ov[pair]["evaluated"] and not ov[pair]["interfering"], ov[pair])
C.check("no floating part", m["contact"]["floating"] == [], m["contact"])
C.check("section manifest", ms.get("section") == {"axis": "Y", "offset": 0.0, "keep": "+"}, ms.get("section"))
guide = C.text("out", "car.md")
C.check("guide lists 17 yes solids", sum(1 for l in guide.splitlines() if l.startswith("| ") and l.rstrip().endswith("| yes | yes |")) == 17, "count")
C.check("guide has assembly steps", "1. Press the four wheels" in guide and "4. Set the two Headlights" in guide, "assembly")
C.finish()
