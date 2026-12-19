# Data formats

All coordinates are canvas pixels: x right, y down, canvas `9120 × 1080` for 60 s.

## assets/compose/00-global.json

```json
{"colors": {"silk": [236,229,208], "water_top": [216,222,204], "water_bottom": [164,190,177],
            "land": [184,179,137], "mist": [231,231,212], "ink": [65,65,53]},
 "water_fade": [420, 820],
 "caption": {"x": 325, "y": 135, "t0": 0.6, "size": 56, "step": 70, "text": "…", "seal": "…"},
 "poem": {"x": 8810, "y": 155, "t0": 50, "size": 32, "step": 40, "col": 60, "speed": 4,
          "lines": ["…", "…"], "by": "", "seal": "…"}}
```

`story.json → grade` colours override `colors` at render time.

## assets/compose/seg-<k>.json

```json
{"lands": [{"pts": [[x,y], …], "color": [r,g,b], "soft": 6, "alpha": 1.0}],
 "items": [{"s": "mtn_main_core", "px": 5880, "top": 58, "foot": 933, "atmo": "mid", "flip": false, "z": 300},
           {"s": "bld_foothill_thatched_cottage", "x": 1790, "y": 645, "h": 34, "z": 480, "w": null}],
 "mist":  [{"x0": 450, "x1": 1430, "y": 485, "h": 60, "a": 0.5, "z": 470}],
 "boats": [{"s": "boat_sail_right", "x": 850, "y": 835, "h": 40, "v": -6}]}
```

- `s` is a base name (`_a`/`_b` resolved automatically) or an exact sprite name.
- Mountains: `px` visual peak x, `top` peak y, `foot` foot y; the engine measures where the peak sits
  inside the sprite. Others: `x`,`y` bottom centre, `h` screen height; `w` forces a width (a bridge
  that must reach both banks).
- `atmo`: `far` | `mid` | `near` or `{"desat", "lift", "haze"}` 0-1.
- Draw order: `z` ascending (default `y`/`foot`).
- Every item gets a stable `_id` on load: `s<seg><kind><index>` (kind `i` item, `l` land, `m`
  mist, `b` boat); items added by edits get `e<n>…`. `compose.py table` prints them.

## assets/compose/edits-<n>.json

`{"edits": [ … ]}`, applied in file-name order:

| op | fields |
|---|---|
| `remove_id` | `ids: [...]` (any kind) |
| `edit_id` | `id`, `set: {…}` merged into the item / land / mist / boat |
| `add` | `item: {…}` (`_id` optional; `asset`/`sprite`/`name` accepted for `s`) |
| `remove`, `move`, `scale` | `s` prefix, `near: [x,y]`, `r`, `to` / `k` (coordinate match; prefer ids) |
| `land`, `land_remove`, `land_reshape` | `near: [x,y]` inside the polygon; `color` / `pts` |
| `land_add`, `mist_add`, `mist_remove` | `land` / `mist` / `near`,`r` |
| `colors`, `grade` | whole-scroll overrides |

The director sometimes writes the short form `{"remove_id": "s1i095"}`, `{"edit_id": "…", "atmo": …}`,
`{"add": {…, "id": "…"}}`; convert to the table form before saving.

## assets/compose/story.json

```json
{"grade": {"silk": [185,150,87], "water_top": [133,134,86], "water_bottom": [69,82,51],
           "land": [128,137,81], "mist": [190,166,111], "sat": 1.16, "contrast": 1.13},
 "camera": [{"t": 0, "cx": 1060, "cy": 760, "zoom": 1.78}, …],
 "actors": [{"id": "hero", "s": "hero_boat_pole", "h": 49, "motion": "boat",
             "poses": [{"t": 0, "s": "hero_boat_pole"}, {"t": 55.3, "s": "hero_boat_rest"}],
             "path": [[t, x, y], …], "flip_when_left": false, "z": null}],
 "flocks": [{"t0": 0, "t1": 5.6, "n": 5, "size": 18, "path": [[t, x, y], …]}],
 "chapters": [{"t0": 3.8, "t1": 8.8, "x": 1320, "y": 251, "text": "…", "size": 38}],
 "music_file": null, "music_start": null,
 "extensions": {
   "actor_render": {"boat_bob_amplitude_px": 0.9, "boat_bob_period_s": 2.7, "visible_only_inside_path_time": true},
   "registration": {"long_bridge": {"id": "e4_bridge", "left_abutment": [x,y], "right_abutment": [x,y],
                    "occluded_actor": null, "occlusion_time": [t0, t1]}},
   "mountain_color": {"azurite": [53,104,145], "deep_azurite": [36,76,111], "malachite": [89,145,112],
                      "ochre": [156,118,66], "regions": [{"u0":0,"u1":0.28,"target":"azurite","mix":0.42},
                      {"u0":0.28,"u1":0.62,"target":"malachite","mix":0.28},{"u0":0.62,"u1":1,"target":"ochre","mix":0.35}],
                      "smooth_boundary": 0.12, "main_peak_tip_target": "deep_azurite"},
   "water_ripples": {"seed": 1113, "length_px": [8,43], "width_px": [0.5,0.9], "opacity": [0.035,0.09], "near_density_multiplier": 1.6},
   "boat_wake": {"actors": ["hero"], "life_s": 3, "opacity": 0.15},
   "waterfall_motion": [{"id": "e4_cascade_main", "speed_px_s": 27, "opacity": 0.19}],
   "flock_render": {"ink": [54,48,34], "fade_s": 0.35},
   "chapter_render": {"ink": [61,47,29], "opacity": 0.84, "character_interval_s": 0.38, "fade_out_s": 0.65, "last_chapter_hold_to_end": true},
   "silk_texture": {"strength": 0.03},
   "audio": {"integrated_lufs": -16, "true_peak_dbtp": -1, "music_gain_keys": [[0,0],[33,-3],[34,-9],[36.8,0],[59.7,-24]]}}}
```

- Camera: monotone cubic (PCHIP) on `cx`, `cy`; zoom interpolated in log space. Two equal keys =
  a real hold. `zoom` 1 shows the full 1080 height; it is clamped so the view stays on the canvas.
- Actors: boats interpolate with PCHIP and bob; walkers interpolate linearly and bounce; `poses`
  switch sprite at times with the same anchor; outside the path's time range the actor is hidden.
- Mountain recolour: per sprite, `u` runs 0 at the peak to 1 at the foot; target colour is scaled to
  the pixel's own luminance, so brushwork survives; dark ink and near-neutral highlights are skipped.
