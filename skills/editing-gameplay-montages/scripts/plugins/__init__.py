"""Modular Edit Plugin Engine (After Effects / Sapphire / Universe / Magic Bullet style).

Every plugin is opt-in and 100% compatible with the SYNC = 2 frame-exact timing contract:
  - Without PLUGINS / FX_PRESET in timeline.py, the render and audio mix are byte-for-byte identical to before.
  - All kill FX start and peak on KILLF (never before the shot frame nk).
  - All transitions act from CUTF (q = n - CUTF[i] >= 0), preserving exact cut-frame detection in syncaudit.py.
  - All kinetic text animations begin on n_in = n_word - HIT_LEAD and finish on n_word.
  - All audio FX (reverb tails, sidechain ducking, sub exciter, custom SFX packs) are strictly causal / zero-latency.

Usage in timeline.py:
    FX_PRESET = "valorant_montage"     # or "esports_clean", "cyberpunk_glitch", "cinema_35mm", "overdrive", None
    PLUGINS = {
        "halation": 1.0,               # 35mm Kodak red-orange highlight scatter (0..2)
        "anamorphic_flare": 0.8,       # horizontal optical lens flares on muzzle flashes / brights (0..2)
        "prism_ca": 1.0,               # 5-band radial spectral chromatic aberration (0..2)
        "shockwave": 1.0,              # expanding radial distortion ring on kills (0..2)
        "edge_glow": {"strength": 1.0, "color": "cyan", "levels": (3,)},   # glowing neon impact outline
        "glitch": {"strength": 0.9, "levels": (2, 3), "scanlines": 0.15},  # beat/kill RGB slice glitch
        "flicker": 0.4,                # Sapphire S_Flicker exposure pulse during slow-motion / drops (0..2)
        "ghost_trail": 0.6,            # chromatic RGB echo during slow-motion / kills (0..2)
        "clarity": 0.5,                # micro-contrast / local detail sharpening (0..2)
        "selective_focus": 0.7,        # crosshair-centered radial bokeh during slow-motion (0..2)
        "lut": "luts/cinema.cube",     # 3D .cube LUT path (or built-in procedural grade name)
        "lut_amount": 0.85,            # LUT blend strength (0..1)
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "cyan", "total": None},
        "audio_bars": {"enabled": False, "color": "cyan", "height": 0.08},
        "text_behind_subject": False,  # GPU AI depth/subject mask: lyric words behind weapon/agent
        "depth_bokeh": 0.0,            # GPU AI depth shallow DOF in slow-motion (0..2)
    }
    TEXT_ANIM = "scale_punch"          # "pop" | "scale_punch" | "glitch_in" | "kinetic_slide" | "tracking_expand" | "extrude_3d"
    AUDIO_FX = {
        "sfx_dir": "sfx",              # custom SFX pack folder (whoosh/, riser/, boom/, impact/, hitmarker/, kill/)
        "reverb_kills": 0.45,          # causal arena reverb tail on level 2/3 kills (0..1.5)
        "sidechain": 0.30,             # causal music ducking on kills & booms (0..0.8)
        "sub_exciter": 0.40,           # warm sub-harmonic saturation on booms/thumps (0..1.5)
        "stereo_width": 1.25,          # zero-latency M/S width on SFX & reverb (0.5..2.0)
        "hitmarker": 0.0,              # crisp transient click on every kill hit (0..1.5)
        "tape_stops": [],              # optional [{"a": beat_a, "b": beat_b, "curve": 2.0}]
    }

Run `python -m plugins` (or `python plugins/__init__.py`) to print the full plugin catalogue.
"""
import copy
import difflib
import os
import unicodedata

