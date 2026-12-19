---
name: scroll-painting-animation
description: >-
  Use when the user wants to animate a classical painting or a long panoramic scene into a short
  scroll film (长卷动画, 名画动起来, 画卷故事, 千里江山图动画, 清明上河图动画, 卷轴动画, isometric scroll,
  handscroll animation, painting to video). Two routes share one toolkit. Route A, local or cloud GPU:
  ComfyUI paints isometric sprites, a numpy/Pillow engine builds districts, crowds, boats, day and night,
  lanterns and inked poems, MMAudio adds sound (case: Along the River During the Qingming Festival,
  180 s). Route B, Neta / Cohub: a vision LLM directs the film end to end (studies the original, writes
  a story, places every item by coordinates, reviews frames and issues numeric edits), krea2 paints,
  birefnet cuts out, Suno scores, and the engine renders camera moves, characters, geese, mineral-pigment
  colour and water ripples, then publishes a Neta work (case: 一叶归舟, 60 s, after A Thousand Li of
  Rivers and Mountains). Sprites and engines from either route can be mixed.
metadata:
  version: 2.0.0
  neta-adaptations: open
---

# Scroll painting animation

The camera travels across a long painting. Static sprites (ground, houses, trees, bridges) and
moving ones (people, carts, boats, geese) sit on it; captions, poems and seals are "on the paper",
outside the painted world. Time is space: where something sits on the scroll decides when it
appears and how long it stays.

**Reply in the user's language. Text the user sees in the deliverable (titles, captions, poem,
work page) follows the user's language unless they ask otherwise.** Most route A references are
written in Chinese; route B references are in English.

## Choose a route

| ask yourself | route A — ComfyUI | route B — Neta / Cohub |
|---|---|---|
| what is available | a GPU box with ComfyUI (Z-Image, Qwen-Image-Edit, BiRefNet), optionally MMAudio | a Neta / Cohub account (inside a Neta sandbox it is already signed in) |
| best for | dense city or town scrolls, 2-3 min, crowds, night lanterns, ambient sound | landscape scrolls with a story, about 1 min, director-led look, music, publishing as a Neta work |
| layout comes from | district fields + rules (`DistrictField`, `SpritePicker`) | the director model's coordinates and revisions |
| engine | `scripts/scroll_demo.py` skeleton + `scrollkit.py` | `scripts/compose.py` + `scripts/story.py` (+ `scrollkit.py`, `ground.py`) |
| sound | MMAudio ambience and spot effects (`sfx_mmaudio.py`) | Suno score, window picked against the story curve (`make_music.py`) |
| start reading | `references/route-comfyui.md` | `references/neta/workflow.md` |

Default: if `cohub` is signed in, or `COHUB_EXECUTION_TOKEN` is set, or you run inside a Neta
sandbox, take route B; if the user names ComfyUI, a GPU host, or MMAudio, take route A; if neither
is available, ask which one they can use.

**Mixing.** Both routes write sprites as `<project>/assets/cut/<category>_<name>.png`, so ComfyUI sprites
(`comfy_client.py sprite`) can be laid out by the route B director and rendered by `story.py`, and
Neta sprites (`make_assets.py`) can feed the route A engine. The route B director needs a Cohub
completion model (`ask_director.py`); without it, use route A's rule-based layout.

## Required inputs

| input | counts as given when |
|---|---|
| subject painting or theme | the user names a work, attaches an image, or describes a scene |
| route | the environment decides as above, or the user names one |
| length | the user states seconds; otherwise route A 180 s, route B 60 s |
| budget | the user states one; otherwise route B up to $5 of credit, route A your GPU hours, and say so |
| publish? | the user says publish / 上传 / 作品 (route B); otherwise deliver the mp4 only |

Missing subject or no usable route → ask once before building. Everything given → build to
delivery without asking, except publishing (public: confirm visibility and slug first).

## Route A in nine steps (details: `references/route-comfyui.md`)

1. read the original, build the timeline table — `references/source-analysis.md`
2. fixed prompt structure, sprites in ComfyUI, seamless textures — `references/assets.md`
3. engine skeleton: coordinates, build order, ground bake, painter's order — `references/engine.md`
4. districts, density, sprite picking, every sprite used — `references/layout.md`
5. walkers, boats turning with hard-cut facings, bridges, set pieces — `references/motion.md`
6. poems in period style, ink reveal, seals — `references/text.md`
7. day, dusk, night, dawn; lantern masks — `references/lighting.md`
8. MMAudio ambience and effects, tagging, mixing — `references/audio.md`
9. QA and delivery; GPU host and cost — `references/qa.md`, `references/infra.md`

