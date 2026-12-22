import _check as C

def ratios(path):
    d = C.load(path)
    return {p["object"]: p["overhang_ratio"] for p in d["checks"]["overhang"]["parts"]}

r45 = ratios("out/o45.export.json")
r30 = ratios("out/o30.export.json")
C.check("Wedge60 0% both thresholds", r45.get("Wedge60") == 0.0 and r30.get("Wedge60") == 0.0, (r45.get("Wedge60"), r30.get("Wedge60")))
C.check("Wedge45 excluded at 45", r45.get("Wedge45") == 0.0, r45.get("Wedge45"))
C.check("Wedge45 counted at 30", C.close(r30.get("Wedge45"), 0.33561, 0.002), r30.get("Wedge45"))
C.check("Wedge30 ratio", C.close(r45.get("Wedge30"), 0.33717, 0.002) and C.close(r30.get("Wedge30"), 0.33717, 0.002), (r45.get("Wedge30"), r30.get("Wedge30")))
C.check("Ball ratio 45", C.close(r45.get("Ball"), 0.14645, 0.001), r45.get("Ball"))
C.check("Ball ratio 30", C.close(r30.get("Ball"), 0.25, 0.001), r30.get("Ball"))
C.finish()
