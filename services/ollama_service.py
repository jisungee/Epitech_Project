from __future__ import annotations

import json
import os
from urllib.error import URLError
from urllib.request import urlopen


OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_MODEL_CANDIDATES = ("llama3:latest", "llama3", "llama3.1", "deepseek-r1:1.5b")


def available_ollama_models() -> list[str]:
    try:
        with urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, json.JSONDecodeError):
        return []

    return [model.get("name", "") for model in payload.get("models", []) if model.get("name")]


def resolve_ollama_model() -> str:
    configured_model = os.getenv("OLLAMA_MODEL", "").strip()
    available_models = available_ollama_models()

    if configured_model and configured_model in available_models:
        return configured_model

    for candidate in DEFAULT_MODEL_CANDIDATES:
        if candidate in available_models:
            return candidate

    if available_models:
        return available_models[0]

    return configured_model or DEFAULT_MODEL_CANDIDATES[0]

