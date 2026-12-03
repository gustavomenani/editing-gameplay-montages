"""Lyric words on screen, in the style of the reference: heavy condensed caps (Impact), letters popping in in
random order (white flash + colour split on the pop), metallic gradient fill, soft
glow, held while the word is sung, then a quick fade. Composited in linear light, before the transition
blur, so a whip blurs the word together with the footage.

Size, by the user's rule ("a letra sempre deve ficar no meio da tela centralizada e nao muito grande tampando tudo, mas com um
tamanho consideravel"): caps of 226 px (the red intro words) / 202 px (the others) on the exact middle of the 1920x1080 frame,
i.e. 21 / 19 % of its height, and the widest word at 70 % of the frame width (frame.py). Caps of 280 / 250 px, a 9-letter word over 86 %
of the width, were "muito grande". Vertical frame (timeline FRAME = "vertical", frame.py): the same words on the exact middle of the
1080x1920 canvas, i.e. over the middle of the gameplay window, caps at frame.CAP_K of the horizontal ones, never wider than 70 % of 1080.

Ducking: the crosshair, i.e. the enemy, is on the same centre. A word steps back while a kill plays and stays back until the body
is down (`duck_death`, at most `duck_max` beats after the shot; DEATH source frames after the shot, 22 by default: deathstrip.py
measures 18-28), lighter for a short word, which covers less of the enemy.

Timing (T.TEXT starts are the sung attacks, musical beats): the first letter appears on T.nearest_frame(start) - T.HIT_LEAD, the picture
leading its sound like a shot's flash does, and every letter is on by T.nearest_frame(start): the whole word is legible on that frame (the
letters share the HIT_LEAD frames in a fixed random order). The kill duck keeps reading T.KILLS (the beats the shots are shown on).

Per-project changes of a style: STYLE_OVERRIDES = {"gold": dict(strength=0.76, ...)} in timeline.py (absent = the defaults here; keys
of a style below, `cap` in horizontal px: it is scaled by CAP_K in the vertical frame).

T.TEXT = [(beat_in, beat_out, "WORD", style)], style in STYLES.  draw(canvas, n, r) paints frame n in place."""
import math, os
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
import timeline as T

_FONTS = [
    os.environ.get("IMPACT_FONT") or "",
    os.path.join("fonts", "Anton-Regular.ttf"),
    os.path.join("fonts", "BebasNeue-Regular.ttf"),
    os.path.join("fonts", "impact.ttf"),
    os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "impact.ttf"),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts", "impact.ttf"),
    "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
    "/usr/share/fonts/truetype/msttcorefonts/impact.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_CUSTOM_FONT = getattr(T, "TEXT_FONT", None)
if _CUSTOM_FONT:
    _FONTS = [_CUSTOM_FONT, os.path.join("fonts", _CUSTOM_FONT)] + _FONTS
FONT = next((f for f in _FONTS if f and os.path.exists(f)), _FONTS[4])
if not os.path.exists(FONT):
    raise SystemExit(f"textfx.py: no heavy condensed font found (tried IMPACT_FONT, fonts/, Windows Fonts, Linux system fonts). "
                     "Install Impact, put a .ttf in fonts/, or set IMPACT_FONT / TEXT_FONT.")
import frame
W, H = frame.W, frame.H
GAMMA = 2.2
MAXW = frame.WORD_MAXW
TEXT_ANIM = getattr(T, "TEXT_ANIM", None)
if TEXT_ANIM is None:
    try:
        import plugins as _pl
        TEXT_ANIM = _pl.get(T).get("text_anim", "pop")
    except Exception:
        TEXT_ANIM = "pop"
