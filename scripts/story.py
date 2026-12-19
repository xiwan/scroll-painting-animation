#!/usr/bin/env python3
"""《千里江山图》60 秒：故事版。

compose.py 画的是一幅静态的卷（每件东西放哪由 astra 逐件指定）；这里在它上面加
**导演层**——全部来自 astra 看过原作之后写的方案（assets/compose/story.json）：

    camera    镜头关键帧 {t, cx, cy, zoom}：可以停、慢、推近、仰拉
    actors    沿路径走的角色（主角、行旅、舟子），走路带颠动，停下就站住
    flocks    雁阵：成行的鸟，翅膀扇动
    chapters  章节题签：到点在画上逐字晕墨写出来
    grade     按原作定的全卷设色（绢色、江水、坡岸、雾、饱和度、对比度、年代感）
    music     配乐文件（Suno 生成），出片时合成进去

    story.py preview 3 12 41 --out /tmp/s
    story.py sheet --out /tmp/s_sheet.jpg      # 全片 12 个时刻拼一张，给 astra 审
    story.py render --out out/story.mp4
"""
import argparse
import json
import math
import pathlib
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compose as C  # noqa: E402
import ground as GR  # noqa: E402
import scrollkit as K  # noqa: E402

ROOT = C.ROOT
STORY = ROOT / "assets" / "compose" / "story.json"
W_OUT, H_OUT, SS, FPS, DUR = C.W_OUT, C.H_OUT, C.SS, C.FPS, C.DUR


def load_story() -> dict:
    return json.loads(STORY.read_text(encoding="utf-8")) if STORY.exists() else {}


def pchip(xs, ys, x: float) -> float:
    """单调三次 Hermite 插值（Fritsch–Carlson）。

    astra 指出：每段关键帧各做一次 ease-in-out，镜头会每两秒刹一次车；
    PCHIP 过关键帧时速度连续，只有相邻两帧取值相同时才真正停住，而且不会过冲。
    """
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] if h[i] else 0.0 for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    for i in range(n - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / h[i]
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1
            h10 = t ** 3 - 2 * t ** 2 + t
            h01 = -2 * t ** 3 + 3 * t ** 2
            h11 = t ** 3 - t ** 2
            return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]
    return ys[-1]


def ease(u: float) -> float:
    """关键帧之间的缓动：两端慢、中间快（smootherstep），停和起都不生硬。"""
    u = min(1.0, max(0.0, u))
    return u * u * u * (u * (u * 6 - 15) + 10)


def interp_keys(keys: list, t: float, fields) -> dict:
    if t <= keys[0]["t"]:
        return {f: float(keys[0][f]) for f in fields}
    if t >= keys[-1]["t"]:
        return {f: float(keys[-1][f]) for f in fields}
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t <= b["t"]:
            u = ease((t - a["t"]) / max(1e-6, b["t"] - a["t"]))
            return {f: float(a[f]) + (float(b[f]) - float(a[f])) * u for f in fields}
    return {f: float(keys[-1][f]) for f in fields}


def interp_path(path: list, t: float):
    """[[t, x, y], ...] 上线性插值（人走路是匀速的），返回 (x, y, vx)。"""
    if t <= path[0][0]:
        return path[0][1], path[0][2], 0.0
    if t >= path[-1][0]:
        return path[-1][1], path[-1][2], 0.0
    for a, b in zip(path, path[1:]):
        if a[0] <= t <= b[0]:
            dt = max(1e-6, b[0] - a[0])
            u = (t - a[0]) / dt
            return (a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u, (b[1] - a[1]) / dt)
    return path[-1][1], path[-1][2], 0.0


