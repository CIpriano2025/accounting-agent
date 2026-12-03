"""Configuração por ambiente. Segredos só vêm do .env / variáveis do sistema."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv()

PROVIDERS: dict[str, dict[str, str]] = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_var": "GROQ_API_KEY",
        "default_model": "openai/gpt-oss-120b",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_var": "OPENROUTER_API_KEY",
        "default_model": "google/gemini-2.5-flash-lite",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "key_var": "OPENAI_API_KEY",
        "default_model": "gpt-4.1-mini",
    },
}


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    api_key: str
    base_url: str
    max_iterations: int


def load_settings(provider: str | None = None, model: str | None = None) -> Settings:
    provider = (provider or os.getenv("LLM_PROVIDER", "groq")).strip().lower()
    if provider not in PROVIDERS:
        raise ValueError(f"Provedor '{provider}' desconhecido. Use: {', '.join(PROVIDERS)}.")

    config = PROVIDERS[provider]
    api_key = os.getenv(config["key_var"], "").strip()
    if not api_key:
        raise ValueError(
            f"Variável {config['key_var']} não configurada. Copie .env.example para .env e preencha a chave."
        )

    return Settings(
        provider=provider,
        model=model or os.getenv("LLM_MODEL", config["default_model"]),
        api_key=api_key,
        base_url=config["base_url"],
        max_iterations=int(os.getenv("MAX_ITERATIONS", "8")),
    )
