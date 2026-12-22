"""Hidden reference object must stay out of renders, exports, checks and guide."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Hidden reference"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    mat = rl.material("Part", (0.6, 0.62, 0.64), roughness=0.4, metallic=0.3)
    part = rl.box("Part", (0.0, 0.0, 0.025), (0.05, 0.05, 0.05), mat)
    ref = rl.box("Reference", (0.15, 0.0, 0.06), (0.12, 0.12, 0.12), mat)
    ref.hide_render = True
    rl.report([part])
