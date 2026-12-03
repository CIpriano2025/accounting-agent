"""Leitura e busca do plano de contas. O plano vive em JSON, nunca no prompt."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from .models import Account

DEFAULT_CHART_PATH = Path(__file__).resolve().parents[2] / "data" / "plano_contas.json"


def _normalize(text: str) -> str:
    without_accents = unicodedata.normalize("NFKD", text)
    return "".join(c for c in without_accents if not unicodedata.combining(c)).lower().strip()


def load_chart(path: Path | None = None) -> list[Account]:
    chart_path = Path(path) if path else DEFAULT_CHART_PATH
    raw = json.loads(chart_path.read_text(encoding="utf-8"))
    return [Account(codigo=item["codigo"], nome=item["nome"], grupo=item["grupo"]) for item in raw]


def search_accounts(term: str, accounts: list[Account]) -> list[Account]:
    needle = _normalize(term)
    if not needle:
        return list(accounts)
    return [
        account
        for account in accounts
        if needle in _normalize(account.codigo) or needle in _normalize(account.nome) or needle in _normalize(account.grupo)
    ]


def find_account(code: str, accounts: list[Account]) -> Account | None:
    return next((account for account in accounts if account.codigo == code), None)
