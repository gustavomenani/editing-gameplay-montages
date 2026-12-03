# The briefing: the first message

Read the "The briefing (first reply)" section of SKILL.md first: when to skip it, and that the language of the reply is the language of
the user's message. This page is the message itself.

Before writing it you may list the folder (read only) to see the clips, the song, the reference video and anything already there.
Leave out every item the message or the folder already answers, and keep the user's tone (Brazilian Portuguese is usually informal:
"bora", "tá", "pra").

## What the briefing must settle

1. **How the edit looks** - always asked unless settled, because the quality of the edit depends on it: a description in their own
   words, a reference video, or "padrão".
2. **Format and length** - vertical (TikTok, Reels, Shorts) or horizontal (YouTube); about 15, 30 or 45 seconds.
3. **Effects** - intensity, transitions (kill rhythm or the bass), colour, vignette / grain / glow / RGB split, kill shake / zoom /
   flash, slow motion, cinema bars (horizontal only). "padrão" is a valid answer.
4. **Lyrics and cover** - words on screen, and the lyrics pasted; a cover image.
5. **The plays** - which are the best, which open and close the video, any that must not miss or that they dislike.
6. **The song and the game** - which file and which part ("o drop em 0:45"); Valorant, CS2 or another game.

## The template (Portuguese)

> Bora fazer esse edit! Pra ficar do jeito que você imagina, me conta:
>
> 1. **Como você quer o edit**: descreve do seu jeito (por exemplo "agressivo, muito tremor e cor fria", "limpo e cinematográfico",
>    "velocity com a letra na tela"). Vertical (TikTok, Reels, Shorts) ou horizontal (YouTube)? Quanto tempo, uns 15, 30 ou 45 segundos?
> 2. **Referência, o que mais faz diferença**: coloca na pasta um edit que você curtiu, baixado do TikTok ou do YouTube, vertical ou
>    horizontal. Com ela eu copio os cortes, o ritmo, os efeitos e o texto, e o resultado fica muito mais perto do que você quer. Sem
>    referência eu uso o meu estilo padrão e as opções abaixo.
> 3. **Efeitos e Plugins Pro** (escolhe os que quiser, ou fala "padrão"):
>    - pacote de plugins (`FX_PRESET`): `valorant_montage` (shockwave, halation 35mm, flares, edge glow, kill counter, reverb/sidechain), `cyberpunk_glitch`, `cinema_35mm`, `overdrive`, `esports_clean` ou padrão
>    - intensidade geral: suave, padrão, intensa ou máxima
>    - transições: no ritmo das kills ou no grave; tipos pro (`optics_zoom`, `swish_pan`, `glitch_cut`, `spin_warp`, `shake_cut`, `flash_cut`, `luma_wipe`)
>    - cor: natural, quente, fria, teal & orange, preto e branco, vibrante, `cyberpunk`, `valorant_neon`, `dark_moody`, `bleach_bypass`, `vintage_film`, `sunset_gold` (ou um arquivo LUT `.cube`)
>    - IA & extras: texto atrás da arma (`text_behind_subject`), `depth_bokeh`, contador de kills, pack de SFX customizado (`sfx/`)
> 4. **Letra e capa**: quer a letra da música na tela, palavra por palavra no tempo da voz (animação `scale_punch`, `glitch_in`, `extrude_3d`, `kinetic_slide`, `tracking_expand` ou `pop`)? Se quiser, cola a letra aqui. Quer capa?
> 5. **Onde rodar**: no **PC local** ou no **Google Colab GPU** (T4/L4/A100 — 10x–20x mais rápido no RIFE, render NVENC e IA)?
> 6. **As jogadas e a música**: quais são as melhores, qual abre e fecha o vídeo, qual arquivo de música (e qual parte, ex.: "drop em 0:45") e qual jogo (Valorant, CS2 ou outro)?
>
> Dicas para ficar top:
> - **Clipes**: o ideal é 1920x1080 ou mais, a 60 fps ou mais (ShadowPlay, Outplayed, OBS, Medal, HLAE), com uns segundos antes e depois de
>   cada jogada. Gravação crua de alguns minutos também serve, eu acho as kills. A entrega final sai em **4K 60 fps com bitrate máximo** (3840x2160 horizontal / 2160x3840 vertical) priorizando sincronia musical exata (`SYNC = 2`).
> - Para **CS2 HvH**, posso usar os sons oficiais das armas (Scout, SCAR-20, AWP, Deagle, R8, etc.) + skeet hitsound e headshot dink direto do `sourcesounds/csgo`!
> - No vertical o gameplay fica inteiro numa janela sobre um fundo desfocado do próprio jogo: eu não corto a imagem para encher a tela,
>   porque isso vira um zoom que borra o jogo.
> - **Música** em boa qualidade: .flac, .wav ou .mp3 320k.
> - Tudo na mesma pasta. Eu crio uma pasta `_editor` lá dentro para o projeto. Reserve de 7 a 13 GB livres nesse disco, mais o tamanho
>   das cópias convertidas quando os clipes não são 1920x1080 a 60 fps, ou estão em outro disco.
>
> Depois disso eu decido o resto sozinho e te entrego cada versão como um arquivo novo, sem apagar nada seu. Depois de ver, é só me
> dizer o que mudar.

