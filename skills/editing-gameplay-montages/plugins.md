# Edit Plugin Engine (VFX, Transitions, Kinetic Text, Overlays, AI Vision, Sound Design)

All plugins live in `scripts/plugins/` (copied into `<project>/plugins/`) and are 100% opt-in and **SYNC = 2 safe**:
- Without `FX_PRESET`, `PLUGINS`, `TEXT_ANIM`, or `AUDIO_FX`, renders are byte-for-byte identical to the original pipeline.
- All kill VFX start and peak strictly on `KILLF` (`q = n - nk >= 0`).
- All pro transitions start strictly on `CUTF` (`q = n - CUTF[i] >= 0`).
- All kinetic text animations start on `n_in = n_word - HIT_LEAD` and settle cleanly on `n_word`.
- All audio FX (`reverb_kills`, `sidechain`, `sub_exciter`, `stereo_width`, `hitmarker`, custom `sfx/` packs) are strictly causal / zero-latency.

Run `$PY -m plugins` to print the live catalog. `preflight.py` validates every key and suggests fixes for typos.

## One-line Pro Presets (`FX_PRESET` in `timeline.py`)

| `FX_PRESET` | Ideal for | Included stack |
|---|---|---|
| `"esports_clean"` | Clean competitive fragmovie | `halation`, `prism_ca`, `clarity`, `anamorphic_flare`, `shockwave` (light) + subtle reverb & sidechain |
| `"valorant_montage"` | High-level TikTok/Reels FPS edit | `halation`, `anamorphic_flare`, `prism_ca`, `shockwave`, `edge_glow` (cyan lvl 3), `clarity`, `selective_focus`, `kill_counter`, `scale_punch` text + reverb/sidechain/hitmarker |
| `"cyberpunk_glitch"` | Dark/neon trap & phonk edits | `prism_ca`, `glitch` (lvl 2/3 + scanlines), `edge_glow` (magenta), `ghost_trail`, `flicker`, `glitch_in` text + heavy sub-exciter & sidechain |
| `"cinema_35mm"` | Film look / YouTube showcase | Strong Kodak `halation`, `anamorphic_flare`, `selective_focus`, `flicker`, `tracking_expand` text + arena reverb |
| `"overdrive"` | Maximum After Effects / Sapphire energy | Full stack: `shockwave`, `edge_glow` (gold), `glitch`, `ghost_trail`, `flicker`, `anamorphic_flare`, `kill_counter`, `extrude_3d` text + full audio FX |
| `"cs2_hvh_skeet"` | CS2 HvH (*gamesense / skeet.cc*) | `deep_glow` (green), `hvh_shake`, `shockwave`, `prism_ca`, `halation`, `hitmarker_fx`, `kill_counter` green + `cs_hitsound="skeet"` |
| `"cs2_hvh_neverlose"` | CS2 HvH (*neverlose / astral*) | `deep_glow` (cyan), `hvh_shake`, `edge_glow` (cyan), `glitch`, `ghost_trail`, `flicker`, `hitmarker_fx` cyan + `cs_hitsound="both"` |
| `"cs2_hvh_dark"` | CS2 HvH (*fatality / dark nightmode*) | `deep_glow` (red), `halation`, `hvh_shake`, `shockwave`, `edge_glow` (red), `hitmarker_fx` red, `extrude_3d` + `cs_hitsound="both"` |

## Visual & AI Plugins (`PLUGINS = { ... }`)

