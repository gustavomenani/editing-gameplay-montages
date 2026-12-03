"""GPU AI Visual Plugins (designed for Google Colab CUDA T4/L4/A100, safe fallback on CPU).

Provides two high-impact neural effects:
  1. `text_behind_subject`: predicts a per-frame depth/foreground mask (weapon + hands + nearby agent)
     using MiDaS Small (PyTorch Hub) or an ultra-fast fallback salient-foreground heuristic when offline/CPU,
     allowing lyric text to render *behind* the foreground gun/hands while remaining cleanly readable!
  2. `depth_bokeh`: depth-aware cinematic shallow depth-of-field during slow-motion / bullet-time takes
     (keeps foreground weapon & target crisp while melting distant geometry into smooth bokeh).

Masks are cached by frame index `n` (and optionally to disk in `cache_ai/`) so re-renders are instant.
"""
import os
import sys
import cv2
import numpy as np


class DepthEngine:
    """Lazy-loaded monocular depth estimator (MiDaS_small on PyTorch CUDA; graceful fallback)."""

    def __init__(self):
        self.ready = False
        self.failed = False
        self.model = None
        self.transform = None
        self.device = "cpu"
        self.torch = None
        self._cache = {}

    def _init(self):
        if self.ready or self.failed:
            return self.ready
        try:
            import torch
            if not torch.cuda.is_available() and os.environ.get("AI_ALLOW_CPU", "0") != "1":
                print("plugins.ai_vision: CUDA GPU not detected (set AI_ALLOW_CPU=1 to run MiDaS on CPU); using fast edge-depth fallback",
                      file=sys.stderr, flush=True)
                self.failed = True
                return False
            self.torch = torch
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            self.model = torch.hub.load("intel-isl/MiDaS", "MiDaS_small", trust_repo=True)
            self.model.to(self.device).eval()
            midas_transforms = torch.hub.load("intel-isl/MiDaS", "transforms", trust_repo=True)
            self.transform = midas_transforms.small_transform
            self.ready = True
            print(f"plugins.ai_vision: MiDaS_small depth engine loaded on {self.device}", file=sys.stderr, flush=True)
            return True
        except Exception as e:
            print(f"plugins.ai_vision: MiDaS depth model unavailable ({type(e).__name__}: {e}); using fast fallback",
                  file=sys.stderr, flush=True)
            self.failed = True
            return False

    def depth_map(self, img_linear, cache_key=None):
        """Return normalized inverse depth map in [0, 1] (1 = closest foreground, 0 = far background), shape (H, W) float32."""
        if cache_key is not None and cache_key in self._cache:
            return self._cache[cache_key]
        h, w = img_linear.shape[:2]
        if self._init():
            torch = self.torch
            rgb_u8 = np.clip((np.clip(img_linear, 0.0, 1.0) ** (1.0 / 2.2)) * 255.0, 0, 255).astype(np.uint8)
            inp = self.transform(rgb_u8).to(self.device)
            with torch.inference_mode():
                pred = self.model(inp)
                pred = torch.nn.functional.interpolate(
                    pred.unsqueeze(1), size=(h, w), mode="bicubic", align_corners=False
                ).squeeze()
            d = pred.detach().cpu().numpy().astype(np.float32)
            lo, hi = float(np.percentile(d, 2)), float(np.percentile(d, 98))
            d = np.clip((d - lo) / max(1e-5, hi - lo), 0.0, 1.0)
        else:
            # Fast fallback heuristic: lower-right weapon/hand region + high-contrast near edges
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            # First-person shooter weapon/hands sit predominantly in lower half
            prior = np.clip((yy / h - 0.35) / 0.65, 0.0, 1.0) * 0.7
            disp = np.clip(img_linear, 0.0, 1.0) ** np.float32(1.0 / 2.2)
            gray = 0.299 * disp[:, :, 0] + 0.587 * disp[:, :, 1] + 0.114 * disp[:, :, 2]
            gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
            edge = cv2.GaussianBlur(np.sqrt(gx * gx + gy * gy), (0, 0), 15.0)
            edge = np.clip(edge / max(1e-4, float(np.percentile(edge, 95))), 0.0, 1.0)
            d = np.clip(prior * (0.4 + 0.6 * edge), 0.0, 1.0).astype(np.float32)

        if cache_key is not None:
            if len(self._cache) > 12:
                self._cache.pop(next(iter(self._cache)))
            self._cache[cache_key] = d
        return d

    def foreground_mask(self, img_linear, threshold=0.68, softness=0.10, cache_key=None):
        """Soft foreground mask [0..1] for 'text behind subject' compositing."""
        d = self.depth_map(img_linear, cache_key=cache_key)
        m = np.clip((d - (threshold - softness)) / max(1e-4, 2.0 * softness), 0.0, 1.0)
        m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.0)
        return m


_ENGINE = None


def engine():
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = DepthEngine()
    return _ENGINE


def apply_depth_bokeh(img_linear, strength=1.0, cache_key=None):
    """Apply depth-aware shallow depth-of-field: foreground & focus plane stay razor sharp,
    distant background melts into smooth cinematic bokeh."""
    if strength <= 1e-3:
        return img_linear
    h, w = img_linear.shape[:2]
    d = engine().depth_map(img_linear, cache_key=cache_key)
    # Focus on center/foreground (near crosshair + weapon); blur background (low depth values)
    far_mask = np.clip((0.55 - d) / 0.55, 0.0, 1.0) ** 1.4
    far_mask = (far_mask * min(1.0, 0.72 * float(strength)))[:, :, None].astype(np.float32)
    half = cv2.resize(img_linear, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    sigma = 4.0 + 5.0 * float(strength)
    blurred = cv2.GaussianBlur(half, (0, 0), sigma)
    blurred = cv2.resize(blurred, (w, h), interpolation=cv2.INTER_LINEAR)
    return img_linear * (1.0 - far_mask) + blurred * far_mask


def composite_text_behind_subject(before_text, after_text, cfg, cache_key=None):
    """Restore foreground subject pixels (weapon/hands/near agent) cleanly over the drawn lyric text!

    `before_text`: linear-light canvas BEFORE textfx.draw()
    `after_text`:  linear-light canvas AFTER textfx.draw()
    """
    if not cfg:
        return after_text
    thresh = 0.68
    opacity = 0.88
    if isinstance(cfg, dict):
        thresh = float(cfg.get("threshold", 0.68))
        opacity = float(cfg.get("opacity", 0.88))
    mask = engine().foreground_mask(before_text, threshold=thresh, cache_key=cache_key)
    a = (mask * np.float32(opacity))[:, :, None]
    return after_text * (1.0 - a) + before_text * a