STYLES = {
    # Original styles (preserved byte-identical)
    "red":         dict(top=(255, 110, 96),  mid=(238, 32, 40),   bot=(120, 6, 16),    glow=(255, 28, 34),   glow_a=0.26, strength=0.80, ov=0.50, cap=frame.WORD_CAP_RED, cy=0.5, gloss=0.22),
    "gold":        dict(top=(255, 246, 190), mid=(250, 204, 92),  bot=(176, 110, 36),  glow=(255, 196, 90),  glow_a=0.08, strength=0.66, ov=0.62, cap=frame.WORD_CAP,     cy=0.5, gloss=0.14),
    "silver":      dict(top=(255, 255, 255), mid=(214, 222, 236), bot=(140, 150, 170), glow=(205, 222, 255), glow_a=0.07, strength=0.64, ov=0.62, cap=frame.WORD_CAP,     cy=0.5, gloss=0.12),
    "white":       dict(top=(255, 255, 255), mid=(250, 250, 250), bot=(222, 222, 230), glow=(255, 255, 255), glow_a=0.07, strength=0.62, ov=0.62, cap=frame.WORD_CAP,     cy=0.5, gloss=0.0),
    # Pro kinetic styles (neon, chrome, fire, ice, toxic)
    "neon_cyan":   dict(top=(215, 255, 255), mid=(45, 235, 255),  bot=(10, 115, 175),  glow=(30, 230, 255),  glow_a=0.32, strength=0.78, ov=0.45, cap=frame.WORD_CAP,     cy=0.5, gloss=0.25),
    "neon_purple": dict(top=(255, 210, 255), mid=(215, 65, 255),  bot=(95, 16, 165),   glow=(210, 50, 255),  glow_a=0.32, strength=0.78, ov=0.45, cap=frame.WORD_CAP,     cy=0.5, gloss=0.25),
    "chrome":      dict(top=(255, 255, 255), mid=(175, 195, 220), bot=(85, 98, 125),   glow=(215, 232, 255), glow_a=0.18, strength=0.76, ov=0.48, cap=frame.WORD_CAP,     cy=0.5, gloss=0.38),
    "fire":        dict(top=(255, 245, 165), mid=(255, 125, 25),  bot=(170, 22, 12),   glow=(255, 95, 18),   glow_a=0.30, strength=0.80, ov=0.46, cap=frame.WORD_CAP_RED, cy=0.5, gloss=0.24),
    "ice":         dict(top=(245, 252, 255), mid=(145, 215, 255), bot=(50, 120, 200),  glow=(125, 210, 255), glow_a=0.22, strength=0.72, ov=0.55, cap=frame.WORD_CAP,     cy=0.5, gloss=0.26),
    "toxic":       dict(top=(230, 255, 180), mid=(95, 255, 70),   bot=(18, 130, 32),   glow=(70, 255, 55),   glow_a=0.28, strength=0.76, ov=0.48, cap=frame.WORD_CAP,     cy=0.5, gloss=0.20),
}
# per-style behaviour that a project may change in STYLE_OVERRIDES; a style that sets none of these gets them
DEFAULTS = dict(
    duck=0.35,                        # how far a word steps back at a shot (a full-width word; see duck_scale), 0 = never
    duck_after=0.28,                  # beats after the shot it stays back, at least
    duck_death=True,                  # stay back until the enemy has fallen (DEATH source frames after the shot)
    duck_max=0.60,                    # ...but never more than this many beats after the shot (a slow fall can take two beats)
    shadow=(0, 7, 9, 0.12),           # (dx, dy, blur, strength) of the soft shadow under the letters, px at cap 226
)
_over = getattr(T, "STYLE_OVERRIDES", {})
for _k in _over:
    if _k not in STYLES:
        raise SystemExit(f"timeline.py: STYLE_OVERRIDES has {_k!r}, which is not a style (they are: {', '.join(STYLES)})")
for _k in STYLES:
    STYLES[_k] = {**DEFAULTS, **STYLES[_k], **_over.get(_k, {})}
for _st in STYLES.values():
    _st["cap"] = int(_st["cap"] * frame.CAP_K)                    # vertical: frame.CAP_K, TRUNCATED: user-rules.md lists 135 / 121 px (0.60 x
                                                                  # 226 = 135.6; round() gave 136, one px over the rule). cover.py's caps are set after this, in its own frame
PAD = 70                              # room around the word for glow / shadow
LP = 18                               # room around a letter for the colour split


def lin(c):
    return (np.asarray(c, np.float32) / 255.0) ** GAMMA


_f = ImageFont.truetype(FONT, 400)
_b = _f.getbbox("H")
CAPR = (_b[3] - _b[1]) / 400.0


