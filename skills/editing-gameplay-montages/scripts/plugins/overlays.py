"""HUD & Reactive Overlay Plugins (synced strictly to KILLF / beats, zero layout interference).

1. `draw_kill_counter`: clean esports Kill Counter / Streak badge ("01 / 12", "ACE", etc.)
   that pops smoothly on every shot frame `nk` in `KILLF` and stays clear of crosshair and kill feed.
2. `draw_audio_bars`: subtle beat-reactive bass visualizer bars (great for vertical backdrop or intro),
   driven deterministically by the measured kill/bump/hit beats in `timeline.py`.
"""
import math
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .vfx import NEON_COLORS

GAMMA = 2.2
_FONT_CACHE = {}


def find_font(prefer=None):
    """Cross-platform heavy condensed font finder (Windows, Linux, Google Colab, project fonts/)."""
    cands = []
    if prefer:
        cands.append(prefer)
        cands.append(os.path.join("fonts", prefer))
    cands += [
        os.environ.get("IMPACT_FONT") or "",
        "fonts/Anton-Regular.ttf",
        "fonts/BebasNeue-Regular.ttf",
        "fonts/Montserrat-ExtraBold.ttf",
        "fonts/impact.ttf",
        os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "impact.ttf"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts", "impact.ttf"),
        "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/impact.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def _get_font(size, prefer=None):
    key = (prefer, int(size))
    if key not in _FONT_CACHE:
        path = find_font(prefer)
        _FONT_CACHE[key] = ImageFont.truetype(path, int(size)) if path else ImageFont.load_default()
    return _FONT_CACHE[key]


def draw_kill_counter(canvas, n, all_kill_frames, cfg, is_vertical=False):
    """Draw a minimal, crisp esports Kill Counter synced to exact shot frames `all_kill_frames` [(nk, lv), ...].

    Never obscures the crosshair or the top-right kill feed:
      - Horizontal: top-left safe area (or bottom-left)
      - Vertical: cleanly centered above the gameplay window on the blurred backdrop
    """
    if not cfg:
        return canvas
    if cfg is True:
        cfg = {"enabled": True}
    if isinstance(cfg, dict) and not cfg.get("enabled", True):
        return canvas

    # Count kills up to and including frame n
    count = 0
    last_nk = -999
    for nk, _lv in all_kill_frames:
        if n >= nk:
            count += 1
            last_nk = nk
    if count == 0:
        return canvas

    total = cfg.get("total") or len(all_kill_frames)
    color_name = cfg.get("color", "cyan")
    pos = cfg.get("pos", "top_left")
    col = np.array(NEON_COLORS.get(color_name, NEON_COLORS["cyan"]), np.float32)

    h, w = canvas.shape[:2]
    age = n - last_nk
    pop = math.exp(-age / 5.5) if age >= 0 else 0.0
    scale = 1.0 + 0.16 * pop

    label = f"{count:02d}"
    sub = f"/ {total:02d}"
    base_size = int(round((54 if not is_vertical else 62) * scale))
    sub_size = int(round(base_size * 0.48))
    f_big = _get_font(base_size, cfg.get("font"))
    f_sub = _get_font(sub_size, cfg.get("font"))

    pad = 24
    tw = int(base_size * 4.0) + 2 * pad
    th = int(base_size * 1.6) + 2 * pad
    im = Image.new("L", (tw, th), 0)
    dr = ImageDraw.Draw(im)
    dr.text((pad, pad), label, font=f_big, fill=255)
    bx = dr.textbbox((pad, pad), label, font=f_big)
    dr.text((bx[2] + 10, pad + int(base_size * 0.42)), sub, font=f_sub, fill=185)
    mask = np.asarray(im, np.float32) / 255.0
    glow = cv2.GaussianBlur(mask, (0, 0), 8.0)

    if is_vertical:
        x0 = (w - tw) // 2
        y0 = max(60, int(h * 0.18))
    elif pos == "bottom_left":
        x0 = 46
        y0 = h - th - 46
    else:  # top_left (away from top-right kill feed)
        x0 = 46
        y0 = 42

    ya, yb = max(0, y0), min(h, y0 + th)
    xa, xb = max(0, x0), min(w, x0 + tw)
    if yb <= ya or xb <= xa:
        return canvas
    m = mask[ya - y0:yb - y0, xa - x0:xb - x0, None]
    g = glow[ya - y0:yb - y0, xa - x0:xb - x0, None]
    roi = canvas[ya:yb, xa:xb]
    # Soft dark backplate shadow for readability
    roi *= (1.0 - g * np.float32(0.35))
    # White core + neon pop glow
    core = np.array([1.0, 1.0, 1.0], np.float32) * np.float32(0.82 + 0.35 * pop)
    roi[:] = roi * (1.0 - m * np.float32(0.78)) + m * core + g * (col * np.float32(0.42 + 0.55 * pop))
    return canvas


def draw_audio_bars(canvas, n, all_kill_frames, bump_frames, cfg, is_vertical=False):
    """Minimal deterministic beat-reactive spectrum bars along the bottom (or vertical lower backdrop)."""
    if not cfg:
        return canvas
    if cfg is True:
        cfg = {"enabled": True}
    if isinstance(cfg, dict) and not cfg.get("enabled", True):
        return canvas

    h, w = canvas.shape[:2]
    n_bars = int(cfg.get("bars", 28))
    max_h = int(h * float(cfg.get("height", 0.065)))
    color_name = cfg.get("color", "cyan")
    col = np.array(NEON_COLORS.get(color_name, NEON_COLORS["cyan"]), np.float32)
    opacity = float(cfg.get("opacity", 0.55))

    # Deterministic beat energy from nearest recent kill or bump frame
    energy = 0.18
    for nk, lv in all_kill_frames:
        d = n - nk
        if 0 <= d < 18:
            energy = max(energy, (0.55, 0.78, 1.0)[lv - 1] * math.exp(-d / 5.5))
    for nb, st in bump_frames:
        d = n - nb
        if 0 <= d < 14:
            energy = max(energy, 0.65 * float(st) * math.exp(-d / 4.5))

    lay = np.zeros((h, w), np.float32)
    margin = int(w * 0.12)
    span = w - 2 * margin
    step = span / max(1, n_bars)
    bar_w = max(3, int(step * 0.52))
    base_y = int(h * 0.88) if is_vertical else h - 28

    for i in range(n_bars):
        # Symmetric spectrum profile (stronger bass in center)
        u = abs((i + 0.5) / n_bars - 0.5) * 2.0
        shape = (1.0 - 0.65 * u * u) * (0.65 + 0.35 * math.sin(n * 0.38 + i * 0.92))
        bh = max(4, int(round(max_h * energy * shape)))
        x0 = int(round(margin + i * step))
        cv2.rectangle(lay, (x0, base_y - bh), (x0 + bar_w, base_y), 1.0, -1)

    glow = cv2.GaussianBlur(lay, (0, 0), 7.0)
    canvas += (lay[:, :, None] * 0.55 + glow[:, :, None] * 0.65) * (col * np.float32(opacity))
    return canvas


def draw_hitmarker(canvas, n, all_kill_frames, cfg, is_vertical=False):
    """Crisp CS2 HvH diagonal X crosshair hitmarker popping on exact kill frame `nk` (q = 0..5).

    Stays centered on the exact crosshair (screen center in both horizontal and vertical frames),
    flashes crimson red on level 2/3 kills (or headshot), and configured neon color on level 1 kills.
    """
    if not cfg:
        return canvas
    if cfg is True:
        cfg = {"enabled": True}
    if isinstance(cfg, dict) and not cfg.get("enabled", True):
        return canvas

    dur = int(cfg.get("frames", 6))
    best = None
    for nk, lv in all_kill_frames:
        q = n - nk
        if 0 <= q < dur:
            best = (q, lv)
    if best is None:
        return canvas

    q, lv = best
    h, w = canvas.shape[:2]
    cx, cy = w // 2, h // 2
    ks = (w / 1920.0) if not is_vertical else (w / 1080.0 * 0.72)
    alpha = (1.0 - q / float(dur)) ** 1.35
    pop = 1.0 + 0.35 * ((1.0 - q / float(dur)) ** 2.0)
    size = float(cfg.get("size", 1.0)) * ks * pop
    gap = int(round(8 * size))
    arm = int(round(20 * size))
    thick = max(2, int(round(3 * ks)))

    color_name = cfg.get("hs_color", "red") if lv >= 2 else cfg.get("color", "white")
    col = np.array(NEON_COLORS.get(color_name, NEON_COLORS["red"]), np.float32)

    # Render only a small ROI around center for ultra-fast compositing
    rad = arm + gap + 24
    x0, y0 = max(0, cx - rad), max(0, cy - rad)
    x1, y1 = min(w, cx + rad), min(h, cy + rad)
    rw, rh = x1 - x0, y1 - y0
    rcx, rcy = cx - x0, cy - y0
    lay = np.zeros((rh, rw), np.float32)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        p0 = (rcx + sx * gap, rcy + sy * gap)
        p1 = (rcx + sx * (gap + arm), rcy + sy * (gap + arm))
        cv2.line(lay, p0, p1, 1.0, thick, cv2.LINE_AA)
    glow = cv2.GaussianBlur(lay, (0, 0), 5.0)
    roi = canvas[y0:y1, x0:x1]
    roi[:] = roi * (1.0 - lay[:, :, None] * np.float32(0.45 * alpha)) + (
        lay[:, :, None] * (np.array([1.0, 1.0, 1.0], np.float32) * 0.55 + col * 0.65)
        + glow[:, :, None] * (col * 0.95)
    ) * np.float32(alpha)
    return canvas

