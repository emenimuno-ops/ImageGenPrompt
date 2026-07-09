# ImageGenPrompt / 睇圖噏 Prompt

[English](README.md) · **繁體中文**

一個獨立桌面程式，利用 **Qwen-VL** 視覺語言模型，把圖片轉成描述文字或圖片／影片生成
prompt——可在 **NVIDIA GPU（CUDA）** 或 **CPU** 上執行。無需 ComfyUI。模型清單與
描述預設沿用 [ComfyUI-QwenVL-Mod](https://github.com/huchukato/ComfyUI-QwenVL-Mod)
節點包。

![icon](assets/icon_256.png)

## 功能重點

- **單張圖片及批次資料夾**描述——輸出 LoRA 風格的 `圖片名.txt` 旁註檔（可另存
  `captions.csv`），並可加上觸發詞前綴。
- **13 種描述類型**——由標籤到超詳細描述、電影風格、結構化分析，以至 Wan 2.2 /
  LTX 影片 prompt 生成器（見 §5）。
- **32 個模型**——官方 Qwen3-VL／Qwen2.5-VL，加上社群未審查版本，HF 與 GGUF 皆備（見 §6）。
- **兩個推論後端**——HF/Transformers（GPU）與 GGUF/llama.cpp（CPU／低顯示記憶體），
  並有 Auto/CUDA/CPU 裝置選擇。
- **程式內 Hugging Face 登入**（帳號選單），下載受限模型無需開終端機。
- **雙語介面**——英文與繁體中文即時切換。
- **現代三欄深色介面**（設定 · 圖片 · 輸出），黑橙主題。
- **介面不卡死**——所有下載／載入模型／推論都在背景執行緒進行。
- **單一 Windows `.exe`**，內含 PyTorch 與 Transformers，使用者無需安裝 Python、
  pip 或 CUDA toolkit（見 §9）。

---

## 1. 兩種使用方式

- **一般使用者／客戶** → 只需把 §9 打包好的單一 **`ImageGenPrompt.exe`** 交給對方，
  雙擊即可執行，毋須安裝任何東西。首次使用會把所選模型下載到 exe 旁邊的 `models/`
  資料夾。
- **開發者** → 由原始碼執行（見下）。

---

## 2. 由原始碼安裝

需要 **Python 3.10+**（在 3.12、Windows 10/11 上測試）。

```bat
python -m venv .venv
.venv\Scripts\activate           REM  （Linux/Mac 用 source .venv/bin/activate）
pip install -r requirements.txt
```

### PyTorch——安裝對應硬件的版本

`requirements.txt` 會裝一個預設 `torch`；用 GPU 請明確安裝 CUDA 版本。
**`torchvision` 必須與 `torch` 版本對應**（qwen-vl-utils 需要它）：

```bat
REM  NVIDIA GPU——CUDA 12.6 版本（已測 torch 2.10 + torchvision 0.25）
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126

REM  純 CPU
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

> CUDA 版本的 torch 在沒有 GPU 的機器上一樣可以執行（自動退回 CPU），所以同一套安裝
> 到處都能用。

### llama-cpp-python——只有用 GGUF 後端才需要（選用）

```bat
REM  CPU wheel（預先編譯，無需編譯器）
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

REM  CUDA 加速 GGUF——用預編 cu12x wheel，或由原始碼編譯：
REM  set CMAKE_ARGS=-DGGML_CUDA=on  &&  pip install llama-cpp-python --no-binary llama-cpp-python
```

> 需要夠新、支援 **Qwen-VL 視覺（mmproj）** 的 `llama-cpp-python`（已測 0.3.33，內附
> 本程式使用的 `MTMDChatHandler`）。若載入模型時提示缺少 multimodal chat handler，
> 請升級。

---

## 3. 執行

```bat
run.bat            REM  Windows 啟動器（用你的 Python，保留錯誤訊息視窗）
REM  或：
python main.py
```

設定——後端、模型、量化、裝置、描述類型、資料夾、進階數值、**介面語言**、視窗大小
——都會在下次啟動時記住。

---

## 4. 介面

三欄深色版面：

```
┌── 設定 ──────────┬── 來源圖片 ─────────────┬── Prompt 輸出 ────┐
│ 模型             │ 來源圖片                │ Prompt 輸出       │
│  後端            │  [加入圖片][資料夾]     │  （可編輯文字）   │
│  模型            │  ┌───────────────────┐  │  [複製][存 .txt]  │
│  裝置 + 標籤     │  │  拖放              │  │                   │
│ 描述類型         │  │  預覽              │  │  ⚠ 受限模型警告   │
│ 指示             │  └───────────────────┘  │                   │
│  觸發詞          │  [縮圖列]               │                   │
│ ▸ 進階           │                         │                   │
│ [▶ 產生描述]     │                         │                   │
│ [批次資料夾]     │                         │                   │
└──────────────────┴─────────────────────────┴───────────────────┘
 狀態列：  ● 模型狀態 | 裝置 | 🤗 帳號 | 耗時
```

- **選單列 → 帳號**——Hugging Face 登入／登出（見 §7）。
- **選單列 → 語言**，或右上角 **🌐 按鈕**——即時切換英文 ⇄ 繁體中文，選擇會被記住。
- **▶ 產生描述** 處理目前選取的圖片；**批次資料夾** 處理整個清單，狀態列會顯示進度
  條與取消按鈕。

---

## 5. 描述類型

在 **描述類型** 下拉選單選擇。Prompt 內容原封不動取自 ComfyUI-QwenVL-Mod 節點包的
視覺預設。

| 類型 | 輸出 |
|---|---|
| 🖼️ Tags | 逗號分隔標籤（最多 50 個） |
| 🖼️ Simple Description | 一句精簡描述 |
| 🖼️ Detailed Description | 一段 6–10 句 |
| 🖼️ Ultra Detailed Description | 10–16 句，約 180–320 字 |
| 🎬 Cinematic Description | 電影劇照風格，8–12 句 |
| 🖼️ Detailed Analysis | 分節標籤（主體／光線／鏡頭／…） |
| 📹 Video Summary | 影片事件摘要 |
| 🎥 Wan 2.2 NSFW I2V Scene (5s) | 單段 5 秒 Wan 2.2 影片 prompt |
| 🍿 Wan 2.2 NSFW I2V Timeline (5s) | 時間軸式 Wan 2.2 prompt（5 秒） |
| 📖 Wan 2.2 NSFW I2V Scene (20s) | 四段連續 5 秒 Wan 2.2 prompt |
| 🎬 Wan 2.2 NSFW I2V Timeline (20s) | 20 秒 Wan 2.2 時間軸 prompt |
| 🎥 LTX 2.3 NSFW I2V | LTX-2 圖生影片 prompt |
| ✏️ Custom Prompt | 啟用 **指示** 輸入框，直接把你的文字送給模型 |

> Wan／LTX 預設屬於 **圖生影片（I2V）**——會讀取你的圖片並寫出影片生成 prompt，配合
> 未審查模型使用最自然。
> **觸發詞**：設定後，批次描述會寫成 `觸發詞, 描述`（Tags）或 `觸發詞. 描述`（散文
> 類），方便製作 LoRA 訓練集。

---

## 6. 模型

`models.json` 是隨附的模型登錄檔，在下拉選單分組（共 32 個）：

| 分組 | 數量 | 例子 |
|---|---|---|
| Qwen3-VL（官方） | 16 | 2B/4B/8B/32B × Instruct/Thinking × 標準/**FP8** |
| Qwen2.5-VL（官方） | 2 | 3B／7B Instruct |
| 社群（未審查） | 7 | huihui-ai abliterated、prithivMLmods Unredacted-MAX／abliterated-v1、rpDungeon Heretic |
| Qwen3-VL GGUF（官方） | 4 | 4B/8B Instruct + Thinking，量化 `Q4_K_M/Q5_K_M/Q6_K/Q8_0/F16` |
| 社群 GGUF（未審查） | 3 | mradermacher c_abliterated／Heretic GGUF |

- **下載** 會在首次使用時（並在確認估計大小後）存到 exe 旁的 `models/<repo-name>/`。
  未按下產生描述前不會下載任何東西。
- **預設模型：** `Qwen3-VL-4B-Instruct`（開放，約 7 GB，16 GB GPU 綽綽有餘）。
- **Thinking 模型**（`*-Thinking`）的 `<think>…</think>` 區塊會被移除；在進階勾選
  **show thinking (debug)** 可保留。
- **自訂模型**：在 exe 旁放一個 **`custom_models.json`**（相同格式）即可，會依 `name`
  疊加合併，毋須改動隨附檔案。
- GGUF 檔名會在下載時對照線上 HF repo 驗證；找不到的量化會自動選最接近的檔案。

---

## 7. Hugging Face 登入（受限模型）

大部分模型都是開放、毋須登入。少數社群 repo 屬 **受限（gated）**（會顯示 ⚠ 警告），
例如 `prithivMLmods/*-abliterated-v1` 及 `rpDungeon/Qwen3-VL-32B-Heretic-v2`。

使用受限模型：

1. 開啟該模型的 Hugging Face 頁面，按 **Agree and access**（有需要時申請權限）。
2. 於 <https://huggingface.co/settings/tokens> 建立一個 **Read** token。
3. 在程式中：**帳號 → Hugging Face Login…**，貼上 token。系統會驗證，狀態列顯示
   **🤗 你的帳號名**。下載受限模型時也會自動彈出登入。

你的 token **只儲存在自己的機器**（Windows 登錄檔，經 `QSettings`）——**不會**被打包進
編譯出來的 exe，所以派發 exe 絕不會外洩你的憑證。客戶端啟動時是未登入狀態，使用他們
自己的帳號。

---

## 8. 進階選項

在可摺疊的 **進階** 面板：

- `max_new_tokens`（預設 1024）、`temperature`（0.6）、`top_p`（0.9）、
  `seed`（−1 = 隨機）、**保持模型載入**、**show thinking (debug)**。
- 批次執行用的 **同時輸出 captions.csv** 與 **輸出資料夾**（留空 = 與各圖片同目錄）。

---

## 9. 打包成單一 Windows `.exe`

執行 **`build.bat`**。它會安裝 PyInstaller，並產生
**`dist\ImageGenPrompt.exe`**——一個自足的單檔可執行程式，內嵌程式圖示，並把
**整個 ML 技術棧打包**（PyTorch + CUDA DLL、Transformers、tokenizers、safetensors、
accelerate、huggingface_hub、qwen-vl-utils、llama.cpp、PySide6、Pillow、NumPy）。

客戶端只需執行該 `.exe`：

- **毋須 Python、pip、CUDA toolkit**。
- 在任何 Windows 10/11 上都能跑——有 NVIDIA 驅動就用 GPU，否則自動退回 CPU。
- 首次執行會在 exe 旁建立 `models/` 並下載所選模型，因此 exe 本身不含數 GB 權重。

**檔案會很大**（約 3 GB，若含 CUDA torch 版本更大）——這是打包深度學習技術棧的代價，
換取的是客戶端零安裝體驗。單檔 exe 首次啟動較慢（要解壓到暫存資料夾），之後會較快。

### 圖示包（`assets/`）
- `icon.ico`——多解析度 Windows 圖示（16/24/32/48/64/128/256），用於 exe 及執行時的
  視窗／工作列圖示。
- `icon.png`（1024）／`icon_512.png`／`icon_256.png`——透明 PNG 母檔。

---

## 10. 專案結構

```
ImageGenPrompt/
├── main.py               進入點（QApplication、圖示、樣式表）
├── i18n.py               英文 + 繁體中文字串表
├── presets.json          描述類型的 system prompt
├── models.json           模型登錄檔
├── requirements.txt
├── run.bat               由原始碼啟動
├── build.bat             打包單檔 exe
├── assets/               圖示包（.ico + .png 母檔）
├── ui/
│   ├── mainwindow.py     版面、接線、設定、語言、HF 登入
│   ├── widgets.py        拖放區、縮圖列、可摺疊面板
│   └── theme.qss         黑橙樣式表
└── core/
    ├── registry.py       載入 models.json / custom_models.json / presets.json
    ├── backend_base.py   抽象後端 + <think> 移除
    ├── backend_hf.py     Transformers 後端
    ├── backend_gguf.py   llama.cpp 後端（MTMD 視覺 handler）
    ├── downloader.py     Hugging Face 下載（含進度）
    ├── worker.py         QThread 背景工作（下載／描述）
    └── paths.py          開發及 PyInstaller 打包後的路徑解析
```

---

## 11. 疑難排解

- **HF 後端很慢**——你在用 CPU。程式會警告並建議 CPU 改用 GGUF。Auto 模式會在 CUDA
  選 HF、在 CPU 選 GGUF。
- **偵測不到 GPU**——你裝了純 CPU 的 `torch`。重裝 CUDA 版本（§2）；
  `torch.cuda.is_available()` 必須為 `True`。
- **`torchvision::nms does not exist`**——`torchvision` 與 `torch` 版本不符。請由同一
  個 CUDA index 安裝對應版本（§2）。
- **GGUF：「no multimodal chat handler」**——把 `llama-cpp-python` 升級到支援
  Qwen-VL／MTMD 視覺的版本。
- **403／受限 repo**——在模型頁申請權限並登入（§7），或改選開放模型。
- **FP8 模型** 依 repo 原樣載入；若你的機器不支援，程式會給出清楚錯誤並建議改用
  非 FP8 版本。
- **中途切換模型** 會先卸載舊模型（釋放 VRAM）再載入新模型。
- 支援的圖片格式：`.jpg .jpeg .png .webp .bmp`。

---

各模型授權歸 Hugging Face 上各作者所有。Qwen3-VL 與 Qwen2.5-VL 為 Apache-2.0；社群
微調版本各有其條款。
