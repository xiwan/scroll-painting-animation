# Art notes (what the director taught, with the numbers that worked)

## From reading *A Thousand Li of Rivers and Mountains*
- **Blue-green grows out of gold silk.** Mountains are layered: ochre feet, malachite slopes, azurite
  ridges and peaks; brown rock and ink lines show through the blue. A flat blue-green mountain on
  cream reads as modern illustration.
- **The water has weight.** Near water is deep olive, distance turns grey-gold, the whole surface is
  covered in very fine horizontal ripple lines, far sandbars are thin light-green strokes. The painting
  dares to leave large areas as water because the water itself carries detail.
- **Hierarchy and breathing.** Dense mountain groups open onto wide water, one peak towers, then the
  view returns to level distance. Keep the climax's colour and darkest ink for the main peak only.
- **Paths that vanish and return.** Trails, plank walkways and waterfalls let the eye enter the
  mountain; houses half-hidden at height say people live inside it.
- **The long bridge** with a pavilion over wide water is the scroll's most recognisable man-made motif.
- **Tiny people with errands**: fishermen, porters on bridges, villagers at doors; nobody poses.
- **Sparse rows of thin dark trunks** set the scale of mountains; blob-shaped trees do not.
- **Empty space has content**: the opening and ending let the eye enter and leave.

There is **no** rule "azurite far, malachite near"; distance comes from overlap, ink density,
pigment thickness and mist. Do not colour-code depth.

## Composition (章法)
- Do not build horizontal bands (mountains / grass strip / water). Mountain feet go straight into
  water; mountains form peninsulas; water winds round rocks into bays.
- Landforms are one-off events (bay, spit, cape), not periodic sine waves; the distance between the
  foot line and the shore line is what makes each one.
- Cover every flat sprite bottom (mist, rocks, trees, a nearer hill); vary the cover height left to
  right; never one horizontal mist band over all feet.
- Houses in hollows and woods, 3-5 together, roofs and a corner visible; trees and rocks only where they
  hold a mountain, guard a bank, hide a house or lead the eye.
- Three empty spaces carried the 60 s example: the opening river, a gully beside the main peak, the
  closing river and sky.

## Numbers that worked (60 s, 1920×1080)
| thing | value |
|---|---|
| silk / water top / water bottom | (185,150,87) / (133,134,86) / (69,82,51) |
| land / mist | (128,137,81) / (190,166,111) warm gold-grey, never milk white |
| grade | saturation 1.16, contrast 1.13 (pull back slightly if banks go neon) |
| atmosphere far / mid / near / main peak | desat .29/.10/.035/.015, lift .09/.035/.012/.008, haze .22/.08/.025/.018 |
| recolour zones | u 0-.28 azurite mix .42; .28-.62 malachite .28; .62-1 ochre .35; boundary .12 |
| main peak | ≈ 81 % of screen height, centred at ~2/3 of the film, its own two-second hold |
| building / figure / boat height | 27-66 px / 18-28 px / 18-49 px |
| ripples | length 8-43 px, width .5-.9, opacity .035-.09, denser near (×1.6) |
| wake | 3 s life, opacity .15, arcs 45-95 px |
| chapter ink | (61,47,29), opacity .84, .38 s per character |
| silk grain | 3 %, locked to the canvas (never per-frame noise) |
| loudness | -16 LUFS, true peak ≤ -1 dBTP |

## Story devices that worked
- one protagonist with the only cinnabar mark in the film (coat (166,78,50)); the child at the end
  wears a matching sash
- hook: geese burst up in front of the boat at 0-3.5 s, camera pulls back from the boat
- a small human moment early (two boats passing at ~17 s, camera tightens)
- climax: camera tilts up along the waterfall to the peak, geese cross the summit, no title there
- ending: the boat slows to the pier, the child runs and stops; the camera holds the last 1.5 s
- titles only three times, short, in faint warm ink, in empty areas
