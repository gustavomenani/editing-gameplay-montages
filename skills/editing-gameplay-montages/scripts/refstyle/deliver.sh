#!/bin/bash
# Upload copy made from the master: same picture at a bit rate that suits TikTok / Reels / Shorts
# (up to 22 Mbps: 124 MB for 46 s of 1920x1080), sound encoded once, straight from mix.wav.
# usage: bash deliver.sh master.mp4 out.mp4          (needs mix.wav from run.sh in the current folder)
#        ACCEPT=code[,code] bash deliver.sh ...      waives the gate's ERRORs of those codes only (written to LEIAME.md); python gate.py --codes lists them
# Always encode the upload copy from the master, never from an earlier upload copy.
# After the encode: peakguard.py (decoded peak) and then gate.py --sync-only on the upload copy (sound vs the song 0 ms, 1/60 s pts lattice, cuts,
# shot flashes): when either reports an ERROR the copy is renamed *.rejected.mp4 and this script fails, so nothing unverified is ever left under
# the name that gets uploaded.
# The copy is written under a temporary name and renamed when ffmpeg succeeds, so a failed or interrupted encode leaves no
# half file that "refusing to overwrite" would then protect.
set -e
if [ -z "${PY:-}" ]; then
  if [ -x "./venv311/Scripts/python.exe" ]; then PY=./venv311/Scripts/python.exe
  elif [ -x "./venv311/Scripts/python" ]; then PY=./venv311/Scripts/python
  elif [ -x "./venv311/bin/python" ]; then PY=./venv311/bin/python
  elif command -v python3 >/dev/null 2>&1; then PY=$(command -v python3)
  else PY=./venv311/Scripts/python
  fi
fi
IN=${1:?usage: bash deliver.sh master.mp4 out.mp4}
OUT=${2:?usage: bash deliver.sh master.mp4 out.mp4}
fail() { echo "deliver.sh: $*" >&2; exit 1; }
[ -e "$OUT" ] && fail "refusing to overwrite $OUT: deliver each version under a new name (e.g. ${OUT%.mp4}_v2.mp4)"
[ -f "$IN" ] || fail "the master $IN does not exist in $(pwd). Render it first: bash run.sh $IN  (it takes minutes: about 3 frames per second)"
[ -f mix.wav ] || fail "mix.wav is not in $(pwd): it is written by run.sh (audio.py) next to the master; run this from the project folder, or run  $PY audio.py  to make it"
[ -d "$(dirname "$OUT")" ] || fail "the folder for $OUT does not exist: create it first"
"$PY" -c "pass" >/dev/null 2>&1 || fail "cannot run Python as PY=$PY: set PY to the project's venv, e.g. PY=\"\$PWD/venv311/Scripts/python.exe\" (pipeline.md Setup)"
if [ -n "${FF:-}" ] && [ ! -e "$FF" ]; then echo "deliver.sh: FF=$FF does not exist, looking for ffmpeg elsewhere" >&2; unset FF; fi
FF=$(FF=${FF:-} "$PY" ff.py | tr -d '\r') && [ -n "$FF" ] || fail "ffmpeg not found: install it (winget install Gyan.FFmpeg) or set FF to its full path"
# the delivery gate (gate.py): nothing is encoded while an ERROR is left; warnings print and pass. ACCEPT=code[,code] waives named codes only.
# FAST_GATE=1 runs gate.py --fast (all sync/pts/flash/audio checks; skips redundant kill_rank re-scan when already verified).
export FF
GATE_FLAGS=""
[ "${FAST_GATE:-0}" = "1" ] && GATE_FLAGS="--fast"
"$PY" gate.py $GATE_FLAGS "$IN" || fail "the delivery gate refused $IN (the errors are above, each with its fix). Fix them and render again; a problem the user accepts is waived per code: ACCEPT=<code> bash deliver.sh $IN $OUT (it is written to LEIAME.md)"
# A master older than timeline.py is refused BEFORE the encode: the copy is audited against the current timeline, so it would be rejected
# after the whole encode. gate.py keeps master-older a WARN (an mtime alone does not prove the picture changed); here the copy is measured
# anyway, so it is the refusal it becomes. Same 2 s tolerance as gate.py's check_file().
if ! "$PY" -c "import os, sys; sys.exit(0 if os.path.getmtime('timeline.py') <= os.path.getmtime(sys.argv[1]) + 2 else 1)" "$IN"; then
  fail "the master $IN is older than timeline.py (edited after it was rendered): the upload copy would be audited against the new timeline and rejected after the encode. Render the master again (bash run.sh $IN), then deliver"
