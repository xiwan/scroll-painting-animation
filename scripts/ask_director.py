#!/usr/bin/env python3
"""Ask the director model (a vision LLM on Cohub) a brief, with frames attached.

This is the core loop of the workflow: render frames, let the director look at them,
and have it answer with concrete numbers and JSON rather than adjectives.

    python ask_director.py brief.md frame1.jpg frame2.jpg --out answer.md
    python ask_director.py brief.md --json-out plan.json        # also extract the ```json block

The default model is gpt-6.3-astra (override with --model or DIRECTOR_MODEL). Streaming
is always on, so long, image-heavy answers are not cut by the 120 s proxy timeout.
One 1080p JPEG costs about 6k input tokens; a 2-4k token answer with 3 frames takes
roughly 1-3 minutes.
"""
import argparse
import json
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cohub_api import Client  # noqa: E402

WORDS = {"ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100}


def extract_json(text: str) -> dict:
    """Take the last ```json fenced block (or the outermost braces) and parse it.

    Models occasionally write a number as a word ("h": seventy) in long coordinate
    tables; those are repaired before parsing.
    """
    blocks = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.S)
    raw = blocks[-1] if blocks else text[text.find("{"): text.rfind("}") + 1]
    raw = re.sub(r":\s*(%s)\b" % "|".join(WORDS), lambda m: ":" + str(WORDS[m.group(1)]), raw)
    return json.loads(raw)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief")
    ap.add_argument("images", nargs="*")
    ap.add_argument("--out", default="-")
    ap.add_argument("--json-out", help="also save the extracted JSON block here")
    ap.add_argument("--model", default=os.environ.get("DIRECTOR_MODEL", "gpt-6.3-astra"))
    ap.add_argument("--max-tokens", type=int, default=8000)
    a = ap.parse_args()

    seen = {"n": 0}

    def tick(_ev):
        seen["n"] += 1
        if seen["n"] % 400 == 0:
            print(f"  ... {seen['n']} stream events", file=sys.stderr, flush=True)

    text, usage = Client().complete(a.model, pathlib.Path(a.brief).read_text(encoding="utf-8"),
                                    a.images, a.max_tokens, on_event=tick)
    if a.out == "-":
        print(text)
    else:
        pathlib.Path(a.out).write_text(text, encoding="utf-8")
        print(f"  {a.out}  {len(text)} chars", file=sys.stderr)
    if a.json_out:
        doc = extract_json(text)
        pathlib.Path(a.json_out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
        print(f"  {a.json_out}", file=sys.stderr)
    cost = (usage.get("cost") or {}).get("total")
    print(f"  tokens {usage.get('totalTokens')}" + (f", ${cost:.4f}" if cost else ""), file=sys.stderr)


if __name__ == "__main__":
    main()
