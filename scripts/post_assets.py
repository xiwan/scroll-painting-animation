#!/usr/bin/env python3
"""Turn the matted downloads into engine-ready sprites.

birefnet returns a full-canvas transparent WebP at whatever size krea2 produced
(2x the requested one).  The engine wants a tightly cropped PNG at a known height,
with the stray specks the matting leaves behind removed.

    post_assets.py            # process everything new
    post_assets.py --force    # redo all of them
    post_assets.py --report   # just print what is in assets/cut

Needs Pillow and numpy; run it with the project venv's python.
"""
import argparse
import os
import json
import pathlib
import sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(os.environ.get("SCROLL_PROJECT", os.getcwd()))
CUT_RAW = ROOT / "assets" / "cut_raw"
CUT = ROOT / "assets" / "cut"
RAW = ROOT / "assets" / "raw"
TEX = ROOT / "assets" / "tex"
PROMPTS = ROOT / "assets" / "prompts.json"

# Longest-edge target per prefix, from the skill's sprite size table scaled for a
# landscape scroll: mountains are the subject here, so they get the big canvas.
TARGET = {
    "mtn": ("long", 1200),
    "bld": ("long", 720),
    "brg": ("long", 900),
    "veg": ("long", 520),
    "rock": ("long", 520),
    "wtr": ("long", 760),
    "boat": ("long", 560),
    "prop": ("long", 360),
    "chars": ("height", 300),
    # astra 故事方案新增的素材
    "hero": ("long", 760), "child": ("height", 300), "porter": ("height", 300),
    "villager": ("height", 300), "bridge": ("long", 1600), "pier": ("long", 560),
    "cascade": ("long", 900), "gallery": ("long", 900), "grove": ("long", 1000),
    "shoal": ("long", 1000), "hamlet": ("long", 800),
}

ALPHA_FLOOR = 12      # below this an edge pixel counts as background
SPECK_FRACTION = 0.02  # drop blobs smaller than this share of the biggest one
FEATHER = 0.055        # fade this fraction of each edge where the subject is cut off


