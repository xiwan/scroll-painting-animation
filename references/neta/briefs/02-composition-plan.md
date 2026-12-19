# Brief 02 — composition plan (章法总纲)

Attach: the current render's contact sheet (if any) and a labelled contact sheet of every sprite
(`contact_sheet.py assets/cut/*_a.png`). Run with `--max-tokens 6000`.

---

You are the painter and composition director of a {DURATION}-second animation after {PAINTING}.
Answer in {USER_LANGUAGE}. We place every element by your coordinates; nothing is random.

Canvas: {W} × 1080 px; the camera moves right {SPEED} px/s, so at second t the view is
x ∈ [{SPEED}t, {SPEED}t + 1920].

## 1. Diagnosis (≤ 6 points)
Against the real painting, why does the current frame lack its beauty? Speak in 章法 terms:
三远 (high, deep, level distance), 开合, 主宾, 虚实, 留白, 聚散, how water meets mountains, how houses
sit in mountains.

## 2. Outline in 4 segments (起承转合), {DURATION}/4 s each
For each: role in the whole; main mountain (x, peak y, foot y, share of screen height) and its
companions; where water opens and where banks pinch; houses, bridges, boats (where on the mountain:
hollow, foot, bay; how many); mist bands (height band, purpose: separate distances, hide feet,
make emptiness); far / middle / near layers.

Whole scroll: the climax peak's x (between {CLIMAX_FROM}–{CLIMAX_TO} s), caption and poem
positions inside empty space, silk / water top / water bottom / land / mist RGB.

## Hard rules
- Buildings ≤ 70 px tall on screen, figures 18-26 px; ≤ 25 buildings, ≤ 14 boats in total.
- Mountain sprites have flat bottoms: every foot must be covered by mist, rocks, trees or a nearer
  mountain; never a straight bottom edge.
- Give numbers, not adjectives; the next step expands each segment into a coordinate table.
- Protect the empty spaces you name; say which three must never be filled.
