#!/usr/bin/env python3
"""照 astra 的构图坐标表作画：《千里江山图》60 秒版。

上一版是程序沿卷轴随机撒点，用户的评价是"摆放非常有问题，缺乏古代美感"。
这一版不再有任何随机布局：每座山、每栋屋、每条船、每道雾都由 astra 按章法
逐件指定（assets/compose/*.json），引擎只负责照着画。

坐标系就是成片的屏幕像素：长卷 9120 × 1080，镜头每秒右移 120 像素，
第 t 秒看到 x ∈ [120t, 120t + 1920]。内部按 2 倍超采样画。

    compose.py check                    # 读坐标表，报告缺图、越界、数量
    compose.py preview 5 20 40 55       # 指定秒数出 JPEG
    compose.py strip                    # 整卷缩略长图（看全卷章法）
    compose.py render --out film.mp4
"""
import argparse
import glob
import json
import math
import os
import pathlib
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ground as GR  # noqa: E402
import scrollkit as K  # noqa: E402

# The project lives in the working directory (or SCROLL_PROJECT), not in the skill folder.
ROOT = pathlib.Path(os.environ.get("SCROLL_PROJECT", os.getcwd()))
CUT = ROOT / "assets" / "cut"
TEX = ROOT / "assets" / "tex"
COMPOSE_DIR = ROOT / "assets" / "compose"

W_OUT, H_OUT = 1920, 1080
FPS = 30
DUR = float(os.environ.get("SCROLL_DUR", "60"))
SPEED = 120.0                      # 屏幕像素 / 秒
CANVAS_W = int(W_OUT + SPEED * DUR)  # 9120
SS = 2                             # 超采样

# 镜头运动：起步 2 秒缓入，收尾 5 秒缓停，最后 HOLD 秒定格。
# 匀速到最后一帧的话，卷尾题诗只在最后一秒才完整入画，等于在画外写完。
EASE_IN, EASE_OUT, HOLD = 2.0, 5.0, 6.0
TRAVEL = CANVAS_W - W_OUT            # 7200


def _cruise_speed() -> float:
    moving = DUR - HOLD
    cruise = moving - EASE_IN - EASE_OUT
    return TRAVEL / (EASE_IN / 2 + cruise + EASE_OUT / 2)


def camera_left(t: float) -> float:
    """第 t 秒画面左缘在画布上的 x。速度曲线是梯形：线性加速、匀速、线性减速、停。"""
    v = _cruise_speed()
    moving = DUR - HOLD
    if t <= 0:
        return 0.0
    if t < EASE_IN:
        return 0.5 * v * t * t / EASE_IN
    d_in = 0.5 * v * EASE_IN
    if t < moving - EASE_OUT:
        return d_in + v * (t - EASE_IN)
    d_cruise = d_in + v * (moving - EASE_OUT - EASE_IN)
    if t < moving:
        u = t - (moving - EASE_OUT)
        return d_cruise + v * u - 0.5 * v * u * u / EASE_OUT
    return float(TRAVEL)

# Text drawn on the scroll comes from assets/compose/00-global.json ("poem", "caption");
# nothing user-visible is hard-coded here.
POEM_LINES: list = []
POEM_BY = ""

# 大气透视：沿用上一轮 astra 开的方子（references/art/01-atmosphere.md）
ATMO = {
    "far": {"desat": 0.38, "lift": 0.16, "haze": 0.32},
    "mid": {"desat": 0.16, "lift": 0.07, "haze": 0.14},
    "near": {"desat": 0.02, "lift": 0.01, "haze": 0.02},
}


