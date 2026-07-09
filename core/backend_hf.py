"""Hugging Face / Transformers backend (GPU-first, CPU allowed but slow)."""

import gc
import os
from typing import Dict, Optional, Callable

from PIL import Image

from .backend_base import Backend, CaptionRequest, strip_thinking
from .downloader import repo_local_dir


class HFBackend(Backend):
    def __init__(self, model_entry: Dict, device: str, progress_cb: Optional[Callable[[str], None]] = None):
        super().__init__(model_entry, device, progress_cb)
        self.model = None
        self.processor = None
        self._torch = None

    # ---------------------------------------------------------------- loading
    def load(self) -> None:
        import torch  # imported lazily so the GUI shell starts without torch

        self._torch = torch
        self._status("Loading model…")

        repo = self.model_entry["repo"]
        family = self.model_entry.get("family", "qwen3vl")
        local = repo_local_dir(repo)
        model_path = local if _looks_downloaded(local) else repo

        use_cuda = self.device == "cuda" and torch.cuda.is_available()
        dtype = torch.float16 if use_cuda else torch.float32
        device_map = "cuda:0" if use_cuda else "cpu"

        from transformers import AutoProcessor

        self.processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)

        if family == "qwen25vl":
            from transformers import Qwen2_5_VLForConditionalGeneration as ModelCls
        else:
            from transformers import AutoModelForImageTextToText as ModelCls

        # transformers >= 5.0 renamed `torch_dtype` -> `dtype`; older uses torch_dtype.
        common = dict(device_map=device_map, trust_remote_code=True)
        try:
            self.model = ModelCls.from_pretrained(model_path, dtype=dtype, **common)
        except TypeError:
            self.model = ModelCls.from_pretrained(model_path, torch_dtype=dtype, **common)
        except Exception as e:
            if self.model_entry.get("fp8"):
                raise RuntimeError(
                    "Failed to load the FP8 variant on this machine. "
                    "FP8 needs a recent GPU and up-to-date transformers/accelerate. "
                    "Try the non-FP8 model instead.\n\n" + str(e)
                )
            raise

        self.model.eval()
        self.loaded = True
        self._status("Model loaded")

    # ------------------------------------------------------------- inference
    def caption(self, image: Image.Image, req: CaptionRequest) -> str:
        self.ensure_loaded()
        torch = self._torch

        if req.params.seed is not None and req.params.seed >= 0:
            torch.manual_seed(req.params.seed)
            if torch.cuda.is_available():
                torch.cuda.manual_seed_all(req.params.seed)

        image = image.convert("RGB")

        messages = [
            {"role": "system", "content": req.system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": image},
                    {"type": "text", "text": req.user_text or "Describe this image."},
                ],
            },
        ]

        text = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )

        image_inputs = self._collect_images(messages)
        inputs = self.processor(
            text=[text], images=image_inputs, padding=True, return_tensors="pt"
        )
        inputs = inputs.to(self.model.device)

        do_sample = req.params.temperature > 0
        gen_kwargs = dict(
            max_new_tokens=req.params.max_new_tokens,
            do_sample=do_sample,
        )
        if do_sample:
            gen_kwargs.update(temperature=req.params.temperature, top_p=req.params.top_p)

        with torch.inference_mode():
            generated = self.model.generate(**inputs, **gen_kwargs)

        trimmed = [out[len(inp):] for inp, out in zip(inputs.input_ids, generated)]
        out_text = self.processor.batch_decode(
            trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0].strip()

        if req.is_thinking_model and not req.params.show_thinking:
            out_text = strip_thinking(out_text)
        return out_text

    def _collect_images(self, messages):
        """Prefer qwen_vl_utils.process_vision_info; fall back to raw PIL list."""
        try:
            from qwen_vl_utils import process_vision_info

            image_inputs, _ = process_vision_info(messages)
            return image_inputs
        except Exception:
            imgs = []
            for m in messages:
                content = m.get("content")
                if isinstance(content, list):
                    for c in content:
                        if c.get("type") == "image":
                            imgs.append(c["image"])
            return imgs

    # ---------------------------------------------------------------- unload
    def unload(self) -> None:
        self.model = None
        self.processor = None
        self.loaded = False
        gc.collect()
        try:
            if self._torch is not None and self._torch.cuda.is_available():
                self._torch.cuda.empty_cache()
        except Exception:
            pass
        self._status("Model unloaded")


def _looks_downloaded(local_dir: str) -> bool:
    if not os.path.isdir(local_dir):
        return False
    return os.path.exists(os.path.join(local_dir, "config.json"))
