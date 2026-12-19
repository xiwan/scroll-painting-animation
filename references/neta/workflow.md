# Workflow, step by step

`S` below is this skill's folder, `P` the project folder (the current directory). Run scripts as
`python "$S/scripts/<name>.py" …` from `P`.

## 0. Set up

```bash
python3 -m venv .venv && .venv/bin/pip install numpy pillow imageio-ffmpeg
mkdir -p assets references/original out
```

- Credential: inside a Neta / Cohub sandbox it is already there. Elsewhere `npm i -g
  @neta-art/cohub-cli && cohub auth login` (device flow), or export `COHUB_EXECUTION_TOKEN`.
  Check with `python -c "import sys; sys.path.insert(0,'$S/scripts'); import cohub_api; cohub_api.Client()"`.
- CJK font for titles: macOS has Kaiti/Songti; on Linux install `fonts-noto-cjk`.
  `scrollkit.find_cjk_font()` reports what it found.
- If PyPI is very slow, a mirror (`-i https://mirrors.aliyun.com/pypi/simple/`) or an existing
  venv that already has numpy/Pillow can be used; the scripts only need numpy, Pillow, ffmpeg.

## 1. Study the original

1. Find a public-domain scan. For Wikimedia Commons, query the file with
   `action=query&prop=imageinfo&iiprop=url|size` and download the original (the full
   *A Thousand Li* scan is 39974 × 1600, 14.7 MB, downloads in seconds).
2. Cut it into 8 sections **in reading order** (a handscroll reads right to left), resize each to
   1900 px wide, stack 4 per sheet; also take 2-3 crops at native resolution (a bridge, a village,
   the water) so the director sees brushwork, figure scale and ripple lines.
3. These sheets go into the treatment brief (step 2). Keep them in `<project>/references/original/`.

## 2. Story and treatment

Brief: `references/neta/briefs/01-study-and-treatment.md`. Attach the original sheets, the crops, and (if any) a
contact sheet of the current render. Ask for: what makes the original distinctive (6-8 points tied
to visible things), a one-line story, 6-8 beats with timestamps, camera keyframes, a colour grade,
new sprites, a music brief, and one JSON block. Save with `--json-out plan.json`.

Expect 25-35k tokens and 3-5 minutes with five images; streaming keeps it alive.

## 3. Sprite prompt library

Brief: `references/neta/briefs/00-prompt-library.md`, one call per category (mountains, buildings, bridges+trees,
rocks+water+props, boats+figures) run in parallel, then merge into `<project>/assets/prompts.json`
(`constants` + `sprites` + `textures`; example: `assets/example-qianli/prompts.json`). Rules that matter:

- subject only in each entry; style and isolation sentences are constants appended by
  `make_assets.py`
- one entry per facing (boat bow left / right) with identical hull wording
- figure atlases: "one row of four figures, widely spaced, not touching, all facing left";
  `post_assets.py` splits them on empty columns
- blue-green belongs to mountains; houses are earth-and-timber, trees ink green

## 4. Sprites

```bash
python "$S/scripts/make_assets.py" plan --variants 2          # count and cost
python "$S/scripts/make_assets.py" gen  --variants 2 --max-cost 3
python "$S/scripts/post_assets.py"                             # → assets/cut/*.png
python "$S/scripts/contact_sheet.py" assets/cut/*_a.png --cols 9 --tile 220x190 --out out/sprites.jpg
```

126 sprites took 12 minutes at 6 in parallel. Look at the contact sheet before going on; regenerate
any with text, wrong facing or matting debris (delete its manifest entry and its files, re-run gen).
Story sprites from step 2 (hero, child, bridge, pier …) go through the same two scripts.

## 5. Composition by coordinates

The canvas is the film's own pixels: `W = 1920 + speed × duration` wide (9120 for 60 s at
120 px/s), 1080 high, y down. Mountains are anchored by visual peak x, peak y and foot y; everything
else by bottom-centre x, y and screen height h.

