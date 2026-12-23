import _check as C

m = C.load("renders", "manifest.json")
ms = C.load("renders_section", "manifest.json")
ml = C.load("renders_lifted", "manifest.json")
e = C.load("out", "contact.export.json")
groups = {tuple(sorted(g["parts"])): g for g in m["contact"]["floating"]}
C.check("only the real floaters", set(groups) == {("Knob", "Shade"), ("Pebble",)}, sorted(groups))
shade = groups.get(("Knob", "Shade"), {})
C.check("gap and neighbour", C.close(shade.get("gap_mm"), 30.0, 0.2) and shade.get("nearest") == "Stand", shade)
C.check("warned without asking", sum("floating" in w for w in m["warnings"]) == 2, m["warnings"])
C.check("section does not change contact", ms["contact"] == m["contact"], ms["contact"])
C.check("export agrees with render", e["contact"] == m["contact"], e["contact"])
C.check("guide lists floaters", "## Floating parts" in C.text("out", "contact.md"), "guide")
C.check("lifted model is reported", C.close(ml["contact"]["floor_gap_mm"], 42.0, 0.1) and any("above the floor" in w for w in ml["warnings"]), (ml["contact"], ml["warnings"]))
C.finish()
