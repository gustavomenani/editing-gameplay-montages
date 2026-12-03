# Edit options: what the user says → what to set

Every look option lives in one `LOOK` value in `timeline.py`, read by both renderers through `scripts/look.py`. `$PY look.py` prints
the table with the range of every key; `preflight.py` names a misspelled key ("vinheta" → did you mean "vignette"?) and `look.py`'s
`get()` clamps a value that would break a user rule and prints the clamp.

```python
LOOK = "intensa"                                            # a preset: suave, padrao, intensa, maxima, modelo
LOOK = {"vignette": 1.6, "shake": 0}                        # single options (multipliers of the default look)
LOOK = {"preset": "intensa", "grade": "cool", "shake": 0.3} # a preset, then single options on top of it
```

Numbers multiply the worked example's look: 1 = as there, 0 = off, 2 = strong. Above 1 the scale is not linear for vignette,
saturation, contrast and grain (2 reads as "clearly strong", not as a 15 % nudge). `exposure` is a multiplier of the light
(0.5 to 1.5); `wide_glow` is an amount (0 = none); `intro_vignette` follows `vignette` unless set. `"modelo"` is the model edit's look
and the reference drafter's default; `"padrao"` (or no `LOOK`) is the worked example's own look; the house style uses `"padrao"`.

| The user says | Set |
|---|---|
| "suave", "leve", "clean" / "intenso", "agressivo" / "no máximo", "pesado" | `LOOK` preset `"suave"` / `"intensa"` / `"maxima"` |
| "vinheta" (forte, leve, sem) | `vignette` 1.6 to 2 / 0.5 / 0 |
| "cor quente", "cor fria", "teal & orange", "preto e branco", "cores vivas", "cyberpunk", "valorant neon", "dark moody", "bleach bypass", "vintage", "sunset gold" (+ "leve" / "forte") | `grade`: `"warm"`, `"cool"`, `"teal_orange"`, `"mono"`, `"vibrant"`, `"cyberpunk"`, `"valorant_neon"`, `"dark_moody"`, `"bleach_bypass"`, `"vintage_film"`, `"sunset_gold"`; `grade_amount` 0.5 / 2 |
| "presets pro" (cinema, cyber, valorant pro) | `LOOK` preset `"cinema"` / `"cyber"` / `"pro_fps"` + `FX_PRESET` (`"cinema_35mm"`, `"cyberpunk_glitch"`, `"valorant_montage"`, `"overdrive"`, `"esports_clean"`) |
| "halation 35mm", "lens flare", "prisma", "shockwave", "edge glow / neon", "glitch", "ghost trail", "flicker", "clarity", "LUT .cube" | `PLUGINS` (`plugins.md`) or `LOOK` keys `halation`, `flare`, `prism`, `shockwave`, `flicker`, `ghost`, `clarity` |
| "transições pro" (optics zoom, swish pan, glitch cut, spin warp, shake cut, flash cut, luma wipe) | segment `tin`: `optics_zoom`, `swish_pan`, `glitch_cut`, `spin_warp`, `shake_cut`, `flash_cut`, `luma_wipe` (`plugins.md`) |
| "texto cinético" (punch, glitch, 3D, slide, tracking) / "texto atrás da arma (IA)" | `TEXT_ANIM` (`scale_punch`, `glitch_in`, `extrude_3d`, `kinetic_slide`, `tracking_expand`, `pop`), `TEXT_FONT`, `PLUGINS["text_behind_subject"] = True` |
| "contador de kills", "barras de áudio", "depth bokeh (IA)" | `PLUGINS["kill_counter"]`, `PLUGINS["audio_bars"]`, `PLUGINS["depth_bokeh"]` |
| "sound design pro", "reverb nas kills", "sidechain", "hitmarker", "pack de SFX", "tape stop" | `AUDIO_FX` (`reverb_kills`, `sidechain`, `sub_exciter`, `stereo_width`, `hitmarker`, `sfx_dir`, `tape_stops`) |
| "mais saturado", "mais contraste" (or less) | `saturation`, `contrast` 1.5 to 2 (0.5) |
| "granulado", "estilo filme" | `grain` 1.5 to 2 (the reference style has none by default: 1 = none there) |
| "glow", "brilho" | `bloom` (alias `glow`) |
| "sem tremor" / "mais tremor" | `shake` 0 / 1.5 to 2 |
| "sem zoom nas kills" / "mais zoom" | `kill_zoom` 0 / up to 1.5 (never more: a bigger zoom stops being an accent) |
| "flash nas kills" (mais, sem) | `flash` |
| "RGB split", "aberração cromática", "glitch" | `fringe` 1.5 to 2 |
| "frame de impacto" (sem) | `impact` False: the house style's impact frames, and in the default style the inverted frame of level-3 kills (`IMPACT` in the timeline) |
| "mais claro" / "mais escuro" | `exposure` 1.1 to 1.3 / 0.8 to 0.9 |
| "brilho em volta", "glow largo" | `wide_glow` 1 to 2 (default 0; `"modelo"` uses 1) |
| "igual ao edit modelo", "o melhor estilo" | `LOOK = "modelo"` and the drafter's defaults (model-edit.md) |
| "barras de cinema", "cinematográfico" | `bars` True (reference style horizontal only: they cover the kill feed and the ammo, say so) |
| "cortes mais secos" / "mais borrão nos cortes" | `blur_in` 0 / 1.5 to 2 (reference style) |
| "transições no ritmo das kills" / "no grave" | `CUTS_ON = "kills"` (default) / `"bass"` |
| "vertical" / "horizontal" | `FRAME = "vertical"` (default) / `"horizontal"` |
| "mais câmera lenta" / "menos" / "sem" | drafted takes slow down only for the enemy's death until the next cut (`fall()`): "mais" = longer gaps between kills, more `"bullet": "hit"` kills, a lower `rate` on the last take; "menos" = shorter gaps; "sem" = gaps of about `(14 + upto) / FPB` beats, where the death fills the take at real time. Hand-written takes: `post()` slow rate 0.12 to 0.16x (house style on request: `tail()` rate and finishers) |
| "transições" of a named kind (whip, zoom, giro) | blur-in kinds `bwhip`, `bzoom`, `broll` (`tin` of an entry); house style on request: `tin` kinds (edit-design.md, "Transitions") |
| "letra na tela", "capa" | reference-style.md, "Lyric words", "Cover image" |
| "estilo janela", "estilo house", "transições que mexem os dois clipes" | the house style (SKILL.md; edit-design.md): vertical only, shows two thirds of the game width, no words, no cover. Only on such a request |

## What is not built

A full 3D camera flythrough, a soundtrack change mid-video, a watermark or burned-in subtitles (other than synced lyrics and the esports kill counter):
say so plainly and name the closest option that exists. Never promise one of them for a later version.

## Where the value must end up

`LOOK` is read by `render.py` (house) and `scripts/refstyle/render.py` (default) and validated by `preflight.py`. After changing it:
stills (`$PY render.py N N+1 look.jpg`) and then a render; the store does not change, so `run.sh` is the only heavy step.
