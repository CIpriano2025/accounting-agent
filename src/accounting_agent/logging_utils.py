"""Log de execução: console legível + JSONL para auditoria."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def _brl(value: str) -> str:
    number = Decimal(str(value))
    return "R$ " + f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class RunLogger:
    def __init__(self, log_dir: Path | None = None, run_label: str = "run") -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safe_label = "".join(c if c.isalnum() or c in "-_" else "-" for c in run_label)[:40]
        directory = Path(log_dir) if log_dir else Path(__file__).resolve().parents[2] / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = directory / f"{safe_label}-{stamp}.jsonl"
        self.text_path = directory / f"{safe_label}-{stamp}.log"
        self._jsonl = self.jsonl_path.open("w", encoding="utf-8")
        self._text = self.text_path.open("w", encoding="utf-8")

    def event(self, kind: str, **payload) -> dict:
        record = {"ts": datetime.now().isoformat(timespec="seconds"), "event": kind, **payload}
        self._jsonl.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        self._jsonl.flush()

        line = self._format(kind, payload)
        print(line, flush=True)
        self._text.write(line + "\n")
        self._text.flush()
        return record

    def _format(self, kind: str, payload: dict) -> str:
        if kind == "plan":
            steps = "\n".join(f"   {i}. {step}" for i, step in enumerate(payload["etapas"], start=1))
            return f"[PLANO]\n{steps}"
        if kind == "tool_call":
            return f"[TOOL] {payload['tool']} <- {json.dumps(payload['args'], ensure_ascii=False)}"
        if kind == "tool_result":
            return f"[RESULTADO] {payload['tool']} -> {json.dumps(payload['result'], ensure_ascii=False)}"
        if kind == "iteration":
            return f"[ITERAÇÃO {payload['n']}]"
        if kind == "entry":
            entry = payload["entry"]
            lines = [f"[LANÇAMENTO] {entry['historico']}"]
            for partida in entry["partidas"]:
                lines.append(f"   {partida['tipo'].upper():8} {partida['conta']}  {_brl(partida['valor'])}")
            lines.append(
                f"   Débitos: {_brl(entry['total_debitos'])} | Créditos: {_brl(entry['total_creditos'])}"
            )
            lines.append(f"   Justificativa: {entry['justificativa']}")
            return "\n".join(lines)
        if kind == "error":
            return f"[ERRO] {payload['message']}"
        if kind == "final":
            return f"[FINAL] success={payload['success']} | {payload['message']}"
        return f"[{kind.upper()}] {json.dumps(payload, ensure_ascii=False, default=str)}"

    def close(self) -> None:
        self._jsonl.close()
        self._text.close()