# ---------------------------------------------------------------- built-in presets
FX_PRESETS = {
    "none": {},
    "esports_clean": {
        "halation": 0.65,
        "prism_ca": 0.6,
        "clarity": 0.55,
        "anamorphic_flare": 0.45,
        "shockwave": 0.55,
        "audio_fx": {
            "reverb_kills": 0.25,
            "sidechain": 0.22,
            "sub_exciter": 0.25,
            "stereo_width": 1.15,
        },
    },
    "valorant_montage": {
        "halation": 0.95,
        "anamorphic_flare": 0.85,
        "prism_ca": 0.9,
        "shockwave": 1.0,
        "edge_glow": {"strength": 1.0, "color": "cyan", "levels": (3,), "frames": 4},
        "clarity": 0.65,
        "selective_focus": 0.6,
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "cyan"},
        "text_anim": "scale_punch",
        "audio_fx": {
            "reverb_kills": 0.45,
            "sidechain": 0.30,
            "sub_exciter": 0.40,
            "stereo_width": 1.25,
            "hitmarker": 0.20,
        },
    },
    "cyberpunk_glitch": {
        "halation": 0.8,
        "prism_ca": 1.4,
        "glitch": {"strength": 1.15, "levels": (2, 3), "scanlines": 0.18, "frames": 5},
        "edge_glow": {"strength": 1.2, "color": "magenta", "levels": (2, 3), "frames": 4},
        "ghost_trail": 0.75,
        "flicker": 0.45,
        "clarity": 0.6,
        "text_anim": "glitch_in",
        "audio_fx": {
            "reverb_kills": 0.40,
            "sidechain": 0.35,
            "sub_exciter": 0.55,
            "stereo_width": 1.35,
        },
    },
    "cinema_35mm": {
        "halation": 1.35,
        "anamorphic_flare": 1.05,
        "prism_ca": 0.5,
        "clarity": 0.4,
        "selective_focus": 0.85,
        "flicker": 0.2,
        "text_anim": "tracking_expand",
        "audio_fx": {
            "reverb_kills": 0.55,
            "sidechain": 0.25,
            "sub_exciter": 0.30,
            "stereo_width": 1.20,
        },
    },
    "overdrive": {
        "halation": 1.2,
        "anamorphic_flare": 1.15,
        "prism_ca": 1.3,
        "shockwave": 1.3,
        "edge_glow": {"strength": 1.25, "color": "gold", "levels": (2, 3), "frames": 5},
        "glitch": {"strength": 0.9, "levels": (3,), "scanlines": 0.10, "frames": 4},
        "ghost_trail": 0.7,
        "flicker": 0.4,
        "clarity": 0.75,
        "selective_focus": 0.7,
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "gold"},
        "text_anim": "extrude_3d",
        "audio_fx": {
            "reverb_kills": 0.55,
            "sidechain": 0.38,
            "sub_exciter": 0.60,
            "stereo_width": 1.35,
            "hitmarker": 0.28,
        },
    },
    # Dedicated CS2 HvH presets (inspired by gamesense/skeet, neverlose, astral, fatality highlights)
    "cs2_hvh_skeet": {
        "deep_glow": {"strength": 1.15, "threshold": 0.44, "color": "green"},
        "hvh_shake": 1.15,
        "halation": 0.85,
        "anamorphic_flare": 0.80,
        "prism_ca": 1.05,
        "shockwave": 1.05,
        "clarity": 0.70,
        "hitmarker_fx": {"enabled": True, "color": "green", "hs_color": "red", "frames": 6},
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "green"},
        "text_anim": "scale_punch",
        "audio_fx": {
            "cs_hitsound": "skeet",
            "cs_hitsound_gain": 0.50,
            "cs_distant": 0.30,
            "reverb_kills": 0.45,
            "sidechain": 0.35,
            "sub_exciter": 0.55,
            "stereo_width": 1.30,
        },
    },
    "cs2_hvh_neverlose": {
        "deep_glow": {"strength": 1.25, "threshold": 0.42, "color": "cyan"},
        "hvh_shake": 1.25,
        "halation": 0.75,
        "anamorphic_flare": 0.90,
        "prism_ca": 1.30,
        "shockwave": 1.10,
        "edge_glow": {"strength": 1.15, "color": "cyan", "levels": (3,), "frames": 4},
        "glitch": {"strength": 0.95, "levels": (3,), "scanlines": 0.12, "frames": 4},
        "ghost_trail": 0.75,
        "flicker": 0.40,
        "clarity": 0.65,
        "hitmarker_fx": {"enabled": True, "color": "cyan", "hs_color": "magenta", "frames": 6},
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "cyan"},
        "text_anim": "glitch_in",
        "audio_fx": {
            "cs_hitsound": "both",
            "cs_hitsound_gain": 0.48,
            "cs_distant": 0.30,
            "reverb_kills": 0.50,
            "sidechain": 0.38,
            "sub_exciter": 0.60,
            "stereo_width": 1.35,
        },
    },
    "cs2_hvh_dark": {
        "deep_glow": {"strength": 1.30, "threshold": 0.40, "color": "red"},
        "hvh_shake": 1.30,
        "halation": 1.10,
        "anamorphic_flare": 0.95,
        "prism_ca": 1.20,
        "shockwave": 1.20,
        "edge_glow": {"strength": 1.25, "color": "red", "levels": (2, 3), "frames": 4},
        "flicker": 0.35,
        "clarity": 0.75,
        "hitmarker_fx": {"enabled": True, "color": "white", "hs_color": "red", "frames": 6},
        "kill_counter": {"enabled": True, "pos": "top_left", "color": "red"},
        "text_anim": "extrude_3d",
        "audio_fx": {
            "cs_hitsound": "both",
            "cs_hitsound_gain": 0.50,
            "cs_distant": 0.35,
            "reverb_kills": 0.55,
            "sidechain": 0.40,
            "sub_exciter": 0.65,
            "stereo_width": 1.35,
        },
    },
}

