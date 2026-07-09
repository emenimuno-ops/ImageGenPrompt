# ImageGenPrompt / 睇圖噏 Prompt

**English** · [繁體中文](README.zh-TW.md)

A standalone desktop app that turns images into captions and image/video-generation
prompts using **Qwen-VL** vision-language models — on **NVIDIA GPU (CUDA)** or **CPU**.
No ComfyUI dependency. The model list and caption presets mirror the
[ComfyUI-QwenVL-Mod](https://github.com/huchukato/ComfyUI-QwenVL-Mod) node pack.

![icon](assets/icon_256.png)

## Highlights

- **Single-image and batch-folder** captioning — writes LoRA-style `imagename.txt`
  sidecars (+ optional `captions.csv`), with an optional trigger-word prefix.
- **13 caption types** — from tags to ultra-detailed prose, cinematic, structured
  analysis, and Wan 2.2 / LTX video-prompt generators (see §5).
- **32 models** in the registry — official Qwen3-VL / Qwen2.5-VL plus community
  uncensored variants, in both HF and GGUF form (see §6).
- **Two inference backends** — HF/Transformers (GPU) and GGUF/llama.cpp (CPU /
  low-VRAM), with an Auto/CUDA/CPU device selector.
- **In-app Hugging Face login** (Account menu) for gated models — no terminal needed.
- **Bilingual UI** — English and Traditional Chinese (繁體中文), toggled live.
- **Modern 3-column dark UI** (config · images · output), black & orange theme.
- **Never freezes** — all download / model-load / inference runs on worker threads.
- **One-file Windows `.exe`** that bundles PyTorch + Transformers, so your users run
  it with no Python, no pip, and no CUDA toolkit (see §9).

---

## 1. Two ways to use it

- **End users / clients** → ship them the single **`ImageGenPrompt.exe`** built in §9.
  They double-click it. Nothing else to install. On first use it downloads the
  selected model into a `models/` folder next to the exe.
- **Developers** → run from source (below).

---

## 2. Install from source

Requires **Python 3.10+** (tested on 3.12, Windows 10/11).

```bat
python -m venv .venv
.venv\Scripts\activate           REM  (source .venv/bin/activate on Linux/Mac)
pip install -r requirements.txt
```

### PyTorch — install the build that matches your hardware

`requirements.txt` pulls a default `torch`; for a GPU install the CUDA build
explicitly. **`torchvision` must match `torch`** (qwen-vl-utils needs it):

```bat
REM  NVIDIA GPU — CUDA 12.6 build (tested with torch 2.10 + torchvision 0.25)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126

REM  CPU-only
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

> A CUDA build of torch still runs fine on a machine with no GPU (it falls back to
> CPU), so the same install works everywhere.

### llama-cpp-python — only for the GGUF backend (optional)

```bat
REM  CPU wheel (prebuilt, no compiler needed)
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

REM  CUDA-accelerated GGUF — prebuilt cu12x wheel, or build from source:
REM  set CMAKE_ARGS=-DGGML_CUDA=on  &&  pip install llama-cpp-python --no-binary llama-cpp-python
```

> Needs a `llama-cpp-python` recent enough for **Qwen-VL vision (mmproj)** support
> (tested 0.3.33, which ships the `MTMDChatHandler` the app uses). If model loading
> complains about a missing multimodal chat handler, upgrade it.

---

## 3. Run

```bat
run.bat            REM  Windows launcher (uses your Python, keeps errors visible)
REM  or:
python main.py
```

Settings — backend, model, quant, device, caption type, folders, advanced values,
**UI language**, and window geometry — persist between runs.

---

## 4. The interface

A three-column dark layout:

```
┌── Config ────────┬── Source Image ─────────┬── Prompt Output ──┐
│ MODEL            │ SOURCE IMAGE            │ PROMPT OUTPUT     │
│  backend         │  [Add Images][Folder]   │  (editable text)  │
│  model           │  ┌───────────────────┐  │  [Copy][Save.txt] │
│  device + chip   │  │  drag & drop       │  │                   │
│ CAPTION TYPE     │  │  preview           │  │  ⚠ gated warning  │
│ INSTRUCTION      │  └───────────────────┘  │                   │
│  trigger word    │  [thumbnail strip]      │                   │
│ ▸ Advanced       │                         │                   │
│ [▶ CAPTION]      │                         │                   │
│ [CAPTION FOLDER] │                         │                   │
└──────────────────┴─────────────────────────┴───────────────────┘
 status bar:  ● model state | device | 🤗 account | elapsed
```

- **Menu bar → Account** — Hugging Face login / logout (see §7).
- **Menu bar → Language**, or the **🌐 button** (top-right) — switch English ⇄
  繁體中文 instantly. Your choice is remembered.
- **▶ CAPTION** captions the selected image; **CAPTION FOLDER** runs the whole
  list, with a progress bar and a Cancel button in the status bar.

---

## 5. Caption types

Selected from the **CAPTION TYPE** dropdown. Prompts are taken verbatim from the
ComfyUI-QwenVL-Mod node pack's vision presets.

| Type | Output |
|---|---|
| 🖼️ Tags | Comma-separated tag list (up to 50) |
| 🖼️ Simple Description | One concise sentence |
| 🖼️ Detailed Description | One 6–10 sentence paragraph |
| 🖼️ Ultra Detailed Description | 10–16 sentences, ~180–320 words |
| 🎬 Cinematic Description | Film-still style, 8–12 sentences |
| 🖼️ Detailed Analysis | Labeled sections (Subject / Lighting / Camera / …) |
| 📹 Video Summary | Summary of events in a video |
| 🎥 Wan 2.2 NSFW I2V Scene (5s) | Single 5-second Wan 2.2 video prompt |
| 🍿 Wan 2.2 NSFW I2V Timeline (5s) | Timeline-style Wan 2.2 prompt (5s) |
| 📖 Wan 2.2 NSFW I2V Scene (20s) | Four continuous 5s Wan 2.2 prompts |
| 🎬 Wan 2.2 NSFW I2V Timeline (20s) | 20s Wan 2.2 timeline prompt |
| 🎥 LTX 2.3 NSFW I2V | LTX-2 image-to-video prompt |
| ✏️ Custom Prompt | Enables the **Instruction** box; your text is sent as-is |

> The Wan/LTX presets are **image-to-video (I2V)** — they read your image and write
> a video-generation prompt. They pair naturally with the uncensored models.
> **Trigger word**: when set, batch captions are written as `trigger, caption`
> (Tags) or `trigger. caption` (prose) — handy for LoRA datasets.

---

## 6. Models

`models.json` is the shipped registry, grouped in the model dropdown (32 total):

| Group | Count | Examples |
|---|---|---|
| Qwen3-VL (official) | 16 | 2B/4B/8B/32B × Instruct/Thinking × standard/**FP8** |
| Qwen2.5-VL (official) | 2 | 3B / 7B Instruct |
| Community (uncensored) | 7 | huihui-ai abliterated, prithivMLmods Unredacted-MAX / abliterated-v1, rpDungeon Heretic |
| Qwen3-VL GGUF (official) | 4 | 4B/8B Instruct + Thinking, quants `Q4_K_M/Q5_K_M/Q6_K/Q8_0/F16` |
| Community GGUF (uncensored) | 3 | mradermacher c_abliterated / Heretic GGUF |

- **Downloads** go to `models/<repo-name>/` next to the app, on first use, after a
  size-estimate confirmation. Nothing downloads until you caption with a model.
- **Default:** `Qwen3-VL-4B-Instruct` (open, ~7 GB, fits a 16 GB GPU comfortably).
- **Thinking models** (`*-Thinking`) have their `<think>…</think>` blocks stripped;
  toggle **show thinking (debug)** under Advanced to keep them.
- **Add your own** without editing the shipped file: drop a **`custom_models.json`**
  next to the app (same schema); it is merged on top (matched by `name`).
- GGUF filenames are verified against the live HF repo at download; a missing quant
  falls back to the closest match automatically.

---

## 7. Hugging Face login (gated models)

Most models are open and need no login. A few community repos are **gated**
(flagged with a ⚠ warning), e.g. `prithivMLmods/*-abliterated-v1` and
`rpDungeon/Qwen3-VL-32B-Heretic-v2`.

To use a gated model:

1. Open the model's Hugging Face page and click **Agree and access** (request
   access if required).
2. Create a **Read** token at <https://huggingface.co/settings/tokens>.
3. In the app: **Account → Hugging Face Login…**, paste the token. It's validated
   and the status bar shows **🤗 your-username**. Downloading a gated model also
   prompts for login automatically.

Your token is stored **per-user on your own machine** (Windows registry via
`QSettings`) — it is **not** embedded in the built exe, so distributing the exe
never leaks your credential. Clients start logged-out and use their own accounts.

---

## 8. Advanced options

Under the collapsible **Advanced** panel:

- `max_new_tokens` (default 1024), `temperature` (0.6), `top_p` (0.9),
  `seed` (−1 = random), **keep model loaded**, **show thinking (debug)**.
- **Also write captions.csv** and **Output folder** (blank = next to each image)
  for batch runs.

---

## 9. Build a single Windows `.exe`

Run **`build.bat`**. It installs PyInstaller and produces
**`dist\ImageGenPrompt.exe`** — a self-contained one-file executable with the app
icon embedded and the **entire ML stack bundled** (PyTorch + CUDA DLLs,
Transformers, tokenizers, safetensors, accelerate, huggingface_hub, qwen-vl-utils,
llama.cpp, PySide6, Pillow, NumPy).

Your client just runs the `.exe`:

- **No Python, no pip, no CUDA toolkit** required.
- Runs on any Windows 10/11 machine — uses the GPU if an NVIDIA driver is present,
  otherwise falls back to CPU automatically.
- On first run it creates a `models/` folder next to the exe and downloads the
  chosen model, so the exe itself ships without multi-GB weights.

**Expect a large file** (~3 GB, or more with the CUDA torch build) — that is the
bundled deep-learning stack, and size is the trade-off for a zero-install client
experience. First launch is slower because the one-file exe unpacks to a temp
folder; subsequent launches are faster.

### Icon pack (`assets/`)
- `icon.ico` — multi-resolution Windows icon (16/24/32/48/64/128/256), used for the
  exe and the runtime window/taskbar icon.
- `icon.png` (1024) / `icon_512.png` / `icon_256.png` — transparent PNG masters.

---

## 10. Project structure

```
ImageGenPrompt/
├── main.py               entry point (QApplication, icon, stylesheet)
├── i18n.py               EN + 繁體中文 string tables
├── presets.json          caption-type system prompts
├── models.json           model registry
├── requirements.txt
├── run.bat               launch from source
├── build.bat             build the one-file exe
├── assets/               icon pack (.ico + .png masters)
├── ui/
│   ├── mainwindow.py     layout, wiring, settings, language, HF login
│   ├── widgets.py        drop area, thumbnail strip, collapsible panel
│   └── theme.qss         black & orange stylesheet
└── core/
    ├── registry.py       loads models.json / custom_models.json / presets.json
    ├── backend_base.py   abstract backend + <think> stripping
    ├── backend_hf.py     Transformers backend
    ├── backend_gguf.py   llama.cpp backend (MTMD vision handler)
    ├── downloader.py     Hugging Face downloads with progress
    ├── worker.py         QThread workers (download / caption)
    └── paths.py          dev + PyInstaller-frozen path resolution
```

---

## 11. Troubleshooting

- **HF backend is slow** — you're on CPU. The app warns and recommends GGUF for
  CPU. Auto mode picks HF on CUDA and GGUF on CPU.
- **GPU not detected** — you have a CPU-only `torch`. Reinstall the CUDA build
  (§2); `torch.cuda.is_available()` must be `True`.
- **`torchvision::nms does not exist`** — `torchvision` doesn't match `torch`.
  Install matching versions from the same CUDA index (§2).
- **GGUF: "no multimodal chat handler"** — upgrade `llama-cpp-python` to a version
  with Qwen-VL / MTMD vision support.
- **403 / gated repo** — request access on the model page and log in (§7), or pick
  an open model.
- **FP8 models** load as provided; if unsupported on your machine the app raises a
  clear error suggesting the non-FP8 variant.
- **Switching models mid-session** unloads the previous model first (frees VRAM).
- Supported image types: `.jpg .jpeg .png .webp .bmp`.

---

Model licenses belong to their respective authors on Hugging Face. Qwen3-VL and
Qwen2.5-VL are Apache-2.0; community fine-tunes carry their own terms.