# ---------------------------------------------------------------- 读表
def apply_edits(doc: dict, edits: list) -> dict:
    """执行 astra 改稿给的指令（assets/compose/edits-*.json）。

    指令按顺序执行，都用画布坐标里的"附近某点"来指认对象——astra 看的是
    画面，它说得出"x=5300 那棵松"，说不出它在列表里排第几。
    """
    def anchor(it):
        if "px" in it:
            return it["px"], it["top"]
        return it.get("x", 0), it.get("y", 0)

    def nearest(items, prefix, near, r):
        best, bd = None, r * r
        for i, it in enumerate(items):
            if prefix and not it["s"].startswith(prefix):
                continue
            ax, ay = anchor(it)
            d = (ax - near[0]) ** 2 + (ay - near[1]) ** 2
            if d <= bd:
                best, bd = i, d
        return best

    def inside(pts, p):
        x, y, hit = p[0], p[1], False
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-9) + x1:
                hit = not hit
        return hit

    log = []
    for e in edits:
        op = e.get("op")
        r = float(e.get("r", 80))
        if op in ("remove", "move", "scale"):
            i = nearest(doc["items"], e.get("s", ""), e["near"], r)
            if i is None:
                log.append(f"未命中 {op} {e.get('s')} @ {e['near']}")
                continue
            it = doc["items"][i]
            if op == "remove":
                doc["items"].pop(i)
            elif op == "move":
                dx = e["to"][0] - anchor(it)[0]
                dy = e["to"][1] - anchor(it)[1]
                if "px" in it:
                    it["px"] += dx
                    it["top"] += dy
                    it["foot"] += dy
                else:
                    it["x"] += dx
                    it["y"] += dy
                if "z" in it:
                    it["z"] += dy
            else:
                k = float(e["k"])
                if "px" in it:
                    it["top"] = it["foot"] - (it["foot"] - it["top"]) * k
                else:
                    it["h"] = it["h"] * k
        elif op == "add":
            item = dict(e["item"])
            # astra 偶尔把素材名写成 asset / sprite，统一成 s
            for alias in ("asset", "sprite", "name"):
                if "s" not in item and alias in item:
                    item["s"] = item.pop(alias)
            doc["items"].append(item)
        elif op in ("land", "land_remove", "land_reshape"):
            hit = [j for j, ld in enumerate(doc["lands"]) if inside(ld["pts"], e["near"])]
            if not hit:
                log.append(f"未命中 {op} @ {e['near']}")
                continue
            if op == "land":
                doc["lands"][hit[-1]]["color"] = e["color"]
            elif op == "land_reshape":
                doc["lands"][hit[-1]]["pts"] = e["pts"]
            else:
                doc["lands"].pop(hit[-1])
        elif op == "land_add":
            doc["lands"].append(e["land"])
        elif op == "remove_id":
            ids = set(e["ids"])
            for key in ("items", "lands", "mist", "boats"):
                doc[key] = [it for it in doc[key] if it.get("_id") not in ids]
        elif op == "edit_id":
            hit = False
            for key in ("items", "lands", "mist", "boats"):
                for it in doc[key]:
                    if it.get("_id") == e["id"]:
                        it.update(e["set"])
                        hit = True
            if not hit:
                log.append(f"未命中 edit_id {e['id']}")
        elif op == "mist_add":
            doc["mist"].append(e["mist"])
        elif op == "mist_remove":
            before = len(doc["mist"])
            doc["mist"] = [m for m in doc["mist"]
                           if ((m["x0"] + m["x1"]) / 2 - e["near"][0]) ** 2
                           + (m["y"] - e["near"][1]) ** 2 > r * r]
            if len(doc["mist"]) == before:
                log.append(f"未命中 mist_remove @ {e['near']}")
        elif op == "colors":
            doc.setdefault("colors", {}).update(e["colors"])
        elif op == "grade":
            doc["grade"] = e["grade"]
    doc["_edit_log"] = log
    return doc


