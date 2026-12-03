<div align="center">

# Editing Gameplay Montages

**Edits de gameplay sincronizados no beat exato (`SYNC = 2`), em 4K 60 fps com bitrate máximo — no Google Colab GPU ou no seu PC.**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/gustavomenani/editing-gameplay-montages/blob/main/colab/editing_gameplay_montages.ipynb)
![Output](https://img.shields.io/badge/Output-4K%2060fps%20%7C%20100Mbps-00e5ff?style=flat-square)
![GPU](https://img.shields.io/badge/GPU-CUDA%20FP16%20%2B%20NVENC%20%7C%20Vulkan-76b900?style=flat-square)
![Sync](https://img.shields.io/badge/Sync-Frame%20%26%20Sample%20Exact-ff3b5c?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

[Google Colab GPU](#-google-colab-gpu) • [Plugins Pro](#-motor-de-plugins-pro) • [CS2 HvH](#-modo-cs2-hvh--sons-oficiais) • [Instalação](#-instalação-local) • [Como Funciona](#-como-funciona)

</div>

---

Uma skill do [Claude Code](https://docs.claude.com/en/docs/claude-code) que transforma clipes de **CS2 / CS2 HvH**, **Valorant** ou qualquer FPS + uma música em um montage pronto para YouTube, TikTok, Reels ou Shorts. Sem editor de vídeo tradicional: a edição vive em código (`timeline.py`), o pipeline monta cada frame em luz linear com plugins VFX estilo After Effects/Sapphire, interpola câmera lenta com **RIFE v4.25** e valida cada corte, clarão de tiro e amostra de áudio antes da entrega.

| Vertical (jogo inteiro na tela) | Horizontal com letra | Estilo janela (opcional) |
| :---: | :---: | :---: |
| ![Vertical](assets/estilo_padrao.gif) | ![Horizontal](assets/estilo_referencia.gif) | ![Janela](assets/estilo_house.gif) |

<sub><i>GIFs em 30 fps / 480 px para preview; a entrega final padrão sai em <b>4K 60 fps (3840×2160 ou 2160×3840)</b> com bitrate máximo (até 100 Mbps).</i></sub>

---

## ⚡ Google Colab GPU

Rode em GPUs **T4, L4 ou A100** sem instalar nada no seu PC — com **PyTorch CUDA RIFE FP16**, **NVENC (`h264_nvenc`)**, **Demucs/Whisper em CUDA** e processamento no SSD local rápido (`/content/work`).

| Etapa (edit de ~30 s) | PC Local (GTX 1650) | Colab GPU (T4 / L4 / A100) |
| :--- | :---: | :---: |
| Interpolação RIFE (~20k sub-frames) | 35–70 min | **2–5 min** |
| Letra na tela (Demucs + CTC) | 3–6 min | **15–30 s** |
| Render + Plugins VFX + Mux | 12–16 min | **45–120 s** |
| Entrega 4K 60 fps (`deliver.sh`) | 3–5 min | **10–25 s** |

- **Modo Standalone:** clique em **Open in Colab** acima, selecione **GPU (T4/L4/A100)**, aponte a pasta de clipes + música no Google Drive e rode as Células 1 → 8.
- **Modo Híbrido (PC ↔ Colab):** o Claude Code no seu PC edita `timeline.py` e delega o trabalho pesado para a Célula 9 do Colab via Google Drive:
  ```bash
  $PY colab_bridge.py pack --stage full --out "G:/My Drive/EDIT_COLAB/job1" --fast --nvenc --include-clips
  $PY colab_bridge.py pull "G:/My Drive/EDIT_COLAB/job1"
  ```

> Detalhes completos em [colab.md](skills/editing-gameplay-montages/colab.md).

---

## 🎛️ Motor de Plugins Pro

Todos os plugins ficam em `scripts/plugins/`, são validados no `preflight.py` e mantêm 100% do contrato `SYNC = 2`.

| Categoria | Recursos incluídos |
| :--- | :--- |
| **Presets 1-linha (`FX_PRESET`)** | `cs2_hvh_skeet`, `cs2_hvh_neverlose`, `cs2_hvh_dark`, `valorant_montage`, `cyberpunk_glitch`, `cinema_35mm`, `overdrive`, `esports_clean` |
| **VFX estilo AE / Sapphire** | `deep_glow` (4 oitavas), `hvh_shake` (`S_Shake`), `halation` (35mm Kodak), `anamorphic_flare`, `prism_ca`, `shockwave` radial nas kills, `edge_glow` neon, `glitch`, `flicker`, `ghost_trail`, `clarity`, `selective_focus`, `optics_warp` |
| **Cor & LUTs 3D** | Leitor nativo de **LUTs 3D `.cube`** (DaVinci / Premiere / Magic Bullet) + 14 grades (`hvh_skeet`, `hvh_neverlose`, `hvh_fatality`, `cyberpunk`, `valorant_neon`, `teal_orange`, `dark_moody`, `bleach_bypass`, `vintage_film`, `sunset_gold`, etc.) |
| **Transições (`tin`)** | `optics_zoom`, `swish_pan`, `glitch_cut`, `spin_warp`, `shake_cut`, `flash_cut`, `luma_wipe` + clássicas `bwhip`, `bzoom`, `broll` |
| **Texto Cinético & Overlays** | Animações `scale_punch`, `glitch_in`, `kinetic_slide`, `tracking_expand`, `extrude_3d`, `pop` • estilos neon/chrome/fire/ice/toxic • fontes customizadas (`fonts/`) • **Hitmarker X** (`hitmarker_fx`), **Kill Counter** e barras de áudio |
| **IA Visual (Colab GPU)** | `text_behind_subject` (letra atrás da arma/personagem via MiDaS) e `depth_bokeh` |
| **Sound Design (`AUDIO_FX`)** | Packs customizados (`sfx/whoosh/`, `riser/`, `boom/`, `impact/`, `hitmarker/`), `reverb_kills` causal (12 ms pre-delay), `sidechain` causal, `sub_exciter`, `stereo_width` e `tape_stops` |

> Catálogo completo e parâmetros em [plugins.md](skills/editing-gameplay-montages/plugins.md).

---

## 🎯 Modo CS2 HvH & Sons Oficiais

Calibrado para highlights de **CS2 HvH** (*gamesense/skeet.cc*, *neverlose*, *astral*, *fatality*):

- **Perfil `cs2_hvh`** (`games/cs2_hvh.json`): adaptado para thirdperson, nightmode, double-tap rápido e wallbangs.
- **Velocity Ramps + 4K 60 fps:** rampas estilo Twixtor (`MAX_SPEED = 2.5` ou `None`) com entrega padrão em **4K 60 fps (`3840×2160` @ até 100 Mbps, CRF 12 / NVENC `p7`)** para desbloquear o stream VP9/AV1 do YouTube sem compressão em cenas escuras com *Deep Glow*.
- **Sons de Armas + Skeet Hitsound ([sourcesounds/csgo](https://github.com/sourcesounds/csgo)):**
  ```bash
  $PY cs_sounds.py fetch hvh
  ```
  Baixa e sincroniza no sample exato (`0.0 ms`) tiros de **Scout (`ssg08`)**, **SCAR-20**, **G3SG1**, **AWP**, **Deagle**, **R8 Revolver**, **AK-47**, **M4A1-S**, **USP-S**, **Dualies**, **Zeus** + **skeet hitsound** (`arena_switch_press_02.wav`) + **headshot dink** (`headshot1.wav`), em modo `replace` (inclusive para demos mutadas) ou `layer` por take (`S(..., weapon="ssg08")`).

> Guia completo em [cs2-hvh.md](skills/editing-gameplay-montages/cs2-hvh.md).

---

## 💻 Instalação Local

> No **Google Colab**, pule esta etapa e abra o notebook direto pelo botão no topo.

**Requisitos locais:** Windows 10/11 ou Linux • [Claude Code](https://docs.claude.com/en/docs/claude-code) • [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) • [uv](https://docs.astral.sh/uv/) • GPU com CUDA ou Vulkan (ou modo híbrido no Colab).

```powershell
# PowerShell (Windows)
git clone https://github.com/gustavomenani/editing-gameplay-montages.git
cd editing-gameplay-montages
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

```bash
# Git Bash / Linux
bash install.sh
```

Instala a skill em `~/.claude/skills/editing-gameplay-montages` (fazendo backup automático da versão anterior). Para atualizar depois: `git pull` e rode o instalador novamente.

### Como usar

1. Coloque clipes + música (e opcionalmente um vídeo de referência) na mesma pasta.
2. Abra o Claude Code nessa pasta e descreva o edit:
   ```text
   faz um edit de cs2 hvh 4k60 estilo neverlose com esses clipes, música X, som de scout + skeet hitsound, rodando no colab
   ```
3. O pipeline roda de forma direta em 3 comandos encadeados via `pipeline_run.py`:
   ```bash
   $PY pipeline_run.py analyze cs2_hvh --seconds 30          # ingest + kills + kverify + música
   $PY pipeline_run.py build --fast && $PY pipeline_run.py spotcheck   # RIFE + 1 folha de revisão
   $PY pipeline_run.py render-deliver master.mp4 ../edit_v1.mp4 --fast --nvenc  # render + gate + 4K60
   ```

---

## ⚙️ Como Funciona

Nada é feito "no olho": cada frame é endereçado por índice, cada batida é medida na forma de onda e cada entrega passa por auditoria numérica independente.

```mermaid
flowchart LR
  A[Clipes + Música] --> B[Ingest 1080p60<br/>+ Kills & BPM]
  B --> C[timeline.py<br/>SYNC = 2 em beats]
  C --> D[RIFE v4.25<br/>CUDA FP16 / Vulkan]
  D --> E[Render + Plugins VFX<br/>Deep Glow, Shake, Texto, IA]
  C --> F[Audio FX + CS SFX<br/>Reverb, Sidechain, Skeet]
  E --> G[master.mp4]
  F --> G
  G --> H[Gate + SyncAudit<br/>Entrega 4K 60fps 100Mbps]
```

- **Sincronia `SYNC = 2`:** todo corte, clarão de tiro, hitmarker e efeito visual cai no frame exato (`vis(hit, lead)`); todo tiro, hitsound, sub-drop e música alinha no sample exato (`< 1 ms`).
- **Slow Motion real:** RIFE gera sub-frames de 240 a 960 fps e o renderer integra sobre o tempo de obturador — motion blur verdadeiro, sem engasgos.
- **Trava de qualidade (`gate.py` + `syncaudit.py`):** bloqueia entregas com frames congelados/travados, áudio estourando (`> 0 dBFS`), offset/deriva de áudio, cortes fora do frame ou timestamps irregulares.

![Folha de verificação de sincronia](assets/verificacao_sync.jpg)

---

## 📁 Estrutura

```text
colab/
  editing_gameplay_montages.ipynb   Notebook Google Colab GPU (Standalone + Worker Híbrido)
skills/editing-gameplay-montages/
  SKILL.md                          Instruções principais, regras SYNC = 2 e fluxo rápido
  plugins.md                        Catálogo completo de Plugins VFX, Texto, IA e Áudio
  cs2-hvh.md                        Guia CS2 HvH + sons oficiais sourcesounds/csgo
  colab.md                          Guia Google Colab (Standalone + ponte híbrida)
  scripts/
    pipeline_run.py                 Orquestrador rápido em 1 comando (analyze / build / render-deliver)
    gpu_accel.py                    Aceleração PyTorch CUDA + detecção automática NVENC / 4K60
    rifeutil.py                     RIFE v4.25 Dual-Backend (PyTorch CUDA FP16 + ncnn Vulkan)
    colab_bridge.py                 Ponte híbrida PC <-> Google Colab via Google Drive
    cs_sounds.py                    Downloader/gerenciador de armas e hitsounds (sourcesounds/csgo)
    plugins/                        Motor modular (vfx.py, transitions.py, overlays.py, ai_vision.py, audio_fx.py)
    games/                          Perfis de detecção de kills (valorant, cs2, cs2_hvh, generic)
    refstyle/                       Renderer, texto cinético, áudio, alinhamento de letra e capa
  models/rife-v4.25/                Pesos ncnn/Vulkan (CUDA baixa flownet.pkl automaticamente)
```

---

## 📄 Créditos e Licença

- **Código e documentação:** [MIT](LICENSE)
- **RIFE v4.25:** [Practical-RIFE](https://github.com/hzwer/Practical-RIFE) (MIT) e [rife-ncnn-vulkan](https://github.com/TNTwise/rife-ncnn-vulkan) (MIT)
- **Sons de armas / hitsounds CS:** [sourcesounds/csgo](https://github.com/sourcesounds/csgo) (baixados sob demanda via `cs_sounds.py`)
- O repositório não distribui músicas nem gravações de gameplay.
