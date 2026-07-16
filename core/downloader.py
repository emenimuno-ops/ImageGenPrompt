"""Model downloads via huggingface_hub with byte-level progress callbacks.

huggingface_hub drives its transfer progress through tqdm; we inject a custom
tqdm subclass that reports aggregate bytes to a callback so the GUI can show a
real percentage instead of a spinner.
"""

import os
from typing import Callable, Dict, List, Optional

from .paths import models_dir


def repo_local_dir(repo: str) -> str:
    """Local directory a repo is downloaded into: ./models/<repo-name>/."""
    name = repo.split("/")[-1]
    return os.path.join(models_dir(), name)


# --------------------------------------------------------------------- progress
class _NullFile:
    """No-op stream so tqdm never writes to a (possibly ``None``) std stream.

    In a PyInstaller ``--windowed`` build ``sys.stderr`` is ``None``; tqdm's
    default output target is ``sys.stderr``, so it would crash with
    ``'NoneType' object has no attribute 'write'``. We drive the GUI progress
    bar from the tracker instead, so tqdm needs no real console output.
    """

    def write(self, *args, **kwargs):
        return 0

    def flush(self, *args, **kwargs):
        pass

    def isatty(self):
        return False


_NULL_FILE = _NullFile()


class _ProgressTqdm:
    """A tqdm-compatible class factory bound to a single ProgressTracker."""

    @staticmethod
    def make(tracker: "ProgressTracker"):
        # Prefer huggingface_hub's own tqdm subclass: newer hf (Xet transfer)
        # passes a `name=` kwarg that plain tqdm rejects, but hf's tqdm handles it.
        try:
            from huggingface_hub.utils.tqdm import tqdm as _base
        except Exception:  # pragma: no cover
            try:
                from tqdm.auto import tqdm as _base
            except Exception:
                from tqdm import tqdm as _base

        class _Tqdm(_base):
            def __init__(self, *a, **k):
                # Route tqdm's output to a null stream (its default is sys.stderr,
                # which is None in a windowed frozen build). Our tracker handles
                # the real progress display.
                if k.get("file") is None:
                    k["file"] = _NULL_FILE
                try:
                    super().__init__(*a, **k)
                except (TypeError, KeyError):
                    # base tqdm doesn't accept some hf-specific kwargs (e.g. `name`)
                    for extra in ("name",):
                        k.pop(extra, None)
                    super().__init__(*a, **k)
                tracker.register(id(self), getattr(self, "total", None))

            def update(self, n=1):
                # pass the current total each time: Xet transfers set/adjust
                # `total` *after* the bar is created.
                tracker.advance(id(self), n, getattr(self, "total", None))
                return super().update(n)

            def close(self):
                tracker.finish(id(self), getattr(self, "total", None))
                return super().close()

        return _Tqdm


class ProgressTracker:
    """Aggregates bytes across concurrent transfers into a bounded 0-100 percent.

    Robustness notes:
      * Bars with an unknown total (``None``/0) are ignored for the percentage
        (their ``done`` would otherwise blow the ratio up to billions and
        overflow Qt's C++ int).
      * Each bar's ``done`` is clamped to its own ``total`` so the aggregate can
        never exceed 100% even when Xet reports an outer file bar *and* inner
        chunk bars for the same bytes.
    """

    def __init__(self, callback: Optional[Callable[[int, str], None]] = None):
        self.callback = callback
        self.totals: Dict[int, int] = {}
        self.done: Dict[int, int] = {}
        self.current_file = ""

    def register(self, key: int, total: Optional[int]):
        if total:
            self.totals[key] = total
        self.done.setdefault(key, 0)

    def advance(self, key: int, n: int, total: Optional[int] = None):
        if total:
            self.totals[key] = total
        self.done[key] = self.done.get(key, 0) + max(0, int(n or 0))
        self._emit()

    def finish(self, key: int, total: Optional[int] = None):
        if total:
            self.totals[key] = total
        if key in self.totals:
            self.done[key] = self.totals[key]
        self._emit()

    def _emit(self):
        total = 0
        done = 0
        for key, t in self.totals.items():
            if t and t > 0:
                total += t
                done += min(self.done.get(key, 0), t)  # clamp per bar
        pct = int(done * 100 / total) if total > 0 else 0
        pct = max(0, min(100, pct))
        if self.callback:
            self.callback(pct, self.current_file)


