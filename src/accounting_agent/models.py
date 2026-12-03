"""Modelos de domínio do agente contábil."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

TipoPartida = Literal["debito", "credito"]


@dataclass(frozen=True)
class Account:
    codigo: str
    nome: str
    grupo: str


@dataclass(frozen=True)
class Partida:
    conta: str
    tipo: TipoPartida
    valor: Decimal


@dataclass
class JournalEntry:
    partidas: list[Partida]
    historico: str
    justificativa: str

    @property
    def total_debitos(self) -> Decimal:
        return sum((p.valor for p in self.partidas if p.tipo == "debito"), Decimal("0"))

    @property
    def total_creditos(self) -> Decimal:
        return sum((p.valor for p in self.partidas if p.tipo == "credito"), Decimal("0"))

    def to_dict(self) -> dict:
        return {
            "partidas": [
                {"conta": p.conta, "tipo": p.tipo, "valor": f"{p.valor:.2f}"}
                for p in self.partidas
            ],
            "historico": self.historico,
            "justificativa": self.justificativa,
            "total_debitos": f"{self.total_debitos:.2f}",
            "total_creditos": f"{self.total_creditos:.2f}",
        }


@dataclass
class RunResult:
    success: bool
    operacao: str
    entry: JournalEntry | None = None
    plan: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    iterations: int = 0
    final_message: str = ""
    events: list[dict] = field(default_factory=list)
