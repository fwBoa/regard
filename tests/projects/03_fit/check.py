import _check as C

e = C.load("out", "fit.export.json")
ov = {tuple(o["pair"]): o for o in e["checks"]["overlap"]}
C.check("clearance 0.2 mm", ov[("Plate", "ShaftLo")]["evaluated"] and not ov[("Plate", "ShaftLo")]["interfering"], ov[("Plate", "ShaftLo")])
hi = ov[("Plate", "ShaftHi")]
C.check("press-fit ~76.65 mm3", hi["evaluated"] and hi["interfering"] and C.close(hi["overlap_mm3"], 76.65, 1.0), hi)
rev = ov[("ShaftHi", "Plate")]
C.check("order independent", rev["evaluated"] and C.close(rev["overlap_mm3"], hi["overlap_mm3"], 0.01), rev)
for pair in (("ShaftHi", "ShaftHi"), ("Plate", "Plate")):
    o = ov[pair]
    C.check("self pair rejected %s" % (pair[0],), o["evaluated"] is False and "different" in o["reason"], o)
guide = C.text("out", "fit.md")
C.check("guide explains self pair", "needs two different parts" in guide, "missing")
C.check("guide flags press-fit", "interfere" in guide and "needs two different parts" in guide, "missing")
C.finish()
