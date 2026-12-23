import os
import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
e = C.load("out", "chair.export.json")
names = sorted(r["object"] for r in e["print"])
C.check("8 parts reported", names == ["Arm_L", "Arm_R", "Backrest", "Seam_ArmL", "Seam_ArmR", "Seam_Back", "Seam_Seat", "Seat"], names)
C.check("all parts printable solids", e["print_ready"] is True and all(r["closed"] and r["components"] == 1 for r in e["print"]), e["print_failures"])
files = sorted(os.path.basename(p) for p in e["files"])
C.check("glb stl blend guide delivered", files == ["chair.blend", "chair.glb", "chair.md", "chair.stl"] and all(os.path.exists(p) for p in e["files"]), files)
parts = {r["object"]: r for r in e["print"]}
C.check("inflated seat volume", 20000.0 < parts["Seat"]["volume_cm3"] < 28000.0, parts["Seat"]["volume_cm3"])
C.check("curved bulges create overhang", 0.05 < parts["Seat"]["overhang_ratio"] < 0.45 and 0.05 < parts["Backrest"]["overhang_ratio"] < 0.45, (parts["Seat"].get("overhang_ratio"), parts["Backrest"].get("overhang_ratio")))
C.check("bed 500 fits every part", e["checks"]["bed"]["fits"] is True, [p["object"] for p in e["checks"]["bed"]["parts"] if not p["fits"]])
ov = {tuple(o["pair"]): o for o in e["checks"]["overlap"]}
C.check("seam frames tangent", ov[("Seat", "Seam_Seat")]["evaluated"] and not ov[("Seat", "Seam_Seat")]["interfering"] and ov[("Arm_R", "Seam_ArmR")]["evaluated"] and not ov[("Arm_R", "Seam_ArmR")]["interfering"], [ov[("Seat", "Seam_Seat")], ov[("Arm_R", "Seam_ArmR")]])
# Welded cushions share a small volume. Zero means a gap (floating part), too much means a fused part.
for a, b in (("Seat", "Backrest"), ("Seat", "Arm_L"), ("Seat", "Arm_R")):
    o = ov[(a, b)]
    smaller = min(parts[a]["volume_cm3"], parts[b]["volume_cm3"])
    C.check("%s touches %s" % (b, a), o["evaluated"] and 1.0 < o["overlap_cm3"] < 0.05 * smaller, o)
C.check("no floating part", m["contact"]["floating"] == [], m["contact"])
C.check("section manifest", ms.get("section") == {"axis": "X", "offset": 0.0, "keep": "+"}, ms.get("section"))
guide = C.text("out", "chair.md")
C.check("guide eight yes solids and steps", sum(1 for l in guide.splitlines() if l.startswith("| ") and l.rstrip().endswith("| yes | yes |")) == 8 and "1. Inflate Seat" in guide and "4. Bond the arm cushions" in guide, "guide")
C.check("hero written", os.path.exists(os.path.join("renders_hero", "camera.png")), False)
try:
    from PIL import Image
    im = Image.open(os.path.join("renders_hero", "camera.png")).convert("RGB")
    px = list(im.resize((80, 60)).getdata())
    teal_px = sum(1 for r, g, b in px if g > r + 12 and g > 60)
    C.check("teal vinyl visible in hero", teal_px > 150, teal_px)
except ImportError:
    pass
C.finish()