def load_composition() -> dict:
    """合并 assets/compose/ 下的全部分段坐标表。

    00-global.json 放全卷参数（颜色、题诗、题签），seg-*.json 各管一段，
    列表类的键（lands/items/mist/boats）直接拼接。
    """
    doc: dict = {"lands": [], "items": [], "mist": [], "boats": []}
    for path in sorted(COMPOSE_DIR.glob("*.json")):
        if path.name.startswith("edits-"):
            continue
        part = json.loads(path.read_text(encoding="utf-8"))
        tag = path.stem.replace("seg-", "s")
        for key, value in part.items():
            if key in ("lands", "items", "mist", "boats"):
                # 稳定编号：段号 + 序号。astra 改稿时按编号指认，不用凭肉眼猜坐标。
                for i, v in enumerate(value):
                    v.setdefault("_id", f"{tag}{key[0]}{i:03d}")
                doc[key].extend(value)
            elif not key.startswith("_"):
                doc[key] = value
    # 改稿指令最后按文件名顺序执行（edits-1、edits-2……一轮一份）
    for path in sorted(COMPOSE_DIR.glob("edits-*.json")):
        edits = json.loads(path.read_text(encoding="utf-8")).get("edits", [])
        doc = apply_edits(doc, edits)
        # 改稿里新加的件也要有编号，下一轮才指认得到
        tag = path.stem.replace("edits-", "e")
        for key in ("lands", "items", "mist", "boats"):
            for i, v in enumerate(doc[key]):
                v.setdefault("_id", f"{tag}{key[0]}{i:03d}")
        if doc["_edit_log"]:
            print(f"  {path.name}: " + "; ".join(doc["_edit_log"]))
    return doc


def sprite_paths() -> dict:
    return {p.stem: p for p in CUT.glob("*.png")}


def resolve(name: str, paths: dict) -> str | None:
    """坐标表里可以写基名（mtn_main_core），也可以写具体版本（mtn_main_core_b）。"""
    if name in paths:
        return name
    for suffix in ("_a", "_b", "_a_0", "_b_0"):
        if name + suffix in paths:
            return name + suffix
    return None


# ---------------------------------------------------------------- 素材
class Sprites:
    def __init__(self, paths: dict):
        self.paths = paths
        self.cache: dict = {}
        self.recolor = None

    def get(self, name: str, h: int, flip: bool, atmo) -> Image.Image:
        key = (name, h, flip, json.dumps(atmo, sort_keys=True))
        if key not in self.cache:
            im = Image.open(self.paths[name]).convert("RGBA")
            hh = max(2, int(h * SS))
            im = im.resize((max(2, round(im.width * hh / im.height)), hh), Image.LANCZOS)
            if flip:
                im = ImageOps.mirror(im)
            if name.startswith(("wtr_cliff_waterfall", "cascade_")):
                # 自带山壁的瀑布是一整幅小画，四边羽化才能化进山里
                im = feather_all(im, 0.30 if name.startswith("cascade_") else 0.22)
            if self.recolor and name.startswith("mtn_"):
                im = self.recolor(im, name)
            if isinstance(atmo, dict):
                im = atmosphere(im, float(atmo.get("desat", 0)), float(atmo.get("lift", 0)),
                                float(atmo.get("haze", 0)))
            elif atmo in ATMO:
                im = atmosphere(im, **ATMO[atmo])
            self.cache[key] = im
        return self.cache[key]


def feather_all(im: Image.Image, frac: float) -> Image.Image:
    """四边都羽化。

    飞瀑那张素材是一整幅小画（瀑布两侧画满了山），抠图抠不出主体，贴上去
    就是一个带直边的矩形。四边羽化后它化进周围的山和雾里。
    """
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    ry = GR.smoothstep(0, frac, np.linspace(0, 1, h)) * GR.smoothstep(0, frac, np.linspace(1, 0, h))
    rx = GR.smoothstep(0, frac, np.linspace(0, 1, w)) * GR.smoothstep(0, frac, np.linspace(1, 0, w))
    a[..., 3] *= (ry[:, None] * rx[None, :])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


HAZE_RGB = [220, 225, 210]


def atmosphere(im: Image.Image, desat: float, lift: float, haze: float,
               haze_rgb=None) -> Image.Image:
    haze_rgb = haze_rgb or HAZE_RGB
    arr = np.asarray(im).astype(np.float32)
    rgb, a = arr[..., :3], arr[..., 3:]
    lum = rgb.mean(axis=2, keepdims=True)
    rgb = rgb * (1 - desat) + lum * desat
    rgb = rgb + (255 - rgb) * lift
    rgb = rgb * (1 - haze) + np.float32(haze_rgb) * haze
    return Image.fromarray(np.clip(np.concatenate([rgb, a], 2), 0, 255).astype(np.uint8))