VALID_PLUGINS = {
    "halation": "35mm Kodak red-orange highlight scatter (0..2)",
    "deep_glow": "After Effects Deep Glow 4-octave exponential glow pyramid (0..2 or dict {strength, threshold, color})",
    "hvh_shake": "Sapphire S_Shake snappy X/Y/roll HvH kill impact shake (0..2)",
    "anamorphic_flare": "horizontal optical streak flares on highlights/muzzle flashes (0..2)",
    "prism_ca": "radial spectral RGB chromatic dispersion (0..2)",
    "shockwave": "expanding circular radial displacement wave on kills (0..2)",
    "edge_glow": "glowing neon Sobel/Canny impact outline on kills (float 0..2 or dict)",
    "glitch": "beat/kill RGB slice tear + scanlines (float 0..2 or dict)",
    "flicker": "Sapphire S_Flicker subtle exposure pulse in slow-mo/drops (0..2)",
    "ghost_trail": "chromatic RGB frame echo trail in slow-mo/kills (0..2)",
    "clarity": "local micro-contrast & edge-aware sharpening (0..2)",
    "selective_focus": "crosshair-centered radial bokeh in slow-mo/kills (0..2)",
    "optics_warp": "sustained or kill-pulsed barrel/pincushion lens distortion (-1..1)",
    "lut": "path to a 3D .cube LUT file (DaVinci / Premiere / Magic Bullet)",
    "lut_amount": "3D LUT blend strength (0..1)",
    "hitmarker_fx": "visual diagonal X crosshair hitmarker overlay flashing on kills (bool or dict)",
    "kill_counter": "esports kill streak HUD overlay (bool or dict)",
    "audio_bars": "beat-reactive subtle bass spectrum overlay (bool or dict)",
    "text_behind_subject": "GPU AI subject/depth mask placing lyric text behind weapon/agent (bool or dict)",
    "depth_bokeh": "GPU AI depth-based shallow depth-of-field in slow-motion (0..2)",
    "text_anim": "kinetic text animation (pop, scale_punch, glitch_in, kinetic_slide, tracking_expand, extrude_3d)",
    "audio_fx": "audio plugin overrides dict (same keys as AUDIO_FX)",
}

VALID_TEXT_ANIMS = ("pop", "scale_punch", "glitch_in", "kinetic_slide", "tracking_expand", "extrude_3d")

VALID_TRANSITIONS = (
    "fade", "cut", "bwhip", "bzoom", "broll",
    "optics_zoom", "swish_pan", "glitch_cut", "spin_warp", "shake_cut", "flash_cut", "luma_wipe",
)

