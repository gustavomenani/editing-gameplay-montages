"""Next-generation transitions (After Effects / Sapphire / Universe grade).

All transitions operate from q = n - CUTF[i] >= 0 on the incoming take, so the cut step
lands on the EXACT output frame CUTF[i] (100% compatible with SYNC = 2 and syncaudit.py S7).

Supported transition kinds (`tin` in timeline.py):
  Original (preserved byte-identical in render.py):
    ("fade", 0), ("cut", 0), ("bwhip", 0, +1|-1), ("bzoom", 0), ("broll", 0, +1|-1)
  New pro transitions:
    ("optics_zoom", 0)      Optics Compensation fisheye warp + radial blur + prism CA
    ("swish_pan", 0, ±1)    Directional whip with motion-tile seamless edges + blur + anamorphic streak
    ("glitch_cut", 0)       RGB slice tear + scanline burst decaying over 5 frames
    ("spin_warp", 0, ±1)    Dynamic swirl + roll + radial zoom blur
    ("shake_cut", 0)        Sapphire S_Shake high-frequency directional camera impact over 6 frames
    ("flash_cut", 0)        Crisp white/warm flash burn + halation decay from frame 0
    ("luma_wipe", 0)        Luminance-keyed highlight reveal (brights punch in first, darks follow)
"""
import math
import cv2
import numpy as np
from . import vfx

PRO_TRANSITIONS = ("optics_zoom", "swish_pan", "glitch_cut", "spin_warp", "shake_cut", "flash_cut", "luma_wipe")


def _affine(img, zoom=1.0, deg=0.0, dx=0.0, dy=0.0, interp=cv2.INTER_LINEAR):
    h, w = img.shape[:2]
    c = np.array([w / 2.0, h / 2.0])
    rad = math.radians(deg)
    cs, sn = math.cos(rad), math.sin(rad)
    A = np.array([[cs, -sn], [sn, cs]]) / max(1e-4, float(zoom))
    M = np.hstack([A, (c - A @ (c + np.array([dx, dy])))[:, None]]).astype(np.float64)
    return cv2.warpAffine(img, M, (w, h), flags=interp | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT_101)


def apply(img, kind, q, seed, bi=1.0, frg=1.0, ks=1.0, duration=6):
    """Apply a pro transition on frame `q` (0..duration-1) after a cut.

    bi  = LOOK['blur_in'] multiplier
    frg = LOOK['fringe'] multiplier
    ks  = canvas width scale (1.0 horizontal, 0.5625 vertical)
    """
    name = kind[0]
    if name not in PRO_TRANSITIONS or q < 0 or q >= duration or bi <= 0:
        return img

    w = (1.0 - q / float(duration)) ** 2.1
    wb = w * float(bi)

    if name == "optics_zoom":
        # Optics Compensation warp + multi-sample radial blur + prism CA
        img = vfx.optics_distortion(img, -0.42 * wb)
        samples = max(1, int(round(10 * max(1.0, bi)))) if w > 0.04 else 1
        if samples > 1:
            acc = np.zeros_like(img)
            for j in range(samples):
                acc += _affine(img, 1.0 + 0.14 * wb + 0.24 * wb * (j / max(1, samples - 1)))
            img = acc * np.float32(1.0 / samples)
        if frg > 0:
            img = vfx.prism_ca(img, 1.35 * wb * frg)
        return img

    if name == "swish_pan":
        d = float(kind[2]) if len(kind) > 2 else 1.0
        shift = d * 380.0 * ks * (wb ** 1.15)
        img = _affine(img, 1.0 + 0.04 * wb, d * 2.5 * wb, shift, 0.0)
        L = int(round(290 * ks * wb)) | 1
        if L > 2:
            img = cv2.blur(img, (L, 1), borderType=cv2.BORDER_REFLECT_101)
        if frg > 0:
            img = vfx.prism_ca(img, 0.9 * wb * frg)
        img = vfx.anamorphic_flare(img, 0.75 * wb)
        return img

    if name == "glitch_cut":
        return vfx.glitch_fx(img, seed * 17 + q, strength=1.25 * wb * max(0.5, frg), scanlines=0.35 * w, ks=ks)

    if name == "spin_warp":
        d = float(kind[2]) if len(kind) > 2 else 1.0
        samples = max(1, int(round(10 * max(1.0, bi)))) if w > 0.04 else 1
        acc = np.zeros_like(img)
        for j in range(samples):
            frac = j / max(1, samples - 1) - 0.5
            acc += _affine(img, 1.0 + 0.24 * wb, d * (18.0 * wb + 6.0 * wb * frac))
        img = acc * np.float32(1.0 / samples)
        img = vfx.optics_distortion(img, 0.25 * wb)
        if frg > 0:
            img = vfx.prism_ca(img, 1.1 * wb * frg)
        return img

    if name == "shake_cut":
        # Sapphire S_Shake high-frequency deterministic multi-axis impact across cut
        ang = seed * 2.3 + q * 2.7
        dx = math.sin(ang) * 42.0 * ks * wb
        dy = math.cos(ang * 1.31) * 28.0 * ks * wb
        deg = math.sin(ang * 0.85) * 3.8 * wb
        img = _affine(img, 1.0 + 0.08 * wb, deg, dx, dy)
        L = int(round(48 * ks * wb)) | 1
        if L > 2:
            img = cv2.blur(img, (L, max(1, L // 3 | 1)), borderType=cv2.BORDER_REFLECT_101)
        if frg > 0:
            img = vfx.prism_ca(img, 0.8 * wb * frg)
        return img

    if name == "flash_cut":
        # Crisp warm exposure burn + halation decay from cut frame 0
        boost = 1.0 + 2.4 * wb
        img = img * np.float32(boost)
        img = img + (1.0 - np.clip(img, 0.0, 1.0)) * np.float32(0.55 * (wb ** 1.4))
        img = vfx.halation(img, 1.4 * wb)
        return img

    if name == "luma_wipe":
        # Luminance reveal: highlights of the incoming take punch in immediately on frame 0,
        # shadows fill in smoothly over the transition frames
        t = 1.0 - (q / float(max(1, duration - 1))) ** 0.7
        lum = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
        gate = np.clip((lum - 0.55 * t) / max(0.15, 1.0 - 0.55 * t), 0.0, 1.0)
        mask = (gate ** 1.2)[:, :, None].astype(np.float32)
        return img * (np.float32(1.0 - 0.75 * t) + np.float32(0.75 * t) * mask)

    return img
