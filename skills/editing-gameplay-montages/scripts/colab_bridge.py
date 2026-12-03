"""Hybrid PC <-> Google Colab GPU Bridge for editing-gameplay-montages.

Allows Claude Code on a local PC (even without a GPU or Python/ffmpeg) to design `timeline.py`
and offload heavy GPU compute (ingest, RIFE CUDA FP16, Demucs/Whisper lyrics, GPU VFX render + NVENC)
to a Google Colab T4 / L4 / A100 runtime via Google Drive or a portable .zip bundle.

IMPORTANT: Inside Colab, all heavy store/ I/O runs on Colab's fast local SSD (/content/work/<job>)
instead of slow Google Drive FUSE, and only the final outputs (master.mp4, upload copy, contact sheets,
kills.json, hits.json, reports) are synced back to Drive!

Commands:
  Local PC -> package a job:
    python colab_bridge.py pack --stage full --out "G:/My Drive/EDIT_COLAB/job1" --game valorant --fast --nvenc --include-clips

  Google Colab -> execute one job or watch a Drive folder:
    python colab_bridge.py run-job /content/drive/MyDrive/EDIT_COLAB/job1
    python colab_bridge.py watch /content/drive/MyDrive/EDIT_COLAB

  Local PC -> pull finished results back into the current project folder:
    python colab_bridge.py pull "G:/My Drive/EDIT_COLAB/job1"
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile

PROJECT_FILES = (
    "timeline.py", "plan.json", "kills.json", "hits.json", "dupes.json",
    "lyrics.txt", "lyric_cues.json", "ranges.json", "posmap.json", "LEIAME.md",
)
PROJECT_DIRS = ("luts", "sfx", "fonts", "plugins", "games")
RESULT_FILES = (
    "master.mp4", "spotcheck.jpg", "audio_report.json", "kills.json",
    "hits.json", "dupes.json", "lyric_cues.json", "colab_result.json",
)


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy_if_newer(src, dst):
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    if os.path.isfile(dst) and os.path.getsize(src) == os.path.getsize(dst):
        if os.path.getmtime(src) <= os.path.getmtime(dst) + 2:
            return False
    shutil.copy2(src, dst)
    return True


def cmd_pack(a):
    """Package project config, scripts, plugins, and optionally media clips for Colab GPU."""
    is_zip = a.out.lower().endswith(".zip")
    stage_dir = a.out[:-4] + "_staging" if is_zip else a.out
    os.makedirs(stage_dir, exist_ok=True)
    os.makedirs(os.path.join(stage_dir, "project"), exist_ok=True)

    # 1. Rewrite clips.json with portable media/<basename> paths when --include-clips is set
    media_dir = os.path.join(stage_dir, "media")
    copied_media = []
    if os.path.isfile("clips.json"):
        clips = json.load(open("clips.json", encoding="utf-8-sig"))
        portable = {}
        for k, v in clips.items():
            if a.include_clips and os.path.isfile(v):
                bn = f"{k}{os.path.splitext(v)[1]}"
                dst = os.path.join(media_dir, bn)
                if _copy_if_newer(v, dst):
                    copied_media.append(bn)
                portable[k] = f"../media/{bn}"
            else:
                portable[k] = v
        json.dump(portable, open(os.path.join(stage_dir, "project", "clips.json"), "w", encoding="utf-8"), indent=2)

    # 2. Copy timeline + metadata + scripts + optional custom assets (luts/, sfx/, fonts/, plugins/)
    for fname in PROJECT_FILES:
        if os.path.isfile(fname):
            _copy_if_newer(fname, os.path.join(stage_dir, "project", fname))
    for pyf in glob.glob("*.py") + glob.glob("*.sh") + glob.glob("*.txt"):
        _copy_if_newer(pyf, os.path.join(stage_dir, "project", pyf))
    for dname in PROJECT_DIRS:
        if os.path.isdir(dname):
            dst_d = os.path.join(stage_dir, "project", dname)
            shutil.copytree(dname, dst_d, dirs_exist_ok=True)

    manifest = {
        "version": 2,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stage": a.stage,
        "game": a.game,
        "seconds": a.seconds,
        "fast": bool(a.fast),
        "nvenc": bool(a.nvenc),
        "out_name": a.deliver_name,
        "timeline_sha1": _sha1("timeline.py") if os.path.isfile("timeline.py") else None,
        "status": "pending",
    }
    json.dump(manifest, open(os.path.join(stage_dir, "colab_job.json"), "w", encoding="utf-8"), indent=2)

    if is_zip:
        with zipfile.ZipFile(a.out, "w", compression=zipfile.ZIP_STORED) as zf:
            for root, _, files in os.walk(stage_dir):
                for fn in files:
                    fp = os.path.join(root, fn)
                    zf.write(fp, os.path.relpath(fp, stage_dir))
        shutil.rmtree(stage_dir, ignore_errors=True)
        print(f"packed Colab job zip -> {a.out} (stage={a.stage}, media={len(copied_media)})")
    else:
        print(f"packed Colab job folder -> {stage_dir} (stage={a.stage}, media={len(copied_media)} new files copied)")


def cmd_run_job(a):
    """Execute a packed Colab job on local fast SSD (/content/work) and sync outputs back."""
    src_path = os.path.abspath(a.job)
    is_zip = src_path.lower().endswith(".zip")
    job_name = os.path.splitext(os.path.basename(src_path))[0]
    work_root = os.path.join(a.work_dir, job_name)
    os.makedirs(work_root, exist_ok=True)

    if is_zip:
        with zipfile.ZipFile(src_path, "r") as zf:
            zf.extractall(work_root)
        out_root = os.path.join(os.path.dirname(src_path), job_name + "_output")
    else:
        # Copy project + media to fast local SSD (never run RIFE store on Drive FUSE!)
        shutil.copytree(os.path.join(src_path, "project"), os.path.join(work_root, "project"), dirs_exist_ok=True)
        if os.path.isdir(os.path.join(src_path, "media")):
            os.makedirs(os.path.join(work_root, "media"), exist_ok=True)
            for fn in os.listdir(os.path.join(src_path, "media")):
                _copy_if_newer(os.path.join(src_path, "media", fn), os.path.join(work_root, "media", fn))
        shutil.copy2(os.path.join(src_path, "colab_job.json"), os.path.join(work_root, "colab_job.json"))
        out_root = os.path.join(src_path, "output")

    manifest_path = os.path.join(work_root, "colab_job.json")
    job = json.load(open(manifest_path, encoding="utf-8"))
    proj = os.path.join(work_root, "project")
    os.makedirs(out_root, exist_ok=True)

    env = os.environ.copy()
    env["PY"] = sys.executable
    env["RIFE_BACKEND"] = env.get("RIFE_BACKEND", "auto")
    if job.get("fast"):
        env["FAST_RENDER"] = "1"
        env["FAST_GATE"] = "1"
    if job.get("nvenc"):
        env["ENCODE_MODE"] = "nvenc"

    py = sys.executable
    stage = job.get("stage", "full")
    t0 = time.time()
    ok = True
    err_msg = None

    def run_step(cmd):
        print(f"\n[colab_bridge] $ {' '.join(cmd)}", flush=True)
        r = subprocess.run(cmd, cwd=proj, env=env)
        if r.returncode != 0:
            raise RuntimeError(f"command failed ({r.returncode}): {' '.join(cmd)}")

    try:
        if stage in ("analyze", "full"):
            run_step([py, "pipeline_run.py", "analyze", job.get("game", "valorant"),
                      "--seconds", str(job.get("seconds", 30)), "--skip-doctor"])
        if stage in ("lyrics", "full") and os.path.isfile(os.path.join(proj, "lyrics.txt")):
            run_step([py, "lyrics_sync.py", "lyrics.txt"])
        if stage in ("build", "render", "full"):
            if not os.path.isdir(os.path.join(proj, "src")) and os.path.isfile(os.path.join(proj, "clips.json")):
                run_step([py, "ingest.py"])
                run_step([py, "mkpts.py"])
            bcmd = [py, "pipeline_run.py", "build"]
            if job.get("fast"):
                bcmd.append("--fast")
            run_step(bcmd)
            run_step([py, "pipeline_run.py", "spotcheck", "spotcheck.jpg"])
        if stage in ("render", "full"):
            rcmd = [py, "pipeline_run.py", "render-deliver", "master.mp4"]
            if job.get("out_name"):
                rcmd.append(job["out_name"])
            if job.get("fast"):
                rcmd.append("--fast")
            if job.get("nvenc"):
                rcmd.append("--nvenc")
            run_step(rcmd)
    except Exception as e:
        ok = False
        err_msg = str(e)
        print(f"[colab_bridge] ERROR: {err_msg}", file=sys.stderr, flush=True)

    # Copy outputs back to Drive/output folder
    exported = []
    for fn in RESULT_FILES:
        fp = os.path.join(proj, fn)
        if os.path.isfile(fp):
            shutil.copy2(fp, os.path.join(out_root, fn))
            exported.append(fn)
    if job.get("out_name"):
        dp = os.path.join(proj, job["out_name"])
        if os.path.isfile(dp):
            bn = os.path.basename(dp)
            shutil.copy2(dp, os.path.join(out_root, bn))
            exported.append(bn)
    for sheet in glob.glob(os.path.join(proj, "sync_*.jpg")) + glob.glob(os.path.join(proj, "kill_rank_*.jpg")):
        bn = os.path.basename(sheet)
        shutil.copy2(sheet, os.path.join(out_root, bn))
        exported.append(bn)

    result = {
        "ok": ok,
        "stage": stage,
        "elapsed_s": round(time.time() - t0, 1),
        "error": err_msg,
        "exported": exported,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    json.dump(result, open(os.path.join(out_root, "colab_result.json"), "w", encoding="utf-8"), indent=2)
    if not is_zip:
        job["status"] = "done" if ok else "failed"
        json.dump(job, open(os.path.join(src_path, "colab_job.json"), "w", encoding="utf-8"), indent=2)
    print(f"[colab_bridge] finished ({'OK' if ok else 'FAILED'}) in {result['elapsed_s']}s -> {out_root}")
    if not ok:
        sys.exit(1)


def cmd_watch(a):
    """Daemon loop inside Google Colab: watches a Drive folder for pending jobs and executes them."""
    root = os.path.abspath(a.dir)
    os.makedirs(root, exist_ok=True)
    print(f"[colab_bridge] watching {root} every {a.interval}s for pending Colab jobs (Ctrl+C to stop)...", flush=True)
    try:
        while True:
            for entry in sorted(os.listdir(root)):
                jdir = os.path.join(root, entry)
                mfile = os.path.join(jdir, "colab_job.json")
                if os.path.isdir(jdir) and os.path.isfile(mfile):
                    try:
                        j = json.load(open(mfile, encoding="utf-8"))
                    except Exception:
                        continue
                    if j.get("status") == "pending":
                        print(f"\n[colab_bridge] picked up job: {entry} (stage={j.get('stage')})", flush=True)
                        j["status"] = "running"
                        json.dump(j, open(mfile, "w", encoding="utf-8"), indent=2)
                        ns = argparse.Namespace(job=jdir, work_dir=a.work_dir)
                        try:
                            cmd_run_job(ns)
                        except SystemExit:
                            pass
            time.sleep(a.interval)
    except KeyboardInterrupt:
        print("\n[colab_bridge] watcher stopped.")


def cmd_pull(a):
    """Pull Colab outputs back into the current local project folder."""
    src = os.path.abspath(a.job)
    out_dir = os.path.join(src, "output") if os.path.isdir(os.path.join(src, "output")) else src
    res_file = os.path.join(out_dir, "colab_result.json")
    if not os.path.isfile(res_file):
        sys.exit(f"colab_bridge.py: no colab_result.json found in {out_dir} (is the Colab job still running?)")
    res = json.load(open(res_file, encoding="utf-8"))
    pulled = []
    for fn in os.listdir(out_dir):
        fp = os.path.join(out_dir, fn)
        if os.path.isfile(fp):
            shutil.copy2(fp, os.path.join(a.dest, fn))
            pulled.append(fn)
    print(f"pulled {len(pulled)} files from {out_dir} -> {os.path.abspath(a.dest)} (Colab ok={res.get('ok')}, {res.get('elapsed_s')}s)")


def main():
    ap = argparse.ArgumentParser(description="Hybrid PC <-> Google Colab GPU bridge")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("pack", help="package local project for Colab GPU execution")
    p1.add_argument("--stage", default="full", choices=("analyze", "lyrics", "build", "render", "full"))
    p1.add_argument("--out", required=True, help="Drive job folder path or .zip file path")
    p1.add_argument("--game", default="valorant")
    p1.add_argument("--seconds", type=int, default=30)
    p1.add_argument("--deliver-name", default="edit_colab_v1.mp4", help="output upload filename")
    p1.add_argument("--fast", action="store_true")
    p1.add_argument("--nvenc", action="store_true")
    p1.add_argument("--include-clips", action="store_true", help="copy source media clips into the job folder")
    p1.set_defaults(fn=cmd_pack)

    p2 = sub.add_parser("run-job", help="execute a packed job on Colab GPU")
    p2.add_argument("job", help="job folder or .zip path")
    p2.add_argument("--work-dir", default="/content/work", help="fast local SSD scratch directory")
    p2.set_defaults(fn=cmd_run_job)

    p3 = sub.add_parser("watch", help="watch a Drive folder inside Colab and auto-run pending jobs")
    p3.add_argument("dir", help="Drive jobs directory (e.g. /content/drive/MyDrive/EDIT_COLAB)")
    p3.add_argument("--work-dir", default="/content/work")
    p3.add_argument("--interval", type=int, default=5)
    p3.set_defaults(fn=cmd_watch)

    p4 = sub.add_parser("pull", help="pull finished Colab outputs back to local project folder")
    p4.add_argument("job", help="job folder or output folder")
    p4.add_argument("--dest", default=".")
    p4.set_defaults(fn=cmd_pull)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
