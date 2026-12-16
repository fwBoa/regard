# Characters and creatures

Organic form is the hardest thing to get right from code, and the place where
"look at the render" matters most. Build the silhouette first; detail cannot
rescue a bad silhouette.

## Proportions — use a head unit, not vibes

Pick the style, then read every measurement as a multiple of head height.

| Style | Heads tall | Where it is used |
| --- | --- | --- |
| Realistic | 7.5–8 | Games, film, product humans |
| Idealised / hero | 7.5 | Stylised realism, animation |
| Stylised | 5.5–6.5 | Pixar-ish, mobile games |
| Chunky / toy | 4–5 | Collectibles, mascots |
| Chibi | 2.5–3.5 | Emotes, cute props |

For a **1.75 m realistic figure**, head = 0.233 m:

| Landmark | Height (m) | Note |
| --- | --- | --- |
| Top of head | 1.75 | |
| Eye line | 1.63 | Middle of the head |
| Chin | 1.52 | |
| Shoulder | 1.44 | Width ≈ 0.45 m |
| Elbow | 1.10 | Waist-ish |
| Wrist | 0.86 | |
| Fingertips | 0.72 | Mid-thigh |
| Crotch | 0.82 | Half of total height |
| Knee | 0.48 | |
| Ankle | 0.08 | |
| Arm span | ≈ 1.75 | Fingertip to fingertip |

Face, in head-relative terms: eyes at 50% of head height, nose base at ~66%,
mouth at ~78% (measuring from the top), ears from eye line to nose base.

If the character is 1.75 m, the eyes are at 1.63 m. If they are at 1.70 m the
character reads as a child with a huge skull. This is the single most common
proportion error.

## Blockout: separate volumes, never one blob

Build the body from primitives, one object per volume, then join only when the
form is approved. This is what prevents fused arms and the "melted" look.

```
Head        sphere / rounded cube     0.22 × 0.20 × 0.23
Neck        cylinder                  0.10 dia × 0.10
Torso       tapered box or two spheres 0.34 × 0.20 × 0.42
Pelvis      box                       0.30 × 0.20 × 0.18
Upper arm   capsule                   0.09 dia × 0.28
Forearm     capsule                   0.075 dia × 0.26
Hand        rounded box / mitten      0.09 × 0.04 × 0.19
Thigh       capsule                   0.13 dia × 0.44
Shin        capsule                   0.10 dia × 0.42
Foot        rounded box               0.10 × 0.26 × 0.07
```

Keep 3–5 mm gaps between adjacent volumes at blockout. Touching is fine; merged
is not — you must be able to see the joint in the render.

Pose the blockout in an **A-pose** (arms 30–45° down from horizontal), not a
T-pose. A-pose matches how the model will be posed and rigged, and it shows the
armpit/shoulder relationship honestly. T-pose only if the user asks for it.

Render `front,three_quarter,right,back` and check:

- Head-to-body ratio matches the chosen style.
- The silhouette has **negative space**: gaps between arms and torso, between
  legs. A silhouette with no gaps reads as a blob.
- Shoulder width and hip width differ; a rectangle torso reads as a robot.
- Hands reach mid-thigh; feet are longer than they are wide.
- Both feet touch z=0. One foot floating is immediately visible in side view.

## Form pass

1. **Block the big planes** before curves: chest, back, hips, brow, jaw.
2. **Subdivide** the volumes (`levels=2`) and pull them toward the reference.
3. **Join** the torso volumes, then use a Remesh or a Boolean union plus
   smooth to blend. Keep limbs separate until the torso is right.
4. **Add the secondary forms**: clavicle, knee, elbow, shoulder blade, heel.
   These are what make a figure read as anatomy instead of balloons.
5. **Face last.** At this stage: eye sockets as shallow spheres, a nose wedge, a
   brow ridge, ears as flattened discs. Do not model eyelashes or lips before
   the head shape is right.

A practical trick for organic blending without sculpting: join the volumes,
add a Remesh modifier (`voxel_size` 0.008–0.02) to fuse them into one skin, then
a Smooth or Corrective Smooth modifier, then Subdivision. It gives a unified
body from primitive parts. Voxel size is the detail/performance dial.

## Hands, feet, hair

- **Hands** at distance: mitten with a thumb. Close up: palm box + four finger
  capsules + thumb, slightly curled. Fingers are ~0.018 m thick; thinner reads
  as skeletal, fatter as a glove.
- **Feet**: wedge, wider at the toes, arch on the inner side, heel behind the
  ankle. Add a sole line if the character wears shoes.
- **Hair**: clumps or cards, not a solid helmet. Build 5–12 tapered curved
  clumps following the skull, with a hairline that dips at the temples. A solid
  cap with a noise texture looks like a swim cap.
- **Eyes**: a sphere set into a socket, iris as a separate disc or texture. If
  the eyes are painted flat, they disappear at 3/4 view.

## Rigging (only when asked)

Rig blocky/robot characters **rigidly**: keep parts separate and parent each
part to one bone. This is robust and honest — no weight painting, and joints
read as mechanical by design.