VALID_AUDIO_FX = {
    "sfx_dir": "folder with custom SFX packs (whoosh/, riser/, boom/, impact/, hitmarker/, kill/)",
    "cs_weapon": "CS weapon shot WAV from sourcesounds/csgo (ssg08, scar20, g3sg1, awp, deagle, revolver, ak47, m4a1s, usp, elite, taser, knife)",
    "cs_weapon_mode": "'replace' (clean studio CS shot even on muted clips) or 'layer' (blend on top of game audio)",
    "cs_weapon_gain": "gain of CS weapon shot (default 0.85)",
    "cs_distant": "distant arena tail layer gain on level 2/3 kills (0..1.0, default 0.25)",
    "cs_hitsound": "CS HvH hitsound on every kill: 'skeet' (gamesense arena_switch_press_02), 'headshot', 'helmet', 'both', or None",
    "cs_hitsound_gain": "gain of CS hitsound (default 0.45)",
    "cs_sfx_dir": "cache directory for sourcesounds/csgo WAVs (default 'sfx/csgo')",
    "reverb_kills": "causal stereo arena reverb tail on level 2/3 kills (0..1.5)",
    "sidechain": "causal music ducking under kills and booms (0..0.8)",
    "sub_exciter": "zero-latency harmonic warmth on sub bass / booms / thumps (0..1.5)",
    "stereo_width": "zero-latency Mid/Side stereo widening on SFX & reverb (0.5..2.0)",
    "hitmarker": "crisp high-frequency transient hitmarker click on kills (0..1.5)",
    "tape_stops": "list of tape-stop / pitch-drop dicts [{a, b, curve}]",
}

PLUGIN_HINTS = {
    "halacao": "halation", "flare": "anamorphic_flare", "flares": "anamorphic_flare", "lens_flare": "anamorphic_flare",
    "prisma": "prism_ca", "onda": "shockwave", "shock": "shockwave", "borda": "edge_glow", "neon": "edge_glow",
    "saber": "edge_glow", "eco": "ghost_trail", "echo": "ghost_trail", "rastro": "ghost_trail", "fantasma": "ghost_trail",
    "nitidez": "clarity", "sharpen": "clarity", "foco": "selective_focus", "bokeh": "depth_bokeh",
    "contador": "kill_counter", "kills_hud": "kill_counter", "barras_audio": "audio_bars",
    "texto_atras": "text_behind_subject", "depth": "depth_bokeh", "cube": "lut",
}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().strip().lower()
    return s.replace(" ", "_").replace("-", "_")


