"""Abstract inference backend."""

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

from PIL import Image

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


@dataclass
class GenParams:
    max_new_tokens: int = 1024
    temperature: float = 0.6
    top_p: float = 0.9
    seed: int = -1  # -1 => random
    keep_model_loaded: bool = True
    show_thinking: bool = False


@dataclass
class CaptionRequest:
    system_prompt: str
    user_text: str = "Describe this image."
    is_thinking_model: bool = False
    params: GenParams = field(default_factory=GenParams)


def strip_thinking(text: str) -> str:
    """Remove <think>...</think> blocks. Also drops a dangling unclosed one."""
    text = _THINK_RE.sub("", text)
    # Handle an unterminated <think> that ran out of tokens.
    if "<think>" in text and "</think>" not in text:
        text = text.split("<think>", 1)[0]
    return text.strip()


class Backend:
    """Common interface. Subclasses implement load()/caption()/unload().

    A `progress_cb(str)` may be set so the worker can surface status text
    (e.g. "Loading model…") on the UI thread.
    """

    def __init__(self, model_entry: Dict, device: str, progress_cb: Optional[Callable[[str], None]] = None):
        self.model_entry = model_entry
        self.device = device  # "cuda" | "cpu"
        self.progress_cb = progress_cb or (lambda s: None)
        self.loaded = False

    @property
    def name(self) -> str:
        return self.model_entry.get("name", "?")

    def load(self) -> None:
        raise NotImplementedError

    def caption(self, image: Image.Image, req: CaptionRequest) -> str:
        raise NotImplementedError

    def unload(self) -> None:
        raise NotImplementedError

    # convenience -----------------------------------------------------------
    def ensure_loaded(self) -> None:
        if not self.loaded:
            self.load()

    def _status(self, msg: str) -> None:
        try:
            self.progress_cb(msg)
        except Exception:
            pass
