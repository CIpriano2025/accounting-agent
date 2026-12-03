from accounting_agent.chart import find_account, load_chart, search_accounts


def test_load_chart_has_seven_accounts():
    accounts = load_chart()
    assert len(accounts) == 7
    assert {a.codigo for a in accounts} == {
        "1.1.1",
        "1.1.2",
        "1.1.3",
        "2.1.1",
        "3.1.1",
        "4.1.1",
        "4.1.2",
    }


def test_search_is_accent_insensitive():
    accounts = load_chart()
    found = search_accounts("aluguel", accounts)
    assert [a.codigo for a in found] == ["4.1.2"]


def test_search_by_code():
    accounts = load_chart()
    found = search_accounts("1.1.2", accounts)
    assert [a.codigo for a in found] == ["1.1.2"]


def test_search_unknown_returns_empty():
    assert search_accounts("xyz", load_chart()) == []


def test_find_account():
    accounts = load_chart()
    assert find_account("4.1.2", accounts).nome == "Despesa com aluguel"
    assert find_account("9.9.9", accounts) is None
