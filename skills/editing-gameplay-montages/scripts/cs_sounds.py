"""Fetch and manage verified Counter-Strike weapon, headshot, and HvH hitsound WAVs from github.com/sourcesounds/csgo.

Downloads clean, studio-quality WAVs once into `sfx/csgo/` (or a custom directory) so `audio.py`
and `plugins/audio_fx.py` can layer or replace gunshots sample-exact on every kill hit — essential for
CS2 HvH highlights (Scout / SCAR-20 / G3SG1 / AWP / Deagle / R8 Revolver / Zeus / AK-47 / M4A1-S)
where demos are often recorded muted, in thirdperson, or over heavy music.

Usage:
  python cs_sounds.py list                         # list every verified weapon & hitsound key
  python cs_sounds.py fetch hvh                    # download the core CS2 HvH pack (ssg08, scar20, g3sg1, awp, deagle, revolver, taser, ak47, skeet hitsound, headshot dinks)
  python cs_sounds.py fetch ssg08 awp skeet        # download specific weapons / hitsounds
  python cs_sounds.py fetch all                    # download all mapped CS weapons + hitsounds
"""
import argparse
import os
import sys
import urllib.request

RAW_BASE = "https://raw.githubusercontent.com/sourcesounds/csgo/master/"

# Every path below was verified directly against the sourcesounds/csgo master tree.
WEAPONS = {
    "ssg08": {
        "shots": ["sound/weapons/ssg08/ssg08_01.wav", "sound/weapons/ssg08/ssg08-1.wav"],
        "distant": "sound/weapons/ssg08/ssg08_distant.wav",
        "bolt": ["sound/weapons/ssg08/ssg08_boltback.wav", "sound/weapons/ssg08/ssg08_boltforward.wav"],
        "zoom": "sound/weapons/ssg08/zoom.wav",
    },
    "scar20": {
        "shots": ["sound/weapons/scar20/scar20_01.wav", "sound/weapons/scar20/scar20_02.wav", "sound/weapons/scar20/scar20_03.wav"],
        "distant": "sound/weapons/scar20/scar20_distant_01.wav",
        "zoom": "sound/weapons/scar20/zoom.wav",
    },
    "g3sg1": {
        "shots": ["sound/weapons/g3sg1/g3sg1_01.wav", "sound/weapons/g3sg1/g3sg1_02.wav", "sound/weapons/g3sg1/g3sg1_03.wav"],
        "distant": "sound/weapons/g3sg1/g3sg1_distant_01.wav",
        "zoom": "sound/weapons/g3sg1/zoom.wav",
    },
    "awp": {
        "shots": ["sound/weapons/awp/awp_01.wav", "sound/weapons/awp/awp_02.wav"],
        "distant": "sound/weapons/awp/awp_distant.wav",
        "bolt": ["sound/weapons/awp/awp_boltback.wav", "sound/weapons/awp/awp_boltforward.wav"],
        "zoom": "sound/weapons/awp/zoom.wav",
    },
    "deagle": {
        "shots": ["sound/weapons/deagle/deagle_01.wav", "sound/weapons/deagle/deagle_02.wav"],
        "distant": "sound/weapons/deagle/deagle-1-distant.wav",
    },
    "revolver": {
        "shots": ["sound/weapons/revolver/revolver-1_01.wav"],
        "distant": "sound/weapons/revolver/revolver-1_distant.wav",
    },
    "ak47": {
        "shots": ["sound/weapons/ak47/ak47_01.wav", "sound/weapons/ak47/ak47-1.wav"],
        "distant": "sound/weapons/ak47/ak47_distant.wav",
    },
    "m4a1s": {
        "shots": ["sound/weapons/m4a1/m4a1_silencer_01.wav"],
        "distant": "sound/weapons/m4a1/m4a1_silencer_distant.wav",
    },
    "m4a4": {
        "shots": ["sound/weapons/m4a1/m4a1_01.wav", "sound/weapons/m4a1/m4a1_02.wav"],
        "distant": "sound/weapons/m4a1/m4a1_distant_01.wav",
    },
    "usp": {
        "shots": ["sound/weapons/usp/usp_01.wav", "sound/weapons/usp/usp_02.wav"],
        "distant": "sound/weapons/usp/usp1-distant.wav",
    },
    "elite": {
        "shots": ["sound/weapons/elite/elites_01.wav", "sound/weapons/elite/elites_02.wav"],
        "distant": "sound/weapons/elite/elite-1-distant.wav",
    },
    "fiveseven": {
        "shots": ["sound/weapons/fiveseven/fiveseven_01.wav"],
        "distant": "sound/weapons/fiveseven/fiveseven-1-distant.wav",
    },
    "p250": {
        "shots": ["sound/weapons/p250/p250_01.wav"],
        "distant": "sound/weapons/p250/p250_distant_01.wav",
    },
    "tec9": {
        "shots": ["sound/weapons/tec9/tec9_02.wav", "sound/weapons/tec9/tec9-1.wav"],
        "distant": "sound/weapons/tec9/tec9_distant_01.wav",
    },
    "taser": {
        "shots": ["sound/weapons/taser/taser_shoot.wav"],
        "distant": "sound/weapons/taser/taser_hit.wav",
    },
    "knife": {
        "shots": ["sound/weapons/knife/knife_stab.wav", "sound/weapons/knife/knife_hit1.wav"],
    },
}

