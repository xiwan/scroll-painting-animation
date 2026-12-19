#!/usr/bin/env python3
"""Generate sprites from a prompt library: krea2 paints, birefnet-general cuts out.

    python make_assets.py plan  [--only bld_] [--variants 2]     # count and cost, nothing sent
    python make_assets.py gen   [--only bld_] [--variants 2] [--max-cost 3]

Reads  $PROJECT/assets/prompts.json  (see assets/example/prompts.json):
    constants: STYLE, STYLE_OBJ, SPRITE, NOTXT, FRONT, WIDE   appended to every subject
    sprites:   {key: subject description}                      matted
    textures:  {key: description}                              not matted
    sizes:     optional {key: "WxH"}                            per-sprite canvas override

Writes  assets/raw/<key>_<v>.<ext>  and  assets/cut_raw/<key>_<v>.<ext>, and records every
finished image in assets/manifest.json, so a re-run resumes and never pays twice.
Then run post_assets.py to crop, resize and split figure atlases.

PROJECT is the current directory unless SCROLL_PROJECT is set.
"""
import argparse
import concurrent.futures as futures
import json
import os
import pathlib
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cohub_api import Client, download  # noqa: E402

ROOT = pathlib.Path(os.environ.get("SCROLL_PROJECT", os.getcwd()))
PROMPTS = ROOT / "assets" / "prompts.json"
MANIFEST = ROOT / "assets" / "manifest.json"
IMAGE_MODEL = os.environ.get("IMAGE_MODEL", "krea2")
MATTE_MODEL = "birefnet-general"
COST_IMAGE, COST_MATTE = 0.010, 0.007            # USD, from the live catalog (Dec 2026)

WIDE = ("mtn_", "brg_", "boat_", "chars_")        # landscape canvases
OBJECTS = ("boat_", "chars_", "prop_", "hero_", "child_", "porter_", "villager_")
_lock = threading.Lock()


def manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"items": {}, "spent_usd": 0.0}


def record(entry: str, value: dict, cost: float) -> None:
    with _lock:
        m = manifest()
        m["items"][entry] = value
        m["spent_usd"] = round(m.get("spent_usd", 0) + cost, 4)
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=1))


def compose(key: str, subject: str, c: dict) -> str:
    """subject + (facing) + isolation + no-text + style. Objects get STYLE_OBJ, which has no
    architecture words, otherwise the model adds houses behind boats and people."""
    parts = [subject.rstrip(". ")]
    if key.startswith("bld_") and c.get("FRONT"):
        parts.append(c["FRONT"])
    if key.startswith("mtn_") and c.get("WIDE"):
        parts.append(c["WIDE"])
    parts += [c.get("SPRITE", ""), c.get("NOTXT", ""),
              c.get("STYLE_OBJ" if key.startswith(OBJECTS) else "STYLE", "")]
    return ", ".join(p.strip().rstrip(".") for p in parts if p and p.strip())


def jobs(doc: dict, variants: int, only: str | None):
    done = set(manifest()["items"])
    c, sizes = doc.get("constants", {}), doc.get("sizes", {})
    out = []
    for key, desc in doc.get("textures", {}).items():
        if (not only or key.startswith(only)) and key not in done:
            out.append((key, ", ".join([desc, c.get("NOTXT", ""), c.get("STYLE", "")]), False,
                        sizes.get(key, "1024x1024")))
    for key, desc in doc.get("sprites", {}).items():
        if only and not key.startswith(only):
            continue
        size = sizes.get(key) if "x" in str(sizes.get(key, "")) else \
            ("1024x576" if key.startswith(WIDE) else "1024x1024")
        for i in range(variants):
            entry = f"{key}_{chr(97 + i)}"
            if entry not in done:
                out.append((entry, compose(key, desc, c), True, size))
    return out


def one(client: Client, entry: str, prompt: str, matte: bool, size: str) -> str:
    res = client.generate(IMAGE_MODEL, [{"type": "text", "text": prompt}], {"size": size})
    url = Client.urls(res)[0]
    ext = pathlib.Path(url.split("?")[0]).suffix or ".webp"
    download(url, ROOT / "assets" / "raw" / f"{entry}{ext}")
    cost, cut = COST_IMAGE, None
    if matte:
        cres = client.generate(MATTE_MODEL, [{"type": "image", "source": {"type": "url", "url": url}}])
        curl = Client.urls(cres)[0]
        cut = f"{entry}{pathlib.Path(curl.split('?')[0]).suffix or '.webp'}"
        download(curl, ROOT / "assets" / "cut_raw" / cut)
        cost += COST_MATTE
    record(entry, {"prompt": prompt, "size": size, "cut": cut}, cost)
    return cut or f"{entry}{ext}"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "gen"])
    ap.add_argument("--only")
    ap.add_argument("--variants", type=int, default=2)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-cost", type=float, default=3.0)
    a = ap.parse_args()
    doc = json.loads(PROMPTS.read_text(encoding="utf-8"))
    todo = jobs(doc, a.variants, a.only)
    est = sum(COST_IMAGE + (COST_MATTE if m else 0) for _, _, m, _ in todo)
    print(f"{len(todo)} images, est. ${est:.2f} ({est * 100:.0f} credits); "
          f"spent so far ${manifest()['spent_usd']:.2f}")
    if a.cmd == "plan" or not todo:
        return
    if est > a.max_cost:
        sys.exit(f"over the ${a.max_cost:.2f} ceiling; raise --max-cost or narrow --only")
    client = Client()

    def run(job):
        for attempt in (1, 2):
            try:
                return job[0], one(client, *job), None
            except Exception as exc:  # noqa: BLE001
                if attempt == 2:
                    return job[0], None, exc
                time.sleep(4)

    with futures.ThreadPoolExecutor(a.workers) as pool:
        for entry, name, exc in pool.map(run, todo):
            print(f"  {'FAIL ' + str(exc) if exc else 'ok  ' + name}  {entry}", flush=True)
    print(f"total spent ${manifest()['spent_usd']:.2f}")


if __name__ == "__main__":
    main()
