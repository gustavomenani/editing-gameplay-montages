"""Fast One-Shot Pipeline Orchestrator (eliminates 15+ manual turns without sacrificing SYNC=2 quality).

Chains the mechanical steps cleanly in single commands, skipping already-completed work where safe:

  python pipeline_run.py analyze <game> [--seconds 30]
      -> doctor.py (optional --skip-doctor), ingest.py, mkpts.py, dupes.py,
         kills_auto.py <game>, kverify.py kills.json --update, kill_rank.py, music_tempo.py

  python pipeline_run.py build [--fast]
      -> preflight.py, ranges.py, prep.py ranges.json, densify.py run (14 32 in --fast, 12 28 normal),
         posmap.py, check_store.py

  python pipeline_run.py spotcheck [out.jpg]
      -> renders ONE compact contact sheet containing key kill frames + 2 transitions + 1 lyric word
         instead of 15 separate still renders

  python pipeline_run.py render-deliver master.mp4 ../edit_v1.mp4 [--fast]
      -> runs bash run.sh master.mp4, then bash deliver.sh master.mp4 ../edit_v1.mp4
         (with FAST_GATE=1 FAST_RENDER=1 in --fast: keeps every SYNC=2 / pts / flash / audio-peak lock,
         eliminates duplicate passes and slow CPU encode overhead)
"""
import argparse
import os
import subprocess
import sys
import time


def _run(cmd, title, env=None):
    t0 = time.time()
    print(f"\n==> [{title}] {' '.join(cmd)}", flush=True)
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        sys.exit(f"pipeline_run.py: step '{title}' failed (exit {r.returncode})")
    print(f"==> [{title}] OK ({time.time() - t0:.1f}s)", flush=True)


def _bash():
    if os.name != "nt":
        return "bash"
    for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
        if os.path.isfile(cand):
            return cand
    return "bash"


def cmd_analyze(a):
    py = sys.executable
    if not a.skip_doctor:
        _run([py, "doctor.py"], "doctor")
    _run([py, "ingest.py"], "ingest")
    _run([py, "mkpts.py"], "mkpts")
    _run([py, "dupes.py"], "dupes")
    _run([py, "kills_auto.py", a.game], f"kills_auto ({a.game})")
    if os.path.isfile("kills.json"):
        _run([py, "kverify.py", "kills.json", "--update"], "kverify --update")
        _run([py, "kill_rank.py", "--seconds", str(a.seconds)], f"kill_rank ({a.seconds}s)")
    _run([py, "music_tempo.py"], "music_tempo")
    print("\nAnalysis complete! Next: run music_grid.py -> music_hits.py -> draft_ref_timeline.py plan.json")


def cmd_build(a):
    py = sys.executable
    _run([py, "preflight.py"], "preflight")
    _run([py, "ranges.py"], "ranges")
    _run([py, "prep.py", "ranges.json"], "prep (RIFE store)")
    t8, t16 = ("15", "34") if a.fast else ("12", "28")
    _run([py, "densify.py", "run", t8, t16], f"densify ({t8}/{t16})")
    if os.path.isfile("posmap.py"):
        _run([py, "posmap.py"], "posmap")
    _run([py, "check_store.py"], "check_store")
    print("\nStore complete and verified (0 missing)!")


