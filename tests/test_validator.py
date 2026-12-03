from decimal import Decimal

from accounting_agent.chart import load_chart
from accounting_agent.models import JournalEntry, Partida
from accounting_agent.validator import validate_entry


def make_entry(debito="4.1.2", credito="1.1.2", valor="2500.00", historico="Aluguel", justificativa="Despesa do mês"):
    return JournalEntry(
        partidas=[
            Partida(debito, "debito", Decimal(valor)),
            Partida(credito, "credito", Decimal(valor)),
        ],
        historico=historico,
        justificativa=justificativa,
    )


def test_balanced_entry_is_valid():
    assert validate_entry(make_entry(), load_chart()) == []


def test_unbalanced_entry_fails():
    entry = JournalEntry(
        partidas=[
            Partida("4.1.2", "debito", Decimal("2500.00")),
            Partida("1.1.2", "credito", Decimal("2000.00")),
        ],
        historico="Aluguel",
        justificativa="Despesa do mês",
    )
    errors = validate_entry(entry, load_chart())
    assert any("não fecham" in error for error in errors)


def test_unknown_account_fails():
    errors = validate_entry(make_entry(debito="9.9.9"), load_chart())
    assert any("não existe" in error for error in errors)


def test_zero_value_fails():
    errors = validate_entry(make_entry(valor="0"), load_chart())
    assert any("maior que zero" in error for error in errors)


def test_empty_history_fails():
    errors = validate_entry(make_entry(historico="  "), load_chart())
    assert any("Histórico" in error for error in errors)


def test_single_line_fails():
    entry = JournalEntry(
        partidas=[Partida("4.1.2", "debito", Decimal("100"))],
        historico="Teste",
        justificativa="Teste",
    )
    assert any("ao menos duas partidas" in error for error in validate_entry(entry, load_chart()))