def make_recolor(spec: dict):
    """山体分区设色（astra 方案 §4）：从峰到脚 u = 0→1，顶部压石青、腰部石绿、脚下赭石。

    只换"色"不换"明暗"：目标色按原像素的亮度重新缩放后再混合，皴法和墨线都留着；
    深墨线、近中性的亮处（瀑布、云）不参与染色。分区边界做平滑过渡，再乘上
    "原本就是蓝绿色"的程度，这样不会在每座山上刷出一条条水平色带。
    """
    regions = spec.get("regions", [])
    smooth = float(spec.get("smooth_boundary", 0.12))
    cols = {k: np.float32(v) for k, v in spec.items()
            if isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v)}

    def lum(rgb):
        return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114

    def recolor(im: Image.Image, name: str) -> Image.Image:
        a = np.asarray(im).astype(np.float32)
        rgb, alpha = a[..., :3], a[..., 3:]
        h = rgb.shape[0]
        u = (np.arange(h, dtype=np.float32) / max(1, h - 1))[:, None]
        target = np.zeros_like(rgb)
        weight = np.zeros(rgb.shape[:2], np.float32)
        for r in regions:
            key = r["target"]
            if "main_core" in name and r["u0"] == 0 and spec.get("main_peak_tip_target"):
                key = spec["main_peak_tip_target"]
            w = (GR.smoothstep(r["u0"] - smooth, r["u0"] + smooth, u)
                 * (1 - GR.smoothstep(r["u1"] - smooth, r["u1"] + smooth, u)))
            if r["u0"] <= 0:
                w = 1 - GR.smoothstep(r["u1"] - smooth, r["u1"] + smooth, u)
            if r["u1"] >= 1:
                w = GR.smoothstep(r["u0"] - smooth, r["u0"] + smooth, u)
            w = np.broadcast_to(w, weight.shape)
            target += cols[key] * (w * float(r["mix"]))[..., None]
            weight += w * float(r["mix"])
        mix = np.clip(weight, 0, 1)
        tgt = target / np.maximum(weight, 1e-4)[..., None]
        L = lum(rgb)
        Lt = np.maximum(lum(tgt), 1.0)
        shifted = tgt * (L / Lt)[..., None]
        sat = rgb.max(axis=2) - rgb.min(axis=2)
        keep = GR.smoothstep(55, 85, L)                               # 深墨线不染
        if spec.get("exclude_neutral_highlights", True):
            keep *= 1 - GR.smoothstep(175, 215, L) * (1 - GR.smoothstep(20, 45, sat))
        colored = GR.smoothstep(10, 35, sat)                          # 本来就有颜色的地方才染
        k = (mix * keep * (0.35 + 0.65 * colored))[..., None]
        out = rgb * (1 - k) + shifted * k
        return Image.fromarray(np.clip(np.concatenate([out, alpha], 2), 0, 255).astype(np.uint8))

    return recolor


def make_ripples(spec: dict, water_top, water_bottom, y_from: float):
    """江面细水纹（astra 方案 §4）：断续的短横线，近密远疏，颜色取江水的深浅变体。

    原作整片江面铺满极细的水纹，这是它"有重量"的原因之一。线画在坡岸之前，
    坡岸盖上来就自然只剩水面上的。"""
    import random

    def bake(im: Image.Image) -> Image.Image:
        rnd = random.Random(int(spec.get("seed", 1113)))
        W, H = im.size
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        lo, hi = spec.get("length_px", [8, 43])
        wl, wh = spec.get("width_px", [0.5, 0.9])
        ol, oh = spec.get("opacity", [0.035, 0.09])
        near = float(spec.get("near_density_multiplier", 1.6))
        top, bot = np.float32(water_top), np.float32(water_bottom)
        area = (C.CANVAS_W * (C.H_OUT - y_from))
        n = int(area / 260)
        for _ in range(n):
            y = y_from + (C.H_OUT - y_from) * rnd.random() ** (1 / near)   # 越往下越密
            x = rnd.uniform(0, C.CANVAS_W)
            depth = (y - y_from) / (C.H_OUT - y_from)
            L = rnd.uniform(lo, hi) * (0.55 + 0.6 * depth)
            base = top + (bot - top) * depth
            col = base * (0.72 if rnd.random() < 0.6 else 1.22)
            a = int(255 * rnd.uniform(ol, oh) * (0.7 + 0.6 * depth))
            sag = rnd.uniform(-1.2, 1.2)
            pts = [(x * SS, y * SS), ((x + L / 2) * SS, (y + sag) * SS), ((x + L) * SS, y * SS)]
            d.line(pts, fill=tuple(int(min(255, c)) for c in col) + (a,),
                   width=max(1, round(rnd.uniform(wl, wh) * SS)))
        base = im.convert("RGBA")
        base.alpha_composite(lay)
        return base.convert("RGB")

    return bake


