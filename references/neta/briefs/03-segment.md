# Brief 03 — one segment as a coordinate table

Run once per segment, in parallel, `--max-tokens 9000 --json-out assets/compose/seg-<k>.json`.
Paste the plan from brief 02 at the end, and the sprite aspect table
(`base_name width/height; …`, plus each split figure).

---

You are the painter. Expand **segment {k} ({T0}-{T1} s)** of your outline into an item-by-item table.
Only place items whose anchor x is in [{X0}, {X1}); mountain silhouettes, mist and banks may cross
the boundary. Answer with JSON only (no fence, no prose).

Coordinates: canvas {W} × 1080, y down.
- Mountains: `px` visual peak x, `top` peak y, `foot` foot y (sprite bottom lands here).
- Others: `x` bottom-centre, `y` bottom, `h` screen height. Width = h × aspect.
- Draw order `z` ascending (default y). Use z so mist covers feet and near hills hide far ones.
- `atmo`: far / mid / near for mountains. `flip: true` mirrors; never repeat the same mountain twice
  in one screen without changing version (_a/_b) or flipping.
- Nothing floats on water or hangs in the air: houses on banks (lands), boats on water, mountain
  feet in mist or banks.
- Every item named in the outline must appear, with matching counts. Trees and rocks in groups
  (one old pine with two or three small ones; three to five stones under a foot); anything that does
  not hold a mountain, guard a bank, hide a house or lead the eye is left out.

Aspect table: {ASPECTS}

```
{"lands":[{"pts":[[x,y],...],"color":[r,g,b],"soft":6}],
 "items":[{"s":"mtn_…","px":0,"top":0,"foot":0,"atmo":"mid","z":0},{"s":"bld_…","x":0,"y":0,"h":0,"z":0}],
 "mist":[{"x0":0,"x1":0,"y":0,"h":0,"a":0.7,"z":0}],
 "boats":[{"s":"boat_…","x":0,"y":0,"h":0,"v":-6}]}
```
lands: 6-16 points clockwise. mist ends fade by themselves. boats: v px/s, 0 when moored.

## Your outline
{PLAN FROM BRIEF 02}