def feather_border(arr: np.ndarray) -> np.ndarray:
    """Fade the alpha where the subject runs off the canvas.

    A mountain that fills its 1024 px frame gets clipped by the frame, and pasting
    it leaves a dead-straight cut across the scroll. Ranges in the original painting
    dissolve into mist instead, so ramp the alpha down over the outer band of any
    edge the subject actually touches. Edges that are already transparent are
    untouched, so properly matted sprites come through unchanged.
    """
    alpha = arr[..., 3].astype(np.float32)
    h, w = alpha.shape
    for axis, length in ((0, h), (1, w)):
        band = max(2, int(length * FEATHER))
        ramp = np.linspace(0.0, 1.0, band, dtype=np.float32)
        for side in (0, 1):
            edge = alpha[0] if (axis == 0 and side == 0) else (
                alpha[-1] if axis == 0 else (alpha[:, 0] if side == 0 else alpha[:, -1]))
            if (edge > 128).mean() < 0.04:        # that edge is already clear
                continue
            shape = (band, 1) if axis == 0 else (1, band)
            r = (ramp if side == 0 else ramp[::-1]).reshape(shape)
            if axis == 0 and side == 0:
                alpha[:band, :] *= r
            elif axis == 0:
                alpha[-band:, :] *= r
            elif side == 0:
                alpha[:, :band] *= r
            else:
                alpha[:, -band:] *= r
    arr[..., 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return arr


def prefix_of(name: str) -> str:
    return name.split("_")[0]


def drop_specks(alpha: np.ndarray) -> np.ndarray:
    """Zero out matting crumbs far from the subject.

    A full connected-component labeller is overkill: the sprites are single
    centred objects, so keeping only the blob that contains the alpha centre of
    mass, grown by a flood fill, gets the same result in a few lines.
    """
    solid = alpha > ALPHA_FLOOR
    if not solid.any():
        return alpha
    rows = np.flatnonzero(solid.any(axis=1))
    cols = np.flatnonzero(solid.any(axis=0))
    # Column/row profiles: a speck shows up as an isolated run separated from the
    # main mass by a gap of empty lines. Trim runs that hold very little area.
    def keep_runs(profile: np.ndarray) -> np.ndarray:
        filled = profile > 0
        keep = np.zeros_like(filled)
        start = None
        runs = []
        for i, v in enumerate(filled):
            if v and start is None:
                start = i
            elif not v and start is not None:
                runs.append((start, i))
                start = None
        if start is not None:
            runs.append((start, len(filled)))
        if not runs:
            return keep
        weights = [profile[a:b].sum() for a, b in runs]
        biggest = max(weights)
        for (a, b), w in zip(runs, weights):
            if w >= biggest * SPECK_FRACTION:
                keep[a:b] = True
        return keep

    row_keep = keep_runs(solid.sum(axis=1))
    col_keep = keep_runs(solid.sum(axis=0))
    mask = np.outer(row_keep, col_keep)
    cleaned = alpha.copy()
    cleaned[~mask] = 0
    del rows, cols
    return cleaned


def process(src: pathlib.Path, dest: pathlib.Path, mode: str, target: int) -> dict:
    img = Image.open(src).convert("RGBA")
    arr = np.array(img)
    arr[..., 3] = drop_specks(arr[..., 3])
    arr = feather_border(arr)
    img = Image.fromarray(arr)

    box = img.getbbox()                       # tight crop to the opaque region
    if box is None:
        return {"skipped": "fully transparent"}
    img = img.crop(box)

    w, h = img.size
    scale = target / (max(w, h) if mode == "long" else h)
    if scale < 1:                             # only ever downscale
        img = img.resize((max(1, round(w * scale)), max(1, round(h * scale))),
                         Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "PNG", optimize=True)
    return {"size": img.size, "cropped_from": (w, h)}


def split_atlas(src: pathlib.Path, stem: str) -> int:
    """把"一行四个人物"的图集按列间隙切成单个精灵。

    提示词里写了"间隔很宽、互不接触"，所以透明的列就是分界——不需要连通块标记，
    数一下空列的位置就能切干净。切出来的存成 <stem>_0..3。
    """
    img = Image.open(src).convert("RGBA")
    alpha = np.array(img)[..., 3]
    filled = (alpha > ALPHA_FLOOR).sum(axis=0) > 0
    runs, start = [], None
    for i, v in enumerate(filled):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(filled)))
    # 太窄的块是抠图碎屑，丢掉
    runs = [(a, b) for a, b in runs if b - a > img.width * 0.04]
    if len(runs) < 2:
        return 0
    mode, target = TARGET["chars"]
    n = 0
    for i, (a, b) in enumerate(runs):
        piece = img.crop((a, 0, b, img.height))
        box = piece.getbbox()
        if box is None:
            continue
        piece = piece.crop(box)
        scale = target / (max(piece.size) if mode == "long" else piece.height)
        if scale < 1:
            piece = piece.resize((max(1, round(piece.width * scale)),
                                  max(1, round(piece.height * scale))), Image.LANCZOS)
        dest = CUT / f"{stem}_{i}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        piece.save(dest, "PNG", optimize=True)
        n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    if args.report:
        files = sorted(CUT.glob("*.png"))
        print(f"{len(files)} sprites in {CUT.relative_to(ROOT)}")
        for f in files:
            with Image.open(f) as im:
                print(f"  {f.stem:<34} {im.size[0]:>5} x {im.size[1]:<5}")
        return

    # Textures keep their background: copy them straight out of raw/ as PNG.
    if PROMPTS.exists():
        tex_keys = set(json.loads(PROMPTS.read_text(encoding="utf-8"))["textures"])
        for key in sorted(tex_keys):
            hits = sorted(RAW.glob(f"{key}.*"))
            if not hits:
                continue
            out = TEX / f"{key}.png"
            if out.exists() and not args.force:
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(hits[0]) as im:
                im.convert("RGB").save(out, "PNG", optimize=True)
            print(f"  tex  {key} -> {out.relative_to(ROOT)}")

    sources = sorted(CUT_RAW.glob("*"))
    if not sources:
        print("nothing in assets/cut_raw yet — run make_assets.py gen first")
        return
    done = fail = 0
    for src in sources:
        if src.suffix.lower() not in (".webp", ".png", ".jpg", ".jpeg"):
            continue
        stem = src.stem
        rule = TARGET.get(prefix_of(stem))
        if rule is None:
            print(f"  [skip] {stem}: no size rule for prefix {prefix_of(stem)!r}")
            continue
        dest = CUT / f"{stem}.png"
        if dest.exists() and not args.force:
            continue
        try:
            info = process(src, dest, *rule)
        except Exception as exc:                          # noqa: BLE001
            fail += 1
            print(f"  [fail] {stem}: {exc}")
            continue
        if "skipped" in info:
            fail += 1
            print(f"  [fail] {stem}: {info['skipped']}")
            continue
        done += 1
        print(f"  {stem:<34} {info['cropped_from'][0]}x{info['cropped_from'][1]}"
              f" -> {info['size'][0]}x{info['size'][1]}")
        if stem.startswith("chars_"):
            # 图集是"一行四个"，引擎要的是单个人，切开后原图不再使用
            cut_n = split_atlas(dest, stem)
            if cut_n:
                dest.unlink()
                print(f"       切成 {cut_n} 个单人精灵")
    print(f"{done} sprites written to {CUT.relative_to(ROOT)}, {fail} failed")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