1. `references/neta/briefs/02-composition-plan.md`: diagnosis + 4-segment outline (起承转合), numbers only.
   Attach the old render's contact sheet and a labelled contact sheet of all sprites.
2. `references/neta/briefs/03-segment.md` for each of the 4 segments in parallel →
   `<project>/assets/compose/seg-<k>.json`. Give it the sprite aspect-ratio table.
3. `<project>/assets/compose/00-global.json` holds colours, caption, poem (example: `assets/example-qianli/compose/00-global.json`).
4. `python "$S/scripts/compose.py" check` → counts, missing sprites, items out of bounds.
5. `python "$S/scripts/compose.py" strip` → one image of the whole scroll; best single view of
   开合, 聚散 and 留白.

## 6. Revisions

`references/neta/briefs/04-revision.md`. Attach the strip and 2-3 key frames, and paste the full output of
`compose.py table` (every item with its id). The director answers with `edits` JSON → save as
`<project>/assets/compose/edits-<n>.json`; edits apply in file-name order on load. Three rounds were enough:
round 1 by coordinates (32/35 hit), round 2 by id (410 removals: the clean-up), round 3 polish.
Check that the table you pasted is complete; a crash in `table` once truncated it to 28 lines and
the director said so.

## 7. Director layer (story)

`references/neta/briefs/05-director-review.md` after the first story render. `<project>/assets/compose/story.json` holds
`camera`, `actors`, `flocks`, `chapters`, `grade`, `extensions` (see `schema.md`).

```bash
python "$S/scripts/story.py" preview 2 23 34.6 44.5 57
python "$S/scripts/story.py" sheet          # 12 moments in one image → attach to the review
```

The review caught both story-breaking bugs of the worked example: the hero invisible under the
bridge (no channel there) and the boat docking on a mountain ridge. Map a frame point back to the
canvas with `film.view(t)` (centre, zoom) before moving things.

## 8. Music

```bash
python "$S/scripts/make_music.py" gen --tags "Chinese traditional instrumental, guqin, xiao, pipa, sheng, ancient, spacious, 72 BPM" --structure structure.txt --title "…"
python "$S/scripts/make_music.py" pick --curve "0:0.35,11:0.5,29:0.75,34.5:0.12,44.5:1,52:0.55,60:0.15"
```

`structure.txt` is the director's arc as `[Section: cue]` lines. The curve is the director's
loudness wish per beat. Volume keys in `story.json → extensions.audio.music_gain_keys` (dB) dip the
music where the story needs silence.

## 9. Render and QA

```bash
python "$S/scripts/story.py" render --out out/story.mp4         # ~5 min for 60 s on an M4
python "$S/scripts/popcheck.py" out/story.mp4 --skip 20          # 0 outliers expected
ffmpeg -i out/story.mp4 -af ebur128=peak=true -f null -          # ≈ -16 LUFS, peak < -1
python "$S/scripts/frame_grid.py" out/story.mp4 1.5 6 12 17 23 29 34.6 41 44.5 50 55 58.5 --cols 4 --out out/final.jpg
```

Popcheck outliers spaced exactly every 750 frames are x264 keyframe quantisation, not jumps:
compare the source frames with `render_frame` before chasing them; silk grain removes most.

## 10. Publish as a Neta work (only after the user says yes)

Make `out/web/` with `index.html` (title, the film, beats, credits: original painting and holder,
public-domain note, director model, sprite and music models), `film.mp4` re-encoded at CRF 21
(94 MB → 35 MB), and `poster.jpg` (the climax frame). Then:

```bash
cohub -s home apps publish <slug> --source local --dir out/web --visibility public --status published \
  --meta '{"title":"…","lang":"zh-CN","description":"…"}'
cohub apps get <user>/home/<slug>        # prints the public URL (cohub.live/<user>/home/w/<slug>)
```

`cohub apps rm <id>` takes it down.
