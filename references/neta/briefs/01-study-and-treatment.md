# Brief 01 — study the original, write the treatment

Fill the `{…}` fields. Attach, in this order: the original's section sheets (reading order),
2-3 native-resolution crops, and the current render's contact sheet if there is one.
Run: `ask_director.py brief.md <images…> --max-tokens 20000 --out treatment.md --json-out plan.json`

---

You are the director of a {DURATION}-second animated film after {PAINTING} ({ARTIST}, {DYNASTY},
{HOLDER}). You decide story, storyboard, art direction and music; I implement your plan in code.
Answer in {USER_LANGUAGE}.

The user's own words about what they want: {USER_FEEDBACK_VERBATIM}

## Attachments
1-2. The original, cut in reading order (first sheet = sections 1-4, from the scroll's beginning).
3-4. Native-resolution crops: {WHAT_EACH_CROP_SHOWS}.
5. Our current film at 8 moments (if any).

## Current state
{WHAT_EXISTS_AND_WHAT_IS_WRONG — e.g. "composition has opening/closing and empty space; colour is
pale cream and mint, nothing moves except 4 boats, camera pans at constant speed, no sound"}

## What the engine can do (use only these, or say exactly what to add)
- Canvas {W} × 1080 px, y down, scroll start at x=0. A handscroll reads right to left; if you want
  that, say why.
- Camera keyframes `{t, cx, cy, zoom}` (zoom 1 = full height). Holds, slow passages, push-ins, tilts.
- Actors walking or boating along `[[t,x,y],…]`, poses switching by time.
- Flocks of geese `{t0,t1,n,path,size}`.
- Chapter captions inked onto the scroll `{t0,t1,x,y,text,size}`.
- Whole-scroll grade: silk, water top/bottom, land, mist RGB, saturation, contrast; per-mountain
  `atmo {desat, lift, haze}`.
- Edits to the static layout by id (item table attached at the end).
- New sprites from a text-to-image model (no reference images, weak at text, each side ≤ 1024;
  write subject only, with facing for figures; ~$0.017 each with matting).
- One music generation (~60 s instrumental; give an English style prompt).

## Deliver (sections, then one JSON)
1. **Reading the original**: 6-8 things that make it moving and distinctive, each tied to something
   visible (colour layering, a motif, people's activity, a compositional device). Then the gap to our film.
2. **Story**: one-line logline (who, from where to where, why); invented for the film, say so.
   People tiny, mountains huge, the eye follows one person. 6-8 beats: time range, what happens, where
   the eye goes, why the viewer keeps watching. Hook within 3 s, a turn mid-way, climax on the main
   peak, an ending with aftertaste.
3. **Camera**: 15-30 keyframes; fast where travelling, slow or held at beats, push-in or tilt at the
   climax; say why for each passage.
4. **Colour**: grade after the original, with RGB and coefficients; rich and aged, still harmonious,
   never garish.
5. **New sprites**: protagonist (poses / facings), supporting figures, the original's signature motifs
   we lack; ≤ 20, key + English prompt each.
6. **Music**: English prompt; how its curve lines up with the beats.
7. **JSON** in a ```json fence:
   `{"direction","grade","camera","actors","flocks","chapters","new_sprites","music_prompt","edits","extensions"}`
   Actor paths must lie on real paths, bridges, banks and water from the item table.

## Item table
{OUTPUT OF `compose.py table`}
