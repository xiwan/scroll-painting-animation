#!/usr/bin/env python3
"""长卷底图的烘焙：天、近岸地面、沙岸、江面。

配色与噪声尺度全部来自 astra 看图后开的方子（references/art/02-ground.md、
03-shoreline.md）。这里只负责把那些数字实现成向量化的计算。

整幅是 43000 × 2160 像素，一张 float32 就 1.1 GB，所以按列分块算
（engine.md §1），每块只有几十 MB。
"""
import math

import numpy as np
from PIL import Image

CHUNK = 1024                      # 每次算多少列（内部像素）

# ---- 地色（astra C1）。不按功能团硬切换：功能团只改权重，噪声决定色块形状。
GRASS = np.float32([165, 187, 151])     # 石绿草地
BASE = np.float32([188, 197, 161])      # 赭绿缓坡，近岸基础地色
EARTH = np.float32([205, 195, 158])     # 黄赭裸土
WET = np.float32([154, 178, 157])       # 湿岸灰绿
FOOT = np.float32([140, 165, 139])      # 山脚深绿
BUILDING_EARTH = np.float32([207, 195, 157])

SKY = np.float32([238, 233, 217])
WATER_TOP = np.float32([208, 222, 208])
WATER_BOTTOM = np.float32([160, 182, 180])

SAND_DRY = np.float32([207, 199, 165])
SAND_WET = np.float32([183, 188, 159])


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _lattice(seed: int, ny: int, nx: int) -> np.ndarray:
    return np.random.default_rng(seed).random((ny, nx), dtype=np.float32) * 2.0 - 1.0


# 全局格点的尺寸。噪声必须在整幅长卷上连续：如果按列块各自生成格点，
# 块与块的边界会在地面上留下竖直的矩形接缝（第一版就是这么翻车的）。
# 用一张固定大小的格点、按绝对格点坐标取模索引，就在所有块之间天然对齐。
# 周期 = 格数 × 特征尺度，最小的尺度 23 也有 23×2048 ≈ 47000 世界单位，
# 远长于全卷的 15466，所以看不出重复。
LATTICE_X, LATTICE_Y = 2048, 256
_LATTICE_CACHE: dict[int, np.ndarray] = {}


def _global_lattice(seed: int) -> np.ndarray:
    if seed not in _LATTICE_CACHE:
        _LATTICE_CACHE[seed] = _lattice(seed, LATTICE_Y, LATTICE_X)
    return _LATTICE_CACHE[seed]


def noise2(xx: np.ndarray, yy: np.ndarray, sx: float, sy: float, seed: int) -> np.ndarray:
    """各向异性的二维值噪声，输出 [-1, 1]。

    astra 要求横向特征尺度是纵向的 2–3 倍，色块才顺着长卷铺开，所以 x 和 y
    用不同的格子尺寸；格点随机值做平滑插值，够用且比 Perlin 省事。
    xx 形状 (1, W)、yy 形状 (H, 1)，广播成 (H, W)。
    """
    fx, fy = xx / sx, yy / sy
    ix0 = np.floor(fx).astype(np.int64)
    iy0 = np.floor(fy).astype(np.int64)
    tx = smoothstep(0.0, 1.0, fx - ix0)
    ty = smoothstep(0.0, 1.0, fy - iy0)
    grid = _global_lattice(seed)
    ax = np.mod(ix0, LATTICE_X)
    ay = np.mod(iy0, LATTICE_Y)
    ax1 = np.mod(ix0 + 1, LATTICE_X)
    ay1 = np.mod(iy0 + 1, LATTICE_Y)
    v00 = grid[ay, ax]
    v10 = grid[ay, ax1]
    v01 = grid[ay1, ax]
    v11 = grid[ay1, ax1]
    top = v00 + (v10 - v00) * tx
    bot = v01 + (v11 - v01) * tx
    return top + (bot - top) * ty


def noise1(x: np.ndarray, sx: float, seed: int) -> np.ndarray:
    """一维版本，用于沙岸宽度这类只随卷轴变化的量。同样用全局格点。"""
    f = x / sx
    i0 = np.floor(f).astype(np.int64)
    t = smoothstep(0.0, 1.0, f - i0)
    grid = _global_lattice(seed)[0]
    a = np.mod(i0, LATTICE_X)
    a1 = np.mod(i0 + 1, LATTICE_X)
    return grid[a] + (grid[a1] - grid[a]) * t


def ground_noise(xx, yy):
    """astra C2：三个尺度叠加，大地块分区、中地块分割、小地块打散边缘。"""
    return (0.55 * noise2(xx, yy, 470, 145, 31)
            + 0.30 * noise2(xx, yy, 175, 68, 47)
            + 0.15 * noise2(xx, yy, 48, 23, 83))


