# Google Colab GPU Mode (Standalone & Hybrid PC <-> Colab)

Use Google Colab (**T4 16 GB**, **L4 24 GB**, or **A100 40/80 GB**) whenever the local PC has a weak GPU, no GPU, no Python/ffmpeg, or you want 10x–20x faster edits and GPU AI effects (`text_behind_subject`, `depth_bokeh`).

## Speed Comparison (typical 30 s 1080p60 montage)

| Stage | Local GTX 1650 + 6-core CPU | Colab T4 / L4 (CUDA + NVENC) |
|---|---|---|
| RIFE 20,000 sub-frames (`prep` + `densify`) | 35–70 min | **2–5 min** (PyTorch CUDA FP16 + async I/O) |
| Lyrics (`demucs` + CTC + `faster-whisper`) | 3–6 min (CPU) | **15–30 s** (CUDA FP16) |
| Render + VFX Plugins + Mux (`run.sh`) | 12–16 min | **45–120 s** (CUDA ops + NVENC + parallel workers) |
| Deliver upload copy (`deliver.sh`) | 3–5 min | **10–25 s** (NVENC) |

## Mode 1: Standalone Notebook (100% in Google Colab)

1. Open `colab/editing_gameplay_montages.ipynb` in Google Colab.
2. Select **Runtime → Change runtime type → GPU (T4, L4 or A100)**.
3. Put clips + song (and optional `reference.mp4`, `lyrics.txt`, `luts/`, `sfx/`) in a Google Drive folder (e.g. `MyDrive/EDIT/meu_edit`).
4. Run Cells 1 → 8: media is copied to Colab's fast local SSD (`/content/work`), processed on CUDA GPU, verified with `gate.py`, and the final `_vN.mp4` is saved back to Drive and displayed inline!

## Mode 2: Hybrid Mode (Claude Code on Local PC + Colab GPU Worker)

Best workflow when iterating with Claude Code locally without waiting hours on a local laptop/PC:

1. In Colab: run **Cells 1, 2, and 9** (starts `colab_bridge.py watch /content/drive/MyDrive/EDIT_COLAB`).
2. On your PC (inside `<project>/`), Claude Code edits `timeline.py` and packs a job to your synced Google Drive folder (or a `.zip` file):
   ```bash
   $PY colab_bridge.py pack --stage render --out "G:/My Drive/EDIT_COLAB/job1" --fast --nvenc --include-clips
   ```
   Supported `--stage` values: `analyze`, `lyrics`, `build`, `render`, `full`.
3. Colab picks up the pending job automatically within 5 seconds, runs it on `/content/work` SSD + CUDA GPU, and exports `master.mp4`, `edit_colab_v1.mp4`, `spotcheck.jpg`, `sync_*.jpg`, `kills.json`, `audio_report.json`, and `colab_result.json` to `<job>/output/`.
4. On your PC, pull the outputs back into `<project>/`:
   ```bash
   $PY colab_bridge.py pull "G:/My Drive/EDIT_COLAB/job1"
   ```

## Environment Variables (Colab / Linux / NVIDIA)

- `RIFE_BACKEND=auto|cuda|ncnn` — `auto` automatically selects PyTorch CUDA FP16 when a CUDA GPU is present, else `rife-ncnn-vulkan-python`.
- `ENCODE_MODE=auto|nvenc|cpu` — `nvenc` uses `h264_nvenc` (auto-enabled in Colab).
- `FAST_RENDER=1` / `FAST_GATE=1` — enables fast encoding (`medium` on CPU / NVENC on GPU) and skips redundant `kill_rank`/`kverify` re-scans while keeping every `SYNC=2`, `pts`, `flash`, and `peakguard` lock active.
- `WORKERS=2..8` — overrides parallel render processes in `run.sh`.
- `RIFE_IO_WORKERS=4` — async JPEG writer threads in `prep.py` and `densify.py`.
- `TORCH_DEVICE=auto|cuda|cpu` — controls GPU usage for `lyrics_stem.py`, `lyrics_ctc_align.py`, `transcribe.py`, and `plugins/ai_vision.py`.
