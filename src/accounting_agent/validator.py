"""Validação determinística. Nenhum LLM participa desta decisão."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .models import Account, JournalEntry


def validate_entry(entry: JournalEntry, accounts: list[Account]) -> list[str]:
    """Retorna a lista de erros. Lista vazia significa lançamento válido."""
    errors: list[str] = []
    valid_codes = {account.codigo for account in accounts}

    if len(entry.partidas) < 2:
        errors.append("Lançamento precisa de ao menos duas partidas (débito e crédito).")

    if not entry.historico.strip():
        errors.append("Histórico não pode ser vazio.")

    if not entry.justificativa.strip():
        errors.append("Justificativa não pode ser vazia.")

    for index, partida in enumerate(entry.partidas, start=1):
        if partida.tipo not in ("debito", "credito"):
            errors.append(f"Partida {index}: tipo deve ser 'debito' ou 'credito'.")
        if partida.conta not in valid_codes:
            errors.append(f"Partida {index}: conta '{partida.conta}' não existe no plano de contas.")
        if not isinstance(partida.valor, Decimal):
            errors.append(f"Partida {index}: valor inválido.")
            continue
        try:
            if partida.valor <= 0:
                errors.append(f"Partida {index}: valor deve ser maior que zero.")
        except InvalidOperation:
            errors.append(f"Partida {index}: valor inválido.")

    if entry.total_debitos != entry.total_creditos:
        errors.append(
            "Débitos e créditos não fecham: "
            f"débitos={entry.total_debitos:.2f}, créditos={entry.total_creditos:.2f}."
        )

    if entry.total_debitos == Decimal("0"):
        errors.append("Lançamento não pode ter valor total zero.")

    return errors