HITSOUNDS = {
    # The iconic gamesense / skeet.cc HvH hitsound (Valve's arena_switch_press_02.wav)
    "skeet":    "sound/buttons/arena_switch_press_02.wav",
    "headshot": "sound/player/headshot1.wav",
    "headshot2": "sound/player/headshot2.wav",
    "helmet":   "sound/player/bhit_helmet-1.wav",
}

ALIASES = {
    "scout": "ssg08",
    "ssg": "ssg08",
    "auto": "scar20",
    "scar": "scar20",
    "g3": "g3sg1",
    "dak": "g3sg1",
    "r8": "revolver",
    "duals": "elite",
    "dualies": "elite",
    "zeus": "taser",
    "ak": "ak47",
    "m4": "m4a4",
    "m4s": "m4a1s",
    "m4a1": "m4a1s",
    "usps": "usp",
    "gamesense": "skeet",
    "dink": "headshot",
    "hs": "headshot",
}

HVH_CORE = ("ssg08", "scar20", "g3sg1", "awp", "deagle", "revolver", "elite", "taser", "ak47", "usp", "knife")


def normalize_weapon(name):
    if not name:
        return None
    k = str(name).strip().lower().replace("-", "").replace(" ", "").replace("_", "")
    return ALIASES.get(k, k)


def _download(rel_path, out_dir):
    dst = os.path.join(out_dir, rel_path.replace("/", os.sep))
    if os.path.isfile(dst) and os.path.getsize(dst) > 100:
        return dst, False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    url = RAW_BASE + rel_path
    tmp = dst + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "editing-gameplay-montages/2.0"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(tmp, "wb") as out:
        out.write(resp.read())
    os.replace(tmp, dst)
    return dst, True


def local_path(rel_path, out_dir="sfx/csgo", auto_fetch=True):
    """Return local path to a sourcesounds/csgo WAV, downloading it once if missing and auto_fetch=True."""
    dst = os.path.join(out_dir, rel_path.replace("/", os.sep))
    if os.path.isfile(dst) and os.path.getsize(dst) > 100:
        return dst
    if not auto_fetch:
        return None
    try:
        p, _ = _download(rel_path, out_dir)
        return p
    except Exception as e:
        print(f"cs_sounds: could not download {rel_path}: {e}", file=sys.stderr, flush=True)
        return None


