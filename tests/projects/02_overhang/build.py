"""p02 — Overhang calibration: wedges with known underside slopes and a sphere.

Expected overhang ratio (faces steeper than 45 deg from vertical, base excluded):
  Wedge60 (φ=30°)  0
  Wedge45 (φ=45°)  0 at strict >45, 41.42% at 30°
  Wedge30 (φ=60°)  0.42265
  Ball    sphere   0.14645 at 45°, 0.25 at 30°
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl

TITLE = "Overhang calibration shapes"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    mat = rl.material("Matte", (0.72, 0.72, 0.70), roughness=0.5)
    depth = 0.05

    def wedge(name, x0, slope_deg, length=0.04):
        h = length * math.tan(math.radians(slope_deg))
        return rl.prism_y(name, [(x0, 0.0), (x0, h), (x0 + length, h)], 0.0, depth, mat)

    parts = [
        wedge("Wedge60", -0.22, 60.0, 0.04),
        wedge("Wedge45", -0.09, 45.0, 0.04),
        wedge("Wedge30", 0.04, 30.0, 0.06),
        rl.sphere("Ball", (0.24, 0.025, 0.03), 0.03, mat, segs=48, rings=24),
    ]
    rl.report(parts)