fi
TMP="${OUT%.mp4}.tmp.mp4"                     # only a trailing .mp4: "${OUT%.*}" cuts at the last dot anywhere ("dir.v2/out" -> "dir.tmp.mp4", another folder)
REJ="${TMP%.tmp.mp4}.rejected.mp4"            # next to the copy, never next to a dot in a folder name
# the same sound chain as run.sh: audio.master_chain() (make-up gain 1.18 / HEADROOM, optional band limit, limiter with latency=1 so the
# look-ahead does not delay the sound by 143 samples, optional trim)
AF=$("$PY" -c "import audio; print(audio.master_chain())" | tr -d '\r' | tail -n 1)
case "$AF" in volume=*latency=1*) ;; *) fail "could not read the sound chain from audio.py (audio.master_chain()): run  $PY -c 'import audio; print(audio.master_chain())'  to see why";; esac
# Output resolution: defaults to 4K 60fps (3840x2160 horizontal / 2160x3840 vertical) at maximum bitrate
# so YouTube / TikTok unlock the high-bitrate VP9/AV1 4K60 tier without macroblocks. Set OUTPUT_RES="1080p" in timeline.py to stay 1080p.
read -r OUT_W OUT_H IS_4K < <("$PY" -c "
import frame
is_4k = 1 if (frame.OUT_W > frame.W or frame.OUT_H > frame.H) else 0
print(frame.OUT_W, frame.OUT_H, is_4k)
" | tr -d '\r')
if [ "$IS_4K" = "1" ]; then
  VF="scale=${OUT_W}:${OUT_H}:flags=lanczos+accurate_rnd+full_chroma_int,unsharp=5:5:0.35:5:5:0.0,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
  echo "deliver.sh: encoding 4K 60fps max-bitrate (${OUT_W}x${OUT_H}) -> $OUT"
else
  VF="setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
fi
V_ARGS=()
while IFS= read -r line; do [ -n "$line" ] && V_ARGS+=("$line"); done < <("$PY" -c "
import os, sys
is_4k = sys.argv[1] == '1'
try:
    import gpu_accel, ff
    args = gpu_accel.video_encoder_args(ff.FF, quality='deliver', is_4k=is_4k)
    print('\n'.join(args))
except Exception:
    preset = 'medium' if os.environ.get('FAST_RENDER') == '1' else 'slow'
    maxr, bufs = ('100M', '200M') if is_4k else ('35M', '70M')
    print('\n'.join(['-c:v','libx264','-preset',preset,'-profile:v','high','-crf','12','-maxrate',maxr,'-bufsize',bufs,'-g','60','-x264-params','aq-mode=3:aq-strength=0.95','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv']))
" "$IS_4K" | tr -d '\r')
"$FF" -v error -y -i "$IN" -i mix.wav -af "$AF" \
  -map 0:v -map 1:a -vf "$VF" \
  "${V_ARGS[@]}" \
  -c:a aac -b:a 320k -aac_pns 0 -aac_tns 0 -aac_is 0 -movflags +faststart -f mp4 "$TMP" \
  || { rm -f "$TMP"; fail "ffmpeg failed (its message is above); nothing was written under $OUT. Common causes: $IN is not a finished video (an interrupted render), or the disk is full"; }
mv "$TMP" "$OUT"
"$PY" peakguard.py "$OUT" chain mix.wav || { mv -f "$OUT" "$REJ"; fail "the decoded sound of $OUT clips (above); the picture is fine. The copy was renamed $REJ, never left under the name that gets uploaded"; }
# the file that leaves is the UPLOAD COPY, whose picture was re-encoded and whose sound was made again from mix.wav: the sync audit runs on
# it too (audio vs the song, pts lattice, frame count, cuts, shot flashes), not only on the master. On an ERROR the copy is renamed
# *.rejected.mp4 (never left under the name that gets uploaded; kept to look at).
"$PY" gate.py --sync-only "$OUT" || { mv -f "$OUT" "$REJ"; fail "the sync audit of the upload copy failed (the errors are above); the copy was renamed $REJ and the master $IN is untouched"; }
echo "done $OUT"
