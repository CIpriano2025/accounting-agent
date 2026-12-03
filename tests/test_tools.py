import json

from accounting_agent.chart import load_chart
from accounting_agent.logging_utils import RunLogger
from accounting_agent.tools import AgentState, build_tools


def make_state(tmp_path):
    logger = RunLogger(tmp_path, run_label="teste-tools")
    return AgentState(accounts=load_chart(), logger=logger), logger


def tool_by_name(tools, name):
    return next(tool for tool in tools if tool.name == name)


def lancamento_valido():
    return {
        "debitos": [{"conta": "4.1.2", "valor": 2500}],
        "creditos": [{"conta": "1.1.2", "valor": 2500}],
        "historico": "Pagamento de aluguel de novembro/2026",
        "justificativa": "Despesa incorrida no mês, paga por transferência.",
    }


def test_consultar_plano_contas(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "consultar_plano_contas")
    result = json.loads(tool.invoke({"termo": "aluguel"}))
    assert result["ok"] is True
    assert [conta["codigo"] for conta in result["contas"]] == ["4.1.2"]


def test_registrar_lancamento_valido(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "registrar_lancamento")
    result = json.loads(tool.invoke(lancamento_valido()))
    assert result["ok"] is True
    assert state.entry is not None
    assert state.entry.total_debitos == state.entry.total_creditos


def test_registrar_invalido_nao_grava(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "registrar_lancamento")
    data = lancamento_valido()
    data["creditos"][0]["valor"] = 2000
    result = json.loads(tool.invoke(data))
    assert result["ok"] is False
    assert state.entry is None
    assert state.registration_attempts == 1


def test_nao_permite_duplicidade(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "registrar_lancamento")
    assert json.loads(tool.invoke(lancamento_valido()))["ok"] is True
    second = json.loads(tool.invoke(lancamento_valido()))
    assert second["ok"] is False
    assert "Já existe" in second["erro"]


def test_limite_de_tentativas_encerra(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "registrar_lancamento")
    data = lancamento_valido()
    data["creditos"][0]["valor"] = 2000
    for _ in range(3):
        result = json.loads(tool.invoke(data))
    assert result["fatal"] is True
    assert state.fatal_error is not None


def test_validar_nao_registra(tmp_path):
    state, _ = make_state(tmp_path)
    tool = tool_by_name(build_tools(state), "validar_lancamento")
    result = json.loads(tool.invoke(lancamento_valido()))
    assert result["ok"] is True
    assert state.entry is None
