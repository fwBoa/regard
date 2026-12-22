import math
import _check as C

m = C.load("renders", "manifest.json")
e = C.load("out", "tf.export.json")
sx = 0.5 * (0.05 * math.cos(math.radians(30)) + 0.04 * math.sin(math.radians(30)))
sy = 0.5 * (0.05 * math.sin(math.radians(30)) + 0.04 * math.cos(math.radians(30)))
ex_w = 0.18 - (-0.15 - sx)
ex_h = 0.05 - (-sy)
C.check("bbox with rotated and mirrored parts", C.close(m["size"][0], ex_w, 0.002) and C.close(m["size"][1], ex_h, 0.002) and C.close(m["size"][2], 0.06, 0.002), (m["size"], [ex_w, ex_h, 0.06]))
C.check("preflight clean", e["print_ready"] is True, e["print_failures"])
parts = {r["object"]: r for r in e["print"]}
C.check("un-applied scale volume", C.close(parts["BoxA"]["volume_cm3"], 48.0, 0.1), parts["BoxA"].get("volume_cm3"))
C.check("negative scale volume", C.close(parts["MirrorWedge"]["volume_cm3"], 51.96, 0.2), parts["MirrorWedge"].get("volume_cm3"))
C.check("mirrored wedge overhang", C.close(parts["MirrorWedge"].get("overhang_ratio"), 0.33717, 0.003), parts["MirrorWedge"].get("overhang_ratio"))
C.check("rotated box overhang 0", parts["RotBox"].get("overhang_ratio") == 0.0, parts["RotBox"].get("overhang_ratio"))
ov = e["checks"]["overlap"][0]
C.check("overlap with un-applied scale", ov["evaluated"] and ov["interfering"] and C.close(ov["overlap_mm3"], 6000.0, 5.0), ov)
guide = C.text("out", "tf.md")
C.check("guide all solid yes", sum(1 for l in guide.splitlines() if l.startswith("| ") and l.rstrip().endswith("| yes | yes |")) == 4, "count")
C.finish()
