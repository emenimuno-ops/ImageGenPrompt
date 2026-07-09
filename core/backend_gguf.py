"""GGUF / llama.cpp backend (CPU or low-VRAM CUDA) via llama-cpp-python."""

import base64
import gc
import inspect
import io
import os
from typing import Callable, Dict, Optional

from PIL import Image

from .backend_base import Backend, CaptionRequest, strip_thinking
from .downloader import repo_local_dir, resolve_gguf_files


def _pil_to_data_uri(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _pick_chat_handler():
    """Return the best available vision chat-handler class for Qwen3-VL.

    Preference order:
      1. Qwen3VLChatHandler        — exact match (future llama-cpp-python versions)
      2. MTMDChatHandler           — llama.cpp's unified multimodal API; auto-detects
                                     the model family from the mmproj, so it handles
                                     Qwen3-VL correctly on current builds
      3. Qwen25VL / Qwen2VL / Llava — older per-family handlers (last resort)
    """
    from llama_cpp import llama_chat_format as fmt

    for candidate in (
        "Qwen3VLChatHandler",
        "MTMDChatHandler",
        "Qwen25VLChatHandler",
        "Qwen2VLChatHandler",
        "Llava15ChatHandler",
    ):
        handler = getattr(fmt, candidate, None)
        if handler is not None:
            return handler
    raise RuntimeError(
        "This llama-cpp-python has no multimodal chat handler. "
        "Upgrade to a version with Qwen-VL vision support."
    )


class GGUFBackend(Backend):
    def __init__(
        self,
        model_entry: Dict,
        device: str,
        quant: str = None,
        progress_cb: Optional[Callable[[str], None]] = None,
    ):
        super().__init__(model_entry, device, progress_cb)
        self.quant = quant or model_entry.get("default_quant") or "Q4_K_M"
        self.llm = None
        self._handler = None

    # ---------------------------------------------------------------- loading
    def load(self) -> None:
        from llama_cpp import Llama

        self._status("Loading model…")
        repo = self.model_entry["repo"]
        local_dir = repo_local_dir(repo)

        resolved = resolve_gguf_files(self.model_entry, self.quant)
        model_path = os.path.join(local_dir, os.path.basename(resolved["model"]))
        mmproj_path = os.path.join(local_dir, os.path.basename(resolved["mmproj"])) if resolved["mmproj"] else None

        if not os.path.exists(model_path):
            raise RuntimeError(f"GGUF model file not found: {model_path}. Download it first.")
        if mmproj_path and not os.path.exists(mmproj_path):
            raise RuntimeError(f"mmproj file not found: {mmproj_path}. Download it first.")
        if not mmproj_path:
            raise RuntimeError(
                "This GGUF model has no mmproj (vision projector) file configured; "
                "vision captioning requires one."
            )

        use_gpu = self.device == "cuda"

        handler_cls = _pick_chat_handler()
        handler_kwargs = dict(clip_model_path=mmproj_path, verbose=False)
        # MTMDChatHandler (and some newer handlers) accept use_gpu for the vision encoder.
        if "use_gpu" in inspect.signature(handler_cls.__init__).parameters:
            handler_kwargs["use_gpu"] = use_gpu
        self._handler = handler_cls(**handler_kwargs)

        n_gpu_layers = -1 if use_gpu else 0

        self.llm = Llama(
            model_path=model_path,
            chat_handler=self._handler,
            n_ctx=8192,
            n_gpu_layers=n_gpu_layers,
            verbose=False,
        )
        self.loaded = True
        self._status("Model loaded")

    # ------------------------------------------------------------- inference
    def caption(self, image: Image.Image, req: CaptionRequest) -> str:
        self.ensure_loaded()

        data_uri = _pil_to_data_uri(image)
        messages = [
            {"role": "system", "content": req.system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_uri}},
                    {"type": "text", "text": req.user_text or "Describe this image."},
                ],
            },
        ]

        seed = req.params.seed if (req.params.seed is not None and req.params.seed >= 0) else None
        kwargs = dict(
            messages=messages,
            max_tokens=req.params.max_new_tokens,
            temperature=req.params.temperature,
            top_p=req.params.top_p,
        )
        if seed is not None:
            kwargs["seed"] = seed

        result = self.llm.create_chat_completion(**kwargs)
        out_text = (result["choices"][0]["message"]["content"] or "").strip()

        if req.is_thinking_model and not req.params.show_thinking:
            out_text = strip_thinking(out_text)
        return out_text

    # ---------------------------------------------------------------- unload
    def unload(self) -> None:
        try:
            if self.llm is not None:
                self.llm.close()
        except Exception:
            pass
        self.llm = None
        self._handler = None
        self.loaded = False
        gc.collect()
        self._status("Model unloaded")