def weapon_shot_path(weapon, index=0, out_dir="sfx/csgo", auto_fetch=True):
    """Return local WAV path for a weapon shot (cycling variants deterministically by index)."""
    w = normalize_weapon(weapon)
    spec = WEAPONS.get(w)
    if not spec:
        return None
    shots = spec["shots"]
    return local_path(shots[index % len(shots)], out_dir=out_dir, auto_fetch=auto_fetch)


def weapon_distant_path(weapon, out_dir="sfx/csgo", auto_fetch=True):
    """Return local WAV path for the distant tail layer of a weapon (or None)."""
    w = normalize_weapon(weapon)
    spec = WEAPONS.get(w)
    if not spec or not spec.get("distant"):
        return None
    return local_path(spec["distant"], out_dir=out_dir, auto_fetch=auto_fetch)


def hitsound_path(kind="skeet", out_dir="sfx/csgo", auto_fetch=True):
    """Return local WAV path for a CS hitsound ('skeet', 'headshot', 'headshot2', 'helmet')."""
    k = normalize_weapon(kind)
    rel = HITSOUNDS.get(k)
    if not rel:
        return None
    return local_path(rel, out_dir=out_dir, auto_fetch=auto_fetch)


def fetch_pack(names, out_dir="sfx/csgo"):
    """Download one or more weapons / hitsounds ('hvh', 'all', or individual keys)."""
    want_weapons = []
    want_hits = []
    for raw in names:
        k = normalize_weapon(raw)
        if k == "hvh":
            want_weapons.extend(HVH_CORE)
            want_hits.extend(HITSOUNDS.keys())
        elif k == "all":
            want_weapons.extend(WEAPONS.keys())
            want_hits.extend(HITSOUNDS.keys())
        elif k in WEAPONS:
            want_weapons.append(k)
        elif k in HITSOUNDS:
            want_hits.append(k)
        else:
            print(f"cs_sounds: unknown weapon/sound {raw!r} (run 'python cs_sounds.py list')", file=sys.stderr)

    rels = []
    for w in dict.fromkeys(want_weapons):
        spec = WEAPONS[w]
        rels.extend(spec["shots"])
        if spec.get("distant"):
            rels.append(spec["distant"])
        rels.extend(spec.get("bolt", []))
        if spec.get("zoom"):
            rels.append(spec["zoom"])
    for h in dict.fromkeys(want_hits):
        rels.append(HITSOUNDS[h])

    downloaded = cached = failed = 0
    for rel in dict.fromkeys(rels):
        try:
            _, is_new = _download(rel, out_dir)
            if is_new:
                downloaded += 1
            else:
                cached += 1
        except Exception as e:
            failed += 1
            print(f"  FAIL {rel}: {e}", file=sys.stderr)
    print(f"cs_sounds -> {os.path.abspath(out_dir)}: {downloaded} downloaded, {cached} already cached, {failed} failed")
    return failed == 0


def main():
    ap = argparse.ArgumentParser(description="CS:GO/CS2 weapon & HvH hitsound fetcher (github.com/sourcesounds/csgo)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list all available weapons, aliases, and hitsounds")

    pf = sub.add_parser("fetch", help="download sounds into sfx/csgo/")
    pf.add_argument("items", nargs="+", help="hvh, all, or weapon/hitsound names (e.g. ssg08 scar20 awp deagle skeet headshot)")
    pf.add_argument("--out", default="sfx/csgo")

    a = ap.parse_args()
    if a.cmd == "list":
        print("Weapons:", ", ".join(sorted(WEAPONS)))
        print("HvH core pack ('hvh'):", ", ".join(HVH_CORE))
        print("Hitsounds:", ", ".join(sorted(HITSOUNDS)))
        print("Aliases:", ", ".join(f"{k}->{v}" for k, v in sorted(ALIASES.items())))
    else:
        ok = fetch_pack(a.items, out_dir=a.out)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