# ---------------------------------------------------------------------- HF size
def estimate_repo_size(repo: str, allow_patterns: Optional[List[str]] = None) -> int:
    """Best-effort total download size in bytes (0 if it can't be determined)."""
    try:
        from huggingface_hub import HfApi

        info = HfApi().repo_info(repo, files_metadata=True)
        total = 0
        for s in info.siblings or []:
            if allow_patterns and not _matches_any(s.rfilename, allow_patterns):
                continue
            total += s.size or 0
        return total
    except Exception:
        return 0


def _matches_any(name: str, patterns: List[str]) -> bool:
    import fnmatch

    return any(fnmatch.fnmatch(name, p) or name == p for p in patterns)


def human_size(num: int) -> str:
    if num <= 0:
        return "unknown"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if num < 1024:
            return f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} PB"


# --------------------------------------------------------------- HF model download
def download_hf_model(repo: str, callback: Optional[Callable[[int, str], None]] = None) -> str:
    """snapshot_download the full HF repo into ./models/<name>/. Returns dir."""
    from huggingface_hub import snapshot_download

    tracker = ProgressTracker(callback)
    tracker.current_file = repo
    local_dir = repo_local_dir(repo)

    snapshot_download(
        repo_id=repo,
        local_dir=local_dir,
        tqdm_class=_ProgressTqdm.make(tracker),
        # skip redundant weight formats to save space where possible
        ignore_patterns=["*.pth", "*.onnx", "*.msgpack", "*.h5"],
    )
    if callback:
        callback(100, repo)
    return local_dir


# ------------------------------------------------------------- GGUF file download
def resolve_gguf_files(entry: Dict, quant: str) -> Dict[str, str]:
    """Return {'model': <file>, 'mmproj': <file>} verifying against the live repo.

    Falls back to the closest matching quant file if the listed name is absent.
    """
    repo = entry["repo"]
    quants = entry.get("quants", {})
    model_file = quants.get(quant) or next(iter(quants.values()))
    mmproj_file = entry.get("mmproj")

    try:
        from huggingface_hub import list_repo_files

        available = set(list_repo_files(repo))

        if model_file not in available:
            model_file = _closest(available, quant, model_file) or model_file
        if mmproj_file and mmproj_file not in available:
            mmproj_file = _closest_mmproj(available) or mmproj_file
    except Exception:
        pass  # offline / already downloaded — use the names as-is

    return {"model": model_file, "mmproj": mmproj_file}


def _closest(files, quant: str, wanted: str):
    ggufs = [f for f in files if f.lower().endswith(".gguf") and "mmproj" not in f.lower()]
    for f in ggufs:
        if quant.lower() in f.lower():
            return f
    return ggufs[0] if ggufs else None


def _closest_mmproj(files):
    for f in files:
        if "mmproj" in f.lower() and f.lower().endswith(".gguf"):
            return f
    return None


def download_gguf_files(
    repo: str, files: List[str], callback: Optional[Callable[[int, str], None]] = None
) -> Dict[str, str]:
    """hf_hub_download each requested file. Returns {filename: local_path}."""
    from huggingface_hub import hf_hub_download

    tracker = ProgressTracker(callback)
    local_dir = repo_local_dir(repo)
    out: Dict[str, str] = {}

    for f in files:
        if not f:
            continue
        tracker.current_file = f
        path = hf_hub_download(
            repo_id=repo,
            filename=f,
            local_dir=local_dir,
            tqdm_class=_ProgressTqdm.make(tracker),
        )
        out[f] = path
    if callback:
        callback(100, repo)
    return out
