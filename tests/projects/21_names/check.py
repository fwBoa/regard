import os

import _check as C

out = "rendus d'été 木"
m = C.load(out, "manifest.json")
C.check("render in accented folder", os.path.exists(os.path.join(out, "front.png")))
C.check("contact sheet stitched", os.path.exists(os.path.join(out, "sheet.png")))
C.check("name reaches the manifest", any("Pièce Ω 木" in w for w in m["warnings"]), m["warnings"], "bare faces warning")
photo = C.load("vue photo", "manifest.json")
C.check("--out= and --views= accepted", [v["name"] for v in photo["views"]] == ["camera"],
        [v["name"] for v in photo["views"]], ["camera"])
base = os.path.join("pièces à imprimer", "bloc 木")
e = C.load(base + ".export.json")
C.check("print ready", e["print_ready"] is True, e.get("print_failures"), [])
C.check("object name kept", [p["object"] for p in e["print"]] == ["Pièce Ω 木"],
        [p["object"] for p in e["print"]], ["Pièce Ω 木"])
for ext in (".glb", ".stl", ".blend", ".md"):
    C.check("wrote " + ext, os.path.exists(base + ext))
C.finish()
