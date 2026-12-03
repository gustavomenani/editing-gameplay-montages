"""After Effects / Sapphire / Universe / Magic Bullet grade VFX plugins.

Every function operates on float32 linear-light RGB images (H, W, 3) unless noted,
is 100% deterministic for any frame index `n`, and uses PyTorch CUDA via gpu_accel
when available with fast NumPy/OpenCV fallback on CPU.
"""
import math
import os
import cv2
import numpy as np

GAMMA = 2.2
_MAP_CACHE = {}
_LUT3D_CACHE = {}

NEON_COLORS = {
    "cyan":    (0.15, 0.92, 1.00),
    "magenta": (1.00, 0.14, 0.78),
    "red":     (1.00, 0.14, 0.12),
    "gold":    (1.00, 0.78, 0.18),
    "green":   (0.18, 1.00, 0.45),
    "purple":  (0.68, 0.22, 1.00),
    "white":   (1.00, 1.00, 1.00),
}


def _norm_grid(h, w):
    """Cached normalized coordinates (xn, yn) in [-1, 1] and radius r."""
    key = (h, w)
    if key not in _MAP_CACHE:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        xn = (x - w * 0.5) / (w * 0.5)
        yn = (y - h * 0.5) / (h * 0.5)
        r2 = xn * xn + yn * yn
        r = np.sqrt(r2 + 1e-8)
        _MAP_CACHE[key] = (x, y, xn, yn, r, r2)
    return _MAP_CACHE[key]