class StoryFilm(C.Film):
    def prepare_items(self, doc: dict) -> None:
        ext = self.story.get("extensions", {})
        mc = ext.get("mountain_color")
        if mc:
            self.spr.recolor = make_recolor(mc)

    def __init__(self, doc: dict, story: dict):
        grade = dict(story.get("grade", {}))
        # 设色里的颜色直接改底图；系数类的留给逐帧调色
        colors = doc.setdefault("colors", {})
        for k in ("silk", "water_top", "water_bottom", "land", "sand", "mist", "ink"):
            if k in grade:
                colors[k] = grade[k]
        for ld in doc.get("lands", []):
            if "land" in grade and story.get("recolor_lands", True):
                ld["color"] = grade["land"]
        doc["grade"] = {k: grade[k] for k in ("sat", "contrast", "tint", "pull") if k in grade}
        self.story = story
        self.ext = story.get("extensions", {})
        self._fall_masks = {}
        # 雾色、大气透视都跟着全卷设色走（不再是乳白）
        if "mist" in grade:
            C.HAZE_RGB = list(grade["mist"])
        C.ATMO.update({"far": {"desat": 0.29, "lift": 0.09, "haze": 0.22},
                       "mid": {"desat": 0.10, "lift": 0.035, "haze": 0.08},
                       "near": {"desat": 0.035, "lift": 0.012, "haze": 0.025}})
        wr = self.ext.get("water_ripples")
        if wr and wr.get("enabled", True):
            self.bake_ripples = make_ripples(wr, colors.get("water_top", [133, 134, 86]),
                                             colors.get("water_bottom", [69, 82, 51]),
                                             float(doc.get("water_fade", [420, 820])[0]))
        wt, wb = np.float32(colors.get("water_top", [133, 134, 86])), np.float32(colors.get("water_bottom", [69, 82, 51]))
        self.wake_rgb = np.clip((wt + wb) / 2 * 1.35, 0, 255)
        self.fall_rgb = self.ext.get("mountain_color", {}).get("waterfall", [202, 185, 139])
        super().__init__(doc)
        self.silk = np.float32(colors.get("silk", [236, 229, 208]))
        self.age = float(grade.get("age", 0.0))
        self.camera = sorted(story.get("camera", []), key=lambda k: k["t"])
        self.actors = []
        for a in story.get("actors", []):
            name = C.resolve(a["s"], self.paths)
            if not name:
                self.missing.append(a["s"])
                continue
            self.actors.append((a, name))
        self.flocks = story.get("flocks", [])
        self.chapter_ink = self.build_chapters()
        self.out_grain = self.output_grain()
        sw, sh = C.CANVAS_W // 8, C.H_OUT // 8
        px = np.arange(sw, dtype=np.float32)[None, :] * 8
        py = np.arange(sh, dtype=np.float32)[:, None] * 8
        stain = (0.6 * GR.noise2(px, py, 900, 260, 901) + 0.4 * GR.noise2(px, py, 260, 90, 903))
        top = GR.smoothstep(380, 0, py)                   # 天头：越往上越深
        self.stain = (1 + 0.055 * stain - 0.16 * top * (0.7 + 0.3 * stain)).astype(np.float32)

    # ---------------------------------------------------------------- 素材
    def build_chapters(self):
        items = []
        cr = self.story.get("extensions", {}).get("chapter_render", {})
        ink = tuple(cr.get("ink", self.doc.get("colors", {}).get("ink", [65, 65, 53]))) + \
            (int(255 * float(cr.get("opacity", 0.9))),)
        chapters = self.story.get("chapters", [])
        for ci, ch in enumerate(chapters):
            ch = dict(ch)
            ch.setdefault("speed", 1.0 / float(cr.get("character_interval_s", 0.38)))
            if cr.get("last_chapter_hold_to_end") and ci == len(chapters) - 1:
                ch["t1"] = 1e9
            size = int(ch.get("size", 36))
            step = int(size * 1.22)
            text = ch["text"]
            x, y = float(ch["x"]), float(ch["y"])
            it = K.InkItem(x - size, y - 8, x + size, y + step * len(text) + 50,
                           t0=float(ch["t0"]), speed=float(ch.get("speed", 3.0)),
                           fonts=self.fonts, R=SS)
            it.column(x, y, text, size, step=step, fill=ink)
            if ch.get("seal"):
                it.seal(x - size * 0.42, y + step * len(text) + 6, int(size * 0.62), ch["seal"])
            d = it.finish()
            d["t1"] = float(ch.get("t1", 1e9))
            items.append(d)
        return items

    def output_grain(self) -> Image.Image:
        """成片分辨率上的绢纹 + 原作那种竖向的绢丝条痕与上缘的年久发暗。"""
        s = 768
        px = np.arange(s, dtype=np.float32)[None, :]
        py = np.arange(s, dtype=np.float32)[:, None]
        g = (0.50 * GR.noise2(px, py, 1.6, 1.6, 801) + 0.30 * GR.noise2(px, py, 0.8, 6.0, 803)
             + 0.20 * GR.noise2(px, py, 9.0, 0.9, 807))
        streak = GR.noise2(px, py * 0 + 0.5, 3.5, 1.0, 809) * 0.5 + GR.noise2(px, py * 0, 37, 1, 811)
        strength = float(self.story.get("extensions", {}).get("silk_texture", {}).get("strength", 0.03))
        v = 128 + (g * 0.65 + streak * 0.35) * 128 * strength * 1.6
        return Image.fromarray(np.clip(v, 0, 255).astype(np.uint8))

    # ---------------------------------------------------------------- 镜头
    def view(self, t: float):
        if not self.camera:
            left = C.camera_left(t)
            return left + W_OUT / 2, H_OUT / 2, 1.0
        ts = [k["t"] for k in self.camera]
        cx = pchip(ts, [float(k["cx"]) for k in self.camera], t)
        cy = pchip(ts, [float(k["cy"]) for k in self.camera], t)
        z = math.exp(pchip(ts, [math.log(max(1.0, float(k["zoom"]))) for k in self.camera], t))
        k = {"cx": cx, "cy": cy}
        z = max(1.0, z)
        vw, vh = W_OUT / z, H_OUT / z
        cx = min(max(k["cx"], vw / 2), C.CANVAS_W - vw / 2)
        cy = min(max(k["cy"], vh / 2), H_OUT - vh / 2)
        return cx, cy, z

    # ---------------------------------------------------------------- 动态
    def actor_pos(self, a: dict, t: float):
        path = a["path"]
        if a.get("motion") == "boat":
            # 船用 PCHIP：转向是圆的，进出港有自然的减速
            ts = [p[0] for p in path]
            x = pchip(ts, [p[1] for p in path], t)
            y = pchip(ts, [p[2] for p in path], t)
            x2 = pchip(ts, [p[1] for p in path], t + 0.05)
            return x, y, (x2 - x) / 0.05
        return interp_path(path, t)

    def actor_layers(self, t: float):
        out = []
        ar = self.ext.get("actor_render", {})
        occ = self.ext.get("registration", {}).get("long_bridge", {})
        for a, name in self.actors:
            path = a["path"]
            if ar.get("visible_only_inside_path_time", True) and not (path[0][0] <= t <= path[-1][0]):
                continue
            for pose in a.get("poses", []):           # 姿态按时间切换，锚点相同
                if t >= pose["t"]:
                    name = C.resolve(pose["s"], self.paths) or name
            x, y, vx = self.actor_pos(a, t)
            moving = abs(vx) > 3
            flip = bool(a.get("flip"))
            if a.get("flip_when_left") and vx < -3:
                flip = not flip
            if a.get("motion") == "boat":
                amp = ar.get("boat_bob_amplitude_px", 0.9) if moving else ar.get("boat_stopped_bob_amplitude_px", 0.35)
                y += amp * math.sin(2 * math.pi * t / ar.get("boat_bob_period_s", 2.7) + x * 0.01)
            elif moving:
                y -= abs(math.sin(t * 7.5 + x * 0.05)) * max(1.0, a["h"] * 0.06)
            im = self.spr.get(name, int(a["h"]), flip, a.get("atmo"))
            z = float(a.get("z", y + 0.5))
            if occ and a["id"] == occ.get("occluded_actor"):
                bridge = self.by_id.get(occ.get("id"))
                if bridge and occ["left_abutment"][0] - 60 < x < occ["right_abutment"][0] + 60:
                    z = bridge[0] - 1                # 过桥这一段排在桥后
                t0, t1 = occ.get("occlusion_time", (0, 0))
                fade = min(1.0, max(0.0, abs(t - (t0 + t1) / 2) - (t1 - t0) / 2 + 0.25) / 0.25)
                if fade < 1:                          # 桥下暗影里，短暂看不见他
                    im = im.copy()
                    im.putalpha(im.getchannel("A").point(lambda v, f=0.08 + 0.92 * fade: int(v * f)))
            out.append((z, int(x * SS - im.width / 2), int(y * SS - im.height), im))
        return out

    def draw_wakes(self, img: Image.Image, t: float, ox: float, oy: float):
        """船尾水痕：几道从船尾向后张开的细弧，3 秒消散；停船不再产生。"""
        wk = self.ext.get("boat_wake")
        if not wk:
            return
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        col = tuple(int(c) for c in self.wake_rgb)
        life = float(wk.get("life_s", 3))
        for a, name in self.actors:
            if a["id"] not in wk.get("actors", []):
                continue
            path = a["path"]
            for k in range(1, 7):
                tau = k * life / 6
                tt = t - tau
                if not (path[0][0] <= tt <= path[-1][0]):
                    continue
                x, y, vx = self.actor_pos(a, tt)
                if abs(vx) < 4:
                    continue
                back = -1 if vx > 0 else 1
                stern = x + back * a["h"] * 0.9
                fade = (1 - tau / life) * float(wk.get("opacity", 0.15)) * 255
                L = 45 + 50 * (tau / life)
                spread = 4 + 9 * (tau / life)
                for side in (-1, 1):
                    pts = [(stern, y), (stern + back * L * 0.5, y + side * spread * 0.45),
                           (stern + back * L, y + side * spread)]
                    d.line([((px - ox) * SS, (py - oy) * SS) for px, py in pts],
                           fill=col + (int(fade),), width=max(1, int(0.9 * SS)))
        img.paste(lay, (0, 0), lay)

    def draw_falls(self, img: Image.Image, t: float, x0: int, y0: int):
        """瀑布动态：在瀑布素材里亮而不饱和的那几缕水上，叠一层向下流的细亮纹。"""
        for spec in self.ext.get("waterfall_motion", []):
            entry = self.by_id.get(spec["id"])
            if not entry:
                continue
            _z, ex, ey, im = entry
            if ex > x0 + img.width or ex + im.width < x0:
                continue
            key = spec["id"]
            if key not in self._fall_masks:
                a = np.asarray(im).astype(np.float32)
                lum = a[..., :3].mean(axis=2)
                sat = a[..., :3].max(axis=2) - a[..., :3].min(axis=2)
                m = GR.smoothstep(150, 205, lum) * (1 - GR.smoothstep(25, 60, sat)) * (a[..., 3] / 255)
                self._fall_masks[key] = m
            m = self._fall_masks[key]
            h, w = m.shape
            yy = np.arange(h, dtype=np.float32)[:, None]
            xx = np.arange(w, dtype=np.float32)[None, :]
            phase = yy / SS - float(spec.get("speed_px_s", 24)) * t + np.sin(xx * 0.9) * 6
            streak = (0.5 + 0.5 * np.sin(phase * 0.55)) ** 6
            alpha = np.clip(m * streak * float(spec.get("opacity", 0.18)) * 255, 0, 255).astype(np.uint8)
            if alpha.max() == 0:
                continue
            lay = Image.new("RGBA", (w, h), tuple(int(c) for c in self.fall_rgb) + (0,))
            lay.putalpha(Image.fromarray(alpha))
            img.paste(lay, (ex - x0, ey - y0), lay)

    def draw_flocks(self, img: Image.Image, t: float, ox: float, oy: float):
        """雁阵：人字形，领头雁在前。每只是一笔墨色的折线，翅膀上下扇。"""
        d = ImageDraw.Draw(img)
        fr_ = self.story.get("extensions", {}).get("flock_render", {})
        ink = tuple(int(c) for c in fr_.get("ink", self.doc.get("colors", {}).get("ink", [65, 65, 53])))
        fade_s = float(fr_.get("fade_s", 0.8))
        for f in self.flocks:
            if not (f["t0"] <= t <= f["t1"]):
                continue
            hx, hy, vx = interp_path(f["path"], t)
            n = int(f.get("n", 7))
            size = float(f.get("size", 12))
            back = -1 if vx >= 0 else 1
            fade = min(1.0, (t - f["t0"]) / fade_s if f["t0"] > 0 else 1.0, (f["t1"] - t) / fade_s)
            col = tuple(int(c * fade + self.silk[i] * (1 - fade)) for i, c in enumerate(ink))
            jit = float(fr_.get("formation_jitter", 0.12))
            pj = float(fr_.get("wing_phase_jitter", 0.35))
            for i in range(n):
                rank = (i + 1) // 2
                side = 1 if i % 2 else -1
                sz = size * (1 - 0.06 * rank)
                bx = hx + back * rank * size * 1.9 + math.sin(t * 1.3 + i * 2.1) * size * jit * 1.4
                by = hy + side * rank * size * 1.05 + math.cos(t * 1.1 + i * 1.7) * size * jit
                flap = math.sin(t * 8.0 + i * (1.0 + pj * 2.3))
                w = sz * 0.95
                lift = sz * (0.10 + 0.32 * flap)              # 翅尖高出身子多少
                wid = max(1, int(round(sz * 0.075 * SS)))
                for sgn in (-1, 1):
                    pts = [(bx, by), (bx + sgn * w * 0.30, by - lift * 0.85 - sz * 0.10),
                           (bx + sgn * w * 0.62, by - lift * 1.05), (bx + sgn * w, by - lift * 0.55)]
                    d.line([((px - ox) * SS, (py - oy) * SS) for px, py in pts], fill=col,
                           width=wid, joint="curve")
                r = sz * 0.10 * SS
                cxp, cyp = (bx - ox) * SS, (by - oy) * SS
                d.ellipse([cxp - r * 1.6, cyp - r, cxp + r * 1.6, cyp + r], fill=col)

    # ---------------------------------------------------------------- 帧
    def frame(self, t: float, fade: bool = True) -> Image.Image:
        cx, cy, z = self.view(t)
        vw, vh = W_OUT / z, H_OUT / z
        ox, oy = cx - vw / 2, cy - vh / 2                 # 视窗左上角（画布像素）
        x0, y0 = int(ox * SS), int(oy * SS)
        Wv, Hv = int(vw * SS), int(vh * SS)
        fr = self.bg.crop((x0, y0, x0 + Wv, y0 + Hv)).convert("RGB")

        layers = [s for s in self.static if s[1] < x0 + Wv and s[1] + s[3].width > x0]
        for b, im in self.boats:
            bx = (b["x"] + b.get("v", 0.0) * t) * SS - im.width / 2
            by = (b["y"] + 1.2 * math.sin(t * 0.8 + b["x"] * 0.01)) * SS - im.height
            if bx < x0 + Wv and bx + im.width > x0:
                layers.append((float(b.get("z", b["y"])), int(bx), int(by), im))
        layers += [l for l in self.actor_layers(t) if l[1] < x0 + Wv and l[1] + l[3].width > x0]
        layers.sort(key=lambda s: s[0])
        for _z, x, y, im in layers:
            fr.paste(im, (x - x0, y - y0), im)
        self.draw_falls(fr, t, x0, y0)
        self.draw_wakes(fr, t, ox, oy)
        self.draw_flocks(fr, t, ox, oy)

        arr = np.asarray(fr).astype(np.float32)
        g = self.doc.get("grade") or {}
        if g:
            lum = arr.mean(axis=2, keepdims=True)
            arr = lum + (arr - lum) * float(g.get("sat", 1.0))
            if "tint" in g:
                arr = arr * np.float32(g["tint"])
            if g.get("pull"):
                k = float(g["pull"]["k"])
                arr = arr * (1 - k) + np.float32(g["pull"]["rgb"]) * k
            if "contrast" in g:
                m = arr.mean()
                arr = m + (arr - m) * float(g["contrast"])
        fr = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

        # 卷上的字：题签、题诗、章节题签。它们写在"纸"上，不受调色影响
        if self.ink:
            K.draw_ink(fr, [dict(it, y0=it["y0"] - oy) for it in self.ink], t, x0)
        for it in self.chapter_ink:
            fo = float(self.story.get("extensions", {}).get("chapter_render", {}).get("fade_out_s", 1.5))
            if t > it["t1"] + fo:
                continue
            im = K.ink_image(it, t)
            if im is None:
                continue
            if t > it["t1"]:
                a = im.getchannel("A").point(lambda v, q=1 - (t - it["t1"]) / fo: int(v * q))
                im = im.copy()
                im.putalpha(a)
            px = int(round(it["x0"] * SS)) - x0
            py = int(round(it["y0"] * SS)) - y0
            fr.paste(im, (px, py), im)

        out = fr.resize((W_OUT, H_OUT), Image.LANCZOS)
        arr = np.asarray(out).astype(np.float32)
        sx0, sy0 = ox / 8, oy / 8
        sm = Image.fromarray(self.stain, mode="F").transform(
            (W_OUT, H_OUT), Image.EXTENT, (sx0, sy0, sx0 + vw / 8, sy0 + vh / 8), Image.BILINEAR)
        arr = arr * np.asarray(sm, dtype=np.float32)[..., None]

        # 年代感：上下两缘略暗、略暖，像原作老绢的边
        if self.age > 0:
            yy = np.linspace(0, 1, H_OUT, dtype=np.float32)[:, None, None]
            edge = (GR.smoothstep(0.30, 0.0, yy) * 0.10 + GR.smoothstep(0.82, 1.0, yy) * 0.06) * self.age
            arr = arr * (1 - edge) + arr * np.float32([0.86, 0.80, 0.66]) * edge

        # 绢纹：跟着画布走（按视窗左缘在成片尺度上的位置平移）
        gr = self.out_grain
        offx = int(ox * z) % gr.width
        offy = int(oy * z) % gr.height
        tiles = Image.new("L", (W_OUT + gr.width, H_OUT + gr.height))
        for gx in range(0, tiles.width, gr.width):
            for gy in range(0, tiles.height, gr.height):
                tiles.paste(gr, (gx, gy))
        gm = np.asarray(tiles.crop((offx, offy, offx + W_OUT, offy + H_OUT))).astype(np.float32) / 128.0
        arr = arr * gm[..., None]

        k = min(1.0, t / 1.2, (DUR - t) / 1.0) if fade else 1.0
        if k < 1:
            arr = arr * k + self.silk * (1 - k)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- 命令