## The template (English)

Translate the block above line by line, keeping the numbering, the tone and the tips. Do not leave a Portuguese word in it. The same
holds for Spanish or any other language the user wrote in.

> Let's make this edit! So it comes out the way you picture it, tell me:
>
> 1. **How you want the edit**: describe it your way ("aggressive, lots of shake and a cold colour", "clean and cinematic", "velocity
>    with the lyrics on screen"). Vertical (TikTok, Reels, Shorts) or horizontal (YouTube)? How long, about 15, 30 or 45 seconds?
> 2. **A reference - this matters most**: drop an edit you liked into the folder, downloaded from TikTok or YouTube, vertical or
>    horizontal. With it I copy the cuts, the rhythm, the effects and the text, and the result gets much closer to what you want.
>    Without one I use my default style and the options below.
> 3. **Effects** (pick any, or say "default"): overall intensity (soft, default, intense, maximum); transitions on the kill rhythm
>    (the default: a cut just before each kill) or on the bass (fewer cuts, finer); colour (natural, warm, cool, teal & orange, black
>    and white, vibrant) and saturation / contrast; vignette, film grain, glow, chromatic aberration (RGB split); on kills: shake,
>    zoom and flash; slow motion; cinema bars (horizontal only).
> 4. **Lyrics and cover**: do you want the words on screen, word by word in time with the voice? If so, paste the lyrics here. A cover?
> 5. **The plays**: which are the best, which should open and close the video, any that must not be missing or that you dislike?
> 6. **The song**: which file, and which part ("the drop at 0:45"). **The game**: Valorant, CS2 or another?
>
> Tips: clips at 1920x1080 or more, 60 fps or more, with a few seconds before and after each play; a raw recording of a few minutes
> also works, I find the kills. The video always comes out 1080p at 60 fps, even from 4K clips. Vertical keeps the whole game in a
> window over a blurred backdrop of the game itself - I never crop the picture to fill the screen, because that becomes a zoom that
> blurs the game. Music at good quality (.flac, .wav, .mp3 320k). Everything in one folder; I create `_editor` inside it for the
> project, so keep 7 to 13 GB free on that disk plus the size of converted copies. After that I decide the rest alone and deliver each
> version as a new file, deleting nothing of yours; after watching, just tell me what to change.

## Next steps after the answer

- Map every effect they named to a `LOOK` value (look-options.md) and write the answers plus the defaults you took into `LEIAME.md`.
- Then ask nothing else. If something is still missing, take the default from SKILL.md and say in one line what you assumed.
- If they answer with something the skill cannot build (a full 3D camera flythrough, a mid-video song switch, or non-lyric subtitles), say so
  plainly and name the closest option; do not silently substitute and do not promise it for "later".
