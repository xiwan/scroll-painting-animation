# Brief 00 — sprite prompt library

Two kinds of call. Run the category calls in parallel (`--max-tokens 3400` each), then merge:
`constants`, `sizes`, `textures` from the first; `sprites` from all.

## A. Constants (one call)

Produce the constants of a sprite prompt library for an isometric 2.5D scroll animation after
{PAINTING}. The image model is Krea 2: text only, no reference images, weak at text, one coherent
paragraph per prompt. Output one JSON object only:

```
{"constants":{"STYLE":"…","STYLE_OBJ":"… (for figures, props and boats; no architecture words)",
  "SPRITE":"single isolated object on a plain flat background …","NOTXT":"no text …",
  "FRONT":"main facade faces lower left","WIDE":"wide mountain composition …"},
 "sizes":{"mtn":"longest 1200","bld":"longest 720",…},
 "textures":{"tex_water":"…orthographic, evenly lit, tileable…","tex_silk":"…","tex_rock":"…","tex_grass":"…"}}
```
STYLE must say: elevated three-quarter view at 45°, {MEDIUM AND PIGMENTS OF THE ORIGINAL}, fine ink
outlines, matte silk, hand-painted 2D game art; **blue-green only on mountains and distance; houses
are earth and timber; trees ink green and malachite.**

## B. One category (five calls)

Write sprite prompts for {CATEGORY} of the same film. Subject description only (25-60 words, English,
one paragraph); no style or background sentences. Different facings of the same subject are separate
entries with identical wording except the facing. Output JSON only: `{"<prefix>_<name>": "…"}`.

Categories used in the worked example:
- `mtn_` 12: two far low ranges, two middle ridges, two near cliffs, pine headland, main peak core,
  left and right companion peaks, foreground gorge, descending tail ridge
- `bld_` 13: two foothill cottages, walled courtyard, stilt fishing house, net shed, watermill,
  hillside courtyard, two-storey pavilion, waterside pavilion, bridgehead house, bridge pavilion …
- `brg_` + `veg_` 12: repeatable long-bridge span, bridge approach, stone stream bridge, cliff
  walkway; two pines, two broadleaf, bamboo, willow, shrub slope, reeds
- `rock_` `wtr_` `prop_` 15: foot rocks, bank rocks, islet, sand bank, shoal; waterfall, cascade,
  pool, water wheel; drying rack, fence, well, stone steps, smoke, mooring post
- `boat_` `chars_` 11: fishing skiff bow left / bow right, sail boat left / right, ferry, moored;
  atlases "one row of four figures, widely spaced, not touching, all facing left"
