# Production brief

Six lines, written before modelling. It takes a minute and prevents a rebuild.
Copy this file or inline it in the response.

```markdown
SUBJECT:      A ceramic pour-over coffee dripper with a cork collar.
SCALE:        0.12 m diameter, 0.09 m tall (fits a 0.10 m mug).
PARTS:        cone body, inner ribs, cork collar, handle loop.
MATERIALS:    matte cream ceramic (rough 0.32); cork (rough 0.85, warm brown);
              no metal.
DELIVERABLE:  .blend + .glb, < 30k tris, origin at base centre.
VIEWS:        three_quarter (hero), front, top, bottom.
```

## What belongs in each line

**SUBJECT** — the object, not the mood. "A low-poly fox" is a subject.
"A cozy woodland vibe" is not.

**SCALE** — real metres. If it sits in a hand, state the hand. If it must fit
something (a mug, a phone, a shelf), state that dimension. Wrong scale is the
most expensive error because it invalidates lighting, physics, and exports.

**PARTS** — the volumes you will block out. Four to eight is right. If you
cannot list them, you do not understand the object yet; look at the reference
again.

**MATERIALS** — name, colour, finish. "Matte white shell, dark grey joints,
blue display" is buildable. "Premium and modern" is not. Include what is *not*
there (no metal, no gloss) — negatives prevent invented detail.

**DELIVERABLE** — files, poly budget, orientation, origin. Add animation or rig
requirements here if they exist.

**VIEWS** — the angles that prove it correct. Always include one three-quarter
and one view that could expose the weakness (top for layout, back for a
character, bottom for a print).

## If there is a reference image

Read the image before writing the brief, then add:

```markdown
REFERENCE:    <path or URL>
SEEN:         proportions, materials, features that are clearly visible
ASSUMED:      what I cannot see, and what I am choosing (back, interior, scale)
```

Keep the assumptions short and specific. "Assumed the back is plain; assumed
the handle is a loop, not a slot" is useful. The user can correct two
assumptions in a sentence; they cannot correct twenty.

## Worked example — reference photo to brief

Input: a photo of a wooden desk lamp shaped like a small house.

```markdown
SUBJECT:      Desk lamp: a gabled house with a glowing window opening.
SCALE:        0.18 m wide, 0.15 m deep, 0.24 m tall.
PARTS:        gabled shell, recessed window, base plinth, switch, cable.
MATERIALS:    walnut shell (rough 0.55); warm emissive panel behind the window
              (2700 K, strength 4); matte black metal switch and cable.
DELIVERABLE:  .blend + .glb, ~20k tris, origin at base centre, lamp glows.
VIEWS:        hero three-quarter, front, side, back (cable exit).
```

That brief can be built directly. Compare to "make a cool wooden lamp" — same
photo, but nothing decided, so the first render is a guess.
