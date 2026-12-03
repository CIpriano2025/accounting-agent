"""Ferramentas de function calling. Toda saída é JSON com a chave `ok`."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from .chart import search_accounts
from .models import Account, JournalEntry, Partida
from .validator import validate_entry

MAX_REGISTRATION_ATTEMPTS = 3


class ConsultarPlanoContasInput(BaseModel):
    termo: str = Field(default="", description="Texto para buscar no nome, código ou grupo da conta. Vazio lista todas.")


class PartidaInput(BaseModel):
    conta: str = Field(description="Código da conta no plano de contas, por exemplo 4.1.2.")
    valor: float = Field(description="Valor positivo da partida em reais.")


class LancamentoInput(BaseModel):
    debitos: list[PartidaInput] = Field(description="Partidas de débito.")
    creditos: list[PartidaInput] = Field(description="Partidas de crédito.")
    historico: str = Field(description="Histórico do lançamento, em uma frase.")
    justificativa: str = Field(description="Justificativa curta da escolha das contas.")


@dataclass
class AgentState:
    accounts: list[Account]
    logger: object
    entry: JournalEntry | None = None
    registration_attempts: int = 0
    fatal_error: str | None = None

    def snapshot(self) -> dict:
        return {
            "lancamento_registrado": self.entry.to_dict() if self.entry else None,
            "tentativas_registro": self.registration_attempts,
        }


def _json(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _to_entry(data: LancamentoInput) -> JournalEntry:
    partidas = [
        Partida(p.conta.strip(), "debito", Decimal(str(p.valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        for p in data.debitos
    ] + [
        Partida(p.conta.strip(), "credito", Decimal(str(p.valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        for p in data.creditos
    ]
    return JournalEntry(partidas=partidas, historico=data.historico, justificativa=data.justificativa)


def build_tools(state: AgentState) -> list[BaseTool]:
    """Cria as tools com acesso ao estado da execução."""

    @tool("consultar_plano_contas", args_schema=ConsultarPlanoContasInput)
    def consultar_plano_contas(termo: str = "") -> str:
        """Consulta o plano de contas oficial. Use antes de escolher qualquer conta."""
        try:
            found = search_accounts(termo, state.accounts)
            return _json(
                {
                    "ok": True,
                    "termo": termo,
                    "total": len(found),
                    "contas": [
                        {"codigo": a.codigo, "nome": a.nome, "grupo": a.grupo} for a in found
                    ],
                }
            )
        except Exception as exc:  # tool nunca derruba o agente
            return _json({"ok": False, "erro": f"Falha ao consultar plano de contas: {exc}"})

    @tool("validar_lancamento", args_schema=LancamentoInput)
    def validar_lancamento(
        debitos: list[PartidaInput],
        creditos: list[PartidaInput],
        historico: str,
        justificativa: str,
    ) -> str:
        """Valida um lançamento sem registrá-lo. Use para conferir antes de registrar."""
        entry = _to_entry(
            LancamentoInput(
                debitos=debitos, creditos=creditos, historico=historico, justificativa=justificativa
            )
        )
        errors = validate_entry(entry, state.accounts)
        return _json({"ok": not errors, "valido": not errors, "erros": errors})

    @tool("registrar_lancamento", args_schema=LancamentoInput)
    def registrar_lancamento(
        debitos: list[PartidaInput],
        creditos: list[PartidaInput],
        historico: str,
        justificativa: str,
    ) -> str:
        """Registra o lançamento contábil. Só aceita lançamento validado e registra uma única vez."""
        if state.entry is not None:
            return _json({"ok": False, "erro": "Já existe um lançamento registrado nesta execução."})
        if state.fatal_error:
            return _json({"ok": False, "erro": state.fatal_error, "fatal": True})

        state.registration_attempts += 1
        entry = _to_entry(
            LancamentoInput(
                debitos=debitos, creditos=creditos, historico=historico, justificativa=justificativa
            )
        )
        errors = validate_entry(entry, state.accounts)
        if errors:
            if state.registration_attempts >= MAX_REGISTRATION_ATTEMPTS:
                state.fatal_error = (
                    f"Limite de {MAX_REGISTRATION_ATTEMPTS} tentativas de registro atingido. "
                    "Último erro: " + "; ".join(errors)
                )
            return _json(
                {
                    "ok": False,
                    "erro": "Lançamento inválido. Corrija e tente novamente.",
                    "erros": errors,
                    "tentativas": state.registration_attempts,
                    "fatal": bool(state.fatal_error),
                }
            )

        state.entry = entry
        state.logger.event("entry", entry=entry.to_dict())
        return _json(
            {
                "ok": True,
                "mensagem": "Lançamento registrado e validado.",
                "lancamento": entry.to_dict(),
            }
        )

    @tool("consultar_historico_execucao")
    def consultar_historico_execucao() -> str:
        """Retorna o estado atual da execução: lançamento registrado e tentativas."""
        return _json({"ok": True, **state.snapshot()})

    return [consultar_plano_contas, validar_lancamento, registrar_lancamento, consultar_historico_execucao]
