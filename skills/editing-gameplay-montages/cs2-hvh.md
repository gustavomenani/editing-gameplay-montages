# CS2 HvH Highlights Guide (gamesense / skeet, neverlose, fatality, astral)

Built specifically for **CS2 HvH (Hack vs Hack)** fragmovies & highlights — prioritizing **surgical music beat sync (`SYNC = 2`)**, **4K 60 fps maximum-bitrate delivery (`3840x2160` @ up to 100 Mbps)**, authentic **CS:GO/CS2 studio weapon sounds + skeet hitsounds (`sourcesounds/csgo`)**, and **After Effects / Sapphire / Deep Glow** visuals.

## 1. Core Principles (Never Compromised)

1. **Music Synchronization is Priority #1 (`SYNC = 2`):**
   - Every kill shot (`K`), every cut, every shake, every hitmarker flash, every CS weapon shot and skeet hitsound lands strictly on a **measured drum attack** (`hits.json`), never approximated on a loose grid.
   - Rapid SCAR-20 / G3SG1 double-tap chains and Scout quick-peeks snap onto consecutive 1/2-beat or 1/4-beat hits.
2. **Always 4K 60 fps Maximum Bitrate (`OUTPUT_RES = "4k"`):**
   - Internal compositing stays ultra-crisp in linear light at 1080p, archival `master.mp4` encodes at `crf 12` / NVENC `p7 cq 12`, and `deliver.sh` outputs **4K 60 fps (`3840x2160` horizontal or `2160x3840` vertical)** via Lanczos + detail micro-sharpening at **up to 100 Mbps (`-crf 12 -maxrate 100M -bufsize 200M`)** — forcing YouTube to unlock the high-bitrate `vp09`/`av01` 4K60 stream so dark nightmode maps + Deep Glow never turn into blocky mush.
3. **Velocity Ramps Are Core to HvH:**
   - Unlike vanilla Valorant edits (`MAX_SPEED = 1.0`), CS2 HvH highlights use Twixtor-style speed ramps: slow-motion approach / mid-air peek → snappy speed-up into the shot → heavy slow-mo drop or beat-synced auto-sniper chain.
   - Set `MAX_SPEED = 2.5` (or `MAX_SPEED = None` explicitly) in `timeline.py` when velocity ramps are used.

## 2. CS Weapon Sounds & Skeet Hitsounds (`sourcesounds/csgo`)

Fetch the verified CS2/CS:GO HvH sound pack once into `sfx/csgo/`:

```bash
$PY cs_sounds.py fetch hvh
```

Verified weapons & aliases:
- **Scout (`ssg08` / `scout`)**: `ssg08_01.wav`, `ssg08-1.wav`, `ssg08_distant.wav`
- **Auto-Sniper (`scar20` / `auto`, `g3sg1` / `g3`)**: `scar20_01..03.wav`, `g3sg1_01..03.wav`
- **AWP (`awp`)**: `awp_01.wav`, `awp_02.wav`, `awp_distant.wav`
- **Deagle (`deagle`) & R8 Revolver (`revolver` / `r8`)**: `deagle_01..02.wav`, `revolver-1_01.wav`
- **AK-47 (`ak47`), M4A1-S (`m4a1s`), M4A4 (`m4a4`), USP-S (`usp`), Dualies (`elite`), Zeus (`taser`), Knife (`knife`)**
- **Hitsounds:**
  - `"skeet"` → `sound/buttons/arena_switch_press_02.wav` (the iconic **gamesense / skeet.cc** HvH hitsound!)
  - `"headshot"` → `sound/player/headshot1.wav` (classic CS headshot dink)
  - `"helmet"` → `sound/player/bhit_helmet-1.wav`
  - `"both"` → layers **skeet hitsound + headshot dink** sample-exact on every kill!

### Using CS Weapon Sounds in `timeline.py`

```python
AUDIO_FX = {
    "cs_weapon": "ssg08",          # default weapon shot (override per take with S(..., weapon="awp"))
    "cs_weapon_mode": "replace",   # "replace" (clean studio shot even on muted clips -> verified state 'cs_sfx')
                                   # or "layer" (blends crisp studio punch over the clip's own audio)
    "cs_weapon_gain": 0.90,
    "cs_distant": 0.30,            # distant arena tail on level 2/3 kills
    "cs_hitsound": "both",         # "skeet" | "headshot" | "helmet" | "both"
    "cs_hitsound_gain": 0.48,
    "reverb_kills": 0.50,
    "sidechain": 0.38,
    "sub_exciter": 0.60,
    "stereo_width": 1.35,
}
```

Per-take weapon switching works directly on segments:
```python
S("c1", ..., weapon="ssg08")
S("c2", ..., weapon="scar20")
S("c3", ..., weapon="awp")
S("c4", ..., weapon="deagle")
```

## 3. Ready-to-Use CS2 HvH Visual Presets

| Preset (`FX_PRESET` + `LOOK`) | Vibe / Theme | Key Effects |
|---|---|---|
| `FX_PRESET = "cs2_hvh_skeet"`<br>`LOOK = "hvh_skeet"` | **gamesense / skeet.cc** dark nightmode + emerald glow | `deep_glow` (green), `hvh_shake`, `shockwave`, `prism_ca`, `halation`, green/red `hitmarker_fx`, `kill_counter` (green), `cs_hitsound="skeet"` |
| `FX_PRESET = "cs2_hvh_neverlose"`<br>`LOOK = "hvh_neverlose"` | **neverlose / astral** cyber cyan & violet neon | `deep_glow` (cyan), `hvh_shake`, `edge_glow` (cyan), `glitch` lvl 3, `ghost_trail`, `flicker`, cyan/magenta `hitmarker_fx`, `cs_hitsound="both"` |
| `FX_PRESET = "cs2_hvh_dark"`<br>`LOOK = "hvh_dark"` | **fatality** obsidian nightmode + crimson red | `deep_glow` (red), heavy `halation`, `hvh_shake`, `shockwave`, `edge_glow` (red lvl 2/3), red `hitmarker_fx`, `extrude_3d` text, `cs_hitsound="both"` |

Recommended HvH transitions (`tin` in `S(...)`):
- `("optics_zoom", 0)` — signature HvH Optics Compensation fisheye punch-in
- `("swish_pan", 0, +1|-1)` — high-speed directional whip + anamorphic flare
- `("shake_cut", 0)` — Sapphire `S_Shake` camera impact across the cut
- `("glitch_cut", 0)` — RGB slice tear on heavy bass drops / auto-sniper chains
- `("spin_warp", 0, +1|-1)` — kinetic swirl on scout mid-air / bhop clips

## 4. Kill Detection Tips for CS2 HvH Footage

Use the dedicated profile:
```bash
$PY pipeline_run.py analyze cs2_hvh --seconds 30
```

- **Thirdperson / Wallbangs:** HvH clips frequently feature thirdperson camera and clean wallbangs where the enemy is behind cover or no first-person muzzle flash is visible. Do **not** discard wallbangs as `hidden`; verify `K` on the ammo counter drop / hitmarker / kill-feed frame and set `"k_checked": true` in `plan.json`.
- **Muted Demos / Music in Clip:** Set `cs_weapon_mode = "replace"` + `weapon="ssg08"` (etc.) so `audio.py` places clean studio CS shots sample-exact on every beat (`state = "cs_sfx"`, passing `gate.py` and `syncaudit.py` cleanly!).
