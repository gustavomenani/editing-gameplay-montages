"""Hardware detection and CUDA/GPU acceleration helpers for rendering, encoding, and AI tasks.

Works transparently across:
  - Google Colab / Linux NVIDIA GPUs (T4, L4, V100, A100) via PyTorch CUDA + NVENC
  - Local Windows/Linux NVIDIA/AMD/Intel GPUs via Vulkan (RIFE) and CPU/CUDA (render)
  - Pure CPU fallback when no GPU is present

Environment variables:
  USE_CUDA      "1" / "auto" (default: auto when torch.cuda.is_available()) or "0" to force CPU
  ENCODE_MODE   "auto" (default: libx264 for bit-exact archival quality, or nvenc when requested),
                "nvenc" (h264_nvenc GPU encoding — 5-10x faster on Colab/NVIDIA),
                "cpu" (libx264 slow crf 14)
  TORCH_DEVICE  "auto" | "cuda" | "cpu"
"""
import os
import shutil
import subprocess
import sys

_INFO_CACHE = None
_NVENC_CACHE = {}


def in_colab():
    """True when running inside a Google Colab runtime."""
    return (
        "COLAB_GPU" in os.environ
        or "COLAB_RELEASE_TAG" in os.environ
        or "google.colab" in sys.modules
        or (os.name != "nt" and os.path.isdir("/content") and os.path.isdir("/usr/local/lib"))
    )


def torch_device(prefer_cuda=True):
    """Return ('cuda' or 'cpu', torch module or None)."""
    env = (os.environ.get("TORCH_DEVICE") or os.environ.get("USE_CUDA") or "auto").strip().lower()
    if env in ("0", "false", "no", "cpu", "off"):
        prefer_cuda = False
    try:
        import torch
    except ImportError:
        return "cpu", None
    if prefer_cuda and torch.cuda.is_available():
        return "cuda", torch
    return "cpu", torch


def cuda_available():
    dev, _ = torch_device(True)
    return dev == "cuda"


