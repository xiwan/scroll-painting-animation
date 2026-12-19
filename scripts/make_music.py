#!/usr/bin/env python3
"""Score: generate with Suno on Cohub, then pick the 60 s window that best fits the story.

    python make_music.py gen  --tags "guqin, xiao, ..." --structure structure.txt
    python make_music.py pick --curve "0:0.35,34.5:0.12,44.5:1.0,60:0.15" [--dur 60]

`gen` uses Suno's custom mode: style goes in `tags`, and the director's emotional arc is
written as bracketed section markers in `prompt` (instrumental, so nothing is sung; Suno
reads the markers as arrangement cues). The automatic-description mode truncates long
prompts. One request returns two takes (~$0.20 observed, catalog lists $1.20).

Suno ignores the requested length and usually writes ~3 minutes. `pick` decodes each
take, computes a 0.5 s loudness envelope (30 dB range mapped to 0-1) and slides a window
of --dur seconds across it, scoring Pearson correlation against the director's desired
loudness curve, with a penalty if the last 3 s are louder than the 12 s before them.
The best (take, start) goes to assets/music/pick.json for story.py render.

Needs ffmpeg (PATH, FFMPEG env, or the imageio-ffmpeg wheel) and numpy.
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import wave

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from cohub_api import Client, download  # noqa: E402

ROOT = pathlib.Path(os.environ.get("SCROLL_PROJECT", os.getcwd()))
OUT = ROOT / "assets" / "music"


def ffmpeg() -> str:
    import shutil
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg not found: install it, `pip install imageio-ffmpeg`, or set FFMPEG")


def cmd_gen(a):
    structure = pathlib.Path(a.structure).read_text(encoding="utf-8") if a.structure else "[Intro]\n[Verse]\n[Outro]\n[End]"
    body_meta = {"mv": "chirp-v6", "make_instrumental": True, "tags": a.tags,
                 "prompt": structure, "gpt_description_prompt": "", "title": a.title}
    res = Client().generate("suno_music_chirp_fenix",
                            [{"type": "text", "text": a.title}], meta=body_meta)
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for url in Client.urls(res):
        ext = pathlib.Path(url.split("?")[0]).suffix.lower()
        if ext in (".mp3", ".m4a", ".wav", ".ogg", ".flac"):
            n += 1
            download(url, OUT / f"take{n}{ext}")
            print(f"  {OUT / f'take{n}{ext}'}")
    print(f"  {n} takes, charged ${(res.get('billing') or {}).get('amountUsd')}")


def cmd_pick(a):
    import numpy as np
    keys = [tuple(float(v) for v in kv.split(":")) for kv in a.curve.split(",")]
    tt = np.arange(0, a.dur, 0.5)
    want = np.interp(tt, [k[0] for k in keys], [k[1] for k in keys])
    best = None
    for take in sorted(OUT.glob("take*.*")):
        wav = OUT / f"{take.stem}.env.wav"
        subprocess.run([ffmpeg(), "-y", "-i", str(take), "-ac", "1", "-ar", "8000", str(wav)],
                       check=True, capture_output=True)
        w = wave.open(str(wav))
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        hop = 4000
        rms = np.array([np.sqrt(np.mean(x[j:j + hop] ** 2) + 1e-9) for j in range(0, len(x) - hop, hop)])
        db = 20 * np.log10(rms + 1e-6)
        env = np.clip((db - db.max() + 30) / 30, 0, 1)
        n = len(tt)
        for k in range(0, len(env) - n):
            e = env[k:k + n]
            score = np.corrcoef(e, want)[0, 1] - 0.6 * max(0.0, e[-6:].mean() - e[-30:-6].mean())
            if best is None or score > best[0]:
                best = (float(score), take.name, k * 0.5)
        wav.unlink()
    if not best:
        sys.exit("no takes in assets/music")
    pick = {"file": f"assets/music/{best[1]}", "start": best[2], "score": round(best[0], 3)}
    (OUT / "pick.json").write_text(json.dumps(pick, indent=1))
    print(f"  best: {pick}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--tags", required=True)
    g.add_argument("--structure", help="text file of [Section: cue] lines")
    g.add_argument("--title", default="Scroll")
    g.set_defaults(func=cmd_gen)
    p = sub.add_parser("pick")
    p.add_argument("--curve", required=True, help="t:level pairs, level 0-1")
    p.add_argument("--dur", type=float, default=60.0)
    p.set_defaults(func=cmd_pick)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
