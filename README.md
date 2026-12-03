# Edit de gameplay no beat, feito pelo Claude Code (Local ou Google Colab GPU)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/gustavomenani/editing-gameplay-montages/blob/main/colab/editing_gameplay_montages.ipynb)

Uma skill do [Claude Code](https://docs.claude.com/en/docs/claude-code) que transforma clipes de Valorant, CS2 ou outro FPS e uma música num edit pronto para TikTok, Reels ou Shorts — rodando **no seu PC** ou nas **GPUs de alto desempenho do Google Colab (T4 / L4 / A100)** via PyTorch CUDA FP16 + NVENC. Ela coloca cada kill no beat exato (`SYNC = 2`), faz slow motion suave com interpolação RIFE, aplica **plugins modulares de VFX estilo After Effects/Sapphire**, texto cinético (inclusive atrás da arma via IA), sound design pro com packs de SFX e entrega até a capa.

Não usa editor de vídeo. O Claude escreve a edição num arquivo Python (`timeline.py`), um pipeline próprio com motor de plugins monta cada frame (com aceleração CUDA na GPU), e o ffmpeg só lê e grava os vídeos.

## Novidades: Google Colab GPU + Motor de Plugins Pro + Fluxo Rápido

- **Google Colab GPU (T4 / L4 / A100 — 10x a 20x mais rápido):**
  - **Modo Standalone:** abra [`colab/editing_gameplay_montages.ipynb`](colab/editing_gameplay_montages.ipynb), monte o Google Drive e rode o pipeline inteiro em CUDA FP16 + NVENC (RIFE cai de ~45–70 min na GTX 1650 para **2–5 min**; render + entrega em ~1–2 min).
  - **Modo Híbrido (`colab_bridge.py`):** o Claude Code no seu PC monta/ajusta `timeline.py` e envia automaticamente os jobs pesados para a GPU do Colab via Google Drive!
- **Motor Modular de Plugins de Edit (`scripts/plugins/`, `plugins.md`):**
  - **VFX estilo AE/Sapphire:** `halation` 35mm Kodak, `anamorphic_flare`, `prism_ca` espectral, `shockwave` radial nas kills, `edge_glow` neon (impact frame estilo anime/Valorant), `glitch` (RGB slice + scanlines), `flicker` (`S_Flicker`), `ghost_trail` cromático, `clarity`, `selective_focus`, leitor de **LUTs 3D `.cube`** (DaVinci/Premiere/Magic Bullet) e 6 novos grades (`cyberpunk`, `valorant_neon`, `dark_moody`, `bleach_bypass`, `vintage_film`, `sunset_gold`).
  - **7 Novas Transições Pro:** `optics_zoom`, `swish_pan`, `glitch_cut`, `spin_warp`, `shake_cut`, `flash_cut`, `luma_wipe`.
  - **Texto Cinético & Overlays:** novas animações (`scale_punch`, `glitch_in`, `kinetic_slide`, `tracking_expand`, `extrude_3d`), 6 novos estilos neon/chrome/fire/ice/toxic, fontes customizadas (`fonts/`), **Kill Counter** esports opcional e barras de áudio reativas.
  - **IA Visual em GPU (Colab):** `text_behind_subject` (letra renderizada *atrás* da arma/personagem via MiDaS) e `depth_bokeh`.
  - **Sound Design Pro (`AUDIO_FX`):** packs customizados (`sfx/whoosh/`, `riser/`, `boom/`, `impact/`, `hitmarker/`), reverb causal de arena em kills slow-mo, sidechain automático, sub-harmonic exciter, stereo widener e `tape_stops`.
  - **Presets 1-linha (`FX_PRESET`):** `"valorant_montage"`, `"cyberpunk_glitch"`, `"cinema_35mm"`, `"overdrive"`, `"esports_clean"`.
- **Entrega Padrão em 4K 60 fps + Bitrate Máximo (`OUTPUT_RES = "4k"`):** entrega final em **3840x2160 (horizontal) ou 2160x3840 (vertical) a 60 fps**, CRF 12 / NVENC `p7` CQ 12, até **100 Mbps** (`bt709`, Lanczos + micro-sharpening, áudio AAC 320k) — desbloqueia o codec VP9/AV1 4K60 do YouTube sem artefatos de compressão e sempre priorizando sincronia musical exata (`SYNC = 2`).
- **Modo CS2 HvH Completo (`cs2-hvh.md`, `cs_sounds.py`, `games/cs2_hvh.json`):**
  - Presets prontos inspirados em highlights de **gamesense/skeet.cc**, **neverlose**, **astral** e **fatality**: `cs2_hvh_skeet`, `cs2_hvh_neverlose`, `cs2_hvh_dark` + `deep_glow` (4 oitavas estilo AE Deep Glow), `hvh_shake` (`S_Shake`), `hitmarker_fx` visual no crosshair e velocity ramps.
  - **Sons Oficiais de Armas CS (`sourcesounds/csgo`):** `cs_sounds.py fetch hvh` baixa e sincroniza no sample exato tiros de **Scout (`ssg08`), SCAR-20, G3SG1, AWP, Deagle, R8 Revolver, AK-47, M4A1-S, USP-S, Zeus (`taser`)** + **skeet hitsound** (`arena_switch_press_02.wav`) + **headshot dink** (`headshot1.wav`) — modo `replace` ou `layer` por take!
- **Fluxo Otimizado (`pipeline_run.py` + `--fast`):** encadeia análise, build do store, 1 folha `spotcheck.jpg`, render e entrega em poucos comandos — **3x a 5x mais ágil** mantendo 100% das travas de sincronia (`SYNC = 2`, `pts`, `av-offset`, `kill-flash`, `peakguard`).

| Estilo padrão, vertical (o jogo inteiro na tela) | Estilo padrão, horizontal, com letra | Estilo "janela" (só a pedido) |
|---|---|---|
| ![estilo padrão vertical](assets/estilo_padrao.gif) | ![estilo padrão horizontal](assets/estilo_referencia.gif) | ![estilo janela](assets/estilo_house.gif) |

*Os GIFs têm 30 fps e 480 px; os vídeos de verdade saem em 60 fps e em resolução cheia.*

## O que você precisa

| Item | Detalhe |
|---|---|
| Sistema | **Windows 10/11, Linux ou Google Colab** (no Colab não precisa instalar nada no seu PC!) |
| [Claude Code](https://docs.claude.com/en/docs/claude-code) | Quem roda a skill (localmente ou em modo híbrido com GPU no Colab) |
| Modelo | **Claude Opus 5.5 com pensamento no `max` (recomendado).** No `xhigh` também funciona, mas com desempenho inferior |
| GPU (Local ou Colab) | **Google Colab GPU (T4 / L4 / A100)** com PyTorch CUDA FP16 + NVENC (recomendado — ~10–20x mais rápido), **OU** placa local com Vulkan (NVIDIA, AMD ou Intel). Sem GPU local, use o Colab ou `RIFE_GPU=-1` na CPU |
| [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) | `winget install Gyan.FFmpeg` |
| [uv](https://docs.astral.sh/uv/) | Cria o Python 3.11 do projeto: `winget install astral-sh.uv` |
| Gravações de qualquer resolução, taxa e formato | 1080p, 1440p, 4K, 4:3 esticado, ultrawide; de 30 a 240 fps; H.264, HEVC, AV1; .mp4, .mkv, .mov, .ts; OBS com várias faixas de áudio (usa a faixa 1); HDR (convertido para SDR) (ShadowPlay, Outplayed, OBS, Medal). O ideal é 60 fps ou mais: a 30 fps metade dos frames tem que ser inventada. Clipe vertical de celular entra com barras pretas dos lados. Pode ser clipe curto ou gravação crua de alguns minutos |
| Espaço em disco | De 7 a 13 GB por vídeo para os frames interpolados (dá para apagar depois). Some o tamanho das cópias convertidas quando os clipes não são 1920x1080 a 60 fps, ou estão em outro disco (aí eles são copiados, não linkados). Letra na tela: mais uns 3 GB uma vez só (o ambiente que separa a voz e os dois modelos de alinhamento) |

## Instalar

No PowerShell:

```powershell
git clone https://github.com/gustavomenani/editing-gameplay-montages.git
cd editing-gameplay-montages
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

No Git Bash: `bash install.sh`.

O script copia a skill para `~/.claude/skills/editing-gameplay-montages`. Se já havia uma cópia, ela é guardada em `editing-gameplay-montages.backup-<data>` e o caminho aparece na tela. Depois ele confere, em português, o que o computador precisa (Git for Windows, uv, ffmpeg, placa de vídeo com Vulkan, fonte Impact, espaço em disco) e mostra o comando exato do `winget` para o que faltar. Nada é instalado sem você pedir. Para o script rodar os comandos do winget por você, use `-Instalar` (`--instalar` no Git Bash). Depois de instalar algo, feche e abra o terminal.

**Para atualizar:** `git pull` na pasta clonada e rode o `install.ps1` de novo. A skill instalada não é editada durante os seus vídeos: o que o Claude aprende num projeto fica no `LEIAME.md` daquele projeto (seção "Lições para a skill"), e a skill só muda quando você pede ("atualiza a skill"), pelo repositório. Por isso dá para atualizar por cima sem perder nada.

O resto (venv, dependências Python, modelo RIFE) o Claude instala sozinho na pasta do projeto. Antes de começar, ele roda um diagnóstico (`doctor.py`) que testa tudo, inclusive o RIFE na sua placa de vídeo, e termina com `PRONTO` ou `FALTA: ...` e o que fazer.

<details><summary>Instalação manual, sem o script</summary>

```bash
mkdir -p ~/.claude/skills
cp -r editing-gameplay-montages/skills/editing-gameplay-montages ~/.claude/skills/
```

Para atualizar assim, apague a pasta antiga antes de copiar a nova: a skill instalada não guarda nada seu.

</details>

## Como pedir o vídeo

1. Coloque numa pasta os clipes e a música. **Recomendado:** coloque também um vídeo de referência, um edit que você curtiu (baixado do TikTok ou do YouTube). Com ele a skill copia os cortes, o ritmo, os efeitos e o texto: quando há referência, o edit é sempre feito a partir dela, e sempre no ritmo da música.
2. Abra o Claude Code nessa pasta e peça o edit, do seu jeito:

```text
faz um edit pro tiktok com esses clipes e essa música
```

3. A skill responde primeiro com um briefing: pergunta o formato, a duração, a intensidade, onde caem as transições, se quer a letra na tela (cole a letra na resposta) e a capa, quais jogadas abrem e fecham, qual parte da música e qual jogo, e dá dicas para o resultado ficar melhor. Responda tudo numa mensagem só. O que você deixar em branco ela decide sozinha.
4. Daí em diante ela não pergunta mais nada. Assim que o edit está montado, você recebe uma **prévia rápida** (`_previa.mp4`, em menos de um minuto): sem efeitos e com a câmera lenta engasgada de propósito, mas com a ordem, os cortes, as kills no beat, a letra e a música. Se quiser mudar algo, é só falar antes do vídeo final, que fica pronto depois da interpolação e do render.
5. Recebeu o vídeo? Diga do seu jeito o que mudar ("tá travado aqui", "a kill tá fora do beat", "mais escuro", "tira essa kill"). Cada versão sai como um arquivo novo.

Se o seu pedido já disser tudo, ela pula o briefing:

```text
edita esses clipes de valorant com a MESMA EDIÇÃO desse vídeo "referencia.mp4", 30 segundos, com a letra da música na tela, abrindo com o ace
```

Depois é ir ajustando como faria com um editor humano: "o slow motion tá travado", "sincroniza melhor as letras", "tira aquela kill da raze". Cada versão sai como um arquivo novo (`_v1`, `_v2`, ...) ao lado dos clipes, e as anteriores ficam.

Tempos medidos em vídeos de 37 a 46 segundos (GTX 1650): de 30 a 75 minutos de interpolação e de 12 a 16 minutos de render, os dois em segundo plano. Um ajuste que não mexe nos cortes só precisa de um render novo.

## Como funciona

A ideia central da skill: **o Claude não consegue ver nem ouvir o vídeo, então nada é feito "no olho".** Os frames são lidos pelo número, os beats são medidos na forma de onda, cada kill é presa ao frame do disparo, e cada render é julgado por números e por imagens que ele lê.

```mermaid
flowchart LR
  A[Clipes de qualquer<br/>resolução e fps + música] --> N[Cópias de trabalho<br/>1920x1080 60 fps]
  N --> B[Achar as kills<br/>frame do disparo]
  A --> C[Medir a música<br/>BPM e grade de beats]
  B --> D[timeline.py<br/>a edição em beats]
  C --> D
  D --> E[Frames interpolados<br/>RIFE 240-960 fps]
  E --> F[Render<br/>blur de obturador, câmera,<br/>transições, letra, cor]
  D --> G[Som<br/>tiro no beat, risers, limitador]
  F --> H[master.mp4]
  G --> H
  H --> I[Verificação<br/>números + folhas de frames]
  I -->|algo errado| D
```

1. **Qualquer gravação vira o formato de trabalho.** 1440p, 4K, 4:3 esticado ou ultrawide, de 30 a 240 fps: cada clipe vira 1920x1080 a 60 fps. Quando um frame original cai no instante certo, ele é usado sem mexer (120 e 240 fps). Quando não cai, o RIFE cria o frame no instante exato (144 fps, por exemplo). Nunca se repete frame, e o som fica alinhado ao frame (0,000 ms de diferença medida).
2. **Frames pelo número.** Cortar com `-ss` e `fps=60` no ffmpeg duplicava 1 frame em cada 3 (era isso que o pessoal sente como "quedas de fps"). Todo frame é lido pelo índice.
3. **Kills em qualquer jogo, e as certas.** A skill acompanha cada linha do kill feed pela cor: fica só com as suas kills (descarta as de aliados e as suas mortes) e não conta duas vezes a mesma linha. Olhando para trás, acha o tiro que matou: o último tiro em que a munição desceu antes da linha aparecer, nunca o primeiro tiro de um spray. O frame que vai no beat é o desse **disparo**, e ele é medido de novo nas imagens (o degrau do contador de munição, o início do clarão): um frame errado são 16,7 ms de dessincronia, e um frame chutado não passa. Kill escondida atrás de parede, smoke ou flash fica marcada e não entra. Cada kill ganha uma nota (headshot, multi-kill, tiro limpo), e a mesma jogada nunca entra duas vezes, mesmo quando a pasta tem a gravação inteira e os cortes dela. No Valorant, medido em 26 clipes: o tiro certo em 62 das 66 kills de dois edits reais, e as outras 4 com até 3 frames de diferença. Há perfis de Valorant, CS2 e um genérico para qualquer outro jogo.
4. **Música.** Mede o ataque de cada batida da bateria (uma definição só, com erro de uns 2 ms em bumbo, caixa e hi-hat) e confere o BPM: um BPM que não encaixa nos ataques é recusado, e a skill diz qual encaixa melhor. Ela também diz com honestidade se uma grade constante serve (banda ao vivo, swing e tempo que oscila não servem: aí cada evento vai no tempo da própria batida). Toda kill, corte, bump e boom é colocado no **ataque medido** da batida, nunca no tempo da grade. As transições vão onde você escolher no briefing: **no ritmo das kills** (o padrão, como no edit modelo: um corte logo antes de cada kill, numa linha da batida) ou **no grave** (mais fino, com menos cortes). No grave, a skill confere que nenhuma transição caiu fora do bumbo. Música em m4a ou mp3 é convertida uma vez para flac, porque o corte de áudio nesses formatos erra de 8 a 40 ms.
5. **A edição é código.** `timeline.py` diz, em beats musicais, qual frame de qual clipe aparece em cada momento. Cada imagem cai num frame exato (o corte e o clarão do tiro um frame antes da batida: uma imagem um frame na frente do som parece em sincronia, atrás parece atrasada, medido na referência) e cada som no instante exato da batida. As rampas de velocidade são curvas suaves entre âncoras.
6. **Slow motion de verdade.** O RIFE cria frames intermediários (240 fps em tudo, 960 fps onde está lento). Cada frame final é a média dos subframes no tempo do obturador, o que dá motion blur real e nenhum engasgo.
7. **Som.** O tiro de cada kill é medido no som do próprio clipe, até a amostra, e colocado exatamente no ataque da batida; o som do vídeo pronto bate com a música em 0,1 ms. Depois vêm risers antes dos drops e um limitador (com o atraso dele compensado). O AAC é gravado com PNS, TNS e intensity stereo desligados, porque com eles três versões saíram estourando.
8. **Verificação e trava de entrega.** Antes de entregar, a skill mede frames repetidos, travadas, saltos, loudness e pico. Para cada kill ela mede em que frame o clarão do tiro aparece: inteiro no frame do tiro e ausente no anterior. Por último, uma trava (`gate.py`) recusa a entrega enquanto houver erro: trecho acelerado, frame congelado, kill fora do beat ou sem tiro, áudio estourando, render de um timeline antigo. Junto vai uma auditoria independente do arquivo pronto (`syncaudit.py`): timestamps do vídeo, som contra a música, frame de cada corte, clarão, efeito e palavra; ela roda no master e de novo na cópia que vai para o upload. Um problema que você aceitar fica anotado no projeto, mas som fora da música, deriva, cortes fora do frame e timestamps irregulares nunca podem ser aceitos.

![folha de sincronia](assets/verificacao_sync.jpg)

## O estilo padrão: o edit modelo

O melhor edit já feito com a skill (o que o autor considera o mais bem sincronizado e bem editado) virou o padrão. Os padrões dele estão em `model-edit.md`, escritos em relação à música (batidas, ataques medidos da bateria, partes da música), e não como tempos copiados: **a música que você manda decide onde cada coisa cai.** A intro fica no break da sua música, a kill em bullet time cai no drop dela, o ace na última frase cantada. Com ou sem vídeo de referência, o edit sai assim (com referência, ele copia também o visual e o ritmo de cortes dela):

| | |
|---|---|
| Formato | Vertical 1080x1920 por padrão, com o jogo **inteiro** numa janela sobre o fundo desfocado (minimapa e kill feed aparecem, nada é cortado), ou horizontal 1920x1080 em tela cheia; 60 fps |
| Estrutura | Intro com kills em câmera lenta sobre o break da música, bullet time com flash branco caindo no drop, uma kill mais ou menos a cada segundo nos ataques medidos da bateria, um segundo bullet time onde a bateria respira, o ace na última frase, escurece pelas sombras primeiro |
| Cortes | Corte seco com 5 frames de blur (whip, zoom, giro) 14 frames antes de cada kill, numa linha da batida, para o inimigo aparecer antes de morrer; ou no ataque do grave da música, se você pedir |
| Velocidade | Nada passa mais rápido que o tempo real (a não ser que você peça "velocity"); depois do tiro a câmera lenta dura até o corpo cair, nunca corta a morte |
| Acentos | Por nível de kill: explosão radial, RGB split, raios de luz, um frame invertido nas kills grandes (drop, a caixa mais forte, o ace); pulsos de luz nos ataques da bateria entre as kills |
| Som | Tiro de cada kill no ataque da batida (medido até a amostra), sub grave sob cada kill, swish nos cortes, booms nas kills grandes, risers antes do drop |
| Cor | Saturada, com vinheta visível (`LOOK = "modelo"`) |
| Texto | Opcional: palavra por palavra da letra, cada uma no ataque em que é cantada (a primeira letra um frame antes, a palavra inteira nele; alinhada na voz isolada da música), translúcida, sempre no centro exato da tela, num tamanho que se lê de relance sem tampar o jogo |
| Extra | Capa com o título, vertical ou horizontal |

O antigo estilo "house" (janela que mostra só 2/3 da largura do jogo, transições que movem os dois clipes, fundo que pulsa) continua disponível se você pedir "estilo janela" ou "estilo house", mas deixou de ser o padrão.

## Opções de edição

Fale do seu jeito como quer o edit. A skill traduz para os ajustes do render. Qualquer coisa que você não pedir fica como no edit modelo.

| Você pede | O que muda |
|---|---|
| "suave", "intensa", "no máximo" | Todos os efeitos juntos, do mais leve ao mais pesado |
| "cor quente", "cor fria", "teal & orange", "preto e branco", "cores vivas" (leve ou forte) | Gradação de cor do vídeo inteiro |
| "vinheta", "mais saturado", "mais contraste", "granulado", "glow" | Acabamento da imagem, de 0 (sem) até forte |
| "sem tremor", "mais zoom nas kills", "flash nas kills", "RGB split" | Acentos nas kills |
| "barras de cinema", "cortes mais secos", "mais borrão nos cortes" | Cortes e formato (barras só no horizontal) |
| "transições no grave" ou "no ritmo das kills", "mais câmera lenta", "vertical" ou "horizontal" | Ritmo e formato |

**A referência continua sendo o que mais faz diferença.** Com um edit de exemplo na pasta, a skill copia os cortes, o ritmo, os efeitos e o texto dele, e as opções acima ajustam o que você quiser diferente.

## Estrutura

```text
colab/
  editing_gameplay_montages.ipynb   notebook pronto pro Google Colab GPU (Standalone + Worker Híbrido)
skills/editing-gameplay-montages/
  SKILL.md              ponto de entrada: briefing, estilos, regras, fluxo rápido
  plugins.md            catálogo completo do Motor de Plugins (VFX, transições, texto, IA, áudio)
  colab.md              guia Google Colab (Standalone + ponte híbrida PC <-> Colab)
  model-edit.md         os padrões do melhor edit (ritmo, estrutura, acentos, som), encaixados na música de quem pede
  pipeline.md           instalação, scripts, tempos, como rodar jobs longos
  edit-design.md        estilo "janela" (house, só a pedido): sequência, rampas, efeitos, transições, som
  reference-style.md    o estilo padrão: copiar uma referência, gerador de timeline, letra, capa, gravação crua
  verification.md       como julgar um render sem assistir
  pitfalls.md           sintoma -> causa -> solução de tudo que já deu errado
  tools-research.md     CapCut, Resolve, Remotion, MCPs: o que foi comparado
  scripts/              pipeline em Python (CUDA/Vulkan RIFE, gpu_accel, pipeline_run, colab_bridge, render, som, música, kills, checagens)
  scripts/plugins/      motor modular de plugins (vfx.py, transitions.py, overlays.py, ai_vision.py, audio_fx.py)
  scripts/games/        perfis de jogo para achar kills (valorant, cs2, generic)
  scripts/refstyle/     arquivos do estilo padrão (render vertical/horizontal, texto cinético, analisador de referência, capa)
  models/rife-v4.25/    rede de interpolação (ncnn/Vulkan; CUDA baixa flownet.pkl v4.25 automaticamente)
```

## Limitações

- O vídeo final sai em 1080x1920 (vertical) ou 1920x1080 (horizontal), a 60 fps.
- A detecção automática de kills foi medida no Valorant: achou 26 das 27 kills de referência e acertou o frame exato do disparo em 22 de 23. O perfil de CS2 foi montado a partir dos arquivos de HUD do jogo, mas ainda não foi testado em gravação real. O perfil genérico acha as linhas do kill feed (26 das 27 no mesmo teste), mas, sem a cor das suas kills e sem o contador de munição do jogo, erra o frame do disparo em sprays. Para outro jogo, o Claude cria o perfil dele olhando um frame. Em qualquer jogo ele confere cada kill nas folhas de revisão antes de usar.
- No vertical, o jogo inteiro ocupa uma faixa no meio da tela (cerca de 1/3 da altura), com o fundo desfocado em volta. Uma referência vertical que corta o jogo para encher a tela não é copiada nesse ponto, porque o corte vira um zoom que borra o jogo e esconde minimapa e kill feed. O estilo padrão vertical foi validado num edit completo de 32 s (16 kills, nenhum frame repetido ou travado).
- Os comandos de shell são de Windows (Git Bash e PowerShell).
- O Claude mede tudo, mas não assiste. Sensação, intensidade e mixagem quem julga é você.
- A letra na tela só usa linhas que você colou ou que foram confirmadas numa página de letras, porque o reconhecimento de voz erra metade de um verso de trap. Com a letra em mãos, a skill separa a voz da música, alinha cada palavra nela com dois modelos e põe cada uma no ataque da voz medido na voz isolada (medido: cortes da voz 5 ms diferentes dão palavras com até 2,4 ms de diferença), e uma auditoria numérica confere cada palavra contra o ataque; as marcadas como duvidosas ganham uma folha de zoom para você conferir antes do render.
- O TikTok pode converter uploads de 60 fps para 30 fps se a opção de alta qualidade estiver desligada (não confirmado oficialmente).

## Contribuir

O projeto é aberto. Issues e pull requests são bem-vindos, principalmente para:

- validar o perfil de CS2 em gravações reais e criar perfis de outros jogos (Fortnite, Apex) para a detecção de kills;
- edits completos de outras pessoas, com outras músicas, para afinar o estilo padrão;
- comandos equivalentes para Linux e macOS.

Toda mudança no pipeline deve vir com a medição que a justifica (`check.py`, folhas de sincronia), seguindo o princípio da skill: nada no olho.

## Créditos e licença

- Scripts e documentação: [MIT](LICENSE).
- Modelo de interpolação RIFE v4.25: [Practical-RIFE](https://github.com/hzwer/Practical-RIFE) (hzwer, MIT), convertido para ncnn em [rife-ncnn-vulkan](https://github.com/TNTwise/rife-ncnn-vulkan) (MIT). Binding Python: `rife-ncnn-vulkan-python-tntwise`.
- O repositório não traz música nem gravações. Os direitos das músicas e dos clipes que você usar são seus para resolver.
