# Pitfalls → cause → fix

| symptom | cause | fix |
|---|---|---|
| completion fails after ~120 s with HTTP 524 | Cloudflare proxy read timeout on a non-streamed response | always stream (`cohub_api.Client.complete` does); never split briefs just to fit |
| director answers "please send me the requirements" | the brief never reached it (piped stdin dropped) | send the brief as the message text; check the answer starts on-topic |
| `invalid_generation_input: size must be <= 1024` | krea2 side limit | wide canvases `1024x576`, tall `512x1024` |
| "two seeds" give the same image | krea2 has no seed parameter | variants are separate requests; the model varies by itself |
| saved `.png` is webp | the provider returns webp | keep the real extension; Pillow reads both |
| background removal rejects the input | birefnet accepts URLs only | pass the image model's output URL |
| straight edges where a mountain meets the scroll | full-frame sprite clipped by its canvas | `post_assets.py` feathers only the edges the subject touches |
| waterfall looks like a framed picture in the mountain | the sprite is a whole little painting | feather all four sides (cascade sprites) or drop it |
| a black hole on a hillside | "deep pool" sprite matted into a dark ellipse | remove; let mist and banks carry the water |
| vertical rectangles in the ground | per-chunk noise lattices do not line up | one global lattice indexed by absolute cell |
| boats on grass after drifting | boat stored an absolute y while the shore moves | store depth below the shoreline, or place boats in water polygons |
| hero invisible under a bridge | no water channel under it, or the bridge drawn over him | route in front of the bridge, or cut a real channel and split the bridge's front piles |
| edits "missed" | eyeballed coordinates | paste the full id table and edit by id |
| id table ends after 28 lines | an item without `_id` crashed `table`, stderr hidden | every item gets an id on load (edits too); check the line count before sending |
| JSON parse error at `"h": seventy` | the model wrote a number as a word | `ask_director.extract_json` repairs number words |
| `{"remove_id": "…"}` without `op` | the model used the short edit form | convert to `{"op": "remove_id", "ids": […]}` (see schema.md) |
| strip has a blank first panel | the 1 s fade-in at t=0 | render strips with `fade=False` (already) |
| popcheck flags every 750 frames | x264 keyframe quantisation on flat colour | compare source frames; keep 3 % silk grain |
| music is 3 minutes long | Suno ignores requested length | `make_music.py pick` chooses the best-fitting window |
| `cohub auth token` fails locally | CLI never logged in | `cohub auth login`, or export `COHUB_EXECUTION_TOKEN` |
| `CERTIFICATE_VERIFY_FAILED` on macOS | Homebrew/uv Python lacks the root | `cohub_api` retries with the system keychain roots |
| very slow pip / downloads | network path | use a PyPI mirror or an existing venv; the scan itself downloads fast |
