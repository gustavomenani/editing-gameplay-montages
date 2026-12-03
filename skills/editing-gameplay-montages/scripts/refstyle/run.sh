#!/bin/bash
# Full render: parallel parts (default 3 on desktop, scales with WORKERS / Colab GPU), then sound, then mux -> high-quality master.
# usage: bash run.sh master.mp4          (run in the background; set WORKERS=4..8 on high-core CPUs, or ENCODE_MODE=nvenc on Colab/NVIDIA)
# Python: $PY, auto-detected across Windows (./venv311/Scripts/python), Linux (./venv311/bin/python), and Google Colab (python3).
# ffmpeg: $FF, default found by ff.py.
set -e
if [ -z "${PY:-}" ]; then
  if [ -x "./venv311/Scripts/python.exe" ]; then PY=./venv311/Scripts/python.exe
  elif [ -x "./venv311/Scripts/python" ]; then PY=./venv311/Scripts/python
  elif [ -x "./venv311/bin/python" ]; then PY=./venv311/bin/python
  elif command -v python3 >/dev/null 2>&1; then PY=$(command -v python3)
  else PY=./venv311/Scripts/python
  fi
fi
OUT=${1:?usage: bash run.sh master.mp4}
fail() { echo "run.sh: $*" >&2; exit 1; }
tail_log() { echo "---- last lines of $1:" >&2; tail -n 12 "$1" >&2; echo "----" >&2; }

[ -f timeline.py ] || fail "timeline.py not found in $(pwd): run this from the project folder (the one the scripts were copied into)"
"$PY" -c "pass" >/dev/null 2>&1 || fail "cannot run Python as PY=$PY. Create the venv first or set PY to your Python interpreter."
[ -d "$(dirname "$OUT")" ] || fail "the folder for $OUT does not exist: create it first"
if [ -n "${FF:-}" ] && [ ! -e "$FF" ]; then echo "run.sh: FF=$FF does not exist, looking for ffmpeg elsewhere" >&2; unset FF; fi
FF=$(FF=${FF:-} "$PY" ff.py | tr -d '\r') && [ -n "$FF" ] || fail "ffmpeg not found: install ffmpeg or set FF to its full path"
export FF
"$PY" preflight.py > /dev/null || fail "the project is not ready to render (the message above says what to fix)"
"$PY" check_store.py || fail "the store does not hold every frame the timeline needs (above): python ranges.py && python prep.py ranges.json, then python check_store.py"
TL_SHA=$("$PY" -c "import hashlib; print(hashlib.sha1(open('timeline.py', 'rb').read()).hexdigest())" | tr -d '\r')

N=$("$PY" -c "import preflight; print(preflight.timeline().N_FRAMES)" | tr -d '\r')
case "$N" in ''|*[!0-9]*) fail "could not read N_FRAMES from timeline.py (got '$N'): run  $PY preflight.py  to see what it reports";; esac
[ "$N" -gt 0 ] || fail "N_FRAMES = $N in timeline.py: the video has no frame"

# Dynamic parallel workers: default 3 (original desktop behaviour), or auto-scaled on Colab / multi-core machines
if [ -z "${WORKERS:-}" ]; then
  WORKERS=$("$PY" -c "
import os
try:
    import gpu_accel
    info = gpu_accel.detect()
    if info['cuda']:
        # CUDA GPU: 2 workers keep GPU saturated without VRAM contention (4 on >=24GB A100/L4)
        print(4 if info['vram_gb'] >= 22 else 2)
    else:
        c = info['cpu_count']
        print(min(6, max(3, c // 3)))
except Exception:
    print(3)
" | tr -d '\r')
fi
case "$WORKERS" in ''|*[!0-9]*) WORKERS=3;; esac
[ "$WORKERS" -lt 1 ] && WORKERS=1
[ "$WORKERS" -gt "$N" ] && WORKERS=1

export CVT=${CVT:-4}
rm -f part_*.mp4 video.mp4 "$OUT.tmp.mp4"
T0=$SECONDS
S=(); E=(); JOINS=(); PID=()
for ((i=0; i<WORKERS; i++)); do
  s=$(( i * N / WORKERS ))
  e=$(( (i + 1) * N / WORKERS ))
  S[$i]=$s; E[$i]=$e
  [ "$i" -gt 0 ] && JOINS+=("$s")
  "$PY" render.py "$s" "$e" "part_$i.mp4" > "part_$i.log" 2>&1 &
  PID[$i]=$!
done
left=$WORKERS
while [ $left -gt 0 ]; do
  for ((i=0; i<WORKERS; i++)); do
    p=${PID[$i]}
    if [ -n "$p" ] && ! kill -0 $p 2>/dev/null; then
      rc=0; wait $p || rc=$?
      PID[$i]=""; left=$((left-1))
      if [ $rc -ne 0 ]; then
        for ((q=0; q<WORKERS; q++)); do [ -n "${PID[$q]}" ] && kill ${PID[$q]} 2>/dev/null || true; done
        tail_log "part_$i.log"
        fail "render part $i (frames ${S[$i]}..${E[$i]}) failed with exit code $rc, the other parts were stopped. The log above says why"
      fi
    fi
  done
  sleep 1
done
T1=$SECONDS
for ((i=0; i<WORKERS; i++)); do [ -s "part_$i.mp4" ] || { tail_log "part_$i.log"; fail "part_$i.mp4 was not written"; }; done
# parts.txt gives every part its EXACT duration (frames / 60 s) so concat never drifts by rounding ms
"$PY" -c "
import sys
N, W = int(sys.argv[1]), int(sys.argv[2])
lines = []
for i in range(W):
    s, e = i * N // W, (i + 1) * N // W
    lines.append(\"file 'part_%d.mp4'\nduration %.9f\n\" % (i, (e - s) / 60.0))
open('parts.txt', 'w').write(''.join(lines))
" "$N" "$WORKERS" || fail "could not write parts.txt"
"$FF" -v error -y -f concat -safe 0 -i parts.txt -c copy video.mp4 || fail "joining the $WORKERS parts failed (ffmpeg's message is above)"
# the picture's time lattice: every video pts step exactly 1/60 s and N frames
"$PY" ff.py pts video.mp4 "$N" "${JOINS[@]}" || fail "the joined video.mp4 does not have exactly $N frames 1/60 s apart (above: the step and the join it sits on)."
"$PY" audio.py > audio.log 2>&1 || { tail_log audio.log; fail "audio.py failed: the log above says why"; }
AF=$("$PY" -c "import audio; print(audio.master_chain())" | tr -d '\r' | tail -n 1)
case "$AF" in volume=*latency=1*) ;; *) fail "could not read the sound chain from audio.py (audio.master_chain())";; esac
"$FF" -v error -y -i video.mp4 -i mix.wav -af "$AF" \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -aac_pns 0 -aac_tns 0 -aac_is 0 -metadata comment="timeline_sha1=$TL_SHA" -movflags +faststart -f mp4 "$OUT.tmp.mp4" \
  || { rm -f "$OUT.tmp.mp4"; fail "adding the sound failed (ffmpeg's message is above); video.mp4 and mix.wav are intact"; }
mv -f "$OUT.tmp.mp4" "$OUT"
"$PY" peakguard.py "$OUT" chain mix.wav || fail "the decoded sound of $OUT clips (above); the picture is fine"
FPS=$("$PY" -c "print('%.1f' % ($N / max(1, $((T1-T0)))))" | tr -d '\r')
echo "done $OUT: $N frames rendered in $((T1-T0)) s ($FPS frames/s across $WORKERS workers), sound and mux $((SECONDS-T1)) s"
