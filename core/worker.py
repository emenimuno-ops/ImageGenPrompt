"""QThread workers: model download and (single/batch) captioning.

All heavy work (download, model load, inference) runs here so the GUI thread
never blocks. Communication is via Qt signals only.
"""

import time
import traceback
from typing import Dict, List, Optional

from PySide6.QtCore import QThread, Signal
from PIL import Image

from .backend_base import Backend, CaptionRequest


# ------------------------------------------------------------------- download
class DownloadWorker(QThread):
    progress = Signal(int, str)   # percent, current file/label
    finished_ok = Signal(str)     # local path
    error = Signal(str)

    def __init__(self, kind: str, entry: Dict, quant: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.kind = kind          # "hf" | "gguf"
        self.entry = entry
        self.quant = quant

    def run(self):
        try:
            from .downloader import (
                download_hf_model,
                download_gguf_files,
                resolve_gguf_files,
            )

            def cb(pct, label):
                self.progress.emit(int(pct), str(label))

            if self.kind == "hf":
                path = download_hf_model(self.entry["repo"], cb)
                self.finished_ok.emit(path)
            else:
                resolved = resolve_gguf_files(self.entry, self.quant)
                files = [resolved["model"]]
                if resolved.get("mmproj"):
                    files.append(resolved["mmproj"])
                download_gguf_files(self.entry["repo"], files, cb)
                self.finished_ok.emit(self.entry["repo"])
        except Exception as e:
            self.error.emit(self._format_error(e))

    def _format_error(self, e: Exception) -> str:
        repo = self.entry.get("repo", "?")
        name = repo.split("/")[-1]
        # Gated / access-restricted repos need a HuggingFace login with granted access.
        is_gated = e.__class__.__name__ in ("GatedRepoError", "RepositoryNotFoundError")
        if not is_gated and "gated" in str(e).lower():
            is_gated = True
        if is_gated or "401" in str(e) or "403" in str(e):
            return (
                f"'{name}' is a gated / access-restricted model on Hugging Face.\n\n"
                f"To download it:\n"
                f"  1. Open https://huggingface.co/{repo} and click \"Agree and access\" "
                f"(or request access and wait for approval).\n"
                f"  2. Create a token at https://huggingface.co/settings/tokens\n"
                f"  3. In a terminal run:  huggingface-cli login   (paste the token)\n"
                f"  4. Restart this app and try again.\n\n"
                f"Or choose a non-gated model — e.g. Qwen3-VL-4B-Instruct (official, open).\n\n"
                f"{'-' * 40}\n{e}\n\n{traceback.format_exc()}"
            )
        return f"{e}\n\n{traceback.format_exc()}"


# ------------------------------------------------------------------- captioning
class CaptionWorker(QThread):
    status = Signal(str)
    item_started = Signal(str)                 # image path
    item_done = Signal(str, str, float)        # path, caption, elapsed seconds
    item_error = Signal(str, str)              # path, message
    batch_progress = Signal(int, int)          # done, total
    finished_all = Signal()
    error = Signal(str)                        # fatal (e.g. model load failed)

    def __init__(
        self,
        backend: Backend,
        image_paths: List[str],
        request: CaptionRequest,
        parent=None,
    ):
        super().__init__(parent)
        self.backend = backend
        self.image_paths = image_paths
        self.request = request
        self._cancel = False

    def request_cancel(self):
        self._cancel = True

    def run(self):
        try:
            self.status.emit("Loading model…")
            self.backend.progress_cb = lambda s: self.status.emit(s)
            self.backend.ensure_loaded()
        except Exception as e:
            self.error.emit(f"{e}\n\n{traceback.format_exc()}")
            return

        total = len(self.image_paths)
        done = 0
        for path in self.image_paths:
            if self._cancel:
                self.status.emit("Cancelled")
                break

            self.item_started.emit(path)
            t0 = time.time()
            try:
                with Image.open(path) as im:
                    im.load()
                    caption = self.backend.caption(im, self.request)
                elapsed = time.time() - t0
                self.item_done.emit(path, caption, elapsed)
            except Exception as e:
                self.item_error.emit(path, str(e))

            done += 1
            self.batch_progress.emit(done, total)

        if not self.request.params.keep_model_loaded:
            try:
                self.backend.unload()
            except Exception:
                pass

        self.finished_all.emit()