```python
def rigid_parent(ob, rig, bone_name):
    world = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone_name
    ob.matrix_world = world      # keep the part where it was

PARTS = {
    "Pelvis": "hips", "Waist": "hips", "Chest": "chest", "Emblem": "chest",
    "Head": "head", "Jaw": "head", "Visor": "head",
    "UpperArm.L": "upper_arm.L", "Elbow.L": "upper_arm.L",
    "Forearm.L": "forearm.L", "Hand.L": "hand.L",
    "Thigh.L": "thigh.L", "Shin.L": "shin.L", "Foot.L": "foot.L",
}
for name, bone_name in PARTS.items():
    rigid_parent(bpy.data.objects[name], rig, bone_name)
```

Duplicate the `.L` entries for `.R`. The shoulder ball belongs on the
`upper_arm` bone, not a separate `shoulder` bone, unless you animate the
shoulder separately — otherwise the arm swings away and leaves the ball behind.

Joining everything and using automatic weights on a hard-surface character
**shears it apart**: each part gets weights from whatever bones are nearest, and
a limb can detach into a floating chunk. Auto weights assume one continuous
skin. Join + remesh first if you need a unified organic surface.

Rig organic characters with an armature and automatic weights:

```python
# After joining the body into one mesh named "Body"
bpy.ops.object.armature_add(location=(0, 0, 0))
rig = bpy.context.object
rig.name = "Rig"

bpy.ops.object.mode_set(mode="EDIT")
eb = rig.data.edit_bones
eb.remove(eb[0])            # drop the default "Bone"
def bone(name, head, tail, parent=None):
    b = eb.new(name)
    b.head, b.tail = head, tail
    if parent:
        b.parent = eb[parent]
        b.use_connect = False
    return b

bone("root",   (0, 0, 0),        (0, 0, 0.15))
bone("hips",   (0, 0, 0.95),     (0, 0, 1.12), "root")
bone("spine",  (0, 0, 1.12),     (0, 0, 1.32), "hips")
bone("chest",  (0, 0, 1.32),     (0, 0, 1.48), "spine")
bone("neck",   (0, 0, 1.48),     (0, 0, 1.56), "chest")
bone("head",   (0, 0, 1.56),     (0, 0, 1.76), "neck")

# Limbs: build the left side, mirror the coordinates for the right.
for side, sx in (("L", 1), ("R", -1)):
    bone(f"shoulder.{side}",  (0.02 * sx, 0, 1.44), (0.16 * sx, 0, 1.44), "chest")
    bone(f"upper_arm.{side}", (0.16 * sx, 0, 1.44), (0.40 * sx, 0, 1.16), f"shoulder.{side}")
    bone(f"forearm.{side}",   (0.40 * sx, 0, 1.16), (0.62 * sx, 0, 0.90), f"upper_arm.{side}")
    bone(f"hand.{side}",      (0.62 * sx, 0, 0.90), (0.70 * sx, 0, 0.78), f"forearm.{side}")
    bone(f"thigh.{side}",     (0.10 * sx, 0, 0.92), (0.10 * sx, 0, 0.50), "hips")
    bone(f"shin.{side}",      (0.10 * sx, 0, 0.50), (0.10 * sx, 0, 0.09), f"thigh.{side}")
    bone(f"foot.{side}",      (0.10 * sx, 0, 0.09), (0.10 * sx, -0.16, 0.03), f"shin.{side}")

bpy.ops.object.mode_set(mode="OBJECT")

body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
```

Then test deformation, do not assume it worked:

```python
bpy.ops.object.mode_set(mode="POSE")
rig.pose.bones["upper_arm.L"].rotation_mode = "XYZ"
rig.pose.bones["upper_arm.L"].rotation_euler = (0, 0, radians(-40))
bpy.ops.object.mode_set(mode="OBJECT")
```

Render the posed character. Bad weights show as pinched elbows, collapsed
armpits, or a leg that drags the torso. Fix by adjusting bone placement or by
weight painting the specific area — not by adding more subdivision.

Keep the rig simple: root, hips, spine, chest, neck, head, two arms (upper,
forearm, hand), two legs (thigh, shin, foot). Fingers and face only if the
deliverable needs them.

## Export for characters

- Origin between the feet, feet at z=0.
- Apply rotation and scale before rigging.
- GLB with `export_skins=True` (default) and animation if there is one.
- Include the rest pose T/A-pose as a separate action or note it in the report.
- Poly budget: 30k–80k tris for a hero game character, 5k–15k for background,
  150k+ fine for offline render.

## What tends to go wrong

| Symptom | Cause | Fix |
| --- | --- | --- |
| Arms fused to torso | Overlapping volumes, joined too early | Separate objects, 3 mm gap, recheck 3/4 view |
| Character reads as a child | Head too large or eye line too high | Use the table; eyes at 50% of head |
| Stiff, mannequin look | No clavicle/knee/elbow forms, straight limbs | Slight bend at elbows and knees in A-pose |
| Balloon limbs | Subdivision without support edges or anatomy | Add secondary forms, crease joints |
| Dead eyes | Painted-flat eyes, no sockets | Sphere in a socket, catchlight from key light |
| Hair is a helmet | Solid cap | Tapered clumps with a real hairline |
| Feet float | Built from the ankle down | Build from the ground up; check side view |
| Rig collapses the mesh | Auto weights on separate parts | Rigid parenting for hard-surface, one mesh for organic |