def sand_segments(pw: float, seed: int = 211):
    """astra C5：交替的露沙段与断沙段，期望露沙比例约 38%。

    返回 [(起, 止, 渐缩长度), ...]，世界单位。
    """
    rng = np.random.default_rng(seed)
    out, x = [], 0.0
    while x < pw:
        length = float(rng.uniform(65, 240))
        fade = float(rng.uniform(18, 42))
        out.append((x, x + length, fade))
        x += length + float(rng.uniform(110, 380))
    return out


def sand_gate_1d(x: np.ndarray, segments) -> np.ndarray:
    """每段两端渐缩到零，段与段之间为零。"""
    gate = np.zeros_like(x, dtype=np.float32)
    lo, hi = float(x.min()), float(x.max())
    for start, end, fade in segments:
        if end < lo or start > hi:
            continue
        a = smoothstep(start, start + fade, x)
        b = 1.0 - smoothstep(end - fade, end, x)
        gate = np.maximum(gate, a * b)
    return gate


class GroundBaker:
    """按 astra 的方子烘焙整幅底图。

    scene 需要提供 land_top(x)、shore_y(x) 和 band_mix(u, key)；建筑落脚点
    必须在烘焙前就确定（astra C4：每组建筑共用一块裸土地色）。
    """

    def __init__(self, scene, vh: float, r: float, pwi: int, pw: float,
                 grass_tex: Image.Image | None = None,
                 water_tex: Image.Image | None = None):
        self.sc = scene
        self.VH, self.R, self.PWI, self.PW = vh, r, pwi, pw
        self.Hp = int(vh * r)
        self.segments = sand_segments(pw)
        self.grass_tex = grass_tex
        self.water_tex = water_tex
        # 建筑落脚点，供 building_ground_mask 用：(x, y, rx, ry)
        self.footprints: list[tuple[float, float, float, float]] = []

    def add_footprint(self, x: float, y: float, courtyard: bool = False) -> None:
        rx = self.VH * (0.125 if courtyard else 0.085)
        ry = self.VH * (0.050 if courtyard else 0.034)
        self.footprints.append((x, y, rx, ry))

    # ---------------------------------------------------------------- 分块
    def _columns(self, x0: int, x1: int):
        """该列块要用到的逐列标量：山脚线、岸线、功能团参数、沙岸。"""
        xs = (np.arange(x0, x1, dtype=np.float32) + 0.5) / self.R
        land = np.array([self.sc.land_top(float(x)) for x in xs], dtype=np.float32)
        shore = np.array([self.sc.shore_y(float(x)) for x in xs], dtype=np.float32)
        us = xs / 0.8660254
        veg = np.array([self.sc.band_mix(float(u), "veg") for u in us], dtype=np.float32)
        dens = np.array([self.sc.band_mix(float(u), "dens") for u in us], dtype=np.float32)
        peak = np.array([self.sc.band_mix(float(u), "peak") for u in us], dtype=np.float32)
        water = np.array([self.sc.band_mix(float(u), "water") for u in us], dtype=np.float32)
        gate = sand_gate_1d(xs, self.segments)
        width = self.VH * (0.0065
                           + 0.0035 * noise1(xs, 155, 223)
                           + 0.0020 * noise1(xs, 39, 227)
                           + 0.0120 * smoothstep(0.30, 0.80, noise1(xs, 330, 229)))
        width = np.clip(width, 0, self.VH * 0.024) * gate
        return xs, land, shore, veg, dens, peak, water, width, gate

    def _building_mask(self, xx, yy, x0w, x1w):
        """astra C4：建筑周围共用一块裸土。相邻建筑取 max，不累加。"""
        near = [fp for fp in self.footprints
                if x0w - fp[2] * 1.6 <= fp[0] <= x1w + fp[2] * 1.6]
        if not near:
            return None
        mask = np.zeros((yy.shape[0], xx.shape[1]), dtype=np.float32)
        jitter = 0.22 * noise2(xx, yy, 42, 27, 151)
        for bx, by, rx, ry in near:
            r = np.sqrt(((xx - bx) / rx) ** 2 + ((yy - by) / ry) ** 2) + jitter
            mask = np.maximum(mask, 1.0 - smoothstep(0.35, 1.0, r))
        return mask

    def bake(self) -> Image.Image:
        out = Image.new("RGB", (self.PWI, self.Hp))
        yy = ((np.arange(self.Hp, dtype=np.float32) + 0.5) / self.R)[:, None]
        for x0 in range(0, self.PWI, CHUNK):
            x1 = min(x0 + CHUNK, self.PWI)
            xs, land, shore, veg, dens, peak, water, sand_w, gate = self._columns(x0, x1)
            xx = xs[None, :]
            land_r, shore_r = land[None, :], shore[None, :]

            # 近岸带内的归一化位置：0 山脚、1 水边
            H = np.maximum(shore_r - land_r, 1.0)
            t = np.clip((yy - land_r) / H, 0.0, 1.0)

            n = ground_noise(xx, yy)
            q = n + 0.32 * (veg[None, :] - 0.5) - 0.26 * (dens[None, :] - 0.5)

            rgb = (EARTH + (BASE - EARTH) * smoothstep(-0.40, 0.02, q)[..., None])
            rgb = rgb + (GRASS - rgb) * smoothstep(0.00, 0.36, q)[..., None]

            f = noise2(xx, yy, 280, 90, 113)
            foot = 1.0 - smoothstep(0.04, 0.28 + 0.10 * f, t)
            k = (foot * (0.50 + 0.35 * peak[None, :]))[..., None]
            rgb = rgb + (FOOT - rgb) * k

            w = noise2(xx, yy, 210, 75, 127)
            wet = smoothstep(0.76 + 0.12 * w, 1.0, t)
            k = (wet * (0.55 + 0.25 * water[None, :]))[..., None]
            rgb = rgb + (WET - rgb) * k

            rgb = rgb + np.float32([5, 6, 4]) * noise2(xx, yy, 95, 38, 109)[..., None]

            grass_mask = smoothstep(-0.18, 0.32, q)
            tex_alpha = (0.10 + 0.18 * grass_mask) * (1 - 0.60 * wet)

            bmask = self._building_mask(xx, yy, float(xs[0]), float(xs[-1]))
            if bmask is not None:
                rgb = rgb + (BUILDING_EARTH - rgb) * (0.58 * bmask)[..., None]
                tex_alpha = tex_alpha * (1.0 - 0.75 * bmask)

            # 天与水覆盖掉近岸带以外的部分
            depth = np.clip((yy - shore_r) / (self.VH - shore_r + 1e-6), 0.0, 1.0)
            water_rgb = WATER_TOP + (WATER_BOTTOM - WATER_TOP) * depth[..., None]
            is_water = (yy >= shore_r)
            is_sky = (yy < land_r)
            rgb = np.where(is_water[..., None], water_rgb, rgb)
            rgb = np.where(is_sky[..., None], SKY, rgb)
            tex_alpha = np.where(is_water | is_sky, 0.0, tex_alpha)

            # 沙岸：只向陆地内侧长，随露沙段收口
            d = shore_r - yy
            edge = np.maximum(
                sand_w[None, :] + self.VH * 0.0025 * noise1(xs, 24, 233)[None, :] * gate[None, :],
                0.0)
            inside = (d >= 0) & (d <= edge) & (edge > 1e-6)
            u = np.where(edge > 1e-6, d / np.maximum(edge, 1e-6), 0.0)
            sand_rgb = SAND_WET + (SAND_DRY - SAND_WET) * smoothstep(0.05, 0.80, u)[..., None]
            alpha = np.where(inside, 0.86 * (1.0 - smoothstep(0.65, 1.0, u)), 0.0)
            rgb = rgb + (sand_rgb - rgb) * alpha[..., None]
            tex_alpha = tex_alpha * (1.0 - alpha)

            block = np.clip(rgb, 0, 255).astype(np.uint8)
            if self.grass_tex is not None:
                tile = np.asarray(self._tiled(self.grass_tex, x0, x1)).astype(np.float32)
                a = tex_alpha[..., None]
                block = np.clip(block * (1 - a) + tile * a, 0, 255).astype(np.uint8)
            if self.water_tex is not None:
                tile = np.asarray(self._tiled(self.water_tex, x0, x1)).astype(np.float32)
                a = (is_water * (0.08 + 0.30 * depth))[..., None]
                block = np.clip(block * (1 - a) + tile * a, 0, 255).astype(np.uint8)
            out.paste(Image.fromarray(block), (x0, 0))
        return out

    def _tiled(self, tile: Image.Image, x0: int, x1: int) -> Image.Image:
        """把一张贴图平铺到这一列块上。"""
        strip = Image.new("RGB", (x1 - x0, self.Hp))
        off = x0 % tile.width
        for x in range(-off, x1 - x0, tile.width):
            for y in range(0, self.Hp, tile.height):
                strip.paste(tile, (x, y))
        return strip
