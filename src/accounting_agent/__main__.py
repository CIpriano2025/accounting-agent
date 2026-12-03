"""CLI: python -m accounting_agent "<operacao>" ou --demo."""

from __future__ import annotations

import argparse
import sys

from .agent import build_llm, run_agent
from .config import load_settings
from .logging_utils import RunLogger

DEMO_OPERATIONS = {
    "A": "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária.",
    "B": "Compra de material de escritório à vista, no valor de R$ 480,00, paga em dinheiro.",
    "C": "Recebimento de R$ 1.200,00 de um cliente, referente a uma duplicata, depositado na conta bancária.",
}


def _print_summary(result) -> None:
    print("\n" + "=" * 60)
    print(f"RESULTADO: {'SUCESSO' if result.success else 'FALHA'}")
    print(f"Operação: {result.operacao}")
    print(f"Iterações: {result.iterations}")
    if result.entry:
        entry = result.entry.to_dict()
        print("Lançamento:")
        for partida in entry["partidas"]:
            print(f"  {partida['tipo'].upper():8} {partida['conta']}  R$ {partida['valor']}")
        print(f"  Histórico: {entry['historico']}")
        print(f"  Justificativa: {entry['justificativa']}")
        print(f"  Débitos R$ {entry['total_debitos']} = Créditos R$ {entry['total_creditos']}")
    if result.errors:
        print("Erros:")
        for error in result.errors:
            print(f"  - {error}")
    print("=" * 60)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="AccountingAgent 0.4")
    parser.add_argument("operacao", nargs="*", help="Operação contábil em texto livre.")
    parser.add_argument("--demo", action="store_true", help="Executa as operações A, B e C.")
    parser.add_argument("--max-iterations", type=int, default=None, help="Limite de iterações do loop.")
    parser.add_argument("--provider", default=None, help="groq | openrouter | openai")
    parser.add_argument("--model", default=None, help="Sobrescreve o modelo do provedor.")
    args = parser.parse_args(argv)

    if not args.demo and not args.operacao:
        parser.error("Informe a operação em texto livre ou use --demo.")

    settings = load_settings(provider=args.provider, model=args.model)
    llm = build_llm(settings)
    max_iterations = args.max_iterations or settings.max_iterations

    operations = DEMO_OPERATIONS if args.demo else {" ".join(args.operacao): " ".join(args.operacao)}
    results = []

    for label, operacao in operations.items():
        print(f"\n\n########## OPERAÇÃO {label} ##########")
        logger = RunLogger(run_label=f"operacao-{label}" if args.demo else "operacao")
        try:
            result = run_agent(
                operacao,
                max_iterations=max_iterations,
                llm=llm,
                logger=logger,
            )
        finally:
            logger.close()
        results.append(result)
        _print_summary(result)

    return 0 if all(result.success for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
