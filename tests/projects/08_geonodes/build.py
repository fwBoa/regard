"""Geometry Nodes scatter: a plate with five studs instanced by a node group."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _lib as rl  # noqa: E402

TITLE = "Geonodes stud plate"
ASSEMBLY = []

if __name__ == "__main__":
    rl.reset()
    steel = rl.material("Steel", (0.55, 0.57, 0.60), roughness=0.32, metallic=0.85)
    plate = rl.box("Plate", (0.0, 0.0, 0.005), (0.12, 0.06, 0.010), steel, bevel=0.002)

    me = bpy.data.meshes.new("StudsHostMesh")
    host = bpy.data.objects.new("Studs", me)
    bpy.context.scene.collection.objects.link(host)
    mod = host.modifiers.new("Scatter", "NODES")
    ng = bpy.data.node_groups.new("StudScatter", "GeometryNodeTree")
    mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    out = ng.nodes.new("NodeGroupOutput")
    line = ng.nodes.new("GeometryNodeMeshLine")
    line.inputs["Count"].default_value = 5
    line.inputs["Start Location"].default_value = (-0.04, 0.0, 0.02)
    line.inputs["Offset"].default_value = (0.02, 0.0, 0.0)
    cyl = ng.nodes.new("GeometryNodeMeshCylinder")
    cyl.inputs["Vertices"].default_value = 24
    cyl.inputs["Radius"].default_value = 0.006
    cyl.inputs["Depth"].default_value = 0.02
    setm = ng.nodes.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = steel
    inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    ng.links.new(cyl.outputs[0], setm.inputs["Geometry"])
    ng.links.new(line.outputs[0], inst.inputs["Points"])
    ng.links.new(setm.outputs[0], inst.inputs["Instance"])
    ng.links.new(inst.outputs[0], out.inputs[0])
    rl.report([plate])
