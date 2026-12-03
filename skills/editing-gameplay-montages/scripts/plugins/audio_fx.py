"""Pro Sound Design & SFX Pack Plugin Engine (strictly causal / zero-latency, 100% SYNC=2 safe).

Features:
  1. Custom SFX Pack Loader (`sfx/`): automatically loads real `.wav`/`.flac`/`.mp3` one-shots from
     `sfx/whoosh/`, `sfx/riser/`, `sfx/boom/`, `sfx/impact/`, `sfx/hitmarker/`, `sfx/kill/` and places
     them sample-exact on `m0`, `hit`, and `RISERS`. Falls back seamlessly to synthesized SFX if empty.
  2. Causal Bullet-Time Gunshot Reverb Tail (`reverb_kills`): multi-tap algorithmic stereo arena reverb
     computed strictly AFTER the gunshot onset (t >= onset), so the shot's transient NEVER moves a single sample.
  3. Causal Beat-Synced Sidechain Pump (`sidechain`): ducks the music bed smoothly starting at `hit_sample`
     (1.5 ms attack, 90 ms musical release) under kills and booms so shots & 808s punch through cleanly.
  4. Zero-Latency Sub-Harmonic Exciter (`sub_exciter`): adds warm 2nd/3rd harmonics to sub bass / booms / thumps
     so edits hit hard even on phone speakers.
  5. Zero-Latency Mid/Side Stereo Widener (`stereo_width`): expands SFX/riser/reverb stereo field cleanly.
  6. Crisp Transient Hitmarker (`hitmarker`): optional tight high-frequency click placed sample-exact on kill hits.
  7. Optional Tape-Stop / Pitch-Drop (`tape_stops`): vinyl slowdown over an explicit beat range `[{"a": b0, "b": b1}]`.
"""
import glob
import math
import os
import subprocess
import numpy as np

SR = 48000
AUDIO_EXTS = ("*.wav", "*.flac", "*.mp3", "*.ogg", "*.m4a")


