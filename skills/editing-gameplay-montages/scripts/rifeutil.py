"""RIFE (AI frame interpolation) loader shared by prep / densify / repair / fixends / ingest / rife_compare.

Supports TWO backends automatically:
  1. PyTorch CUDA backend ("cuda") — Practical-RIFE v4.25 on NVIDIA CUDA GPUs (Google Colab T4 / L4 / A100,
     or local NVIDIA GPU with PyTorch CUDA). Runs in FP16 with Tensor Cores: ~0.008–0.020 s per 1080p sub-frame
     (10x–20x faster than GTX 1650 Vulkan, 150x+ faster than CPU).
  2. ncnn-Vulkan backend ("ncnn") — rife-ncnn-vulkan-python on Windows/Linux/macOS Vulkan GPUs (NVIDIA, AMD, Intel)
     using models/rife-v4.25/{flownet.bin,flownet.param}.

Environment:
  RIFE_BACKEND  "auto" (default: uses CUDA PyTorch if a CUDA GPU + weights/downloader are ready, else ncnn-Vulkan),
                "cuda" (force PyTorch CUDA), or "ncnn" (force rife-ncnn-vulkan-python).
  RIFE_GPU      GPU index (default 0). For ncnn: Vulkan device number, or -1 / "cpu" for CPU fallback (~15x slower).
                For cuda: CUDA device index (0, 1, ...).
  RIFE_MODEL    Full path of the model folder (ncnn: holds flownet.bin; cuda: holds flownet.pkl or rife-v4.25.pkl).
  RIFE_FP16     "1" (default on CUDA) or "0" to force FP32 on CUDA.
"""
import os
import sys
import urllib.request

DEFAULT = "rife-v4.25"          # best of seven versions on real gameplay triplets (see rife_compare.py)
LAYOUT = ("rife-v2", "rife-v3", "rife-v4", "rife4", "rife-4")      # ncnn binding picks the network layout from these in the path
JPG = None                       # set on first use (cv2 flags), see write_jpg
_ACTIVE_BACKEND = None           # "cuda" or "ncnn" (controls finish() behaviour)

# Official Practical-RIFE v4.25 PyTorch checkpoint mirrors (used when RIFE_BACKEND=cuda on Colab/NVIDIA)
CUDA_WEIGHT_URLS = [
    "https://huggingface.co/Isi99999/Frame_Interpolation_Models/resolve/main/4.25/train_log/flownet.pkl",
    "https://huggingface.co/hzwer/RIFE/resolve/main/RIFEv4.25_0919/flownet.pkl",
]


def finish(code=0):
    """Call as the very last statement of a script that loaded the model.

    The ncnn-Vulkan runtime can segfault during process teardown on Windows even after all work finished;
    for the ncnn backend we terminate cleanly without running Vulkan unload handlers. For the CUDA PyTorch
    backend normal sys.exit() is clean and flushes all buffers properly."""
    sys.stdout.flush()
    sys.stderr.flush()
    if _ACTIVE_BACKEND == "ncnn":
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.TerminateProcess(ctypes.c_void_p(k.GetCurrentProcess()), code)
        os._exit(code)
    sys.exit(code)


def die(msg, code=1):
    """Print a message and end the process safely across both ncnn and cuda backends."""
    sys.stdout.flush()
    print(msg, file=sys.stderr, flush=True)
    finish(code)


def model_dir(name=DEFAULT):
    env = os.environ.get("RIFE_MODEL")
    cands = [env] if env else [
        f"models/{name}",
        f"dl_rife_models/{name}",
        os.path.expanduser(f"~/.claude/skills/editing-gameplay-montages/models/{name}"),
    ]
    for c in cands:
        if c and os.path.exists(os.path.join(c, "flownet.bin")):
            path = os.path.abspath(c)
            break
    else:
        if env:
            die(f"RIFE_MODEL={env} has no flownet.bin: it must be the model folder itself (e.g. .../models/{name}), not the folder above it. "
                f"Unset RIFE_MODEL to use ./models/{name}.")
        die(f"RIFE model {name} not found (it needs flownet.bin and flownet.param). Looked for: "
            + ", ".join(os.path.abspath(c) for c in cands) + f". The scripts run from the project folder ({os.getcwd()}): "
            f"copy the skill's models folder into it (cp -r $SK/models . , pipeline.md Setup), keep the folder name {name}, "
            "or set RIFE_MODEL to the full path of the model folder.")
    if not os.path.exists(os.path.join(path, "flownet.param")):
        die(f"{path} has flownet.bin but no flownet.param: the model folder is incomplete, copy it again from the skill's models folder.")
    if not any(t in path.replace("\\", "/") for t in LAYOUT):
        die(f"{path}: the Python binding reads the network layout from the folder name, and '{os.path.basename(path)}' has no RIFE version in it "
            f"(rife-v4.25, rife-v4.6 ...). Rename the folder back to {name} (or set RIFE_MODEL to a folder whose name has one).")
    return path


