"""UI string tables.

All user-facing strings live here so a new locale can be added by dropping in
another dict. English is the default; a Traditional Chinese (zh-TW) placeholder
is provided - fill in the empty values to translate.

Usage:
    from i18n import tr, set_locale
    set_locale("en")
    label.setText(tr("app_title"))
"""

STRINGS = {
    "en": {
        "app_title": "ImageGenPrompt",
        "settings": "Settings",
        "sec_model": "MODEL",
        "sec_caption_type": "CAPTION TYPE",
        "sec_instruction": "INSTRUCTION",
        "sec_source_image": "SOURCE IMAGE",
        "sec_prompt_output": "PROMPT OUTPUT",
        "backend": "Backend",
        "model": "Model",
        "quant": "Quant",
        "device": "Device",
        "caption_type": "Caption Type",
        "custom_prompt": "Custom prompt",
        "custom_prompt_placeholder": "Type your instruction for the model…",
        "trigger_word": "Trigger word",
        "trigger_word_placeholder": "optional, e.g. mystyle",
        "advanced": "Advanced",
        "max_new_tokens": "max_new_tokens",
        "temperature": "temperature",
        "top_p": "top_p",
        "seed": "seed",
        "keep_loaded": "keep model loaded",
        "show_thinking": "show thinking (debug)",
        "caption": "▶  CAPTION",
        "caption_folder": "▶  CAPTION FOLDER",
        "cancel": "Cancel",
        "add_images": "Add Images",
        "add_folder": "Add Folder",
        "clear_list": "Clear",
        "drop_here": "Drag & drop images here\nor use Add Images / Add Folder",
        "caption_output": "Caption Output",
        "copy": "Copy",
        "save_txt": "Save .txt",
        "output_placeholder": "The generated caption will appear here and can be edited before saving.",
        "auto": "Auto",
        "cuda": "CUDA",
        "cpu": "CPU",
        "status_ready": "Ready",
        "status_loading": "Loading model…",
        "status_model_loaded": "Model: {name} (loaded)",
        "status_model_unloaded": "Model: {name} (unloaded)",
        "status_no_model": "No model selected",
        "status_captioning": "Captioning…",
        "status_downloading": "Downloading {name}…",
        "status_done": "Done",
        "status_cancelled": "Cancelled",
        "elapsed": "{sec:.1f}s",
        "device_cuda_named": "Device: CUDA ({gpu})",
        "device_cpu": "Device: CPU",
        "copied": "Copied to clipboard",
        "saved_to": "Saved to {path}",
        "err_no_image": "Select or add an image first.",
        "err_no_files": "No images in the list. Add images or a folder first.",
        "err_title": "Error",
        "err_details": "Details",
        "download_title": "Download Model",
        "download_confirm": "Model '{name}' is not downloaded yet.\nEstimated size: {size}.\nDownload now?",
        "download_progress": "Downloading {file} — {pct}%",
        "warn_hf_cpu": "⚠ HF/Transformers on CPU is very slow. GGUF backend is recommended for CPU.",
        "warn_big_model": "⚠ This model needs ~{vram} GB VRAM and may not fit your GPU.",
        "warn_fp8": "⚠ FP8 weights require recent GPU + libraries; falling back may be needed.",
        "warn_gated": "⚠ Gated repo — log in via the Account menu (with access granted) before downloading.",
        "account_menu": "Account",
        "hf_login_action": "Hugging Face Login…",
        "hf_logout_action": "Log Out",
        "hf_login_title": "Hugging Face Login",
        "hf_login_prompt": "Paste your Hugging Face access token.\nCreate one at https://huggingface.co/settings/tokens (role: Read).\nIt is stored locally and used to download gated models.",
        "hf_login_ok": "Logged in as {user}.",
        "hf_login_invalid": "That token could not be validated. Check the token (and your internet connection) and try again.",
        "hf_logout_done": "Logged out of Hugging Face.",
        "gated_needs_login": "'{name}' is a gated model. Log in with a Hugging Face token that has been granted access to this repo, then the download will continue.",
        "account_logged_in": "🤗 {user}",
        "account_logged_out": "🤗 not logged in",
        "language_menu": "Language",
        "confirm": "Confirm",
        "yes": "Yes",
        "no": "No",
        "batch_pending": "⏳",
        "batch_done": "✅",
        "batch_error": "❌",
        "batch_progress": "{done}/{total}",
        "save_caption_title": "Save caption",
        "select_folder_title": "Select image folder",
        "select_images_title": "Select images",
        "csv_export": "Also write captions.csv",
        "out_folder": "Output folder (blank = next to images)",
        "browse": "Browse…",
        "model_not_installed": "not downloaded",
        "model_installed": "downloaded",
    },
    # Traditional Chinese (繁體中文).
    "zh-TW": {
        "app_title": "睇圖噏 Prompt",
        "settings": "設定",
        "sec_model": "模型",
        "sec_caption_type": "描述類型",
        "sec_instruction": "指示",
        "sec_source_image": "來源圖片",
        "sec_prompt_output": "PROMPT 輸出",
        "backend": "後端",
        "model": "模型",
        "quant": "量化",
        "device": "裝置",
        "caption_type": "描述類型",
        "custom_prompt": "自訂提示",
        "custom_prompt_placeholder": "輸入你對模型的指示…",
        "trigger_word": "觸發詞",
        "trigger_word_placeholder": "選填，例如 mystyle",
        "advanced": "進階",
        "max_new_tokens": "最大生成長度",
        "temperature": "溫度 (temperature)",
        "top_p": "top_p",
        "seed": "隨機種子",
        "keep_loaded": "保持模型載入",
        "show_thinking": "顯示思考過程（除錯）",
        "caption": "▶  產生描述",
        "caption_folder": "▶  批次資料夾",
        "cancel": "取消",
        "add_images": "加入圖片",
        "add_folder": "加入資料夾",
        "clear_list": "清除",
        "drop_here": "將圖片拖放到此處\n或使用「加入圖片」/「加入資料夾」",
        "caption_output": "描述輸出",
        "copy": "複製",
        "save_txt": "儲存 .txt",
        "output_placeholder": "產生的描述會顯示於此，儲存前可自行編輯。",
        "auto": "自動",
        "cuda": "CUDA",
        "cpu": "CPU",
        "status_ready": "就緒",
        "status_loading": "正在載入模型…",
        "status_model_loaded": "模型：{name}（已載入）",
        "status_model_unloaded": "模型：{name}（未載入）",
        "status_no_model": "未選擇模型",
        "status_captioning": "正在產生描述…",
        "status_downloading": "正在下載 {name}…",
        "status_done": "完成",
        "status_cancelled": "已取消",
        "elapsed": "{sec:.1f} 秒",
        "device_cuda_named": "裝置：CUDA（{gpu}）",
        "device_cpu": "裝置：CPU",
        "copied": "已複製到剪貼簿",
        "saved_to": "已儲存至 {path}",
        "err_no_image": "請先選擇或加入圖片。",
        "err_no_files": "清單中沒有圖片，請先加入圖片或資料夾。",
        "err_title": "錯誤",
        "err_details": "詳細資訊",
        "download_title": "下載模型",
        "download_confirm": "模型「{name}」尚未下載。\n預估大小：{size}。\n是否立即下載？",
        "download_progress": "正在下載 {file} — {pct}%",
        "warn_hf_cpu": "⚠ HF/Transformers 在 CPU 上非常慢，CPU 建議使用 GGUF 後端。",
        "warn_big_model": "⚠ 此模型約需 {vram} GB 顯示記憶體，可能無法載入你的 GPU。",
        "warn_fp8": "⚠ FP8 權重需要較新的 GPU 與函式庫；可能需要改用非 FP8 版本。",
        "warn_gated": "⚠ 受限模型 — 請先透過「帳號」選單登入（且已取得存取權）再下載。",
        "account_menu": "帳號",
        "hf_login_action": "Hugging Face 登入…",
        "hf_logout_action": "登出",
        "hf_login_title": "Hugging Face 登入",
        "hf_login_prompt": "貼上你的 Hugging Face 存取權杖 (token)。\n可於 https://huggingface.co/settings/tokens 建立（權限：Read）。\n權杖只會儲存在本機，用於下載受限模型。",
        "hf_login_ok": "已登入為 {user}。",
        "hf_login_invalid": "無法驗證此權杖，請確認權杖（與網路連線）後再試。",
        "hf_logout_done": "已登出 Hugging Face。",
        "gated_needs_login": "「{name}」是受限模型。請以已取得此儲存庫存取權的 Hugging Face 權杖登入，之後便會繼續下載。",
        "account_logged_in": "🤗 {user}",
        "account_logged_out": "🤗 尚未登入",
        "language_menu": "語言",
        "confirm": "確認",
        "yes": "是",
        "no": "否",
        "batch_pending": "⏳",
        "batch_done": "✅",
        "batch_error": "❌",
        "batch_progress": "{done}/{total}",
        "save_caption_title": "儲存描述",
        "select_folder_title": "選擇圖片資料夾",
        "select_images_title": "選擇圖片",
        "csv_export": "同時輸出 captions.csv",
        "out_folder": "輸出資料夾（留空 = 與圖片同目錄）",
        "browse": "瀏覽…",
        "model_not_installed": "未下載",
        "model_installed": "已下載",
    },
}

# Native display names for the language switcher (never translated).
LOCALE_NAMES = {
    "en": "English",
    "zh-TW": "繁體中文",
}

_current = "en"


def available_locales():
    """Return an ordered list of (code, native_display_name) for the switcher."""
    return [(code, LOCALE_NAMES.get(code, code)) for code in STRINGS.keys()]


def set_locale(locale: str) -> None:
    global _current
    if locale in STRINGS:
        _current = locale


def get_locale() -> str:
    return _current


def tr(key: str, **kwargs) -> str:
    """Translate a key. Falls back to English, then to the raw key."""
    table = STRINGS.get(_current, {})
    value = table.get(key)
    if value is None:
        value = STRINGS["en"].get(key, key)
    if kwargs:
        try:
            return value.format(**kwargs)
        except (KeyError, IndexError):
            return value
    return value
