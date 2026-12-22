import json
import os
import _check as C

mo = C.load("renders_orbit", "manifest.json")
cn = C.load("renders_named", "manifest.json")
C.check("orbit manifest", mo["orbit"] == 6 and len(mo["views"]) == 6, (mo["orbit"], len(mo["views"])))
C.check("orbit frames written", all(os.path.exists(os.path.join("renders_orbit", "frames", "frame_%03d.png" % i)) for i in range(6)), False)
names = sorted(v["name"] for v in cn["views"])
C.check("named views", names == ["front", "top"], names)
bases = sorted(os.path.basename(v["path"]) for v in cn["views"])
C.check("name tag in filenames", bases == ["hero_front.png", "hero_top.png"], bases)
C.check("named sheet exists", os.path.exists(os.path.join("renders_named", "sheet.png")), False)
C.check("tag in manifest", cn.get("tag") == "hero", cn.get("tag"))
mx = C.load("renders_section_orbit", "manifest.json")
C.check("orbit with section", mx["orbit"] == 3 and len(mx["views"]) == 3 and mx.get("section") == {"axis": "X", "offset": 0.0, "keep": "+"}, (mx["orbit"], mx.get("section")))
C.check("orbit section frames", all(os.path.exists(os.path.join("renders_section_orbit", "frames", "frame_%03d.png" % i)) for i in range(3)), False)
C.finish()