| Key | Type / Range | What it does |
|---|---|---|
| `halation` | `0..2` | True 35mm Kodak Vision3 red-orange highlight scatter (fused on CUDA GPU when available) |
| `anamorphic_flare` | `0..2` | Horizontal optical streak flares on highlights and muzzle flashes (boosts on kills) |
| `prism_ca` | `0..2` | Radial spectral RGB chromatic dispersion from center to corners (crosshair stays sharp) |
| `shockwave` | `0..2` | Expanding circular distortion wave + refraction rim radiating from crosshair on kills |
| `edge_glow` | `0..2` or `{"strength", "color", "levels", "frames"}` | Glowing neon Sobel impact frame (`cyan`, `magenta`, `red`, `gold`, `green`, `purple`, `white`) |
| `glitch` | `0..2` or `{"strength", "levels", "scanlines", "frames"}` | Deterministic RGB slice tear + block shift + optional CRT scanlines on kills |
| `flicker` | `0..2` | Sapphire `S_Flicker` subtle exposure flutter during slow-motion and kill accents |
| `ghost_trail` | `0..2` | Chromatic RGB motion-masked ghost frame echo during slow-motion and kills |
| `clarity` | `0..2` | Midtone-weighted edge-aware micro-contrast sharpening (makes 1080p look like 4K downscale) |
| `selective_focus` | `0..2` | Crosshair-centered radial bokeh during slow-motion |
| `optics_warp` | `-1..1` | Sustained barrel/pincushion lens distortion (`Optics Compensation`) |
| `lut` / `lut_amount` | `".cube"` path / `0..1` | Standard DaVinci / Premiere / Magic Bullet 3D `.cube` LUT loader (trilinear interpolation) |
| `kill_counter` | `bool` or `{"enabled", "pos", "color", "total"}` | Clean esports kill counter HUD (`01 / 12`) popping on every `KILLF` |
| `audio_bars` | `bool` or `{"enabled", "color", "bars", "height"}` | Subtle beat-reactive bass visualizer bars |
| `text_behind_subject` | `bool` or `{"threshold", "opacity"}` | GPU AI MiDaS depth/foreground mask placing lyric words behind weapon/hands (best on Colab CUDA) |
| `depth_bokeh` | `0..2` | GPU AI depth-aware shallow depth-of-field in slow-motion (best on Colab CUDA) |

## Pro Transitions (`tin` in `S(...)`)

Drop-in replacements for `bwhip` / `bzoom` / `broll` (all preserve exact cut frame `CUTF[i]`):
- `("optics_zoom", 0)` — Optics Compensation fisheye zoom + radial blur + prism CA
- `("swish_pan", 0, +1|-1)` — Smooth directional whip + motion blur + anamorphic flare
- `("glitch_cut", 0)` — RGB slice tear + scanline burst over 6 frames
- `("spin_warp", 0, +1|-1)` — High-energy roll + radial zoom blur + lens warp
- `("shake_cut", 0)` — Sapphire `S_Shake` multi-axis camera impact across cut
- `("flash_cut", 0)` — Crisp exposure flash + halation decay from frame 0
- `("luma_wipe", 0)` — Luminance-keyed highlight reveal

## Kinetic Typography (`TEXT_ANIM`, `TEXT_FONT`, new `STYLES`)

- `TEXT_ANIM`: `"pop"` (original), `"scale_punch"`, `"glitch_in"`, `"kinetic_slide"`, `"tracking_expand"`, `"extrude_3d"`
- `TEXT_FONT`: optional `.ttf` path or filename in `fonts/` (supports Impact, Anton, Bebas Neue, Montserrat, Oswald, etc.)
- New `STYLES`: `"neon_cyan"`, `"neon_purple"`, `"chrome"`, `"fire"`, `"ice"`, `"toxic"` (in addition to `"red"`, `"gold"`, `"silver"`, `"white"`)

## Sound Design & Custom SFX Packs (`AUDIO_FX = { ... }`)

- `sfx_dir`: path to a folder containing custom one-shots (`sfx/whoosh/`, `sfx/riser/`, `sfx/boom/`, `sfx/impact/`, `sfx/hitmarker/`, `sfx/kill/`). Aligned automatically to transient onset!
- `reverb_kills` (`0..1.5`): strictly causal stereo arena reverb tail (12 ms pre-delay) on level 2/3 kills — shot onset never moves.
- `sidechain` (`0..0.8`): causal music ducking under kills and booms.
- `sub_exciter` (`0..1.5`): warm sub-harmonic saturation so 808s/thumps hit hard on phone speakers.
- `stereo_width` (`0.5..2.0`): zero-latency M/S stereo widener for SFX & reverb.
- `hitmarker` (`0..1.5`): crisp esports transient click placed sample-exact on every kill hit.
- `tape_stops`: optional list `[dict(a=beat_a, b=beat_b, curve=2.0)]` for vinyl/tape pitch-drops into drops.
