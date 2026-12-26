"""A block whose name leaves the Latin alphabet, rendered into folders with spaces and accents."""
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0, 0, 0.05))
bpy.context.object.name = "Pièce Ω 木"
print("built", bpy.context.object.name)