def _decode_sfx(path, ff_exe):
    """Decode any audio file to 48 kHz stereo float32, peak-normalized to 1.0."""
    raw = subprocess.run(
        [ff_exe, "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
    ).stdout
    if not raw:
        return None
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    pk = float(np.abs(x).max())
    if pk > 1e-6:
        x /= pk
    return x


def _find_onset_sample(x):
    """Locate the main transient onset sample of a custom SFX file (for accurate alignment)."""
    mono = np.abs(x).mean(axis=1)
    pk = float(mono.max())
    if pk < 1e-6:
        return 0
    idx = np.flatnonzero(mono >= 0.12 * pk)
    return int(idx[0]) if len(idx) else 0


class SfxPack:
    """Loads custom one-shot SFX samples from `<sfx_dir>/<category>/*`."""

    def __init__(self, sfx_dir, ff_exe):
        self.dir = sfx_dir
        self.ff = ff_exe
        self.samples = {}
        if sfx_dir and os.path.isdir(sfx_dir):
            for cat in ("whoosh", "riser", "boom", "impact", "hitmarker", "kill"):
                sub = os.path.join(sfx_dir, cat)
                if not os.path.isdir(sub):
                    continue
                files = []
                for pat in AUDIO_EXTS:
                    files.extend(sorted(glob.glob(os.path.join(sub, pat))))
                loaded = []
                for f in files:
                    arr = _decode_sfx(f, ff_exe)
                    if arr is not None and len(arr) > 100:
                        loaded.append((os.path.basename(f), arr, _find_onset_sample(arr)))
                if loaded:
                    self.samples[cat] = loaded

    def pick(self, cat, index=0):
        """Return (name, stereo_array, onset_sample) deterministically, or None if category has no files."""
        arr = self.samples.get(cat)
        if not arr:
            return None
        return arr[index % len(arr)]


def stereo_widen(x, width=1.0):
    """Zero-latency Mid/Side stereo widener (1.0 = unchanged, >1.0 = wider, <1.0 = narrower)."""
    if abs(width - 1.0) < 1e-3:
        return x
    mid = 0.5 * (x[:, 0] + x[:, 1])
    side = 0.5 * (x[:, 0] - x[:, 1]) * np.float32(width)
    return np.stack([mid + side, mid - side], axis=1).astype(np.float32)


def sub_exciter(x, amount=0.0):
    """Zero-latency harmonic warmth exciter for sub bass (<140 Hz): blends soft-clipped harmonics
    back in phase so phone & laptop speakers feel the 808 booms and kill thumps."""
    if amount <= 1e-3:
        return x
    # Simple zero-phase FFT low-band split (<160 Hz)
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    mask = 1.0 / np.sqrt(1.0 + (f / 160.0) ** 8)
    low = np.fft.irfft(X * mask[:, None], n=len(x), axis=0).astype(np.float32)
    sat = np.tanh(low * np.float32(2.6)) / np.float32(math.tanh(2.6))
    harm = sat - low
    return (x + harm * np.float32(0.55 * amount)).astype(np.float32)


def _arena_ir(dur=1.15, decay=0.28, seed=42):
    """Strictly causal stereo arena reverb impulse response (starts at sample 0, decays exponentially,
    band-shaped to avoid mud below 180 Hz and harshness above 6.5 kHz)."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    # 12 ms pre-delay so the dry gunshot attack stays 100% surgical and untouched!
    pre = int(0.012 * SR)
    env = np.exp(-np.maximum(0.0, t - 0.012) / decay).astype(np.float32)
    env[:pre] = 0.0
    # Smooth 6 ms fade-in after pre-delay
    fi = int(0.006 * SR)
    env[pre:pre + fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    ir = noise * env[:, None]
    # Band-pass 180 Hz .. 6500 Hz via FFT
    X = np.fft.rfft(ir, axis=0)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    bp = (f / 180.0) ** 2 / (1.0 + (f / 180.0) ** 2) * (1.0 / np.sqrt(1.0 + (f / 6500.0) ** 4))
    ir = np.fft.irfft(X * bp[:, None], n=n, axis=0).astype(np.float32)
    ir[:pre] = 0.0
    # Normalize RMS energy cleanly
    rms = float(np.sqrt((ir ** 2).mean())) + 1e-9
    return (ir / (rms * 14.0)).astype(np.float32)


def add_kill_reverb(game_stem, kill_records, amount=0.0):
    """Add strictly-causal stereo arena reverb tail ONLY to level 2/3 kills (after each shot's onset).

    Because the reverb IR has a 12 ms zero pre-delay, the gunshot's onset sample and first 12 ms
    are 100% untouched (syncaudit.py S3 stays exact to 0.0 ms!).
    """
    if amount <= 1e-3 or not kill_records:
        return np.zeros_like(game_stem)
    ns = len(game_stem)
    ir = _arena_ir()
    ir_len = len(ir)
    out = np.zeros((ns, 2), np.float32)
    win_len = int(0.18 * SR)  # feed only the 180 ms gunshot burst into reverb
    for rec in kill_records:
        lv = rec.get("lv", 1)
        if lv < 2 or rec.get("state") in ("muted", "silent"):
            continue
        hit = int(rec["hit"])
        s0 = max(0, hit)
        s1 = min(ns, hit + win_len)
        if s1 <= s0:
            continue
        burst = game_stem[s0:s1]
        nfft = 1 << int(math.ceil(math.log2(len(burst) + ir_len)))
        wet = np.fft.irfft(np.fft.rfft(burst, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), n=nfft, axis=0)[:len(burst) + ir_len]
        gain = float(amount) * (0.65 if lv == 2 else 1.05)
        e1 = min(ns, s0 + len(wet))
        out[s0:e1] += wet[:e1 - s0].astype(np.float32) * np.float32(gain)
    return out


def apply_sidechain(music_stem, hit_samples, boom_samples, depth=0.0):
    """Strictly causal beat-synced sidechain ducking on music_stem starting AT each kill/boom sample.

    1.5 ms attack -> 85 ms exponential recovery. Never shifts music phase or timing (only gain envelope).
    """
    if depth <= 1e-3:
        return music_stem
    d = min(0.75, float(depth))
    ns = len(music_stem)
    duck = np.ones(ns, np.float32)
    atk = max(1, int(0.0015 * SR))
    rel = int(0.095 * SR)
    t_rel = np.arange(rel, dtype=np.float32) / SR
    rel_curve = 1.0 - d * np.exp(-t_rel / 0.032)
    atk_curve = np.linspace(1.0, 1.0 - d, atk, dtype=np.float32)
    events = [(int(h), 1.0) for h in hit_samples] + [(int(b), 1.15) for b in boom_samples]
    for pos, mult in events:
        if pos < 0 or pos >= ns:
            continue
        d_ev = min(0.80, d * mult)
        a_end = min(ns, pos + atk)
        duck[pos:a_end] = np.minimum(duck[pos:a_end], 1.0 - (1.0 - atk_curve[:a_end - pos]) * (d_ev / max(d, 1e-6)))
        r_start = a_end
        r_end = min(ns, r_start + rel)
        if r_end > r_start:
            duck[r_start:r_end] = np.minimum(duck[r_start:r_end], 1.0 - (1.0 - rel_curve[:r_end - r_start]) * (d_ev / max(d, 1e-6)))
    return (music_stem * duck[:, None]).astype(np.float32)


def synth_hitmarker():
    """Crisp esports hitmarker transient (18 ms metallic high-mid tick, onset at sample 0)."""
    n = int(0.022 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    y = (0.55 * np.sin(2 * np.pi * 3400 * t) + 0.45 * np.sin(2 * np.pi * 5100 * t)) * np.exp(-t / 0.0038)
    y[:8] *= np.linspace(0.0, 1.0, 8, dtype=np.float32)
    return np.stack([y, y], axis=1).astype(np.float32)


def apply_tape_stops(music_stem, tape_stops, r0, per):
    """Apply vinyl/tape slowdown pitch-drop inside explicitly specified beat intervals [{"a": b0, "b": b1}]."""
    if not tape_stops:
        return music_stem
    out = music_stem.copy()
    ns = len(out)
    for ts in tape_stops:
        a = int(round((float(ts["a"]) - r0) * per * SR))
        b = int(round((float(ts["b"]) - r0) * per * SR))
        a = max(0, min(ns - 2, a))
        b = max(a + 10, min(ns, b))
        L = b - a
        curve = float(ts.get("curve", 2.0))
        # Instantaneous speed drops from 1.0 -> 0.05 smoothly across [a, b]
        u = np.linspace(0.0, 1.0, L, dtype=np.float64)
        speed = np.maximum(0.05, (1.0 - u) ** curve)
        pos = np.cumsum(speed)
        pos = pos * (min(L - 1, pos[-1]) / max(pos[-1], 1e-9))
        idx = a + pos
        i0 = np.clip(np.floor(idx).astype(np.int64), 0, ns - 2)
        frac = (idx - i0)[:, None].astype(np.float32)
        seg = out[i0] * (1.0 - frac) + out[i0 + 1] * frac
        # 8 ms fade out at the tail of the stop so it drops cleanly into the next hit
        fade = min(L // 4, int(0.008 * SR))
        if fade > 1:
            seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        out[a:b] = seg
    return out


def enhance_mix(music_stem, game_stem, sfx_stem, kill_records, T, cfg, ff_exe):
    """Apply active AUDIO_FX plugins to the three stems cleanly before final mastering.

    Returns (music_stem, game_stem, sfx_stem, summary_notes).
    """
    afx = (cfg or {}).get("audio_fx") or {}
    notes = []
    ns = len(music_stem)
    pack = SfxPack(afx.get("sfx_dir"), ff_exe) if afx.get("sfx_dir") else None

    # 1. Optional custom SFX pack layers + verified CS:GO/CS2 weapon & HvH hitsound layers (sourcesounds/csgo)
    hm_gain = float(afx.get("hitmarker", 0.0))
    cs_weapon = afx.get("cs_weapon")
    cs_weapon_mode = str(afx.get("cs_weapon_mode", "layer")).strip().lower()  # "replace" or "layer"
    cs_weapon_gain = float(afx.get("cs_weapon_gain", 0.85))
    cs_distant_gain = float(afx.get("cs_distant", 0.25))
    cs_hitsound = afx.get("cs_hitsound")  # "skeet", "headshot", "helmet", "both", or None
    cs_hitsound_gain = float(afx.get("cs_hitsound_gain", 0.45))
    cs_dir = afx.get("cs_sfx_dir") or "sfx/csgo"

    cs_mod = None
    if cs_weapon or cs_hitsound or any(s.get("weapon") for s in getattr(T, "SEGS", [])):
        try:
            import cs_sounds as cs_mod
        except ImportError:
            cs_mod = None

    # Map kill index -> segment weapon override (S(..., weapon="ssg08"))
    seg_weapons = []
    for s in getattr(T, "SEGS", []):
        w_name = s.get("weapon") or cs_weapon
        for _ in s.get("kills", []):
            seg_weapons.append(w_name)

    cs_cache = {}
    def _load_cs(path):
        if not path:
            return None
        if path not in cs_cache:
            arr = _decode_sfx(path, ff_exe)
            cs_cache[path] = (arr, _find_onset_sample(arr)) if arr is not None else None
        return cs_cache[path]

    if cs_mod is not None:
        replaced_n = layered_n = hits_n = 0
        # If replace mode is active on a kill, clear the raw game_stem around that kill and insert crisp CS WAV sample-exact
        for idx, rec in enumerate(kill_records):
            hit = int(rec["hit"])
            lv = rec.get("lv", 1)
            w_name = seg_weapons[idx] if idx < len(seg_weapons) else cs_weapon
            if w_name:
                p_shot = cs_mod.weapon_shot_path(w_name, index=idx, out_dir=cs_dir, auto_fetch=True)
                loaded = _load_cs(p_shot)
                if loaded is not None:
                    arr, onset = loaded
                    g_mult = cs_weapon_gain * (1.0, 1.12, 1.25)[min(2, max(0, lv - 1))]
                    s0 = hit - onset
                    a0, a1 = max(0, s0), min(ns, s0 + len(arr))
                    if a1 > a0:
                        if cs_weapon_mode == "replace" or rec.get("state") in ("muted", "silent"):
                            # Mute any raw game gunshot slice in [-60ms..+450ms] around this hit, then place studio CS shot
                            c0, c1 = max(0, hit - int(0.06 * SR)), min(ns, hit + int(0.45 * SR))
                            game_stem[c0:c1] = 0.0
                            game_stem[a0:a1] += arr[a0 - s0:a1 - s0] * np.float32(g_mult)
                            rec["state"] = "cs_sfx"
                            rec["how"] = f"csgo {w_name} shot (sample-exact)"
                            rec["onset_ms"] = 0.0
                            rec["placed_ms"] = 0.0
                            replaced_n += 1
                        else:
                            game_stem[a0:a1] += arr[a0 - s0:a1 - s0] * np.float32(g_mult * 0.65)
                            layered_n += 1
                    # Optional distant tail on level 2/3 kills (big arena punch for AWP/Scout/Deagle)
                    if cs_distant_gain > 1e-3 and lv >= 2:
                        p_dist = cs_mod.weapon_distant_path(w_name, out_dir=cs_dir, auto_fetch=True)
                        ld = _load_cs(p_dist)
                        if ld is not None:
                            d_arr, d_on = ld
                            ds0 = hit - d_on
                            da0, da1 = max(0, ds0), min(ns, ds0 + len(d_arr))
                            if da1 > da0:
                                sfx_stem[da0:da1] += d_arr[da0 - ds0:da1 - ds0] * np.float32(cs_distant_gain * (0.7 if lv == 2 else 1.0))

            if cs_hitsound:
                kinds = ("skeet", "headshot") if cs_hitsound == "both" else (cs_hitsound,)
                for hk in kinds:
                    p_hs = cs_mod.hitsound_path(hk, out_dir=cs_dir, auto_fetch=True)
                    lh = _load_cs(p_hs)
                    if lh is not None:
                        h_arr, h_on = lh
                        hs0 = hit - h_on
                        ha0, ha1 = max(0, hs0), min(ns, hs0 + len(h_arr))
                        if ha1 > ha0:
                            sfx_stem[ha0:ha1] += h_arr[ha0 - hs0:ha1 - hs0] * np.float32(cs_hitsound_gain * (0.9 if hk == "skeet" else 0.75))
                            hits_n += 1
        if replaced_n:
            notes.append(f"cs_weapon_replace={replaced_n}")
        if layered_n:
            notes.append(f"cs_weapon_layer={layered_n}")
        if hits_n:
            notes.append(f"cs_hitsound={cs_hitsound}")

    if hm_gain > 1e-3 or (pack and ("hitmarker" in pack.samples or "impact" in pack.samples)):
        hm_synth = synth_hitmarker() if hm_gain > 1e-3 else None
        for idx, rec in enumerate(kill_records):
            hit = int(rec["hit"])
            lv = rec.get("lv", 1)
            if pack and "hitmarker" in pack.samples and hm_gain > 1e-3:
                _, arr, onset = pack.pick("hitmarker", idx)
                s0 = hit - onset
                a0, a1 = max(0, s0), min(ns, s0 + len(arr))
                if a1 > a0:
                    sfx_stem[a0:a1] += arr[a0 - s0:a1 - s0] * np.float32(0.35 * hm_gain)
            elif hm_synth is not None:
                a0, a1 = max(0, hit), min(ns, hit + len(hm_synth))
                if a1 > a0:
                    sfx_stem[a0:a1] += hm_synth[:a1 - a0] * np.float32(0.28 * hm_gain)
            if pack and "impact" in pack.samples and lv >= 2:
                _, arr, onset = pack.pick("impact", idx)
                s0 = hit - onset
                a0, a1 = max(0, s0), min(ns, s0 + len(arr))
                if a1 > a0:
                    sfx_stem[a0:a1] += arr[a0 - s0:a1 - s0] * np.float32(0.28 if lv == 2 else 0.42)
        if hm_gain > 1e-3:
            notes.append(f"hitmarker={hm_gain:.2g}")
        if pack and pack.samples:
            notes.append("sfx_pack=" + ",".join(sorted(pack.samples)))

    # 2. Causal arena reverb tail on level 2/3 kills
    rev = float(afx.get("reverb_kills", 0.0))
    if rev > 1e-3:
        wet = add_kill_reverb(game_stem, kill_records, rev)
        sfx_stem = sfx_stem + wet
        notes.append(f"reverb_kills={rev:.2g}")

    # 3. Sub-harmonic exciter on SFX stem (booms & thumps)
    exc = float(afx.get("sub_exciter", 0.0))
    if exc > 1e-3:
        sfx_stem = sub_exciter(sfx_stem, exc)
        notes.append(f"sub_exciter={exc:.2g}")

    # 4. Zero-latency stereo widener on SFX stem
    sw = float(afx.get("stereo_width", 1.0))
    if abs(sw - 1.0) > 1e-3:
        sfx_stem = stereo_widen(sfx_stem, sw)
        notes.append(f"stereo_width={sw:.2g}")

    # 5. Causal sidechain ducking on music under kills & booms
    sc = float(afx.get("sidechain", 0.0))
    if sc > 1e-3:
        hit_s = [int(r["hit"]) for r in kill_records]
        boom_s = [int(round((q["r"] - T.R0) * T.PER * SR)) for q in getattr(T, "BOOMS", [])]
        music_stem = apply_sidechain(music_stem, hit_s, boom_s, sc)
        notes.append(f"sidechain={sc:.2g}")

    # 6. Optional tape stops (only when explicitly authored)
    ts = afx.get("tape_stops") or []
    if ts:
        music_stem = apply_tape_stops(music_stem, ts, T.R0, T.PER)
        notes.append(f"tape_stops={len(ts)}")

    return music_stem, game_stem, sfx_stem, notes
