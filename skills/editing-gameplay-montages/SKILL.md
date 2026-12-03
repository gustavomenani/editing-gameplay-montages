---
name: editing-gameplay-montages
description: Edit gameplay clips (Valorant, CS2 or any shooter) into a music-synced highlight montage, frag movie, velocity edit or TikTok/Reels/Shorts "edit" with beat sync, slow motion, speed ramps, kill zooms, transitions, lyric words and a cover image; also copy the editing of a reference video ("com a mesma edição desse vídeo"), or fix a rendered edit that stutters ("travado", "quedas de fps"), has choppy slow motion or kills off the beat. Portuguese - "edita um vídeo", "faz um montage", "highlight", "edit pro TikTok", "faz uma capa". Not for plain trimming, joining or converting clips (use ffmpeg).
---

# Editing gameplay montages

A music-synced gameplay edit rendered by a custom Python pipeline. ffmpeg only decodes and encodes; time remapping, motion blur,
camera moves, transitions, text, colour and sound are computed in Python from one file, `timeline.py`, written in beats of the music.

**Core principle: you cannot watch or hear the video, so nothing is done by feel.** Frames are addressed by index, beats are measured
on the waveform, each kill is pinned to its muzzle-flash frame, and every render is judged by numbers and by images you read. Every
shortcut around this produced a version the user sent back (pitfalls.md).

The bundled scripts are measured, not assumed (on synthetic projects with sample-exact truth: every picture event on its exact frame,
every gunshot within 0.2 ms, the delivered sound within 0.1 ms of the song; verification.md). Copy them into the project and edit
`timeline.py`; do not rewrite the pipeline from memory.

## The rules that are never broken

1. **Every event on a MEASURED hit.** A kill, a cut, a bump, a boom, a riser end and a word sit on the attack of a drum hit
   (`beat_hits.py` is the one attack definition; `music_hits.py` writes `hits.json`) or a sung onset, converted with
   `hit(t) = (t - BEAT0) / PER - M0` to 9 decimals. A grid line only where the music has no hit. Never the grid time of a hit.
2. **One exact output frame per picture event:** `vis(beat, lead)` = the frame nearest the moment, then `lead` whole frames earlier.
   Cuts use `CUT_LEAD`, shots, accents, flash-ins and words `HIT_LEAD`; default 1 frame, with a reference its measured lead. The
   muzzle flash is whole on that frame and absent on the one before. No `ceil`, no tolerance.
3. **The enemy is SEEN before he dies:** a take's cut is SHOWN 12 to 16 whole frames (`lead_frames`, default 14) before its first shot,
   at real time up to it. Never a kill 4 frames after a cut ("tem kill que nem aparece").
4. **The enemy visibly DIES inside the take:** the take runs until the body is down (`upto`, measured per kill with `deathstrip.py`),
   slow motion only after that frame; the next cut never comes earlier.
5. **No take without a kill**, and no enemy of a few pixels; the kill feed row confirms each kill.
6. **No standing zoom:** never a crop or zoom that enlarges the gameplay for a whole shot. Only short accents that ease in and out,
   capped (`kill_zoom` ≤ 1.5).
7. **Nothing plays faster than real time** unless the user asks for velocity: `MAX_SPEED = 1.0`, which `draft_ref_timeline.py`
   writes and `preflight.py` enforces. In the house style (only on request) state the choice explicitly: `MAX_SPEED = None` (its
   blur-in squeezes to 1.6x) or `1.0` and a calmer blur-in; a timeline that omits it is refused at delivery (`no-ceiling`).
8. **Words:** centred in the exact middle, caps 21 / 19 % of the frame height (226 / 202 px at 1080p; vertical 0.60 of that), widest
   word 70 % of the width, translucent, and a word steps back from the shot until the body is down (`textfx` `duck_death`).
9. **Every kill is the player's**, visible at the aim, and its K is the shot that killed, re-measured on the pictures (`kverify.py`).
   The same play never twice (a DVR and its trim are the same footage); the best kills first (`kill_rank.py --check` clean).