## Route B in ten steps (details: `references/neta/workflow.md`)

| step | who | output |
|---|---|---|
| 0 set up | agent | project dir, venv (numpy, Pillow, imageio-ffmpeg), CJK font, Cohub credential |
| 1 study the original | director (vision) | reading-order section sheets + native crops |
| 2 story + treatment | director | beats, camera, grade, new sprites, music brief, JSON |
| 3 sprite prompts | director | `<project>/assets/prompts.json` |
| 4 sprites | krea2 + birefnet (`make_assets.py`, `post_assets.py`) | `<project>/assets/cut/*.png` |
| 5 composition | director per segment | `<project>/assets/compose/seg-*.json` |
| 6 revisions | director sees frames + full id table | `<project>/assets/compose/edits-*.json` |
| 7 director layer | director review | `<project>/assets/compose/story.json` |
| 8 music | Suno (`make_music.py gen`, `pick`) | `<project>/assets/music/pick.json` |
| 9 render + QA | `story.py render`, `popcheck.py`, director review | `<project>/out/story.mp4` |
| 10 publish | `cohub apps publish` (optional) | public work URL |

Brief templates: `references/neta/briefs/`. Data formats: `references/neta/schema.md`. Colour and
composition rules learned from the original: `references/neta/art-notes.md`. Failures:
`references/neta/pitfalls.md`. Worked example data: `assets/example-qianli/`.

What made route B good: let the director **see** rendered frames and answer in numbers; study the
original before designing; one protagonist and 6-8 beats (hook in 3 s, a turn, climax on the main
peak, a quiet ending); revise by stable ids, not by eyeballed coordinates.

## Scripts

| script | route | what it does |
|---|---|---|
| `scrollkit.py` | both | Iso/Camera, DistrictField, SpritePicker, InkItem (ink reveal), seals, fonts, DayNight, lantern mask |
| `contact_sheet.py`, `frame_grid.py`, `popcheck.py` | both | sprite sheets, frame grids and follow strips, jump-frame check |
| `scroll_demo.py` | A | runnable 14 s skeleton with every layer (`stats` / `preview` / `render`) |
| `comfy_client.py` | A | submit / wait / fetch ComfyUI workflows, composite transparent sprites |
| `tex_tile.py` | A | seamless textures (bond / grid / soft / wrapx) |
| `sfx_mmaudio.py`, `ssm_run.sh` | A | config-driven MMAudio pipeline; run commands on the GPU host over SSM |
| `cohub_api.py` | B | stdlib Cohub client: credential chain, generations, streamed vision completions |
| `ask_director.py` | B | brief + frames → answer (+ extracted JSON) |
| `make_assets.py`, `post_assets.py` | B | prompt library → krea2 → birefnet; crop, resize, feather, split figure atlases |
| `make_music.py` | B | Suno custom mode; pick the window that best fits the story curve |
| `compose.py`, `story.py`, `ground.py` | B | static scroll from coordinates + edits; director layer (camera, actors, flocks, chapters, recolour, ripples, wakes, music) |

Route B scripts run from the project directory (or `SCROLL_PROJECT`) and write to `out/`.

## Deliver

The user gets the film (route A `film.mp4`, route B `<project>/out/story.mp4`) and, if asked, a
published Neta work. Hand it over with a short card in the user's language: path and URL, length and
resolution, the beats or districts with timestamps, what was verified (duration, loudness, jump
check, the final review) and what was not, cost (credits or GPU hours, and whether the GPU host is
still running), known gaps.

## Out of scope

- Do not change world settings or space configuration.
- Do not delete existing files; write only inside the project directory.
- Do not present an invented story as the painting's history; credit the original and its holder.
- Do not use scans that are not public domain or the user's own; do not publish without a yes.
- Do not stop or create cloud machines without the user's decision (route A); report their state.
- No voice-over, no real-person likeness, no brand names in prompts.

## Files

| file | read when |
|---|---|
| `references/route-comfyui.md` | route A, before step 1 |
| `references/{source-analysis,assets,engine,layout,motion,text,lighting,audio,qa,infra}.md` | route A, per step |
| `references/neta/workflow.md` | route B, before step 0 |
| `references/neta/briefs/*.md` | route B, each director step |
| `references/neta/{schema,art-notes,pitfalls}.md` | route B, writing tables, judging frames, debugging |
| `assets/districts.qingming.json`, `prompts.qingming.json`, `sfx_config.example.json` | route A starting configs |
| `assets/example-qianli/` | route B worked example: prompt library, composition, edits, story |
| `evals/matrix.json` | what each scenario must deliver |