def gpu_setting():
    raw = os.environ.get("RIFE_GPU", "0").strip().lower()
    if raw == "cpu":
        return -1
    try:
        gpu = int(raw)
    except ValueError:
        die(f"RIFE_GPU={raw!r} is not a number: use the GPU device number (0, 1, ...), or -1 for the CPU (about 15 times slower).")
    return max(-1, gpu)


# ---------------------------------------------------------------- PyTorch CUDA Practical-RIFE v4.25 backend
def _build_ifnet_v425():
    """Practical-RIFE v4.25 IFNet architecture in pure PyTorch (MIT, hzwer/Practical-RIFE)."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    _grid_cache = {}

    def warp(tenInput, tenFlow):
        k = (str(tenFlow.device), str(tenInput.dtype), tuple(tenFlow.size()))
        if k not in _grid_cache:
            h = torch.linspace(-1.0, 1.0, tenFlow.shape[3], device=tenFlow.device, dtype=tenInput.dtype).view(
                1, 1, 1, tenFlow.shape[3]).expand(tenFlow.shape[0], -1, tenFlow.shape[2], -1)
            v = torch.linspace(-1.0, 1.0, tenFlow.shape[2], device=tenFlow.device, dtype=tenInput.dtype).view(
                1, 1, tenFlow.shape[2], 1).expand(tenFlow.shape[0], -1, -1, tenFlow.shape[3])
            _grid_cache[k] = torch.cat([h, v], 1)
        tenFlow = torch.cat([
            tenFlow[:, 0:1, :, :] / ((tenInput.shape[3] - 1.0) / 2.0),
            tenFlow[:, 1:2, :, :] / ((tenInput.shape[2] - 1.0) / 2.0),
        ], 1)
        g = (_grid_cache[k] + tenFlow).permute(0, 2, 3, 1)
        return F.grid_sample(input=tenInput, grid=g, mode="bilinear", padding_mode="border", align_corners=True)

    def conv(in_planes, out_planes, kernel_size=3, stride=1, padding=1, dilation=1):
        return nn.Sequential(
            nn.Conv2d(in_planes, out_planes, kernel_size=kernel_size, stride=stride,
                      padding=padding, dilation=dilation, bias=True),
            nn.LeakyReLU(0.2, True),
        )

    class Head(nn.Module):
        def __init__(self):
            super().__init__()
            self.cnn0 = nn.Conv2d(3, 16, 3, 2, 1)
            self.cnn1 = nn.Conv2d(16, 16, 3, 1, 1)
            self.cnn2 = nn.Conv2d(16, 16, 3, 1, 1)
            self.cnn3 = nn.ConvTranspose2d(16, 4, 4, 2, 1)
            self.relu = nn.LeakyReLU(0.2, True)

        def forward(self, x, feat=False):
            x0 = self.cnn0(x)
            x = self.relu(x0)
            x1 = self.cnn1(x)
            x = self.relu(x1)
            x2 = self.cnn2(x)
            x = self.relu(x2)
            x3 = self.cnn3(x)
            if feat:
                return [x0, x1, x2, x3]
            return x3

    class ResConv(nn.Module):
        def __init__(self, c, dilation=1):
            super().__init__()
            self.conv = nn.Conv2d(c, c, 3, 1, dilation, dilation=dilation, groups=1)
            self.beta = nn.Parameter(torch.ones((1, c, 1, 1)), requires_grad=True)
            self.relu = nn.LeakyReLU(0.2, True)

        def forward(self, x):
            return self.relu(self.conv(x) * self.beta + x)

    class IFBlock(nn.Module):
        def __init__(self, in_planes, c=64):
            super().__init__()
            self.conv0 = nn.Sequential(
                conv(in_planes, c // 2, 3, 2, 1),
                conv(c // 2, c, 3, 2, 1),
            )
            self.convblock = nn.Sequential(
                ResConv(c), ResConv(c), ResConv(c), ResConv(c),
                ResConv(c), ResConv(c), ResConv(c), ResConv(c),
            )
            self.lastconv = nn.Sequential(
                nn.ConvTranspose2d(c, 4 * 13, 4, 2, 1),
                nn.PixelShuffle(2),
            )

        def forward(self, x, flow=None, scale=1):
            x = F.interpolate(x, scale_factor=1.0 / scale, mode="bilinear", align_corners=False)
            if flow is not None:
                flow = F.interpolate(flow, scale_factor=1.0 / scale, mode="bilinear", align_corners=False) * (1.0 / scale)
                x = torch.cat((x, flow), 1)
            feat = self.conv0(x)
            feat = self.convblock(feat)
            tmp = self.lastconv(feat)
            tmp = F.interpolate(tmp, scale_factor=scale, mode="bilinear", align_corners=False)
            flow = tmp[:, :4] * scale
            mask = tmp[:, 4:5]
            feat = tmp[:, 5:]
            return flow, mask, feat

    class IFNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.block0 = IFBlock(7 + 8, c=192)
            self.block1 = IFBlock(8 + 4 + 8 + 8, c=128)
            self.block2 = IFBlock(8 + 4 + 8 + 8, c=96)
            self.block3 = IFBlock(8 + 4 + 8 + 8, c=64)
            self.block4 = IFBlock(8 + 4 + 8 + 8, c=32)
            self.encode = Head()

        def forward(self, img0, img1, timestep=0.5, scale_list=(8, 4, 2, 1, 1)):
            f0 = self.encode(img0[:, :3])
            f1 = self.encode(img1[:, :3])
            if not torch.is_tensor(timestep):
                timestep = (img0[:, :1].clone() * 0 + 1) * float(timestep)
            else:
                timestep = timestep.repeat(1, 1, img0.shape[2], img0.shape[3])
            flow = None
            mask = None
            block = [self.block0, self.block1, self.block2, self.block3, self.block4]
            for i in range(5):
                if flow is None:
                    flow, mask, feat = block[i](torch.cat((img0, img1, f0, f1, timestep), 1), None, scale=scale_list[i])
                else:
                    wf0 = warp(f0, flow[:, :2])
                    wf1 = warp(f1, flow[:, 2:4])
                    fd, m0, feat = block[i](
                        torch.cat((warped_img0, warped_img1, wf0, wf1, timestep, mask, feat), 1),
                        flow, scale=scale_list[i],
                    )
                    mask = m0
                    flow = flow + fd
                warped_img0 = warp(img0, flow[:, :2])
                warped_img1 = warp(img1, flow[:, 2:4])
            mask = torch.sigmoid(mask)
            return warped_img0 * mask + warped_img1 * (1 - mask)

    return IFNet()


def _find_or_download_cuda_weights(name=DEFAULT):
    """Locate flownet.pkl for PyTorch CUDA RIFE, or download it once into models/rife-v4.25/flownet.pkl."""
    env = os.environ.get("RIFE_MODEL")
    cands = []
    if env:
        cands.append(env if env.endswith(".pkl") else os.path.join(env, "flownet.pkl"))
    cands += [
        f"models/{name}/flownet.pkl",
        os.path.expanduser(f"~/.cache/editing-gameplay-montages/{name}/flownet.pkl"),
        os.path.expanduser(f"~/.claude/skills/editing-gameplay-montages/models/{name}/flownet.pkl"),
    ]
    for p in cands:
        if p and os.path.isfile(p) and os.path.getsize(p) > 1_000_000:
            return os.path.abspath(p)

    # Download once into local cache (or models/ if writable)
    target_dir = f"models/{name}" if os.path.isdir(f"models/{name}") else os.path.expanduser(f"~/.cache/editing-gameplay-montages/{name}")
    os.makedirs(target_dir, exist_ok=True)
    target = os.path.join(target_dir, "flownet.pkl")
    tmp = target + ".part"
    for url in CUDA_WEIGHT_URLS:
        try:
            print(f"rifeutil (CUDA): downloading Practical-RIFE v4.25 PyTorch weights -> {target} ...", file=sys.stderr, flush=True)
            req = urllib.request.Request(url, headers={"User-Agent": "editing-gameplay-montages/2.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
            if os.path.getsize(tmp) > 1_000_000:
                os.replace(tmp, target)
                return os.path.abspath(target)
        except Exception as e:
            print(f"rifeutil (CUDA): mirror failed ({url}): {e}", file=sys.stderr, flush=True)
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
    return None


class CudaRife:
    """Drop-in replacement for rife_ncnn_vulkan_python.Rife powered by PyTorch CUDA FP16."""

    def __init__(self, weights_path, gpuid=0, fp16=True):
        import torch
        self.torch = torch
        self.device = torch.device(f"cuda:{gpuid}")
        self.fp16 = bool(fp16)
        self.net = _build_ifnet_v425()
        state = torch.load(weights_path, map_location="cpu")
        if isinstance(state, dict) and "state_dict" in state:
            state = state["state_dict"]
        cleaned = {
            k.replace("module.", ""): v
            for k, v in state.items()
            if not k.replace("module.", "").startswith(("teacher.", "caltime."))
        }
        missing, unexpected = self.net.load_state_dict(cleaned, strict=False)
        if missing:
            raise RuntimeError(f"RIFE v4.25 checkpoint missing keys: {missing[:6]}")
        self.net.eval().to(self.device)
        if self.fp16:
            self.net.half()
        # Pair upload cache: avoids re-uploading the same (a, b) 16 times across a 16x slow-mo interval!
        self._pair_ids = None
        self._pair_tensors = None

    def _prep_pair(self, a, b):
        key = (id(a), id(b), a.shape)
        if self._pair_ids == key and self._pair_tensors is not None:
            return self._pair_tensors
        torch = self.torch
        F = torch.nn.functional
        h, w = a.shape[:2]
        # Practical-RIFE v4.25 needs dimensions divisible by 64 (scale_list max 8 * block stride)
        ph = ((h - 1) // 64 + 1) * 64
        pw = ((w - 1) // 64 + 1) * 64
        dtype = torch.float16 if self.fp16 else torch.float32
        t0 = torch.from_numpy(a).to(self.device, non_blocking=True).permute(2, 0, 1).unsqueeze(0).to(dtype) / 255.0
        t1 = torch.from_numpy(b).to(self.device, non_blocking=True).permute(2, 0, 1).unsqueeze(0).to(dtype) / 255.0
        if ph != h or pw != w:
            pad = (0, pw - w, 0, ph - h)
            t0 = F.pad(t0, pad, mode="replicate")
            t1 = F.pad(t1, pad, mode="replicate")
        self._pair_ids = key
        self._pair_tensors = (t0, t1, h, w)
        return self._pair_tensors

    def process_cv2(self, a, b, timestep=0.5):
        """Interpolate between uint8 numpy frames a and b (same H, W, 3) at timestep in (0, 1)."""
        torch = self.torch
        t0, t1, h, w = self._prep_pair(a, b)
        with torch.inference_mode():
            mid = self.net(t0, t1, timestep=float(timestep))
            mid = mid[0, :, :h, :w].clamp(0.0, 1.0).mul(255.0).byte().permute(1, 2, 0).cpu().numpy()
        return mid


def _try_load_cuda(name=DEFAULT, gpu=0):
    try:
        import torch
    except ImportError:
        return None, "PyTorch not installed"
    if not torch.cuda.is_available():
        return None, "no CUDA GPU detected"
    n_cuda = torch.cuda.device_count()
    if gpu >= n_cuda:
        return None, f"RIFE_GPU={gpu} out of range ({n_cuda} CUDA GPU(s) available)"
    weights = _find_or_download_cuda_weights(name)
    if not weights:
        return None, "could not find or download Practical-RIFE v4.25 PyTorch weights (flownet.pkl)"
    fp16 = (os.environ.get("RIFE_FP16", "1").strip().lower() not in ("0", "false", "no"))
    try:
        rife = CudaRife(weights, gpuid=gpu, fp16=fp16)
        props = torch.cuda.get_device_properties(gpu)
        print(f"RIFE CUDA ({props.name}, {props.total_memory / 2**30:.1f} GB VRAM, {'FP16' if fp16 else 'FP32'}): {weights}",
              file=sys.stderr, flush=True)
        return rife, None
    except Exception as e:
        return None, f"CUDA RIFE init failed ({type(e).__name__}: {e})"


def load(name=DEFAULT):
    global _ACTIVE_BACKEND
    backend = (os.environ.get("RIFE_BACKEND") or "auto").strip().lower()
    gpu = gpu_setting()

    # 1. PyTorch CUDA backend (default on Colab / NVIDIA with torch.cuda, or explicit RIFE_BACKEND=cuda)
    if backend in ("auto", "cuda") and gpu >= 0:
        cuda_rife, err = _try_load_cuda(name, gpu)
        if cuda_rife is not None:
            _ACTIVE_BACKEND = "cuda"
            return cuda_rife
        if backend == "cuda":
            die(f"RIFE_BACKEND=cuda failed: {err}. On Google Colab make sure Runtime -> Change runtime type -> T4/L4/A100 GPU is enabled.")
        # In "auto" mode, silently fall through to ncnn-Vulkan (e.g. local Windows PC without CUDA PyTorch)

    # 2. ncnn-Vulkan backend (local Windows/Linux/AMD/Intel/NVIDIA Vulkan GPUs)
    _ACTIVE_BACKEND = "ncnn"
    model = model_dir(name)
    try:
        from rife_ncnn_vulkan_python import Rife
        from rife_ncnn_vulkan_python import rife_ncnn_vulkan_wrapper as wrapper
    except ImportError as e:
        die(f"cannot load the RIFE binding ({e}). Install requirements.txt for Python 3.11 (local Vulkan PC), "
            f"or run on Google Colab / NVIDIA CUDA with PyTorch installed (RIFE_BACKEND=cuda). "
            f"Current Python: {sys.executable}"
            + (" . A 'DLL load failed' on Windows also means Microsoft Visual C++ Redistributable (x64) is missing." if "DLL" in str(e) else ""))
    n = wrapper.get_gpu_count()
    if gpu >= 0 and gpu >= n:
        if n == 0:
            die("No Vulkan GPU is usable and CUDA RIFE is not available: the graphics driver is missing/old, or this is a headless VM.\n"
                "Tip: on Google Colab enable a GPU runtime (T4/L4/A100) so PyTorch CUDA RIFE runs automatically.\n"
                "Local PC without GPU? RIFE_GPU=-1 runs on CPU (~15x slower, resumable).")
        die(f"RIFE_GPU={gpu}, but the binding found only {n} Vulkan GPU{'s' if n > 1 else ''} (numbered "
            f"{'0' if n == 1 else '0 to %d' % (n - 1)}). Unset RIFE_GPU or set RIFE_GPU=-1 for CPU.")
    if gpu < 0:
        threads = os.cpu_count() or 2
        print(f"RIFE on the CPU (RIFE_GPU=-1, {threads} threads): ~2.4 s per sub-frame, ~15x slower than a GPU. Resumable.",
              file=sys.stderr, flush=True)
    else:
        threads = 2
    return Rife(gpuid=gpu, model=model, num_threads=threads)


def write_jpg(path, bgr):
    """Store a sub-frame atomically (.part -> rename) so interrupts never leave truncated JPEGs."""
    import cv2
    global JPG
    if JPG is None:
        JPG = [cv2.IMWRITE_JPEG_QUALITY, 95, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
    ok, buf = cv2.imencode(".jpg", bgr, JPG)
    if not ok:
        die(f"cannot encode {path} as JPEG (picture {getattr(bgr, 'shape', None)})")
    tmp = path + ".part"
    try:
        with open(tmp, "wb") as f:
            buf.tofile(f)
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        import shutil
        try:
            free = "%.1f GB free" % (shutil.disk_usage(os.path.dirname(os.path.abspath(path))).free / 2**30)
        except OSError:
            free = "drive not readable"
        if e.errno == 28:
            why = f"the disk is full ({free}). Free some space (~0.4 MB per sub-frame) or move the project to a larger drive"
        else:
            why = f"{e.strerror or e} ({free}). Check write permissions / sync locks"
        die(f"Cannot write {path}: {why}. Everything written so far is intact: run the same command again to resume.")


def is_jpeg_complete(path):
    """True when the file is a whole JPEG (starts with FFD8, ends with FFD9)."""
    try:
        with open(path, "rb") as f:
            head = f.read(2)
            f.seek(-2, 2)
            tail = f.read(2)
    except OSError:
        return False
    return head == b"\xff\xd8" and tail == b"\xff\xd9"


class Tween:
    """Interpolation that stays inside the linear zone of RIFE's time step.

    For ncnn v4.25, steps outside 0.2..0.8 hit a dead zone near 0 and 1, so they are done in two stages
    through 0.25 or 0.75 (cached per pair). On CUDA PyTorch v4.25 we keep the exact same two-stage scheme
    so posmap.json and store positions remain 100% consistent across local and Colab renders."""

    def __init__(self, rife):
        self.rife, self.tag, self.q = rife, None, {}

    def __call__(self, a, b, t, tag=None):
        if 0.2 <= t <= 0.8:
            return self.rife.process_cv2(a, b, t)
        if tag is None or tag != self.tag:
            self.tag, self.q = tag, {}
        if t < 0.2:
            if "lo" not in self.q:
                self.q["lo"] = self.rife.process_cv2(a, b, 0.25)
            return self.rife.process_cv2(a, self.q["lo"], t / 0.25)
        if "hi" not in self.q:
            self.q["hi"] = self.rife.process_cv2(a, b, 0.75)
        return self.rife.process_cv2(self.q["hi"], b, (t - 0.75) / 0.25)
