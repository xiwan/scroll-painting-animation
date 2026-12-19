# Brief 05 — director's review of a story cut (审片)

Attach `story.py sheet` (12 moments) and full frames at the 2-3 beats you doubt. Paste the current
director layer (story.json without extensions) and the item table. `--max-tokens 14000`.

---

You are the director of "{TITLE}". I implemented your treatment: {LIST WHAT WAS BUILT}. Music: {HOW
IT WAS CHOSEN}. Answer in {USER_LANGUAGE}.

Attached: 1. 12 moments (seconds top-left), 2-3. full frames at {TIMES}.

The user wants: {USER_REQUIREMENTS_VERBATIM}.

Review as director. First ≤ 10 notes (second, where, how to fix). Look hard for story-breaking
errors: the protagonist invisible when he should be seen, boats on land, people in the air, a beat
whose point the viewer cannot read. Then a ```json fence with only the keys you change:
`camera`, `actors`, `flocks`, `chapters`, `grade` (each replaces the whole list), and `edits`
(same ops as brief 04).

## Current director layer
{story.json minus extensions}

## Item table
{OUTPUT OF `compose.py table`}
