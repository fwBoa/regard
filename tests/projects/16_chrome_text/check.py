import os
import _check as C

m = C.load("renders", "manifest.json")
mh = C.load("renders_hero", "manifest.json")
e = C.load("out", "chrome.export.json")
C.check("text mesh in manifest", m["triangles"] > 5000, m["triangles"])
C.check("no material warnings", not any("material" in w for w in m["warnings"]) and e["warnings"] == [], (m["warnings"], e["warnings"]))
names = sorted(r["object"] for r in e["print"])
C.check("parts reported", names == ["Backdrop", "ChromeText", "Floor", "SoftboxAmber", "SoftboxSides", "SoftboxTeal", "SoftboxTop"], names)
C.check("glb and blend delivered", sorted(os.path.basename(p) for p in e["files"]) == ["chrome.blend", "chrome.glb", "chrome.md"] and all(os.path.exists(p) for p in e["files"]), e["files"])
C.check("hero camera view", [v["name"] for v in mh["views"]] == ["camera"] and os.path.exists(os.path.join("renders_hero", "camera.png")), mh["views"])
try:
    from PIL import Image
    im = Image.open(os.path.join("renders_hero", "camera.png")).convert("L")
    w, h = im.size
    px = list(im.getdata())
    bright = sum(1 for v in px if v > 200)
    mean = sum(px) / float(len(px))
    C.check("chrome highlights present", bright > 500 and 8 < mean < 245, (bright, round(mean, 1)))
except ImportError:
    pass
guide = C.text("out", "chrome.md")
C.check("guide lists ChromeText", "| ChromeText |" in guide, "missing row")
C.finish()