def build() -> StoryFilm:
    story = load_story()
    film = StoryFilm(C.load_composition(), story)
    if film.missing:
        print("  缺图:", sorted(set(film.missing)))
    print(f"  镜头关键帧 {len(film.camera)}  角色 {len(film.actors)}  雁阵 {len(film.flocks)}  "
          f"章节题签 {len(film.chapter_ink)}")
    return film


def cmd_preview(args):
    film = build()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for t in args.seconds:
        p = out / f"t{t:05.1f}.jpg"
        film.frame(t).save(p, "JPEG", quality=90)
        print(f"  {p}")


def cmd_sheet(args):
    """全片若干时刻拼成一张，每格标秒数——给 astra 看整部片的节奏。"""
    film = build()
    ts = args.times or [1.5, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 57]
    cols = 3
    w, h = 632, 356
    rows = (len(ts) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(ts):
        im = film.frame(t).resize((w, h), Image.LANCZOS)
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 64, y + 20], fill=(0, 0, 0))
        d.text((x + 5, y + 4), f"{t:.1f}s", fill=(255, 255, 255))
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out, "JPEG", quality=88)
    print(f"  {args.out} {sheet.size}")


def cmd_render(args):
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    film = build()
    n = int(DUR * FPS)
    tmp = str(pathlib.Path(args.out).with_suffix(".video.mp4"))
    cmd = [C.find_ffmpeg(), "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W_OUT}x{H_OUT}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
           "-tune", "film", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    started = time.time()
    try:
        for fi in range(n):
            proc.stdin.write(film.frame(fi / FPS).tobytes())
            if (fi + 1) % 150 == 0:
                print(f"    {fi + 1}/{n} 帧  {(fi + 1) / (time.time() - started):.1f} fps", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    music = film.story.get("music_file")
    pick = ROOT / "assets" / "music" / "pick.json"
    if not music and pick.exists():               # written by make_music.py pick
        chosen = json.loads(pick.read_text())
        music = chosen["file"]
        film.story.setdefault("music_start", chosen["start"])
    if music and (ROOT / music).exists():
        # 配乐：从选定的起点截 60 秒；按 astra 的增益关键帧做音量包络（34 秒桥下压低、
        # 结尾收）；首尾淡入淡出；响度 -16 LUFS、真峰值 -1 dBTP；采样率写死 48 kHz
        start = float(film.story.get("music_start", 0.0))
        keys = film.story.get("extensions", {}).get("audio", {}).get("music_gain_keys", [])
        env = "1"
        if keys:
            expr = f"{10 ** (keys[-1][1] / 20):.5f}"
            for (ta, ga), (tb, gb) in reversed(list(zip(keys, keys[1:]))):
                va, vb = 10 ** (ga / 20), 10 ** (gb / 20)
                expr = (f"if(lt(t,{tb}),{va:.5f}+({vb:.5f}-{va:.5f})*(t-{ta})/{max(1e-3, tb - ta)},{expr})")
            env = expr
        lufs = film.story.get("extensions", {}).get("audio", {}).get("integrated_lufs", -16)
        tp = film.story.get("extensions", {}).get("audio", {}).get("true_peak_dbtp", -1)
        subprocess.run([C.find_ffmpeg(), "-y", "-i", tmp, "-ss", str(start), "-t", str(DUR),
                        "-i", str(ROOT / music),
                        "-filter_complex",
                        f"[1:a]asetpts=PTS-STARTPTS,volume='{env}':eval=frame,afade=t=in:d=1.2,"
                        f"afade=t=out:st={DUR - 2.5}:d=2.5,loudnorm=I={lufs}:TP={tp}:LRA=11,"
                        "aresample=48000[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-ar", "48000", "-shortest", "-movflags", "+faststart", args.out],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pathlib.Path(tmp).unlink()
    else:
        pathlib.Path(tmp).replace(args.out)
    print(f"  完成 {args.out}  {(time.time() - started) / 60:.1f} 分钟")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preview")
    p.add_argument("seconds", type=float, nargs="+")
    p.add_argument("--out", default="out/story_preview")
    p.set_defaults(func=cmd_preview)
    s = sub.add_parser("sheet")
    s.add_argument("--out", default="out/story_sheet.jpg")
    s.add_argument("--times", type=float, nargs="*")
    s.set_defaults(func=cmd_sheet)
    r = sub.add_parser("render")
    r.add_argument("--out", default=str(ROOT / "out" / "story.mp4"))
    r.set_defaults(func=cmd_render)
    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