def frame_of(beat):
    """The output frame nearest to a musical beat (the timeline's own rule)."""
    return T.nearest_frame(beat)


HIT_LEAD = int(T.HIT_LEAD)


DEATH = 22          # source frames after the shot in which the enemy falls (deathstrip.py: 18-28 on these clips)


def _death_ends():
    """Beat at which each kill's take reaches the shot frame + DEATH (or the take's end): the word stays stepped back
    that long, so the fall is seen through it even in slow motion."""
    out = []
    for k, lv, i in T.KILLS:
        s = T.SEGS[i]
        K = float(s["map"](k)[0])
        rs = np.linspace(k, s["r1"], 400)
        p = s["map"](rs)[0]
        j = np.searchsorted(p, K + DEATH)
        out.append((k, float(rs[min(j, len(rs) - 1)])))
    return out


DEATH_ENDS = _death_ends()


def duck(r, amount=0.35, after=0.28, death=True, cap=0.60):
    """The word steps back while a shot fires, so the kill itself stays readable. amount = how far it steps back
    (STYLES "duck"); after = beats after the shot it stays back (STYLES "duck_after"); death=True (STYLES "duck_death"): it
    stays back until the enemy has fallen (DEATH source frames after the shot); cap (STYLES "duck_max", beats): never longer
    than this after the shot. A slow-motion fall can take two beats: with kills every 1.5-2.5 beats an uncapped duck kept
    see-through words faint for most of their cues."""
    m = 0.0
    for k, kend in DEATH_ENDS:
        e = max(after, kend - k) if death else after
        if cap is not None:
            e = min(e, max(after, cap))
        d = r - k
        if -0.16 < d < e:
            m = max(m, T.ease((d + 0.16) / 0.06) * T.ease((e - d) / 0.08))
    return 1.0 - amount * m


