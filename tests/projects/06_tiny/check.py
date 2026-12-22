import os
import _check as C

e = C.load("out", "ring.export.json")
C.check("tiny parts solid", e["print_ready"] is True and all(r["closed"] for r in e["print"]), e["print_failures"])
guide = C.text("out", "ring.md")
C.check("ring precision", "| Ring | 5 × 5 × 2 | 0.025 | 0.03 |" in guide, [l for l in guide.splitlines() if l.startswith("| Ring |")])
C.check("bead precision", "| Bead | 1.6 × 1.6 × 1.6 | 0.0021 | 0.0030 |" in guide, [l for l in guide.splitlines() if l.startswith("| Bead |")])
C.check("bead overhang area shown", "| Bead | 12.9% | 0.01 |" in guide, [l for l in guide.splitlines() if l.startswith("| Bead | 12.9")])
C.check("spaced/unicode path export", os.path.exists(os.path.join("out", "é space", "ring.glb")), False)
sheet = os.path.join("renders", "tiny_sheet.png")
C.check("tiny sheet written", os.path.exists(sheet), False)
try:
    from PIL import Image
    im = Image.open(sheet).convert("RGB")
    C.check("tiny sheet width 100", im.width == 100, im.size)
    w, h = im.size
    px = im.load()
    footer = [(x, y) for y in range(h - 60, h) for x in range(w) if max(px[x, y]) > 80]
    C.check("footer drawn inside sheet", bool(footer), len(footer))
    if footer:
        xs = [p[0] for p in footer]
        C.check("footer not clipped", min(xs) >= 1 and max(xs) <= w - 2, (min(xs), max(xs)))
except ImportError:
    pass
C.finish()
