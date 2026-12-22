import os
import _check as C

e = C.load("out", "edges.export.json")
fails = e["print_failures"]
text = "\n".join(fails)
C.check("four parts reported", sorted(r["object"] for r in e["print"]) == ["Good", "Inconsistent", "LooseVertex", "NonManifold"], [r["object"] for r in e["print"]])
C.check("non-manifold detected", "NonManifold" in text and "non-manifold" in text, fails)
C.check("inconsistent winding detected", "Inconsistent has inconsistent winding" in text, fails)
C.check("loose vertex detected", "LooseVertex is not closed" in text and "loose vertices" in text, fails)
C.check("good part not blamed", not any(f.startswith("Good ") for f in fails), fails)
C.check("no STL delivered", not os.path.exists(os.path.join("out", "edges.stl")), e["files"])
guide = C.text("out", "edges.md")
def row(name):
    for line in guide.splitlines():
        if line.startswith("| %s |" % name):
            return line
    return ""
C.check("guide Solid flags", row("Good").rstrip().endswith("| yes | yes |") and row("NonManifold").rstrip().endswith("| no | no |") and row("Inconsistent").rstrip().endswith("| no | no |") and row("LooseVertex").rstrip().endswith("| no | no |"), [row("Good"), row("NonManifold"), row("Inconsistent"), row("LooseVertex")])
C.check("guide banner", "STL preflight rejected" in guide, guide[:200])
C.finish()
