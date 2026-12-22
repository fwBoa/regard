import _check as C

m = C.load("renders", "manifest.json")
e = C.load("out", "mat.export.json")
C.check("render warns bare faces", "BareCube: 6 of 6 faces without an assigned material." in m["warnings"], m["warnings"])
C.check("render faces_without_material", m["faces_without_material"] == {"BareCube": 6}, m["faces_without_material"])
C.check("render does not warn linked roughness", not any("LinkedCube" in w for w in m["warnings"]), m["warnings"])
C.check("export warns linked roughness", any("LinkedMat: Roughness is linked to a procedural node" in w for w in e["warnings"]), e["warnings"])
C.check("single export warning", len(e["warnings"]) == 1, e["warnings"])
bare = [r for r in e["print"] if r["object"] == "BareCube"][0]
C.check("export reports bare faces", bare["faces_without_material"] == 6, bare["faces_without_material"])
C.check("glb still delivered", any(p.endswith(".glb") for p in e["files"]) and e["print_ready"] is None, e["files"])
guide = C.text("out", "mat.md")
C.check("guide lists three solid parts", sum(1 for l in guide.splitlines() if l.startswith("| ") and l.rstrip().endswith("| yes | yes |")) == 3, "count")
C.finish()
