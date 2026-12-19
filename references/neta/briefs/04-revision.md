# Brief 04 — revision round (改稿)

Attach: `compose.py strip` (whole scroll), and 2-3 frames from `compose.py preview`.
Paste the complete `compose.py table`. Run with `--max-tokens 8000-12000`, extract the JSON to
`assets/compose/edits-<n>.json`.

---

You are the painter of this {DURATION}-second scroll; the engine drew your coordinates. Attached:
1. the whole scroll (canvas {W}×1080 scaled down; left = 0 s, right = end), 2-3. frames at {TIMES}.
Answer in {USER_LANGUAGE}.

{ROUND_GOAL — round 1: "check 开合, 主宾, 虚实, 留白 against your outline"; round 2: "be bold: clear
everything floating or hanging and every tree or stone with no job; houses into hollows, showing only
roofs; banks reshaped or removed; mist that breaks waists and hides feet, never a band"; final round:
"fix only what remains: {SPECIFIC DEFECTS SEEN}"}

Protect the empty spaces: {LIST}.

First ≤ 8 diagnostic points (with canvas x). Then in a ```json fence:

```
{"edits":[
 {"op":"remove_id","ids":["s1i012","s1m003"]},
 {"op":"edit_id","id":"s2i004","set":{"x":0,"y":0,"h":0}},
 {"op":"edit_id","id":"s2i010","set":{"px":0,"top":0,"foot":0,"atmo":{"desat":0.2,"lift":0.05,"haze":0.1}}},
 {"op":"edit_id","id":"s0l002","set":{"color":[r,g,b],"alpha":0.6,"soft":14}},
 {"op":"land_reshape","near":[x,y],"pts":[[x,y],...]},
 {"op":"add","item":{"s":"…","x":0,"y":0,"h":0,"z":0}},
 {"op":"mist_add","mist":{"x0":0,"x1":0,"y":0,"h":0,"a":0.5}},
 {"op":"grade","grade":{"sat":0.92,"contrast":0.97}}]}
```
Id prefixes: i item, l land, m mist, b boat. Fewer, precise edits beat many guesses.

## Item table
{OUTPUT OF `compose.py table`}
