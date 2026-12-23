"""Contact calibration: parts that touch in awkward ways, next to parts that really float."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

if __name__ == "__main__":
    rl.reset()
    grey = rl.material("Grey", (0.35, 0.37, 0.37))
    red = rl.material("Red", (0.70, 0.12, 0.06))
    parts = []

    def box(name, center, dims, mat=grey):
        parts.append(rl.box(name, center, dims, mat))
        return parts[-1]

    # Touching: crossed bars share a face area with no vertex near it.
    box("Bar_X", (-0.45, 0, 0.01), (0.20, 0.02, 0.02))
    box("Bar_Y", (-0.45, 0, 0.03), (0.02, 0.20, 0.02))
    # Touching: a printing clearance is not a floating part.
    box("Fit_Base", (-0.20, 0, 0.02), (0.08, 0.08, 0.04))
    box("Fit_Lid", (-0.20, 0, 0.0503), (0.08, 0.08, 0.02))
    # Touching: buried in the material of another solid.
    box("Block", (0.0, 0, 0.05), (0.10, 0.10, 0.10))
    box("Insert", (0.0, 0, 0.05), (0.02, 0.02, 0.02))
    # Floating: a pair 30 mm above its base, reported as one group.
    box("Stand", (0.20, 0, 0.02), (0.08, 0.08, 0.04))
    box("Shade", (0.20, 0, 0.09), (0.08, 0.08, 0.04), red)
    box("Knob", (0.20, 0, 0.12), (0.02, 0.02, 0.02), red)
    # Floating: loose in a cavity, even though its bounding box is inside the shell.
    shell = box("Shell", (0.40, 0, 0.06), (0.12, 0.12, 0.12))
    solid = shell.modifiers.new("Wall", "SOLIDIFY")
    solid.thickness, solid.offset = 0.01, -1.0
    box("Pebble", (0.40, 0, 0.06), (0.03, 0.03, 0.03), red)
    # Floating on purpose.
    halo = box("Halo", (0.0, 0, 0.20), (0.10, 0.10, 0.01))
    halo["regard_float"] = True
    rl.report(parts)
