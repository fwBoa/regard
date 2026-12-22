"""p07 — Tiny jewellery: ring 5 mm OD, 2 mm tall, and a 1.6 mm bead."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl

TITLE = "Tiny ring and bead"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    gold = rl.material("Gold", (0.85, 0.60, 0.18), roughness=0.25, metallic=1.0)
    gem = rl.material("Gem", (0.05, 0.35, 0.45), roughness=0.05)
    ring = rl.lathe("Ring", [(0.0015, 0.0), (0.0025, 0.0), (0.0025, 0.002), (0.0015, 0.002)],
                    gold, segs=48)
    bead = rl.sphere("Bead", (0.002, 0.0, 0.002 + 0.0008), 0.0008, gem, segs=24, rings=12)
    rl.report([ring, bead])