def mist_band(width: int, height: int, alpha: float, rgb, seed: int) -> Image.Image:
    """一道横向烟岚：上下用余弦收边，左右两端渐隐，中间用低频噪声打散成絮状。

    雾是山水画里藏山脚、隔远近、造留白的主力，所以边缘一定要软——
    任何一条直边都会让它看起来像贴上去的纸条。
    """
    w, h = max(4, width * SS), max(4, height * SS)
    yy = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    vertical = 0.5 + 0.5 * np.cos(np.pi * np.clip(yy, -1, 1))
    ends = GR.smoothstep(0.0, 0.18, xx) * (1 - GR.smoothstep(0.82, 1.0, xx))
    px = (np.arange(w, dtype=np.float32) / SS)[None, :]
    py = (np.arange(h, dtype=np.float32) / SS)[:, None]
    n = 0.5 + 0.5 * (0.65 * GR.noise2(px, py, 140, 22, seed)
                     + 0.35 * GR.noise2(px, py, 47, 9, seed + 1))
    a = np.clip(vertical * ends * (0.35 + 0.85 * n) * alpha, 0, 1)
    out = np.empty((h, w, 4), np.uint8)
    out[..., :3] = rgb
    out[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(out)


# ---------------------------------------------------------------- 底图
def bake_background(doc: dict, ripple_fn=None) -> Image.Image:
    """丝绢 → 水面（上淡下浓，上沿化进绢色）→ 坡岸（astra 给的多边形）。

    水和天在宋画里没有地平线，远水直接化进绢底，所以水色用纵向渐变从
    water_fade[0] 的纯绢色过渡到 water_fade[1] 的满水色。
    """
    c = doc.get("colors", {})
    silk = np.float32(c.get("silk", [236, 231, 214]))
    w_top = np.float32(c.get("water_top", [214, 224, 210]))
    w_bot = np.float32(c.get("water_bottom", [168, 190, 184]))
    land_rgb = c.get("land", [196, 196, 160])
    f0, f1 = doc.get("water_fade", [380, 760])

    Wi, Hi = CANVAS_W * SS, H_OUT * SS
    y = (np.arange(Hi, dtype=np.float32) / SS)[:, None]
    k = GR.smoothstep(f0, f1, y)
    deep = GR.smoothstep(f1, H_OUT, y)
    col = silk * (1 - k[..., None]) + (w_top * (1 - deep[..., None]) + w_bot * deep[..., None]) * k[..., None]
    base = np.broadcast_to(col, (Hi, 1, 3)).repeat(Wi, axis=1).astype(np.uint8)
    im = Image.fromarray(np.ascontiguousarray(base))

    tex = TEX / "tex_water.png"
    if tex.exists():
        tile = Image.open(tex).convert("RGB")
        tw = 760 * SS
        tile = tile.resize((tw, int(tw * tile.height / tile.width)), Image.LANCZOS)
        layer = Image.new("RGB", (Wi, Hi))
        for x in range(0, Wi, tile.width):
            for yy in range(0, Hi, tile.height):
                layer.paste(tile, (x, yy))
        mask = Image.fromarray((np.broadcast_to(k * 0.22 + deep * 0.12, (Hi, 1)).repeat(Wi, 1)
                                * 255).astype(np.uint8))
        im = Image.composite(layer, im, mask)

    if ripple_fn:
        im = ripple_fn(im)

    # 坡岸：多边形遮罩稍作模糊，岸边就是一道柔边，不是剪纸
    for land in doc.get("lands", []):
        pts = [(float(x) * SS, float(yv) * SS) for x, yv in land["pts"]]
        if len(pts) < 3:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = int(max(0, min(xs) - 40)), int(min(Wi, max(xs) + 40))
        y0, y1 = int(max(0, min(ys) - 40)), int(min(Hi, max(ys) + 40))
        if x1 <= x0 or y1 <= y0:
            continue
        mask = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(mask).polygon([(px - x0, py - y0) for px, py in pts], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(land.get("soft", 6) * SS))
        if "alpha" in land:
            mask = mask.point(lambda v, a=float(land["alpha"]): int(v * a))
        rgb = np.float32(land.get("color", land_rgb))
        px = ((np.arange(x0, x1, dtype=np.float32)) / SS)[None, :]
        py = ((np.arange(y0, y1, dtype=np.float32)) / SS)[:, None]
        n = GR.noise2(px, py, 90, 30, 31) * 0.6 + GR.noise2(px, py, 28, 11, 37) * 0.4
        # 坡岸上沿偏石绿、下沿露赭石——青绿山水的坡脚就是这么设色的
        t = np.clip((py - y0 / SS) / max(1.0, (y1 - y0) / SS), 0, 1)
        top = rgb + np.float32([-18, -6, -14])
        bottom = rgb + np.float32([10, 2, -10])
        fill = top * (1 - t[..., None]) + bottom * t[..., None] + n[..., None] * 9
        patch = Image.fromarray(np.clip(fill, 0, 255).astype(np.uint8))
        im.paste(patch, (x0, y0), mask)
    return im


def silk_grain() -> Image.Image:
    """绢纹：一张可平铺的颗粒图，乘到每帧上。

    既让大片平色有绢的质感，也打散 x264 在平色上的量化色阶（上一版
    popcheck 报的 22 处离群就是这个）。跟着画布走，不是逐帧随机，所以不闪。
    """
    s = 512 * SS
    px = (np.arange(s, dtype=np.float32))[None, :]
    py = (np.arange(s, dtype=np.float32))[:, None]
    g = (0.55 * GR.noise2(px, py, 3.0, 3.0, 501) + 0.30 * GR.noise2(px, py, 1.2, 9.0, 503)
         + 0.15 * GR.noise2(px, py, 14.0, 1.4, 507))
    return Image.fromarray(np.clip(128 + g * 9, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- 场景
class Film:
    def __init__(self, doc: dict):
        self.doc = doc
        self.paths = sprite_paths()
        self.spr = Sprites(self.paths)
        self.mist_rgb = tuple(doc.get("colors", {}).get("mist", [232, 234, 224]))
        self.static = []      # (z, x_int, y_int, image)
        self.by_id = {}       # 编号 -> (z, x, y, image)，导演层按编号配准桥、瀑布、码头
        self.missing = []
        self.prepare_items(doc)
        for it in doc["items"]:
            name = resolve(it["s"], self.paths)
            if not name:
                self.missing.append(it["s"])
                continue
            if "top" in it and "foot" in it:
                # 山体按 astra 的写法定位：视觉峰顶落在 (px, top)，山脚落在 foot。
                # 扁长的山体素材峰顶多半不在正中，按矩形中心摆会整座偏掉。
                h = max(4, int(it["foot"] - it["top"]))
                flip = bool(it.get("flip"))
                im = self.spr.get(name, h, flip, it.get("atmo"))
                frac = self.peak_frac(name)
                frac = 1.0 - frac if flip else frac
                x = int(it.get("px", it.get("x", 0)) * SS - im.width * frac)
                y = int(it["foot"] * SS - im.height)
                entry = (float(it.get("z", it["foot"])), x, y, im)
                self.static.append(entry)
                self.by_id[it.get("_id")] = entry
                continue
            im = self.spr.get(name, int(it["h"]), bool(it.get("flip")), it.get("atmo"))
            if it.get("w"):   # 指定宽度时按宽度缩放（长桥这种要跨两岸的）
                im = im.resize((int(it["w"] * SS), max(2, int(im.height * it["w"] * SS / im.width))),
                               Image.LANCZOS)
            x = int(it["x"] * SS - im.width / 2)
            y = int(it["y"] * SS - im.height)
            entry = (float(it.get("z", it["y"])), x, y, im)
            self.static.append(entry)
            self.by_id[it.get("_id")] = entry
        for i, m in enumerate(doc["mist"]):
            w = int(m["x1"] - m["x0"])
            band = mist_band(w, int(m["h"]), float(m.get("a", 0.7)), self.mist_rgb, 700 + i)
            self.static.append((float(m.get("z", m["y"])), int(m["x0"] * SS),
                                int((m["y"] - m["h"] / 2) * SS), band))
        self.static.sort(key=lambda s: s[0])
        self.boats = []
        for b in doc["boats"]:
            name = resolve(b["s"], self.paths)
            if not name:
                self.missing.append(b["s"])
                continue
            im = self.spr.get(name, int(b["h"]), bool(b.get("flip")), b.get("atmo"))
            self.boats.append((b, im))
        self.bg = bake_background(doc, ripple_fn=getattr(self, "bake_ripples", None))
        self.grain = silk_grain()
        self.fonts = K.FontBank(required=False)
        self.ink = self.build_ink()

    _peak_cache: dict = {}

    def prepare_items(self, doc: dict) -> None:
        """子类钩子：在建精灵之前调整坐标表。"""

    def peak_frac(self, name: str) -> float:
        """素材里视觉峰顶的横向位置（0 = 左边缘，1 = 右边缘）。

        取最上面几行不透明像素的中心。山体素材是扁长条，峰顶常偏在一侧，
        astra 给的是"峰顶 x"，不先量出来就会整座山摆偏几百像素。
        """
        if name not in self._peak_cache:
            a = np.asarray(Image.open(self.paths[name]).convert("RGBA"))[..., 3]
            rows = np.flatnonzero((a > 96).any(axis=1))
            if len(rows) == 0:
                self._peak_cache[name] = 0.5
            else:
                band = a[rows[0]:rows[0] + max(3, a.shape[0] // 40)] > 96
                cols = np.flatnonzero(band.any(axis=0))
                self._peak_cache[name] = float(cols.mean() / a.shape[1])
        return self._peak_cache[name]

    def build_ink(self):
        items = []
        ink = tuple(self.doc.get("colors", {}).get("ink", [65, 65, 53])) + (240,)
        poem = self.doc.get("poem")
        if poem and poem.get("lines"):
            lines = poem["lines"]
            by = poem.get("by", POEM_BY)
            cx, top, t0 = float(poem["x"]), float(poem["y"]), float(poem.get("t0", 48))
            size = int(poem.get("size", 30))
            step = int(poem.get("step", 36))
            col = int(poem.get("col", 42))
            longest = max(len(ln) for ln in lines)
            it = K.InkItem(cx - col * (len(lines) + 1), top - 10, cx + size,
                           top + step * longest + 80,
                           t0=t0, speed=float(poem.get("speed", 4.0)), fonts=self.fonts, R=SS)
            for j, line in enumerate(lines):
                it.column(cx - j * col, top, line, size, step=step, fill=ink)
            bx = cx - len(lines) * col - 8
            if by:
                it.column(bx, top + 14, by, 17, step=21, fill=ink)
            if poem.get("seal"):
                it.seal(bx - (16 if by else -4), top + 22 + (len(by) * 21 if by else step * longest - 20),
                        26, poem["seal"])
            items.append(it.finish())
        cap = self.doc.get("caption")
        if cap:
            cx, top = float(cap["x"]), float(cap["y"])
            size, step = int(cap.get("size", 32)), int(cap.get("step", 40))
            it = K.InkItem(cx - size, top - 10, cx + size, top + 4 * step + 80,
                           t0=float(cap.get("t0", 0.4)), speed=4.0, fonts=self.fonts, R=SS)
            text = cap.get("text", "")
            it.column(cx, top, text, size, step=step, fill=ink)
            if cap.get("seal"):
                it.seal(cx - 17, top + len(text) * step + 14, 34, cap["seal"])
            items.append(it.finish())
        return items

    def frame(self, t: float, fade: bool = True) -> Image.Image:
        left = camera_left(t)
        x0 = int(left * SS)
        Wv, Hv = W_OUT * SS, H_OUT * SS
        fr = self.bg.crop((x0, 0, x0 + Wv, Hv)).convert("RGB")

        layers = [s for s in self.static if s[1] < x0 + Wv and s[1] + s[3].width > x0]
        for b, im in self.boats:
            bx = (b["x"] + b.get("v", 0.0) * t) * SS - im.width / 2
            by = (b["y"] + 1.2 * math.sin(t * 0.8 + b["x"] * 0.01)) * SS - im.height
            if bx < x0 + Wv and bx + im.width > x0:
                layers.append((float(b.get("z", b["y"])), int(bx), int(by), im))
        layers.sort(key=lambda s: s[0])
        for _z, x, y, im in layers:
            fr.paste(im, (x - x0, y), im)

        # 全卷统一调色（astra 的 grade）：饱和度、色温、向主调色拉近
        g = self.doc.get("grade")
        if g:
            arr = np.asarray(fr).astype(np.float32)
            lum = arr.mean(axis=2, keepdims=True)
            sat = float(g.get("sat", 1.0))
            arr = lum + (arr - lum) * sat
            if "tint" in g:
                arr = arr * np.float32(g["tint"])
            pull = g.get("pull")
            if pull:
                arr = arr * (1 - float(pull["k"])) + np.float32(pull["rgb"]) * float(pull["k"])
            if "contrast" in g:
                arr = 128 + (arr - 128) * float(g["contrast"])
            fr = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

        # 暮色：最后一段轻轻压暖压暗，不入夜
        dusk = GR.smoothstep(44.0, 60.0, np.float32(t))
        if dusk > 0:
            arr = np.asarray(fr).astype(np.float32)
            lum = arr.mean(axis=2, keepdims=True)
            arr = arr * (1 - 0.22 * dusk) + lum * 0.22 * dusk
            arr *= np.float32([1.0, 0.975, 0.93]) ** dusk
            fr = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

        if self.ink:
            K.draw_ink(fr, self.ink, t, x0)

        # 绢纹：乘法，跟着画布平移
        g = self.grain
        off = x0 % g.width
        tiled = Image.new("L", (Wv + g.width, Hv))
        for gx in range(0, Wv + g.width, g.width):
            for gy in range(0, Hv, g.height):
                tiled.paste(g, (gx, gy))
        gm = np.asarray(tiled.crop((off, 0, off + Wv, Hv))).astype(np.float32) / 128.0
        arr = np.asarray(fr).astype(np.float32) * gm[..., None]

        # 首尾各 1 秒淡入淡出到绢色
        k = min(1.0, t / 1.0, (DUR - t) / 0.8) if fade else 1.0
        if k < 1:
            arr = arr * k + np.float32([236, 231, 214]) * (1 - k)
        fr = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        return fr.resize((W_OUT, H_OUT), Image.LANCZOS)


# ---------------------------------------------------------------- 命令
def find_ffmpeg() -> str:
    """ffmpeg from FFMPEG, PATH, or the imageio-ffmpeg wheel (pip install imageio-ffmpeg)."""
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


def cmd_check(args):
    doc = load_composition()
    paths = sprite_paths()
    miss = sorted({it["s"] for it in doc["items"] + doc["boats"] if not resolve(it["s"], paths)})
    builds = sum(1 for it in doc["items"] if it["s"].startswith("bld_"))
    print(f"  坡岸 {len(doc['lands'])} 片  精灵 {len(doc['items'])} 件  雾 {len(doc['mist'])} 道  "
          f"船 {len(doc['boats'])} 条  建筑 {builds} 栋")
    tall = [(it["s"], it["h"]) for it in doc["items"]
            if it["s"].startswith("bld_") and it.get("h", 0) > 70]
    if tall:
        print(f"  超过 70px 的建筑: {tall}")
    ax = lambda it: it.get("x", it.get("px", 0))
    out = [(it["s"], ax(it)) for it in doc["items"] if not (-200 <= ax(it) <= CANVAS_W + 200)]
    if out:
        print(f"  越界: {out}")
    print("  缺图: " + (", ".join(miss) if miss else "无"))
    for k in range(4):
        lo, hi = 1800 * k, 1800 * k + 3720
        n = sum(1 for it in doc["items"] if lo <= ax(it) < hi)
        print(f"    段 {k}（x {lo}–{hi}）精灵 {n}")


def cmd_table(args):
    """打印当前（已执行改稿后）的全部件，一行一件，给 astra 改稿时对照编号用。"""
    doc = load_composition()
    print("# 坡岸 lands：编号 颜色 顶点")
    for ld in doc["lands"]:
        pts = " ".join(f"{int(x)},{int(y)}" for x, y in ld["pts"])
        print(f"{ld['_id']} {ld.get('color', '-')} {pts}")
    print("# 精灵 items：编号 素材 锚点 尺寸 [atmo] [z]")
    for it in sorted(doc["items"], key=lambda it: it.get("x", it.get("px", 0))):
        if "px" in it:
            pos = f"峰顶({int(it['px'])},{int(it['top'])}) 山脚y={int(it['foot'])}"
        else:
            pos = f"底({int(it['x'])},{int(it['y'])}) h={int(it['h'])}"
        extra = " ".join(x for x in (it.get("atmo", ""), f"z={int(it['z'])}" if "z" in it else "",
                                     "flip" if it.get("flip") else "") if x)
        print(f"{it['_id']} {it['s']} {pos} {extra}".rstrip())
    print("# 雾 mist：编号 x0-x1 y h a")
    for m in doc["mist"]:
        print(f"{m['_id']} {int(m['x0'])}-{int(m['x1'])} y={int(m['y'])} h={int(m['h'])} a={m.get('a', 0.7)}")
    print("# 舟 boats：编号 素材 (x,y) h v")
    for b in doc["boats"]:
        print(f"{b['_id']} {b['s']} ({int(b['x'])},{int(b['y'])}) h={int(b['h'])} v={b.get('v', 0)}")


def cmd_preview(args):
    film = Film(load_composition())
    if film.missing:
        print("  缺图:", sorted(set(film.missing)))
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for t in args.seconds:
        p = out / f"t{t:05.1f}.jpg"
        film.frame(t).save(p, "JPEG", quality=90)
        print(f"  {p}")


def cmd_strip(args):
    """整卷一张缩略长图：看全卷的开合、聚散、留白，比逐帧看清楚得多。"""
    film = Film(load_composition())
    # 每 16 秒一帧刚好首尾相接（1920 / 120 = 16），最后一帧取 t=60 贴在卷尾
    times = []
    for target in (0, 1920, 3840, 5760, TRAVEL):     # 画面左缘依次落在这些位置
        lo, hi = 0.0, DUR
        for _ in range(50):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if camera_left(mid) < target else (lo, mid)
        times.append(hi)
    strip = Image.new("RGB", (CANVAS_W, H_OUT))
    for t in times:
        strip.paste(film.frame(t, fade=False), (int(camera_left(t)), 0))
    strip = strip.resize((strip.width * args.height // H_OUT, args.height), Image.LANCZOS)
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    strip.save(args.out, "JPEG", quality=88)
    print(f"  {args.out} {strip.size}")


def cmd_render(args):
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    film = Film(load_composition())
    n = int(DUR * FPS)
    cmd = [find_ffmpeg(), "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W_OUT}x{H_OUT}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
           "-tune", "film", "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    started = time.time()
    try:
        for fi in range(n):
            proc.stdin.write(film.frame(fi / FPS).tobytes())
            if (fi + 1) % 150 == 0:
                print(f"    {fi + 1}/{n} 帧  {(fi + 1) / (time.time() - started):.1f} fps",
                      flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    print(f"  完成 {args.out}  {(time.time() - started) / 60:.1f} 分钟")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").set_defaults(func=cmd_check)
    sub.add_parser("table").set_defaults(func=cmd_table)
    p = sub.add_parser("preview")
    p.add_argument("seconds", type=float, nargs="+")
    p.add_argument("--out", default="out/preview")
    p.set_defaults(func=cmd_preview)
    s = sub.add_parser("strip")
    s.add_argument("--out", default="out/strip.jpg")
    s.add_argument("--height", type=int, default=260)
    s.set_defaults(func=cmd_strip)
    r = sub.add_parser("render")
    r.add_argument("--out", default=str(ROOT / "out" / "scroll.mp4"))
    r.set_defaults(func=cmd_render)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
