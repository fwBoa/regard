import os
import _check as C

bad = C.load("out", "bad.export.json")
C.check("bad print_ready false", bad["print_ready"] is False, bad["print_ready"])
C.check("three preflight failures", len(bad["print_failures"]) == 3, bad["print_failures"])
delivered = [p for p in bad["files"] if p.endswith((".stl", ".glb", ".blend"))]
C.check("no model file delivered on rejection", not delivered and not os.path.exists(os.path.join("out", "bad.stl")), bad["files"])
guide = C.text("out", "bad.md")
C.check("guide rejection banner", "STL preflight rejected" in guide and "no files were delivered" in guide, guide[:200])
def row(name):
    for line in guide.splitlines():
        if line.startswith("| %s |" % name):
            return line
    return ""
C.check("guide Solid Good yes", row("Good").rstrip().endswith("| yes | yes |"), row("Good"))
C.check("guide Solid OpenTube no", row("OpenTube").rstrip().endswith("| no | no |"), row("OpenTube"))
C.check("guide Solid Inverted no", row("Inverted").rstrip().endswith("| no | no |"), row("Inverted"))
C.check("guide TwinShells solid but not single-solid", row("TwinShells").rstrip().endswith("| yes | no |"), row("TwinShells"))
allow = C.load("out", "bad_allow.export.json")
C.check("allow-broken delivers STL", any(p.endswith(".stl") for p in allow["files"]) and os.path.exists(os.path.join("out", "bad_allow.stl")), allow["files"])
C.check("allow-broken keeps failures", allow["print_ready"] is False and len(allow["print_failures"]) == 3, allow["print_failures"])
C.finish()