def has_nvenc(ff_exe):
    """Probe whether the given ffmpeg binary has a working h264_nvenc encoder."""
    if ff_exe in _NVENC_CACHE:
        return _NVENC_CACHE[ff_exe]
    ok = False
    try:
        r = subprocess.run([ff_exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=15)
        if "h264_nvenc" in (r.stdout or ""):
            # Verify actual GPU initialization with a 256x256 null encode (NVENC requires >=145 px width)
            t = subprocess.run(
                [ff_exe, "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:r=60:d=0.05",
                 "-frames:v", "2", "-c:v", "h264_nvenc", "-f", "null", "-"],
                capture_output=True, text=True, timeout=20,
            )
            ok = t.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    _NVENC_CACHE[ff_exe] = ok
    return ok


def video_encoder_args(ff_exe, quality="master", is_4k=False):
    """Return ffmpeg video codec arguments preserving exact bt709 colorspace and 60-frame GOP.

    Always prioritizes maximum visual quality and bitrate:
      "master"   near-lossless archival master (crf 12 / nvenc p7 cq 12)
      "deliver"  4K 60fps max-bitrate upload copy (crf 12, maxrate 100M, bufsize 200M — unlocks YouTube 4K60 VP9/AV1!)
                 or 1080p60 high-bitrate (crf 14, maxrate 35M)
      "preview"  fast rough preview
    """
    mode = (os.environ.get("ENCODE_MODE") or "auto").strip().lower()
    use_nvenc = False
    if mode == "nvenc":
        use_nvenc = has_nvenc(ff_exe)
        if not use_nvenc:
            print("gpu_accel: ENCODE_MODE=nvenc requested but h264_nvenc is unavailable; falling back to libx264", file=sys.stderr, flush=True)
    elif mode == "auto" and in_colab() and quality in ("master", "deliver", "preview"):
        use_nvenc = has_nvenc(ff_exe)

    color = [
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-color_range", "tv",
    ]
    if use_nvenc:
        if quality == "deliver":
            maxr, bufs = ("100M", "200M") if is_4k else ("35M", "70M")
            return [
                "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-profile:v", "high",
                "-rc", "vbr", "-cq", "12", "-b:v", "0", "-maxrate", maxr, "-bufsize", bufs,
                "-g", "60", "-bf", "2", "-spatial-aq", "1", "-temporal-aq", "1", "-pix_fmt", "yuv420p",
            ] + color
        if quality == "preview":
            return [
                "-c:v", "h264_nvenc", "-preset", "p2", "-rc", "vbr", "-cq", "24",
                "-b:v", "0", "-g", "60", "-pix_fmt", "yuv420p",
            ] + color
        return [
            "-c:v", "h264_nvenc", "-preset", "p7", "-tune", "hq", "-profile:v", "high",
            "-rc", "vbr", "-cq", "12", "-b:v", "0",
            "-g", "60", "-bf", "2", "-spatial-aq", "1", "-temporal-aq", "1", "-pix_fmt", "yuv420p",
        ] + color

    # CPU libx264 (maximum visual quality / bitrate)
    if quality == "deliver":
        preset = "medium" if os.environ.get("FAST_RENDER") == "1" else "slow"
        maxr, bufs = ("100M", "200M") if is_4k else ("35M", "70M")
        return [
            "-c:v", "libx264", "-preset", preset, "-profile:v", "high", "-crf", "12",
            "-maxrate", maxr, "-bufsize", bufs, "-g", "60",
            "-x264-params", "aq-mode=3:aq-strength=0.95", "-pix_fmt", "yuv420p",
        ] + color
    if quality == "preview":
        return [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-g", "60",
        ] + color
    preset = "medium" if os.environ.get("FAST_RENDER") == "1" else "slow"
    return [
        "-c:v", "libx264", "-preset", preset, "-profile:v", "high", "-crf", "12", "-g", "60",
        "-x264-params", "aq-mode=3:aq-strength=0.95",
    ] + color


def detect():
    """Return a summary dict of detected compute capabilities."""
    global _INFO_CACHE
    if _INFO_CACHE is not None:
        return dict(_INFO_CACHE)
    info = {
        "os": os.name,
        "platform": sys.platform,
        "colab": in_colab(),
        "cpu_count": os.cpu_count() or 2,
        "cuda": False,
        "gpu_name": None,
        "vram_gb": 0.0,
        "torch": None,
        "vulkan_rife": False,
    }
    try:
        import torch
        info["torch"] = torch.__version__
        if torch.cuda.is_available():
            info["cuda"] = True
            props = torch.cuda.get_device_properties(0)
            info["gpu_name"] = props.name
            info["vram_gb"] = round(props.total_memory / (1024 ** 3), 1)
    except Exception:
        pass
    try:
        import importlib.util
        info["vulkan_rife"] = importlib.util.find_spec("rife_ncnn_vulkan_python") is not None
    except Exception:
        pass
    _INFO_CACHE = info
    return dict(info)


class CudaOps:
    """Optional PyTorch CUDA image-processing kernels for high-throughput frame compositing.

    Falls back silently to None/CPU when CUDA is not available or disabled.
    All methods accept and return float32 RGB arrays of shape (H, W, 3) in linear light [0..inf).
    """

    def __init__(self):
        dev, torch = torch_device(True)
        self.enabled = dev == "cuda" and torch is not None
        self.torch = torch
        self.device = "cuda" if self.enabled else "cpu"
        self._gauss_cache = {}

    def _to_t(self, img):
        # (H, W, C) float32 -> (1, C, H, W) CUDA tensor
        return self.torch.from_numpy(img).to(self.device, non_blocking=True).permute(2, 0, 1).unsqueeze(0).contiguous()

    def _to_np(self, t):
        return t.squeeze(0).permute(1, 2, 0).detach().cpu().numpy()

    def _gauss_kernel1d(self, sigma):
        key = round(float(sigma), 2)
        if key not in self._gauss_cache:
            import math
            radius = max(1, int(math.ceil(3.0 * key)))
            x = self.torch.arange(-radius, radius + 1, device=self.device, dtype=self.torch.float32)
            k = self.torch.exp(-0.5 * (x / max(key, 1e-4)) ** 2)
            k = k / k.sum()
            self._gauss_cache[key] = (k.view(1, 1, 1, -1), k.view(1, 1, -1, 1), radius)
        return self._gauss_cache[key]

    def gaussian_blur(self, t, sigma):
        """Separable Gaussian blur on a (1, C, H, W) CUDA tensor."""
        if sigma <= 0.1:
            return t
        F = self.torch.nn.functional
        kh, kv, r = self._gauss_kernel1d(sigma)
        c = t.shape[1]
        t = F.pad(t, (r, r, 0, 0), mode="reflect")
        t = F.conv2d(t, kh.expand(c, 1, 1, -1), groups=c)
        t = F.pad(t, (0, 0, r, r), mode="reflect")
        t = F.conv2d(t, kv.expand(c, 1, -1, 1), groups=c)
        return t

    def bloom_and_halation(self, img, bloom=0.0, bloom_gain=0.09, wide_glow=0.0, halation=0.0):
        """Fused CUDA bloom + wide glow + 35mm Kodak film halation in one GPU round-trip."""
        if not self.enabled or (bloom <= 0 and wide_glow <= 0 and halation <= 0):
            return None
        torch = self.torch
        F = torch.nn.functional
        H, W = img.shape[:2]
        with torch.inference_mode():
            t = self._to_t(img)
            small = F.interpolate(t, size=(max(1, H // 8), max(1, W // 8)), mode="area")
            add = torch.zeros_like(small)
            if bloom > 0:
                hi = torch.clamp(small - 0.60, min=0.0)
                add = add + self.gaussian_blur(hi, 7.0) * float(bloom_gain * bloom)
            if wide_glow > 0:
                hi_w = torch.clamp(small - 0.40, min=0.0)
                add = add + self.gaussian_blur(hi_w, 17.5) * float(0.05 * wide_glow)
            if halation > 0:
                # 35mm red-orange scatter around highlights (tight core + wider red skirt)
                lum = 0.2126 * small[:, 0:1] + 0.7152 * small[:, 1:2] + 0.0722 * small[:, 2:3]
                hi_h = torch.clamp(lum - 0.55, min=0.0)
                h_tight = self.gaussian_blur(hi_h, 3.2)
                h_wide = self.gaussian_blur(hi_h, 11.0)
                tint = torch.tensor([1.0, 0.26, 0.06], device=self.device, dtype=torch.float32).view(1, 3, 1, 1)
                add = add + (0.65 * h_tight + 0.35 * h_wide) * tint * float(0.24 * halation)
            t = t + F.interpolate(add, size=(H, W), mode="bilinear", align_corners=False)
            return self._to_np(t)

    def radial_zoom_blur(self, img, strength, samples=12):
        """Fast GPU radial zoom blur about frame center (crosshair stays sharp, edges streak)."""
        if not self.enabled or strength <= 0.002:
            return None
        torch = self.torch
        F = torch.nn.functional
        H, W = img.shape[:2]
        with torch.inference_mode():
            t = self._to_t(img)
            ys = torch.linspace(-1.0, 1.0, H, device=self.device, dtype=torch.float32)
            xs = torch.linspace(-1.0, 1.0, W, device=self.device, dtype=torch.float32)
            gy, gx = torch.meshgrid(ys, xs, indexing="ij")
            base = torch.stack([gx, gy], dim=-1).unsqueeze(0)  # (1, H, W, 2)
            acc = torch.zeros_like(t)
            for j in range(samples):
                scale = 1.0 / (1.0 + float(strength) * (j / max(1, samples - 1)))
                acc = acc + F.grid_sample(t, base * scale, mode="bilinear", padding_mode="reflection", align_corners=False)
            return self._to_np(acc / float(samples))


_CUDA_OPS = None


def cuda_ops():
    global _CUDA_OPS
    if _CUDA_OPS is None:
        _CUDA_OPS = CudaOps()
    return _CUDA_OPS


if __name__ == "__main__":
    import json
    info = detect()
    try:
        from ff import FF
        info["ffmpeg"] = FF
        info["nvenc"] = has_nvenc(FF)
    except SystemExit:
        info["ffmpeg"] = None
        info["nvenc"] = False
    print(json.dumps(info, indent=2))