def resolve(T):
    """Merge FX_PRESET + PLUGINS + LOOK plugin bridges + TEXT_ANIM + AUDIO_FX from timeline module T.

    Returns (cfg_dict, errors_list).
    """
    errors = []
    cfg = {
        "halation": 0.0,
        "deep_glow": None,
        "hvh_shake": 0.0,
        "anamorphic_flare": 0.0,
        "prism_ca": 0.0,
        "shockwave": 0.0,
        "edge_glow": None,
        "glitch": None,
        "flicker": 0.0,
        "ghost_trail": 0.0,
        "clarity": 0.0,
        "selective_focus": 0.0,
        "optics_warp": 0.0,
        "lut": None,
        "lut_amount": 1.0,
        "hitmarker_fx": None,
        "kill_counter": None,
        "audio_bars": None,
        "text_behind_subject": False,
        "depth_bokeh": 0.0,
        "text_anim": "pop",
        "audio_fx": {
            "sfx_dir": None,
            "cs_weapon": None,
            "cs_weapon_mode": "layer",
            "cs_weapon_gain": 0.85,
            "cs_distant": 0.25,
            "cs_hitsound": None,
            "cs_hitsound_gain": 0.45,
            "cs_sfx_dir": "sfx/csgo",
            "reverb_kills": 0.0,
            "sidechain": 0.0,
            "sub_exciter": 0.0,
            "stereo_width": 1.0,
            "hitmarker": 0.0,
            "tape_stops": [],
        },
    }

    preset = getattr(T, "FX_PRESET", None)
    if preset is not None:
        if not isinstance(preset, str):
            errors.append(f"FX_PRESET = {preset!r} must be a preset name ({', '.join(FX_PRESETS)})")
        else:
            pn = _norm(preset)
            if pn not in FX_PRESETS:
                close = difflib.get_close_matches(pn, list(FX_PRESETS), 1, 0.55)
                hint = f"; did you mean {close[0]!r}?" if close else ""
                errors.append(f"FX_PRESET = {preset!r} is unknown (available: {', '.join(FX_PRESETS)}){hint}")
            else:
                for k, v in FX_PRESETS[pn].items():
                    if k == "audio_fx":
                        cfg["audio_fx"].update(copy.deepcopy(v))
                    else:
                        cfg[k] = copy.deepcopy(v)

    # Bridge plugin multipliers set inside LOOK (supports both preset strings like LOOK="pro_fps" and dicts)
    raw_look = getattr(T, "LOOK", None)
    if raw_look is not None:
        resolved_look = None
        try:
            import look as _lk_mod
            resolved_look, _lk_err, _ = _lk_mod._resolve(raw_look)
        except Exception:
            resolved_look = raw_look if isinstance(raw_look, dict) else None
        if isinstance(resolved_look, dict):
            for lk_key, pl_key in (
                ("halation", "halation"),
                ("deep_glow", "deep_glow"),
                ("hvh_shake", "hvh_shake"),
                ("flare", "anamorphic_flare"),
                ("prism", "prism_ca"),
                ("shockwave", "shockwave"),
                ("edge_glow", "edge_glow"),
                ("glitch", "glitch"),
                ("flicker", "flicker"),
                ("ghost", "ghost_trail"),
                ("clarity", "clarity"),
                ("lut", "lut"),
                ("lut_amount", "lut_amount"),
            ):
                val = resolved_look.get(lk_key)
                if val is not None and (not isinstance(val, (int, float)) or float(val) > 0):
                    cfg[pl_key] = val

    raw_plugins = getattr(T, "PLUGINS", None)
    if raw_plugins is not None:
        if isinstance(raw_plugins, (list, tuple, set)):
            # Shorthand list of plugin names: PLUGINS = ["halation", "shockwave"]
            raw_plugins = {name: 1.0 for name in raw_plugins}
        if not isinstance(raw_plugins, dict):
            errors.append("PLUGINS must be a dict like {'halation': 1.0, 'shockwave': 1.0} or a list of plugin names")
        else:
            for k, v in raw_plugins.items():
                kn = _norm(k)
                if kn not in VALID_PLUGINS:
                    hint = PLUGIN_HINTS.get(kn)
                    if not hint:
                        close = difflib.get_close_matches(kn, list(VALID_PLUGINS), 1, 0.55)
                        hint = close[0] if close else None
                    errors.append(f"PLUGINS has unknown plugin {k!r}" + (f"; did you mean {hint!r}?" if hint else f" (valid: {', '.join(VALID_PLUGINS)})"))
                    continue
                if kn == "audio_fx":
                    if isinstance(v, dict):
                        cfg["audio_fx"].update(v)
                    else:
                        errors.append("PLUGINS['audio_fx'] must be a dict")
                else:
                    cfg[kn] = copy.deepcopy(v)

    ta = getattr(T, "TEXT_ANIM", None)
    if ta is not None:
        cfg["text_anim"] = ta
    if not isinstance(cfg["text_anim"], str) or cfg["text_anim"] not in VALID_TEXT_ANIMS:
        errors.append(f"TEXT_ANIM = {cfg['text_anim']!r} must be one of {', '.join(VALID_TEXT_ANIMS)}")

    afx = getattr(T, "AUDIO_FX", None)
    if afx is not None:
        if not isinstance(afx, dict):
            errors.append("AUDIO_FX must be a dict (keys: " + ", ".join(VALID_AUDIO_FX) + ")")
        else:
            for k, v in afx.items():
                if k not in VALID_AUDIO_FX:
                    close = difflib.get_close_matches(str(k), list(VALID_AUDIO_FX), 1, 0.55)
                    hint = f"; did you mean {close[0]!r}?" if close else ""
                    errors.append(f"AUDIO_FX has unknown option {k!r}{hint}")
                else:
                    cfg["audio_fx"][k] = copy.deepcopy(v)

    # Validate scalar plugin ranges
    for k, (lo, hi) in (
        ("halation", (0.0, 2.0)),
        ("hvh_shake", (0.0, 2.0)),
        ("anamorphic_flare", (0.0, 2.0)),
        ("prism_ca", (0.0, 2.0)),
        ("shockwave", (0.0, 2.0)),
        ("flicker", (0.0, 2.0)),
        ("ghost_trail", (0.0, 2.0)),
        ("clarity", (0.0, 2.0)),
        ("selective_focus", (0.0, 2.0)),
        ("depth_bokeh", (0.0, 2.0)),
        ("optics_warp", (-1.0, 1.0)),
        ("lut_amount", (0.0, 1.0)),
    ):
        v = cfg[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errors.append(f"PLUGINS[{k!r}] = {v!r} must be a number in {lo:g}..{hi:g}")
        elif not lo <= float(v) <= hi:
            cfg[k] = min(hi, max(lo, float(v)))

    # Validate LUT path if given
    lut = cfg.get("lut")
    if lut is not None and not isinstance(lut, str):
        errors.append(f"PLUGINS['lut'] = {lut!r} must be a path to a .cube LUT file")
    elif isinstance(lut, str) and lut.endswith(".cube") and not os.path.isfile(lut):
        # Also allow looking inside luts/<name>
        alt = os.path.join("luts", lut)
        if os.path.isfile(alt):
            cfg["lut"] = alt
        else:
            errors.append(f"PLUGINS['lut'] = {lut!r} not found (put the .cube file in the project folder or luts/)")

    return cfg, errors


def problems(T):
    """Return list of validation errors for preflight.py."""
    _, errs = resolve(T)
    return errs


def get(T):
    """Resolve active plugin config (exits with readable message if invalid)."""
    cfg, errs = resolve(T)
    if errs:
        import sys
        sys.exit("timeline.py PLUGINS/AUDIO_FX has %d problem%s:\n  - %s" % (
            len(errs), "" if len(errs) == 1 else "s", "\n  - ".join(errs)))
    return cfg


def is_active(cfg):
    """True when at least one visual plugin is turned on."""
    return bool(
        cfg["halation"] > 0
        or cfg["deep_glow"]
        or cfg["hvh_shake"] > 0
        or cfg["anamorphic_flare"] > 0
        or cfg["prism_ca"] > 0
        or cfg["shockwave"] > 0
        or cfg["edge_glow"]
        or cfg["glitch"]
        or cfg["flicker"] > 0
        or cfg["ghost_trail"] > 0
        or cfg["clarity"] > 0
        or cfg["selective_focus"] > 0
        or abs(cfg["optics_warp"]) > 1e-4
        or cfg["lut"]
        or cfg["hitmarker_fx"]
        or cfg["kill_counter"]
        or cfg["audio_bars"]
        or cfg["text_behind_subject"]
        or cfg["depth_bokeh"] > 0
    )


def catalog():
    lines = ["=== Edit Plugin Engine (editing-gameplay-montages) ===", "", "FX_PRESET bundles:"]
    for name, bundle in FX_PRESETS.items():
        keys = [k for k in bundle if k != "audio_fx"]
        lines.append(f"  {name:<18} {', '.join(keys) or '(plain render)'}")
    lines += ["", "Visual / AI plugins (PLUGINS dict):"]
    for k, doc in VALID_PLUGINS.items():
        lines.append(f"  {k:<20} {doc}")
    lines += ["", "Transitions (segment tin):"]
    lines.append("  " + ", ".join(VALID_TRANSITIONS))
    lines += ["", "Kinetic text animations (TEXT_ANIM):"]
    lines.append("  " + ", ".join(VALID_TEXT_ANIMS))
    lines += ["", "Audio FX plugins (AUDIO_FX dict):"]
    for k, doc in VALID_AUDIO_FX.items():
        lines.append(f"  {k:<20} {doc}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(catalog())