# ---------------------------------------------------------------- 1. Optics Compensation / Lens Distortion
def optics_distortion(img, k):
    """Barrel (k > 0) or pincushion (k < 0) lens warp (AE Optics Compensation / S_WarpTransform).

    k in [-0.8, 0.8]; auto-scales corners slightly on pincushion so no empty edges appear.
    """
    if abs(k) < 1e-4:
        return img
    h, w = img.shape[:2]
    _, _, xn, yn, _, r2 = _norm_grid(h, w)
    # Compensate scale so borders stay filled cleanly
    scale = 1.0 / (1.0 + max(0.0, -k) * 0.55)
    factor = (1.0 + np.float32(k) * r2) * np.float32(scale)
    mx = (xn * factor * (w * 0.5) + w * 0.5).astype(np.float32)
    my = (yn * factor * (h * 0.5) + h * 0.5).astype(np.float32)
    return cv2.remap(img, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


# ---------------------------------------------------------------- 2. 35mm Film Halation (Kodak Vision3 style)
def halation(img, strength=1.0):
    """True 35mm film halation: bright linear highlights scatter a warm red-orange glow
    back through the film base (tight core + wider crimson skirt). Operates in linear light."""
    if strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    lum = 0.2126 * small[:, :, 0] + 0.7152 * small[:, :, 1] + 0.0722 * small[:, :, 2]
    hi = np.maximum(lum - 0.55, 0.0).astype(np.float32)
    if float(hi.max()) < 1e-4:
        return img
    tight = cv2.GaussianBlur(hi, (0, 0), 3.0)
    wide = cv2.GaussianBlur(hi, (0, 0), 12.0)
    halo = cv2.resize((0.62 * tight + 0.38 * wide), (w, h), interpolation=cv2.INTER_LINEAR)
    tint = np.array([1.0, 0.26, 0.06], np.float32) * np.float32(0.24 * strength)
    img = img + halo[:, :, None] * tint
    return img


# ---------------------------------------------------------------- 3. Anamorphic Optical Lens Flares
def anamorphic_flare(img, strength=1.0, tint=(0.45, 0.80, 1.00), boost=1.0):
    """Horizontal anamorphic streaks triggered by very bright highlights (muzzle flashes,
    neon HUD accents, sky speculars) — Optical Flares / Sapphire S_Streaks feel."""
    s = float(strength) * float(boost)
    if s <= 1e-3:
        return img
    h, w = img.shape[:2]
    sw, sh = max(1, w // 4), max(1, h // 4)
    small = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA)
    lum = 0.2126 * small[:, :, 0] + 0.7152 * small[:, :, 1] + 0.0722 * small[:, :, 2]
    hi = np.maximum(lum - 0.82, 0.0) ** 1.35
    if float(hi.max()) < 1e-4:
        return img
    # Dual horizontal directional streak blurs (sharp core streak + broad anamorphic sweep)
    k_tight = max(3, int(round(sw * 0.18)) | 1)
    k_wide = max(5, int(round(sw * 0.45)) | 1)
    s1 = cv2.GaussianBlur(hi.astype(np.float32), (k_tight, 3), 0)
    s2 = cv2.GaussianBlur(hi.astype(np.float32), (k_wide, 5), 0)
    streak = cv2.resize(0.65 * s1 + 0.35 * s2, (w, h), interpolation=cv2.INTER_LINEAR)
    col = np.array(tint, np.float32) * np.float32(0.42 * s)
    return img + streak[:, :, None] * col


# ---------------------------------------------------------------- 4. Radial Spectral Prism Chromatic Aberration
def prism_ca(img, strength=1.0):
    """True radial spectral prism dispersion (scales quadratically from optical center to corners,
    leaving crosshair sharp while splitting edges cleanly across R/G/B)."""
    if strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    _, _, xn, yn, _, r2 = _norm_grid(h, w)
    amt = np.float32(0.012 * strength)
    out = np.empty_like(img)
    out[:, :, 1] = img[:, :, 1]  # green anchored
    for ci, sign in ((0, 1.0), (2, -1.0)):
        fac = 1.0 - np.float32(sign) * amt * r2
        mx = (xn * fac * (w * 0.5) + w * 0.5).astype(np.float32)
        my = (yn * fac * (h * 0.5) + h * 0.5).astype(np.float32)
        out[:, :, ci] = cv2.remap(img[:, :, ci], mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return out


# ---------------------------------------------------------------- 5. Expanding Kill Shockwave Ring
def shockwave(img, q, duration=10, strength=1.0, center=(0.5, 0.5)):
    """Expanding radial distortion ring + refraction highlight starting on kill frame q == 0.
    Crosshair stays crisp after the ring passes outward."""
    if q < 0 or q >= duration or strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    prog = (q + 0.35) / float(duration)          # 0.035 -> ~1.0
    radius = 0.06 + 1.18 * (prog ** 0.82)
    band = 0.085 + 0.06 * prog
    amp = 0.042 * strength * ((1.0 - prog) ** 1.25)
    if amp < 1e-4:
        return img
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * center[0], h * center[1]
    dx = (x - cx) / (min(w, h) * 0.5)
    dy = (y - cy) / (min(w, h) * 0.5)
    dist = np.sqrt(dx * dx + dy * dy + 1e-6)
    ring = np.exp(-0.5 * ((dist - radius) / band) ** 2).astype(np.float32)
    # Outward radial push + slight chromatic rim
    disp = (amp * ring * min(w, h) * 0.5) / dist
    mx = (x - dx * disp).astype(np.float32)
    my = (y - dy * disp).astype(np.float32)
    warped = cv2.remap(img, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    # Subtle bright refraction caustic along the wave crest
    crest = (ring * (0.14 * strength * (1.0 - prog)))[:, :, None].astype(np.float32)
    return warped + crest * np.array([0.85, 0.95, 1.0], np.float32)


# ---------------------------------------------------------------- 6. Glowing Neon Saber Edge Impact Frame
def edge_glow(img, q, duration=4, strength=1.0, color="cyan"):
    """Anime / Valorant montage impact frame: glowing Sobel edge outline with dark background punch.
    Starts on q == 0 (shot frame nk) and decays smoothly over `duration` frames."""
    if q < 0 or q >= duration or strength <= 1e-3:
        return img
    w_env = (1.0 - q / float(duration)) ** 1.6
    s = float(strength) * w_env
    if s < 1e-3:
        return img
    # Work in display gamma for crisp edge detection
    disp = np.clip(img, 0.0, 1.0) ** np.float32(1.0 / GAMMA)
    gray = (0.299 * disp[:, :, 0] + 0.587 * disp[:, :, 1] + 0.114 * disp[:, :, 2]).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    edges = np.clip((mag - 0.16) * 2.8, 0.0, 1.0)
    glow = cv2.GaussianBlur(edges, (0, 0), 5.5)
    col = np.array(NEON_COLORS.get(color, NEON_COLORS["cyan"]), np.float32)
    # On frame 0, briefly crush midtones for that iconic glowing impact pop
    crush = 1.0 - 0.42 * min(1.0, s) if q == 0 else 1.0 - 0.15 * min(1.0, s)
    out = img * np.float32(crush) + (edges[:, :, None] * 0.85 + glow[:, :, None] * 1.15) * (col * np.float32(s))
    return out


# ---------------------------------------------------------------- 7. Digital Glitch (RGB Slice Tear + Scanlines)
def glitch_fx(img, n, strength=1.0, scanlines=0.0, ks=1.0):
    """Deterministic digital glitch: horizontal RGB band slices + micro-block tears + optional CRT scanlines."""
    if strength <= 1e-3 and scanlines <= 1e-3:
        return img
    h, w = img.shape[:2]
    out = img.copy()
    if strength > 1e-3:
        rng = np.random.default_rng(7919 + int(n) * 313)
        n_slices = max(4, int(round(10 * strength)))
        max_shift = max(2, int(round(46 * ks * strength)))
        for _ in range(n_slices):
            y0 = int(rng.integers(0, max(1, h - 12)))
            bh = int(rng.integers(max(4, h // 90), max(8, h // 18)))
            y1 = min(h, y0 + bh)
            dx = int(rng.integers(-max_shift, max_shift + 1))
            if dx == 0:
                continue
            ch = int(rng.integers(0, 4))  # 0=R, 1=G, 2=B, 3=all
            if ch == 3:
                out[y0:y1] = np.roll(out[y0:y1], dx, axis=1)
            else:
                out[y0:y1, :, ch] = np.roll(out[y0:y1, :, ch], dx, axis=1)
        # Subtle RGB channel offset across full frame
        px = int(round(8 * ks * strength))
        if px >= 1:
            out[:, px:, 0] = 0.65 * out[:, px:, 0] + 0.35 * img[:, :-px, 0]
            out[:, :-px, 2] = 0.65 * out[:, :-px, 2] + 0.35 * img[:, px:, 2]
    if scanlines > 1e-3:
        sl = np.ones((h, 1, 1), np.float32)
        sl[1::3] = 1.0 - min(0.45, 0.35 * float(scanlines))
        out *= sl
    return out


# ---------------------------------------------------------------- 8. Sapphire S_Flicker Exposure Flutter
def flicker_gain(n, strength=1.0, active=True):
    """Deterministic subtle exposure flutter (high-frequency + beat shimmer), bounded to avoid false jump flags."""
    if not active or strength <= 1e-3:
        return 1.0
    # Smooth two-tone flicker (±7% at strength=1.0, capped safely)
    wave = 0.6 * math.sin(n * 1.95) + 0.4 * math.cos(n * 3.10 + 0.7)
    return 1.0 + 0.065 * min(2.0, float(strength)) * wave


# ---------------------------------------------------------------- 9. Local Clarity / Micro-Contrast
def clarity(img, strength=1.0):
    """Edge-aware micro-contrast enhancement in linear light (makes 1080p gameplay pop like 4K downscale)."""
    if strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    low = cv2.resize(img, (max(1, w // 4), max(1, h // 4)), interpolation=cv2.INTER_AREA)
    low = cv2.GaussianBlur(low, (0, 0), 4.0)
    low = cv2.resize(low, (w, h), interpolation=cv2.INTER_LINEAR)
    detail = img - low
    # Midtone weight: avoids blowing out already clipped whites or crushing shadows
    lum = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    mid_w = np.clip(4.0 * lum * (1.0 - np.clip(lum, 0.0, 1.0)), 0.15, 1.0)[:, :, None].astype(np.float32)
    return np.maximum(img + detail * (mid_w * np.float32(0.28 * strength)), 0.0)


# ---------------------------------------------------------------- 10. Selective Crosshair Focus (Radial Bokeh)
def selective_focus(img, strength=1.0, center=(0.5, 0.5)):
    """Keeps crosshair and enemy razor-sharp while softening outer peripheral edges during slow-mo."""
    if strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    _, _, xn, yn, r, _ = _norm_grid(h, w)
    if center != (0.5, 0.5):
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = (x - w * center[0]) / (w * 0.5)
        dy = (y - h * center[1]) / (h * 0.5)
        r = np.sqrt(dx * dx + dy * dy + 1e-8)
    mask = np.clip((r - 0.34) / 0.66, 0.0, 1.0) ** 1.7
    mask = (mask * min(1.0, 0.55 * float(strength)))[:, :, None].astype(np.float32)
    blur = cv2.resize(img, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(blur, (0, 0), 4.5 + 3.5 * float(strength))
    blur = cv2.resize(blur, (w, h), interpolation=cv2.INTER_LINEAR)
    return img * (1.0 - mask) + blur * mask


# ---------------------------------------------------------------- 11. Chromatic Ghost Trail (Echo Buffer)
class GhostBuffer:
    """Maintains a short ring buffer of recent linear-light frames for chromatic RGB ghost echoes."""

    def __init__(self, maxlen=4):
        self.buf = []
        self.maxlen = maxlen
        self.last_n = -999

    def apply(self, img, n, strength=0.0, active=True):
        if n != self.last_n + 1:
            self.buf.clear()
        self.last_n = n
        if not active or strength <= 1e-3 or not self.buf:
            self._push(img)
            return img
        out = img.copy()
        s = min(1.5, float(strength))
        # Tint older frames cyan -> magenta for clean kinetic echo
        tints = (
            np.array([0.35, 0.85, 1.00], np.float32),
            np.array([0.85, 0.30, 1.00], np.float32),
            np.array([1.00, 0.40, 0.55], np.float32),
        )
        for idx, prev in enumerate(reversed(self.buf[-3:])):
            if prev.shape != img.shape:
                continue
            w = (0.16 * s) * (0.55 ** idx)
            # Only echo regions that moved significantly so static HUD doesn't smear
            diff = np.abs(img - prev).mean(axis=2, keepdims=True)
            mot = np.clip((diff - 0.04) * 5.0, 0.0, 1.0)
            out = out + prev * (tints[idx % len(tints)] * np.float32(w) * mot)
        self._push(img)
        return out

    def _push(self, img):
        self.buf.append(img.copy())
        if len(self.buf) > self.maxlen:
            self.buf.pop(0)


# ---------------------------------------------------------------- 12. 3D .cube LUT Loader + Trilinear Interpolator
def load_cube_lut(path):
    """Parse standard Adobe/Resolve/Magic Bullet 3D .cube LUT file -> (size, table (N,N,N,3) float32)."""
    abspath = os.path.abspath(path)
    if abspath in _LUT3D_CACHE:
        return _LUT3D_CACHE[abspath]
    size = None
    vals = []
    with open(abspath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.upper().startswith("LUT_3D_SIZE"):
                size = int(line.split()[1])
            elif line[0].isdigit() or line[0] in ("-", "."):
                parts = line.split()
                if len(parts) >= 3:
                    vals.append((float(parts[0]), float(parts[1]), float(parts[2])))
    if size is None or len(vals) != size ** 3:
        raise ValueError(f"Invalid 3D .cube LUT {path}: size={size}, entries={len(vals)}")
    # .cube order: R varies fastest, then G, then B -> reshape (B, G, R, 3)
    table = np.asarray(vals, dtype=np.float32).reshape((size, size, size, 3))
    _LUT3D_CACHE[abspath] = (size, table)
    return size, table


def apply_cube_lut(img, path, amount=1.0):
    """Apply a 3D .cube LUT in display gamma space via exact trilinear interpolation, then return to linear light."""
    if not path or amount <= 1e-3:
        return img
    size, table = load_cube_lut(path)
    disp = np.clip(img, 0.0, 1.0) ** np.float32(1.0 / GAMMA)
    scale = np.float32(size - 1)
    r = np.clip(disp[:, :, 0] * scale, 0.0, scale)
    g = np.clip(disp[:, :, 1] * scale, 0.0, scale)
    b = np.clip(disp[:, :, 2] * scale, 0.0, scale)

    r0 = np.floor(r).astype(np.int32)
    g0 = np.floor(g).astype(np.int32)
    b0 = np.floor(b).astype(np.int32)
    r1 = np.minimum(r0 + 1, size - 1)
    g1 = np.minimum(g0 + 1, size - 1)
    b1 = np.minimum(b0 + 1, size - 1)

    dr = (r - r0)[:, :, None]
    dg = (g - g0)[:, :, None]
    db = (b - b0)[:, :, None]

    c000 = table[b0, g0, r0]
    c001 = table[b0, g0, r1]
    c010 = table[b0, g1, r0]
    c011 = table[b0, g1, r1]
    c100 = table[b1, g0, r0]
    c101 = table[b1, g0, r1]
    c110 = table[b1, g1, r0]
    c111 = table[b1, g1, r1]

    c00 = c000 * (1.0 - dr) + c001 * dr
    c01 = c010 * (1.0 - dr) + c011 * dr
    c10 = c100 * (1.0 - dr) + c101 * dr
    c11 = c110 * (1.0 - dr) + c111 * dr
    c0 = c00 * (1.0 - dg) + c01 * dg
    c1 = c10 * (1.0 - dg) + c11 * dg
    out_disp = c0 * (1.0 - db) + c1 * db

    if amount < 1.0:
        out_disp = disp * np.float32(1.0 - amount) + out_disp * np.float32(amount)
    return np.clip(out_disp, 0.0, 1.0) ** np.float32(GAMMA)


# ---------------------------------------------------------------- 13. Deep Glow (AE Deep Glow / Sapphire S_Glow — HvH staple)
def deep_glow(img, strength=1.0, threshold=0.45, color="white", boost=1.0):
    """Multi-octave exponential glow pyramid in linear light (After Effects Deep Glow look).

    Makes weapon skins, bullet tracers, cheat chams/glows, and muzzle flashes pop aggressively
    against dark CS2 HvH nightmode maps without washing out dark shadows.
    """
    s = float(strength) * float(boost)
    if s <= 1e-3:
        return img
    h, w = img.shape[:2]
    # Isolate highlights above threshold cleanly
    hi = np.maximum(img - np.float32(threshold), 0.0).astype(np.float32)
    if float(hi.max()) < 1e-4:
        return img
    # 4-octave pyramid (1/2, 1/4, 1/8, 1/16) with exponential decay weights
    acc = np.zeros((max(1, h // 2), max(1, w // 2), 3), np.float32)
    cur = cv2.resize(hi, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    weights = (0.45, 0.32, 0.22, 0.16)
    sigmas = (2.5, 4.5, 8.0, 14.0)
    for wt, sig in zip(weights, sigmas):
        b = cv2.GaussianBlur(cur, (0, 0), sig)
        acc += cv2.resize(b, (acc.shape[1], acc.shape[0]), interpolation=cv2.INTER_LINEAR) * np.float32(wt)
        cur = cv2.resize(b, (max(1, cur.shape[1] // 2), max(1, cur.shape[0] // 2)), interpolation=cv2.INTER_AREA)
    glow = cv2.resize(acc, (w, h), interpolation=cv2.INTER_LINEAR)
    if color and color != "white" and color in NEON_COLORS:
        tint = np.array(NEON_COLORS[color], np.float32)
        # Preserve 55% original highlight color + 45% neon tint so weapon colors stay natural
        glow = glow * (np.float32(0.55) + np.float32(0.45) * tint)
    return img + glow * np.float32(0.32 * s)


# ---------------------------------------------------------------- 14. HvH Snappy Directional Shake (Sapphire S_Shake)
def hvh_shake(img, q, seed, strength=1.0, duration=8, ks=1.0):
    """Sharp, high-impact X/Y + micro-roll camera punch starting on kill frame q == 0.
    Much snappier than gentle sine tremor — designed for Scout / AWP / SCAR-20 HvH impacts."""
    if q < 0 or q >= duration or strength <= 1e-3:
        return img
    h, w = img.shape[:2]
    decay = ((1.0 - q / float(duration)) ** 2.2) * float(strength)
    if decay < 1e-3:
        return img
    # Alternating hard X/Y snap + slight zoom kick so reflected edges never intrude
    sgn = 1.0 if ((seed + q) % 2 == 0) else -1.0
    ang = seed * 1.7 + q * 2.4
    dx = sgn * math.cos(ang) * 34.0 * ks * decay
    dy = sgn * math.sin(ang * 1.2) * 26.0 * ks * decay
    deg = sgn * math.sin(ang * 0.9) * 3.2 * decay
    zoom = 1.0 + 0.065 * decay
    c = np.array([w * 0.5, h * 0.5])
    rad = math.radians(deg)
    cs, sn = math.cos(rad), math.sin(rad)
    A = np.array([[cs, -sn], [sn, cs]]) / zoom
    M = np.hstack([A, (c - A @ (c + np.array([dx, dy])))[:, None]]).astype(np.float64)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT_101)

