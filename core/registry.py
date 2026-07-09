"""Loads the model registry (models.json + optional custom_models.json) and
caption presets (presets.json)."""

import json
import os
from typing import Any, Dict, List, Optional

from .paths import resource_path, user_config_path


def _load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class Preset:
    def __init__(self, data: Dict[str, Any]):
        self.name: str = data["name"]
        self.emoji: str = data.get("emoji", "")
        self.system_prompt: str = data["system_prompt"]
        # "tags" | "prose" | "custom"
        self.style: str = data.get("style", "prose")

    @property
    def label(self) -> str:
        return f"{self.emoji}  {self.name}".strip()

    @property
    def is_custom(self) -> bool:
        return self.style == "custom"

    @property
    def is_tags(self) -> bool:
        return self.style == "tags"


class Registry:
    def __init__(self):
        self.hf_models: List[Dict[str, Any]] = []
        self.gguf_models: List[Dict[str, Any]] = []
        self.presets: List[Preset] = []
        self.reload()

    # ------------------------------------------------------------------ presets
    def reload_presets(self) -> None:
        data = _load_json(resource_path("presets.json"))
        self.presets = [Preset(d) for d in data]

    def preset_by_name(self, name: str) -> Optional[Preset]:
        for p in self.presets:
            if p.name == name or p.label == name:
                return p
        return self.presets[0] if self.presets else None

    # ------------------------------------------------------------------- models
    def reload_models(self) -> None:
        base = _load_json(resource_path("models.json"))
        hf = list(base.get("hf_models", []))
        gguf = list(base.get("gguf_models", []))

        # Merge user's custom_models.json on top (matched by name -> override/extend).
        custom_path = user_config_path("custom_models.json")
        if os.path.exists(custom_path):
            try:
                custom = _load_json(custom_path)
                hf = self._merge_by_name(hf, custom.get("hf_models", []))
                gguf = self._merge_by_name(gguf, custom.get("gguf_models", []))
            except Exception:
                pass  # a broken custom file must never break startup

        self.hf_models = hf
        self.gguf_models = gguf

    @staticmethod
    def _merge_by_name(base: List[Dict], extra: List[Dict]) -> List[Dict]:
        by_name = {m["name"]: dict(m) for m in base}
        for m in extra:
            name = m.get("name")
            if not name:
                continue
            if name in by_name:
                by_name[name].update(m)
            else:
                by_name[name] = dict(m)
        return list(by_name.values())

    def reload(self) -> None:
        self.reload_models()
        self.reload_presets()

    # ------------------------------------------------------------------ lookups
    def hf_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        return next((m for m in self.hf_models if m["name"] == name), None)

    def gguf_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        return next((m for m in self.gguf_models if m["name"] == name), None)

    def default_hf(self) -> Optional[Dict[str, Any]]:
        for m in self.hf_models:
            if m.get("default"):
                return m
        return self.hf_models[0] if self.hf_models else None

    def models_for_backend(self, backend: str) -> List[Dict[str, Any]]:
        return self.hf_models if backend == "hf" else self.gguf_models