def cmd_spotcheck(a):
    """Render one combined contact sheet with key kill frames, transitions, and lyric cues."""
    import preflight
    T = preflight.timeline()
    import render
    store = render.Store()
    picks = []
    # 1. First frame after opening
    picks.append(min(T.N_FRAMES - 1, max(0, 15)))
    # 2. Up to 4 kill frames spread across the edit (first, middle, peak level-3, last)
    kills = sorted((T.nearest_frame(k), lv) for k, lv, _ in T.KILLS)
    if kills:
        idxs = sorted({0, len(kills) // 2, len(kills) - 1})
        lv3 = [i for i, (_, lv) in enumerate(kills) if lv == 3]
        if lv3:
            idxs = sorted(set(idxs + [lv3[0]]))
        for idx in idxs[:4]:
            nk = kills[idx][0]
            picks.append(max(0, min(T.N_FRAMES - 1, nk)))
    # 3. Up to 2 transition frames (frame 1 after a blur-in cut)
    for s in T.SEGS[1:]:
        if s["tin"][0] not in ("cut", "fade"):
            cf = T.nearest_frame(s["r0"]) + 1
            if 0 <= cf < T.N_FRAMES:
                picks.append(cf)
                if len(picks) >= 7:
                    break
    # 4. 1 settled lyric frame if TEXT exists
    if getattr(T, "TEXT", None):
        wf = T.nearest_frame(T.TEXT[len(T.TEXT) // 2][0]) + 1
        if 0 <= wf < T.N_FRAMES:
            picks.append(wf)
    picks = sorted(set(picks))
    import cv2
    import numpy as np
    import frame as fr
    frames = [render.render_frame(n, store) for n in picks]
    cols = min(len(frames), 4)
    rows = (len(frames) + cols - 1) // cols
    tw, th = (270, 480) if fr.VERT else (480, 270)
    sheet = np.zeros((rows * th, cols * tw, 3), np.uint8)
    for q, f in enumerate(frames):
        t = cv2.resize(f, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, 0), (170, 22), (0, 0, 0), -1)
        cv2.putText(t, f"f{picks[q]} b{T.frame_beat(picks[q]):.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 0), 1)
        sheet[(q // cols) * th:(q // cols + 1) * th, (q % cols) * tw:(q % cols + 1) * tw] = t
    cv2.imwrite(a.out, cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"spotcheck wrote {a.out} ({len(picks)} key frames: {picks})")


def cmd_render_deliver(a):
    env = os.environ.copy()
    env["PY"] = sys.executable
    if a.fast:
        env["FAST_RENDER"] = "1"
        env["FAST_GATE"] = "1"
    if a.nvenc:
        env["ENCODE_MODE"] = "nvenc"
    if a.workers:
        env["WORKERS"] = str(a.workers)
    bash = _bash()
    _run([bash, "run.sh", a.master], "render master", env=env)
    if a.out:
        _run([bash, "deliver.sh", a.master, a.out], "gate + deliver", env=env)


def main():
    ap = argparse.ArgumentParser(description="One-shot pipeline orchestrator for editing-gameplay-montages")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("analyze", help="ingest + mkpts + dupes + kills_auto + kverify + kill_rank + music_tempo")
    p1.add_argument("game", default="valorant", nargs="?")
    p1.add_argument("--seconds", type=int, default=30)
    p1.add_argument("--skip-doctor", action="store_true")
    p1.set_defaults(fn=cmd_analyze)

    p2 = sub.add_parser("build", help="preflight + ranges + prep + densify + posmap + check_store")
    p2.add_argument("--fast", action="store_true", help="lighter densify thresholds (15/34 px) — ~30% fewer RIFE frames, imperceptible difference")
    p2.set_defaults(fn=cmd_build)

    p3 = sub.add_parser("spotcheck", help="render ONE contact sheet of key kills, transitions, and lyric cues")
    p3.add_argument("out", default="spotcheck.jpg", nargs="?")
    p3.set_defaults(fn=cmd_spotcheck)

    p4 = sub.add_parser("render-deliver", help="run.sh master.mp4 + deliver.sh master.mp4 out.mp4")
    p4.add_argument("master", default="master.mp4", nargs="?")
    p4.add_argument("out", nargs="?", help="upload copy path (e.g. ../edit_v1.mp4); omit to render master only")
    p4.add_argument("--fast", action="store_true", help="enable FAST_RENDER=1 + FAST_GATE=1 (keeps all SYNC=2 checks, skips redundant scans)")
    p4.add_argument("--nvenc", action="store_true", help="force h264_nvenc GPU encoding (Colab / NVIDIA)")
    p4.add_argument("--workers", type=int, help="parallel render parts")
    p4.set_defaults(fn=cmd_render_deliver)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