10. **The ending only darkens** (no zoom on the ace); no label, subtitle or watermark.
11. **Always prioritize musical synchronization (`SYNC = 2`) and 4K 60 fps maximum-bitrate delivery (`OUTPUT_RES = "4k"` by default):**
    internal compositing runs cleanly in linear light and `deliver.sh` delivers **3840x2160 (horizontal) or 2160x3840 (vertical) at 60 fps and up to 100 Mbps (`crf 12` / NVENC `p7 cq 12`, Lanczos + micro-sharpening, 320k AAC)** so YouTube/TikTok unlock VP9/AV1 4K60 without compression artifacts. (Set `OUTPUT_RES = "1080p"` only if the user explicitly asks for 1080p.) The whole game screen shows in both frames: vertical puts the 16:9 picture in a window over a blurred backdrop of the same footage.
12. **Never waive a sync code and never work around the gate** (`av-offset`, `av-drift`, `frame-count`, `cut-frame`, `pts-gap`,
    `timeline-old`, `check-failed`). Fix the cause and render again.

Everything the user actually said, with their words, is in **user-rules.md**; that page outranks a reference video and the defaults.

## Request → path

| The user asks | Style | Read |
|---|---|---|
| anything, with or without a reference video | the DEFAULT (reference style with the model edit's patterns) | model-edit.md, reference-style.md, `scripts/` + `scripts/refstyle/` |
| "estilo house", "estilo janela", "transições que mexem os dois clipes" | the house style, on that request only | edit-design.md, `scripts/` only |
| "mais ou menos intenso", cor, vinheta, grão, tremor, zoom, flash, barras | one `LOOK` value in `timeline.py` | the table below; `$PY look.py` |
| "com a MESMA edição desse vídeo" + a file in the folder | default; `ref_analyze.py` measures it and the `adopt` block drives every trait | reference-style.md "Reading the reference" |
| only a link or a description of an edit ("igual aquele do TikTok") | default with the model edit's patterns; ask for the file once, never promise a copy | reference-style.md |
| letra na tela | default + lyric words (a separate venv and a lossless song) | reference-style.md "Lyric words" |
| capa | default + cover image | reference-style.md "Cover image" |
| another game (Fortnite, Apex, ...) | default; a kill profile is needed and guessed kills must be checked | step 3 below and `games/` |
| "cs2 hvh", "hvh", "skeet", "gamesense", "neverlose", "fatality", "astral", "sons de arma do cs" | default + CS2 HvH mode (`cs2_hvh` profile, `cs_sounds.py`, `FX_PRESET = "cs2_hvh_skeet" / "cs2_hvh_neverlose" / "cs2_hvh_dark"`, velocity allowed, 4K60 max bitrate) | cs2-hvh.md, plugins.md |
| "travado", "kill fora do beat", "muito escuro", "tira essa kill" (after a version) | what feedback.md says for that symptom | feedback.md |
| plain trimming, joining or converting | not this skill (ffmpeg directly) | — |

**Defaults when the user leaves it open:** the reference style, vertical, about 30 s, the model edit's patterns and `LOOK = "modelo"`,
cuts with the kill rhythm (`CUTS_ON = "kills"`, a cut 14 frames before each kill), no words unless the lyrics were pasted or asked for,
no cover, the section and plays you judge best. With a reference video in the folder it ALWAYS drives the edit. Write the answers and
the defaults taken into the project's `LEIAME.md`.

## Per-style defaults (the two styles never mix in one project)

| | DEFAULT (reference style) | HOUSE (only on request) |
|---|---|---|
| Frame | vertical `1080x1920`, whole game in a window | vertical `1080x1920`, window shows two thirds of the game width |
| Cuts | `CUTS_ON = "kills"` (the model edit) | `CUTS_ON = "bass"` (the house example's rhythm) |
| Look | `LOOK = "modelo"` | no `LOOK` (`"padrao"`: the house look) |
| Speed | `MAX_SPEED = 1.0` written by the drafter | `MAX_SPEED = None` stated explicitly |
| Words / cover | on request | not built (the house style has no text renderer) |
| Drafter | `draft_ref_timeline.py` | `draft_timeline.py` |

The house style used to be the default; the user found it weaker than the reference style and it crops the game, so it stays available
on request only. Say so when it is asked for, and if that user wants words or a cover, build the default style instead and tell them why.

## The briefing (first reply)

**Language comes first:** write the whole first message in the language of the user's message, and translate every line of the
template (headings, questions, tips) - leave no Portuguese word in an English or Spanish reply.

**Skip the briefing** and say in two or three lines which defaults you take, then start, when either holds: they told you not to ask
("não me pergunte nada", "só faz", "decide você", "don't ask me anything"); or their message already settles the build options AND how
the edit should look (format, length, look or reference video, where transitions land, lyrics, cover, song and section). Plays,
intensity and the game are not reasons to ask once those are set.

Otherwise the first message is the briefing, in the user's language and tone; you may list the folder (read only) first to see the
clips, song and reference, and leave out every item the message or the folder already answers. The template, the per-item questions
and the "never promise" list are in **briefing.md**. Then wait for the answer; after it, decide everything else alone and ask nothing
in the middle of the work.

## Edit options (what the user says → what to set)

Every look option lives in one `LOOK` value in `timeline.py`, read by both renderers through `scripts/look.py` (`$PY look.py` prints
the table with ranges): `LOOK = "intensa"`, `LOOK = {"vignette": 1.6, "shake": 0}`, or `LOOK = {"preset": "intensa", "grade": "cool"}`.
Numbers multiply the worked example's look: 1 = as there, 0 = off, 2 = strong. A value that would break a user rule is clamped and the
clamp is printed; `preflight.py` names a misspelled key ("vinheta" → did you mean "vignette"?). The full mapping, with the ranges to
use for every phrasing a user may try, is in **look-options.md**.

| The user says | Set |
|---|---|
| "suave", "leve", "clean" / "intenso", "agressivo" / "no máximo", "pesado" | `LOOK` preset `"suave"` / `"intensa"` / `"maxima"` |
| "cinematográfico", "cyberpunk", "pro fps / valorant pro" | `LOOK` preset `"cinema"` / `"cyber"` / `"pro_fps"` + `FX_PRESET` (`"cinema_35mm"`, `"cyberpunk_glitch"`, `"valorant_montage"`, `"overdrive"`, `"esports_clean"`) |
| "vinheta" / "granulado" / "glow" / "RGB split" / "flash" | `vignette` / `grain` / `bloom` / `fringe` / `flash` |
| "halation 35mm" / "lens flare" / "prisma" / "shockwave" / "edge glow / neon" / "glitch" / "ghost trail" / "flicker" / "clarity" | `PLUGINS` (`plugins.md`): `halation`, `anamorphic_flare`, `prism_ca`, `shockwave`, `edge_glow`, `glitch`, `ghost_trail`, `flicker`, `clarity`, `selective_focus`, `lut` (`.cube`) |
| "cor quente", "cor fria", "teal & orange", "preto e branco", "cores vivas", "cyberpunk", "valorant neon", "dark moody", "bleach bypass", "vintage", "sunset gold" | `grade`: `"warm"`, `"cool"`, `"teal_orange"`, `"mono"`, `"vibrant"`, `"cyberpunk"`, `"valorant_neon"`, `"dark_moody"`, `"bleach_bypass"`, `"vintage_film"`, `"sunset_gold"` |
| "sem tremor" / "mais tremor"; "sem zoom nas kills" / "mais zoom" | `shake` 0 / 1.5-2; `kill_zoom` 0 / up to 1.5 |
| "transições pro" (optics zoom, swish pan, glitch cut, spin warp, shake cut, flash cut, luma wipe) | `tin`: `optics_zoom`, `swish_pan`, `glitch_cut`, `spin_warp`, `shake_cut`, `flash_cut`, `luma_wipe` (`plugins.md`) |
| "texto cinético / 3D / glitch / punch" / "texto atrás da arma (IA)" | `TEXT_ANIM` (`scale_punch`, `glitch_in`, `kinetic_slide`, `tracking_expand`, `extrude_3d`, `pop`), `TEXT_FONT`, `PLUGINS["text_behind_subject"] = True` |
| "contador de kills" / "barras de áudio" / "depth bokeh (IA)" | `PLUGINS["kill_counter"]`, `PLUGINS["audio_bars"]`, `PLUGINS["depth_bokeh"]` |
| "sound design pro / reverb / sidechain / hitmarker / sfx pack / tape stop" | `AUDIO_FX` (`reverb_kills`, `sidechain`, `sub_exciter`, `stereo_width`, `hitmarker`, `sfx_dir`, `tape_stops`) |
| "barras de cinema" (horizontal only), "mais borrão nos cortes" | `bars` True; `blur_in` 1.5-2 |
| "transições no ritmo das kills" / "no grave" | `CUTS_ON = "kills"` (default) / `"bass"` |
| "vertical" / "horizontal" | `FRAME = "vertical"` (default) / `"horizontal"` |
| "igual ao edit modelo", "o melhor estilo" | `LOOK = "modelo"` and the drafter's defaults |
| "usar Google Colab" / "rodar na GPU do Colab" | Standalone notebook `colab/editing_gameplay_montages.ipynb` or hybrid `colab_bridge.py` (`colab.md`) |

Anything not in that table or `plugins.md` (e.g. a full 3D camera flythrough or soundtrack switch mid-video) is not built: say so plainly and name the closest option.

## Fast & Balanced Workflow (same SYNC = 2 quality, 3x–5x faster)

`PY` is `./venv311/Scripts/python` on Windows Git Bash, or `python3` on Linux / Google Colab. Always `export PY`.
Use `pipeline_run.py` to chain mechanical stages in single calls instead of 20 separate turns, and avoid redundant visual inspections:

0. **Briefing** - unless a skip condition holds; settle format, length, look/plugins (`FX_PRESET`), lyrics/cover, song, game, and **Local PC vs Google Colab GPU**.
1. **Project & Auto-Analysis (one shot)** - copy `scripts/*.*`, `scripts/refstyle/*.*`, `scripts/games/`, `scripts/plugins/`, `models/` into `<clips>/_editor/`; write `clips.json`; run:
   `$PY pipeline_run.py analyze <game> --seconds <length>`
   (runs `doctor.py`, `ingest.py`, `mkpts.py`, `dupes.py`, `kills_auto.py`, `kverify.py --update`, `kill_rank.py`, `music_tempo.py` in one shot).
   - **Smart review rule (faster, zero quality drop):** trust kills that `kverify.py --update` confirmed with `conf="high"` (`how` in `ammo`/`flash`). Only open `kv_NN.jpg` / `autokill_NN.jpg` for kills flagged `SUSPECT`, `low`, or from an unverified non-Valorant profile!
2. **Reference** (only if a reference video is in the folder) - `$PY ref_analyze.py "$REF" --music src/music.flac`, read `ref_notes.md` and key `ref_sheets/` images.
3. **Music & Timeline** - `$PY music_grid.py BPM BEAT0`, `$PY music_hits.py`, write `plan.json` (use default `upto=22` unless a kill visibly cuts off; only run `deathstrip.py` on suspect kills), run `$PY draft_ref_timeline.py plan.json`, set `LOOK` / `FX_PRESET` / `PLUGINS` / `TEXT_ANIM` / `AUDIO_FX`, then verify `$PY timeline.py && $PY music_pulses.py`.
   - If lyrics requested: `$PY lyrics_sync.py lyrics.txt --models mms` (use `mms,en` only for English tracks; auto-runs on CUDA GPU in Colab with `--shifts 4`).
4. **Preview (optional/quick)** - `$PY preview.py ../<name>_previa.mp4` if the user wants an early rough cut before heavy RIFE work.
5. **Build Store + Spotcheck (one shot)** -
   - Local PC: `$PY pipeline_run.py build --fast && $PY pipeline_run.py spotcheck spotcheck.jpg`
   - Google Colab Hybrid: `$PY colab_bridge.py pack --stage full --out "<drive>/job1" --fast --nvenc --include-clips` (then `pull` when done).
   - Read **ONE** `spotcheck.jpg` (contains opening + 4 key kills + 2 transitions + 1 lyric cue) instead of rendering 15 separate stills!
6. **Render, Verify & Deliver (one shot)** -
   `$PY pipeline_run.py render-deliver master.mp4 "../<name>_vN.mp4" --fast` (add `--nvenc` on Colab/NVIDIA).
   - Keeps EVERY non-negotiable lock intact (`SYNC = 2`, `pts-gap`, `av-offset`, `av-drift`, `frame-count`, `cut-frame`, `kill-flash`, `peakguard`, zero frozen/stalled frames).
   - Skips redundant source-clip re-scans (`FAST_GATE=1`) and slow CPU preset overhead (`FAST_RENDER=1`), cutting total turnaround dramatically.
   - Save what was learned in the project's `LEIAME.md`.

## When a check or the gate says no

| Symptom | What it means |
|---|---|
| `preflight.py` lists problems | fix `timeline.py`; it lists every problem at once, with the value it wanted |
| `music_pulses.py` FAIL | an event sits more than 8.3 ms off every measured attack: move it onto the attack's own time |
| `check_store.py` missing / too coarse / duplicates | `ranges.py && prep.py ranges.json && densify.py run 12 28`, then `repair.py` for duplicates |
| `check.py` `EARLY` / `LATE` / `not measurable` | the flash is not on the shot frame: never a pass; fix the anchors and render again |
| gate ERROR `fast-forward` / `no-ceiling` | the footage plays faster than the ceiling: fix the anchors, or `MAX_SPEED` only if the user asked |
| gate ERROR `no-gunshot` / `kill-frame` / `hidden` / `not-yours` | the kill or its sound is wrong: fix the kill, do not waive |
| gate WARN | it passes, but say so in the report; every item that could not be measured is a WARN, never a pass |
| a code the user accepted | `ACCEPT=<code> bash deliver.sh ...` only for a code that is not sync, and write it in `LEIAME.md` |

## Never promise, never offer

Say it in the first message, name what you deliver instead, and go on; never turn it into a question you cannot act on:

- a vertical edit never crops the gameplay to fill the screen (it sits whole in a window over a blurred backdrop) - say so when the reference fills the screen;
- lyric words or a cover in the house style (it has no text renderer): a user of it who wants them gets the default style instead;
- proven kill finding for any game but Valorant (for CS2 / CS2 HvH / other games, check regions with `--regions` and confirm suspect/wallbang kills on the review sheets).

## Reporting to the user

Reply in the user's language (typically Brazilian Portuguese, informal). Lead with the file path and its state, say what changed, give
the measured facts, and state plainly that you cannot watch or hear it, so feel, intensity and mix are theirs to judge. End by saying
they can describe in their own words anything to change. No questions after the briefing: decide, and never need a confirmation by not
deleting or overwriting anything of theirs. Answer a message that arrives mid-run in the next line you write.

## Files

| File | Read it when |
|---|---|
| briefing.md | writing the first message: the template in PT and EN, the questions, the skip rules |
| user-rules.md | before deciding anything the user has an opinion about: every rule **in their words**, both styles |
| workflow.md | running a step: the exact commands, what to read before moving on, the traps of each step |
| look-options.md | mapping a user's phrasing ("vinheta", "mais contraste", "cor fria") to a `LOOK` value |
| model-edit.md | before writing or tuning any timeline in the default style; after a render, its section 9 |
| reference-style.md | the DEFAULT style: drafting its timeline, copying a reference, vertical frame, lyric words, cover, raw recordings |
| edit-design.md | the house ("janela") style, only on request; its "Music" section serves both styles |
| verification.md | judging a render: thresholds, reading the sheets, the delivery gate and the sync audit, the report |
| feedback.md | the user commented on a delivered version ("travado", "kill fora do beat", "muito escuro", "tira essa kill") |
| pitfalls.md | something looks or measures wrong (symptom, cause, fix), including shell traps on Windows |
| pipeline.md | setup, the script table, timings, what to re-run after a change, jobs on the user's PC |
| tools-research.md | the user asks about other editors, MCPs or skills |
| plugins.md | configuring VFX plugins (`FX_PRESET`, `PLUGINS`), pro transitions, kinetic text, AI vision, and `AUDIO_FX` |
| cs2-hvh.md | CS2 HvH highlights (gamesense/skeet, neverlose, fatality, astral), `sourcesounds/csgo` weapon/hitsound pack, velocity & 4K60 max bitrate |
| colab.md | running on Google Colab GPUs (T4/L4/A100): standalone notebook or hybrid PC <-> Colab bridge |
| scripts/, models/, scripts/games/, scripts/plugins/, scripts/refstyle/ | the pipeline, CUDA/Vulkan RIFE, kill profiles, modular FX plugins, default style scripts |