class Cue:
    def __init__(self, j):
        self.a, self.b, self.word, style = T.TEXT[j]
        st = self.st = STYLES[style]
        nxt = T.TEXT[j + 1][0] if j + 1 < len(T.TEXT) else 1e9
        self.fade = min(0.36, max(0.08, nxt - self.b - 0.02))      # gone before the next word pops in
        self.n_word = frame_of(self.a)                  # the frame the whole word is legible on: the sung attack's nearest frame
        self.n_in = self.n_word - HIT_LEAD              # the first letter: HIT_LEAD frames before, like a shot's flash before its hit
        self.built = False
        rng = np.random.default_rng(1000 + j)
        letters = [i for i, ch in enumerate(self.word) if ch != " "]
        order = rng.permutation(len(letters))
        step = HIT_LEAD / float(max(1, len(letters) - 1))      # letters spread over the HIT_LEAD frames: every letter is on by n_word, one on n_in
        self.appear = {letters[q]: self.n_in + int(round(order[q] * step)) for q in range(len(letters))}
        self.n_settled = self.n_word + 3                       # the last letter's colour flash (ages 0..2) is over
        self.n_end = frame_of(self.b + self.fade) + 1

    def build(self):
        st, word = self.st, self.word
        size = st["cap"] / CAPR
        for _ in range(2):
            font = ImageFont.truetype(FONT, int(round(size)))
            track = st.get("track", 0.018) * size          # letter spacing (the cover's subtitle uses a wide one)
            xs, x = [], 0.0
            for ch in word:
                xs.append(x)
                x += font.getlength(ch) + track
            tot = x - track
            if tot <= st.get("maxw", MAXW):
                break
            size *= st.get("maxw", MAXW) / tot
        cap = self.cap = CAPR * size
        self.hb = hb = int(cap * 1.55) + 2 * PAD
        base = int(round(PAD + 0.42 * cap + cap))                                  # baseline inside the band (a whole row)
        self.y0 = int(round(st["cy"] * H + cap / 2)) - base                        # top of the band on the canvas: the caps' middle is on cy * H
        x0 = W / 2 - tot / 2
        # vertical gradient over the cap height, with a glossy band in the upper third
        yy = (np.arange(hb, dtype=np.float32) - (base - cap)) / cap
        t = np.clip(yy, 0, 1)[:, None]
        top, mid, bot = (np.asarray(st[c], np.float32) / 255.0 for c in ("top", "mid", "bot"))      # display values
        g = np.where(t < 0.48, top + (mid - top) * (t / 0.48), mid + (bot - mid) * ((t - 0.48) / 0.52)).astype(np.float32)
        gloss = st["gloss"] * np.exp(-((yy - 0.30) / 0.11) ** 2)[:, None] * (yy[:, None] < 0.47)
        self.grad = np.clip(g + gloss.astype(np.float32), 0, 1.2)[:, None, :]      # (hb, 1, 3)
        self.tiles = {}
        full = np.zeros((hb, W), np.float32)
        for i, ch in enumerate(word):
            if ch == " ":
                continue
            wt = int(math.ceil(font.getlength(ch))) + 2 * LP
            im = Image.new("L", (wt, hb), 0)
            ImageDraw.Draw(im).text((LP, base), ch, font=font, fill=255, anchor="ls")
            m = np.asarray(im, np.float32) / 255.0
            xt = int(round(x0 + xs[i])) - LP
            # bevel: a light rim on the upper edges, a darker one on the lower edges
            up = np.zeros_like(m); up[3:] = m[:-3]
            dn = np.zeros_like(m); dn[:-3] = m[3:]
            hi = np.clip(m - up, 0, 1)[:, :, None] * 0.22
            lo = np.clip(m - dn, 0, 1)[:, :, None] * 0.30
            col = np.clip(self.grad + hi, 0, 1.3) * (1 - lo)
            self.tiles[i] = (xt, m, (col * m[:, :, None]).astype(np.float32))
        # the user: "tem que centralizar a letra no meio da tela": the visible ink is centred exactly on W/2
        # (advance widths carry side bearings) and the caps on H/2 (cy above)
        lo = min(xt + int(np.argmax(m.max(0) > 0.5)) for xt, m, _ in self.tiles.values())
        hi = max(xt + m.shape[1] - 1 - int(np.argmax(m.max(0)[::-1] > 0.5)) for xt, m, _ in self.tiles.values())
        dx = int(round(W / 2.0 - (lo + hi + 1) / 2.0))
        self.tiles = {i: (xt + dx, m, c) for i, (xt, m, c) in self.tiles.items()}
        self.ink = (lo + dx, hi + dx)
        for xt, m, _ in self.tiles.values():
            wt = m.shape[1]
            a0, a1 = max(0, xt), min(W, xt + wt)
            full[:, a0:a1] = np.maximum(full[:, a0:a1], m[:, a0 - xt:a1 - xt])
        ks = cap / 226.0                                 # glow and shadow keep their proportion to the letters
        self.glow = np.clip(cv2.GaussianBlur(full, (0, 0), 16 * ks) - 0.55 * full, 0, 1)      # mostly outside the letters
        sx, sy, sb, self.shadow_a = st["shadow"]
        sx, sy = int(round(sx * ks)), int(round(sy * ks))
        sh = np.zeros_like(full)
        sh[sy:, sx:] = full[:hb - sy, :W - sx] if sx > 0 else full[:hb - sy]
        self.shadow = np.clip(cv2.GaussianBlur(sh, (0, 0), sb * ks), 0, 1)
        self.glowcol = lin(st["glow"])
        self.nlet = len(self.tiles)
        self.settled = None
        self.built = True
        # a short word covers less of the enemy: its duck is lighter (half at 15 % of the frame width or less, full at 45 % or more)
        self.duck_scale = 0.5 + 0.5 * min(1.0, max(0.0, ((self.ink[1] - self.ink[0] + 1) / W - 0.15) / 0.30))

    def layer(self, n):
        """(alpha per channel, premultiplied colour, share of letters visible) for frame n.
        Supports kinetic animations via TEXT_ANIM while strictly honoring SYNC=2:
        first visible change on n_in = n_word - HIT_LEAD, fully legible on n_word."""
        anim = TEXT_ANIM
        if anim == "pop" and n >= self.n_settled and self.settled is not None:
            return self.settled
        a3 = np.zeros((self.hb, W, 3), np.float32)
        c3 = np.zeros((self.hb, W, 3), np.float32)
        vis = 0
        if anim == "pop":
            for i, (xt, m, colm) in self.tiles.items():
                age = n - self.appear[i]
                if age < 0:
                    continue
                vis += 1
                fl = {0: 1.0, 1: 0.6, 2: 0.25}.get(age, 0.0)
                wt = m.shape[1]
                a0, a1 = max(0, xt), min(W, xt + wt)
                sl = slice(a0 - xt, a1 - xt)
                if fl > 0:
                    dx = int(round(9 * fl))
                    colf = colm * (1 - fl) + m[:, :, None] * fl * 1.15            # flash towards white
                    for c, s in enumerate((dx, 0, -dx)):
                        mm = np.roll(m, s, axis=1) if s else m
                        cc = np.roll(colf[:, :, c], s, axis=1) if s else colf[:, :, c]
                        a3[:, a0:a1, c] = np.maximum(a3[:, a0:a1, c], mm[:, sl])
                        c3[:, a0:a1, c] = np.maximum(c3[:, a0:a1, c], cc[:, sl])
                else:
                    a3[:, a0:a1] = np.maximum(a3[:, a0:a1], m[:, sl, None])
                    c3[:, a0:a1] = np.maximum(c3[:, a0:a1], colm[:, sl])
            out = (a3, c3, vis / max(1, self.nlet))
            if n >= self.n_settled:
                self.settled = out
            return out

        # Kinetic animations: build full settled word once, then apply exact frame-based motion
        if self.settled is None:
            for i, (xt, m, colm) in self.tiles.items():
                wt = m.shape[1]
                a0, a1 = max(0, xt), min(W, xt + wt)
                sl = slice(a0 - xt, a1 - xt)
                a3[:, a0:a1] = np.maximum(a3[:, a0:a1], m[:, sl, None])
                c3[:, a0:a1] = np.maximum(c3[:, a0:a1], colm[:, sl])
            self.settled = (a3, c3, 1.0)
        ba, bc, _ = self.settled
        age_w = n - self.n_in  # >= 0 on n_in
        cx, cy = W * 0.5, self.hb * 0.5

        if anim == "scale_punch":
            # Explosive elastic punch-in from n_in, slight overshoot on n_word, smooth settle
            if age_w == 0:
                sc = 1.38
            elif age_w == 1:
                sc = 1.12
            elif age_w == 2:
                sc = 0.98
            elif age_w == 3:
                sc = 1.02
            else:
                return self.settled
            M = cv2.getRotationMatrix2D((cx, cy), 0.0, sc)
            oa = cv2.warpAffine(ba, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            oc = cv2.warpAffine(bc, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            if age_w <= 1:
                oa[:, 6:, 0] = np.maximum(oa[:, 6:, 0], oa[:, :-6, 0])
                oc[:, 6:, 0] = np.maximum(oc[:, 6:, 0], oc[:, :-6, 0])
            return (oa, oc, 1.0)

        if anim == "glitch_in":
            if age_w >= 4:
                return self.settled
            oa, oc = ba.copy(), bc.copy()
            rng = np.random.default_rng(4200 + self.n_in * 31 + age_w)
            strength = (1.0 - age_w / 4.0)
            for _ in range(max(3, int(8 * strength))):
                y0 = int(rng.integers(0, max(1, self.hb - 10)))
                bh = int(rng.integers(6, max(8, self.hb // 8)))
                dx = int(rng.integers(-int(45 * strength) - 2, int(45 * strength) + 3))
                oa[y0:y0 + bh] = np.roll(oa[y0:y0 + bh], dx, axis=1)
                oc[y0:y0 + bh] = np.roll(oc[y0:y0 + bh], dx, axis=1)
            px = max(1, int(round(14 * strength)))
            oa[:, px:, 0] = np.maximum(oa[:, px:, 0], ba[:, :-px, 0])
            oc[:, px:, 0] = np.maximum(oc[:, px:, 0], bc[:, :-px, 0])
            oa[:, :-px, 2] = np.maximum(oa[:, :-px, 2], ba[:, px:, 2])
            oc[:, :-px, 2] = np.maximum(oc[:, :-px, 2], bc[:, px:, 2])
            return (oa, oc, 1.0)

        if anim == "kinetic_slide":
            if age_w >= 4:
                return self.settled
            dy = int(round((1.0 - age_w / 3.0) ** 2 * 56.0))
            M = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, float(dy)]], np.float32)
            oa = cv2.warpAffine(ba, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            oc = cv2.warpAffine(bc, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            k = max(1, int(round(24 * (1.0 - age_w / 4.0))) | 1)
            if k > 2:
                oa = cv2.blur(oa, (1, k))
                oc = cv2.blur(oc, (1, k))
            return (oa, oc, 1.0)

        if anim == "tracking_expand":
            # Smooth horizontal scale-out expansion while word is held (cinematic movie-trailer feel)
            dur = max(1.0, float(self.n_end - self.n_in))
            prog = min(1.0, max(0.0, age_w / dur))
            sx = 0.94 + 0.10 * prog
            M = np.array([[sx, 0.0, cx * (1.0 - sx)], [0.0, 1.0, 0.0]], np.float32)
            oa = cv2.warpAffine(ba, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            oc = cv2.warpAffine(bc, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            return (oa, oc, 1.0)

        if anim == "extrude_3d":
            # Layered pseudo-3D metallic extrusion behind letters + scale punch entry
            oa, oc = ba.copy(), bc.copy()
            for depth in range(1, 9):
                sh_a = np.zeros_like(ba)
                sh_c = np.zeros_like(bc)
                sh_a[depth:, depth:] = ba[:-depth, :-depth]
                sh_c[depth:, depth:] = bc[:-depth, :-depth] * np.float32(0.32 * (1.0 - depth / 10.0))
                mask_behind = (1.0 - oa) * sh_a
                oa = np.clip(oa + mask_behind, 0.0, 1.0)
                oc = oc + mask_behind * sh_c
            if age_w < 3:
                sc = 1.24 - 0.10 * age_w
                M = cv2.getRotationMatrix2D((cx, cy), 0.0, sc)
                oa = cv2.warpAffine(oa, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                oc = cv2.warpAffine(oc, M, (W, self.hb), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            return (oa, oc, 1.0)

        return self.settled


CUES = [Cue(j) for j in range(len(T.TEXT))]


def draw(canvas, n, r):
    """Paint the words that are on screen at frame n (beat r) onto the linear-light canvas, in place."""
    for cue in CUES:
        if n < cue.n_in or n > cue.n_end:
            if cue.built and n > cue.n_end + 2:
                cue.tiles, cue.settled, cue.built = {}, None, False      # free the memory once the word is gone
            continue
        if not cue.built:
            cue.build()
        f = 1.0 - T.ease((r - cue.b) / cue.fade)
        f *= duck(r, cue.st["duck"] * cue.duck_scale, cue.st["duck_after"], cue.st["duck_death"], cue.st["duck_max"])
        if f <= 0.004:
            continue
        a3, c3, share = cue.layer(n)
        st = cue.st
        y0, y1 = cue.y0, cue.y0 + cue.hb
        ya, yb = max(0, y0), min(H, y1)
        reg = canvas[ya:yb]
        sl = slice(ya - y0, yb - y0)
        a3, c3 = a3[sl], c3[sl]
        reg *= (1 - cue.shadow[sl, :, None] * np.float32(cue.shadow_a * f * share))
        # translucent letters, as in the reference: mostly an overlay blend (the footage keeps its texture inside
        # the letters, dark things in front stay dark) plus some flat colour so the word still reads on dark scenes
        base = np.clip(reg, 0, 1) ** np.float32(1 / GAMMA)                 # display values
        t = np.clip(c3 / np.maximum(a3, 1e-3), 0, 1)                        # letter colour, un-premultiplied
        ov = np.where(base < 0.5, 2 * base * t, 1 - 2 * (1 - base) * (1 - t))
        mix = ov * np.float32(st["ov"]) + t * np.float32(1 - st["ov"])
        out = base + a3 * np.float32(st["strength"] * f) * (mix - base)
        reg[:] = np.clip(out, 0, 1) ** np.float32(GAMMA)
        reg += cue.glow[sl, :, None] * (cue.glowcol * np.float32(st["glow_a"] * f * share))
