from langchain_core.messages import AIMessage

from accounting_agent.agent import run_agent
from accounting_agent.logging_utils import RunLogger

PLAN = ["Consultar contas", "Registrar lançamento"]


class ScriptedLLM:
    def __init__(self, responses):
        self.responses = list(responses)

    def bind_tools(self, tools):
        self.tools = tools
        return self

    def invoke(self, messages):
        return self.responses.pop(0)


def tool_call(name, args, call_id="call_1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


def registrar_args(valor_credito=2500):
    return {
        "debitos": [{"conta": "4.1.2", "valor": 2500}],
        "creditos": [{"conta": "1.1.2", "valor": valor_credito}],
        "historico": "Pagamento de aluguel de novembro/2026",
        "justificativa": "Despesa do mês paga por transferência.",
    }


def execute(responses, tmp_path, max_iterations=8):
    logger = RunLogger(tmp_path, run_label="teste-loop")
    try:
        return run_agent(
            "Pagamento de aluguel de R$ 2.500,00",
            max_iterations=max_iterations,
            llm=ScriptedLLM(responses),
            plan=PLAN,
            logger=logger,
        )
    finally:
        logger.close()


def test_lancamento_valido_encerra_com_sucesso(tmp_path):
    result = execute([tool_call("registrar_lancamento", registrar_args())], tmp_path)
    assert result.success is True
    assert result.entry is not None
    assert result.entry.total_debitos == result.entry.total_creditos
    assert result.iterations == 1
    assert result.plan == PLAN


def test_erro_de_ferramenta_permite_correcao(tmp_path):
    responses = [
        tool_call("registrar_lancamento", registrar_args(valor_credito=2000), "call_1"),
        tool_call("registrar_lancamento", registrar_args(), "call_2"),
    ]
    result = execute(responses, tmp_path)
    assert result.success is True
    assert result.iterations == 2


def test_resposta_sem_ferramenta_falha(tmp_path):
    result = execute([AIMessage(content="Não precisei de ferramentas.")], tmp_path)
    assert result.success is False
    assert any("sem usar ferramentas" in error for error in result.errors)


def test_limite_de_iteracoes_encerra(tmp_path):
    responses = [
        tool_call("consultar_plano_contas", {"termo": "aluguel"}, f"call_{i}") for i in range(2)
    ]
    result = execute(responses, tmp_path, max_iterations=2)
    assert result.success is False
    assert result.iterations == 2
    assert any("Limite de 2 iterações" in error for error in result.errors)


def test_tres_registros_invalidos_encerram(tmp_path):
    responses = [
        tool_call("registrar_lancamento", registrar_args(valor_credito=2000), f"call_{i}") for i in range(3)
    ]
    result = execute(responses, tmp_path)
    assert result.success is False
    assert any("Limite de 3 tentativas" in error for error in result.errors)
