"""AccountingAgent 0.4 — desafio do Ciclo 1 (I2A2).

Recebe uma operação contábil em texto livre, planeja, executa o plano com
ferramentas (function calling), valida em partidas dobradas e registra o
lançamento. Usa LangChain como framework base e um LLM real.

Execução:
    python agente.py "operação em texto livre"
    python agente.py --demo
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
CHART_PATH = BASE_DIR / "plano_contas.json"
LOG_DIR = BASE_DIR / "logs"
load_dotenv(BASE_DIR / ".env")

MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "8"))
MAX_REGISTRATION_ATTEMPTS = 3

PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY", "openai/gpt-oss-120b"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "google/gemini-2.5-flash-lite"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-4.1-mini"),
}

PLANNING_PROMPT = """Você é um agente contábil. Antes de executar, crie um plano curto e ordenado.

Operação recebida em texto livre:
{operacao}

Regras do plano:
- Entre 3 e 5 etapas, cada uma começando com um verbo no infinitivo.
- A primeira etapa deve ser consultar o plano de contas.
- A última etapa deve registrar e validar o lançamento em partidas dobradas.
- Não escolha números de conta no plano; descubra-os na execução.
"""

SYSTEM_PROMPT = """Você é o AccountingAgent, um agente contábil que executa lançamentos em partidas dobradas.

Plano aprovado para esta operação:
{plano}

Regras obrigatórias:
1. Use SEMPRE as ferramentas. Nunca responda com um lançamento inventado de memória.
2. Consulte o plano de contas antes de escolher qualquer conta. Use apenas códigos retornados pela ferramenta.
3. Registre o lançamento com `registrar_lancamento`. Todo lançamento tem débitos e créditos de igual valor.
4. Se uma ferramenta devolver erro, leia o erro e corrija a chamada. Não repita a mesma chamada inválida.
5. Encerre quando `registrar_lancamento` retornar ok=true. Não registre o mesmo lançamento duas vezes.
6. Se não conseguir completar, explique o motivo em uma frase curta.

Operação do usuário:
{operacao}
"""


# ---------------------------------------------------------------------------
# Plano de contas e lançamento
# ---------------------------------------------------------------------------


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).lower().strip()


def carregar_plano() -> list[dict]:
    return json.loads(CHART_PATH.read_text(encoding="utf-8"))


def buscar_contas(termo: str, contas: list[dict]) -> list[dict]:
    agulha = normalizar(termo)
    if not agulha:
        return contas
    return [
        conta
        for conta in contas
        if agulha in normalizar(conta["codigo"])
        or agulha in normalizar(conta["nome"])
        or agulha in normalizar(conta["grupo"])
    ]


def brl(valor: str | Decimal) -> str:
    numero = Decimal(str(valor))
    return "R$ " + f"{numero:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class Partida:
    conta: str
    tipo: Literal["debito", "credito"]
    valor: Decimal


@dataclass
class Lancamento:
    partidas: list[Partida]
    historico: str
    justificativa: str

    @property
    def total_debitos(self) -> Decimal:
        return sum((p.valor for p in self.partidas if p.tipo == "debito"), Decimal("0"))

    @property
    def total_creditos(self) -> Decimal:
        return sum((p.valor for p in self.partidas if p.tipo == "credito"), Decimal("0"))

    def para_dict(self) -> dict:
        return {
            "partidas": [
                {"conta": p.conta, "tipo": p.tipo, "valor": f"{p.valor:.2f}"} for p in self.partidas
            ],
            "historico": self.historico,
            "justificativa": self.justificativa,
            "total_debitos": f"{self.total_debitos:.2f}",
            "total_creditos": f"{self.total_creditos:.2f}",
        }


def validar_lancamento(entrada: Lancamento, contas: list[dict]) -> list[str]:
    """Validação determinística. Nenhum LLM participa desta decisão."""
    erros: list[str] = []
    codigos = {conta["codigo"] for conta in contas}

    if len(entrada.partidas) < 2:
        erros.append("Lançamento precisa de ao menos duas partidas (débito e crédito).")
    if not entrada.historico.strip():
        erros.append("Histórico não pode ser vazio.")
    if not entrada.justificativa.strip():
        erros.append("Justificativa não pode ser vazia.")

    for indice, partida in enumerate(entrada.partidas, start=1):
        if partida.tipo not in ("debito", "credito"):
            erros.append(f"Partida {indice}: tipo inválido.")
        if partida.conta not in codigos:
            erros.append(f"Partida {indice}: conta '{partida.conta}' não existe no plano de contas.")
        if not isinstance(partida.valor, Decimal):
            erros.append(f"Partida {indice}: valor inválido.")
            continue
        try:
            if partida.valor <= 0:
                erros.append(f"Partida {indice}: valor deve ser maior que zero.")
        except InvalidOperation:
            erros.append(f"Partida {indice}: valor inválido.")

    if entrada.total_debitos != entrada.total_creditos:
        erros.append(
            f"Débitos e créditos não fecham: débitos={entrada.total_debitos:.2f}, "
            f"créditos={entrada.total_creditos:.2f}."
        )
    if entrada.total_debitos == Decimal("0"):
        erros.append("Lançamento não pode ter valor total zero.")
    return erros


# ---------------------------------------------------------------------------
# Log de execução (evidência)
# ---------------------------------------------------------------------------


class Log:
    def __init__(self, rotulo: str = "execucao") -> None:
        LOG_DIR.mkdir(exist_ok=True)
        marca = datetime.now().strftime("%Y%m%d-%H%M%S")
        seguro = "".join(c if c.isalnum() or c in "-_" else "-" for c in rotulo)[:40]
        self.texto = (LOG_DIR / f"{seguro}-{marca}.log").open("w", encoding="utf-8")
        self.jsonl = (LOG_DIR / f"{seguro}-{marca}.jsonl").open("w", encoding="utf-8")

    def evento(self, tipo: str, **dados) -> None:
        registro = {"ts": datetime.now().isoformat(timespec="seconds"), "evento": tipo, **dados}
        self.jsonl.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
        self.jsonl.flush()
        linha = self._formatar(tipo, dados)
        print(linha, flush=True)
        self.texto.write(linha + "\n")
        self.texto.flush()

    def _formatar(self, tipo: str, dados: dict) -> str:
        if tipo == "plano":
            passos = "\n".join(f"   {i}. {p}" for i, p in enumerate(dados["etapas"], start=1))
            return f"[PLANO]\n{passos}"
        if tipo == "iteracao":
            return f"[ITERAÇÃO {dados['n']}]"
        if tipo == "tool":
            return f"[TOOL] {dados['nome']} <- {json.dumps(dados['args'], ensure_ascii=False)}"
        if tipo == "resultado":
            return f"[RESULTADO] {dados['nome']} -> {json.dumps(dados['resultado'], ensure_ascii=False)}"
        if tipo == "lancamento":
            linhas = [f"[LANÇAMENTO] {dados['historico']}"]
            for partida in dados["partidas"]:
                linhas.append(f"   {partida['tipo'].upper():8} {partida['conta']}  {brl(partida['valor'])}")
            linhas.append(f"   Débitos: {brl(dados['total_debitos'])} | Créditos: {brl(dados['total_creditos'])}")
            linhas.append(f"   Justificativa: {dados['justificativa']}")
            return "\n".join(linhas)
        if tipo == "erro":
            return f"[ERRO] {dados['mensagem']}"
        if tipo == "final":
            return f"[FINAL] sucesso={dados['sucesso']} | {dados['mensagem']}"
        return f"[{tipo.upper()}] {json.dumps(dados, ensure_ascii=False, default=str)}"

    def fechar(self) -> None:
        self.texto.close()
        self.jsonl.close()


# ---------------------------------------------------------------------------
# Ferramentas (function calling)
# ---------------------------------------------------------------------------


class ConsultaInput(BaseModel):
    termo: str = Field(default="", description="Busca no nome, código ou grupo. Vazio lista todas.")


class PartidaInput(BaseModel):
    conta: str = Field(description="Código da conta, por exemplo 4.1.2.")
    valor: float = Field(description="Valor positivo em reais.")


class LancamentoInput(BaseModel):
    debitos: list[PartidaInput] = Field(description="Partidas de débito.")
    creditos: list[PartidaInput] = Field(description="Partidas de crédito.")
    historico: str = Field(description="Histórico do lançamento, em uma frase.")
    justificativa: str = Field(description="Justificativa curta da escolha das contas.")


@dataclass
class Estado:
    contas: list[dict]
    log: Log
    lancamento: Lancamento | None = None
    tentativas: int = 0
    erro_fatal: str | None = None


def json_ok(dados: dict) -> str:
    return json.dumps(dados, ensure_ascii=False)


def montar_lancamento(dados: LancamentoInput) -> Lancamento:
    centavos = Decimal("0.01")
    partidas = [
        Partida(p.conta.strip(), "debito", Decimal(str(p.valor)).quantize(centavos, rounding=ROUND_HALF_UP))
        for p in dados.debitos
    ] + [
        Partida(p.conta.strip(), "credito", Decimal(str(p.valor)).quantize(centavos, rounding=ROUND_HALF_UP))
        for p in dados.creditos
    ]
    return Lancamento(partidas, dados.historico, dados.justificativa)


def criar_ferramentas(estado: Estado) -> list[BaseTool]:
    @tool("consultar_plano_contas", args_schema=ConsultaInput)
    def consultar_plano_contas(termo: str = "") -> str:
        """Consulta o plano de contas oficial. Use antes de escolher qualquer conta."""
        try:
            encontradas = buscar_contas(termo, estado.contas)
            return json_ok({"ok": True, "total": len(encontradas), "contas": encontradas})
        except Exception as exc:
            return json_ok({"ok": False, "erro": f"Falha ao consultar plano: {exc}"})

    def _validar(debitos, creditos, historico, justificativa) -> str:
        entrada = montar_lancamento(
            LancamentoInput(
                debitos=debitos, creditos=creditos, historico=historico, justificativa=justificativa
            )
        )
        erros = validar_lancamento(entrada, estado.contas)
        return json_ok({"ok": not erros, "valido": not erros, "erros": erros})

    @tool("validar_lancamento", args_schema=LancamentoInput)
    def validar_lancamento_tool(
        debitos: list[PartidaInput],
        creditos: list[PartidaInput],
        historico: str,
        justificativa: str,
    ) -> str:
        """Valida um lançamento sem registrá-lo."""
        return _validar(debitos, creditos, historico, justificativa)

    @tool("registrar_lancamento", args_schema=LancamentoInput)
    def registrar_lancamento(
        debitos: list[PartidaInput],
        creditos: list[PartidaInput],
        historico: str,
        justificativa: str,
    ) -> str:
        """Registra o lançamento validado. Registra uma única vez por execução."""
        if estado.lancamento is not None:
            return json_ok({"ok": False, "erro": "Já existe um lançamento registrado nesta execução."})
        if estado.erro_fatal:
            return json_ok({"ok": False, "erro": estado.erro_fatal, "fatal": True})

        estado.tentativas += 1
        entrada = montar_lancamento(
            LancamentoInput(
                debitos=debitos, creditos=creditos, historico=historico, justificativa=justificativa
            )
        )
        erros = validar_lancamento(entrada, estado.contas)
        if erros:
            if estado.tentativas >= MAX_REGISTRATION_ATTEMPTS:
                estado.erro_fatal = (
                    f"Limite de {MAX_REGISTRATION_ATTEMPTS} tentativas de registro. "
                    "Último erro: " + "; ".join(erros)
                )
            return json_ok(
                {
                    "ok": False,
                    "erro": "Lançamento inválido. Corrija e tente novamente.",
                    "erros": erros,
                    "tentativas": estado.tentativas,
                    "fatal": bool(estado.erro_fatal),
                }
            )

        estado.lancamento = entrada
        estado.log.evento("lancamento", **entrada.para_dict())
        return json_ok({"ok": True, "mensagem": "Lançamento registrado e validado.", "lancamento": entrada.para_dict()})

    @tool("consultar_historico_execucao")
    def consultar_historico_execucao() -> str:
        """Retorna o estado atual: lançamento registrado e tentativas."""
        return json_ok(
            {
                "ok": True,
                "lancamento_registrado": estado.lancamento.para_dict() if estado.lancamento else None,
                "tentativas_registro": estado.tentativas,
            }
        )

    return [consultar_plano_contas, validar_lancamento_tool, registrar_lancamento, consultar_historico_execucao]


# ---------------------------------------------------------------------------
# Planejamento e agent loop
# ---------------------------------------------------------------------------


class Plano(BaseModel):
    etapas: list[str] = Field(description="Etapas ordenadas do plano de execução.")


PLANO_PADRAO = [
    "Consultar o plano de contas para identificar as contas exigidas pela operação.",
    "Classificar o fato contábil em débitos e créditos de igual valor.",
    "Validar o lançamento com a ferramenta determinística.",
    "Registrar o lançamento validado e encerrar.",
]


def criar_llm() -> ChatOpenAI:
    provedor = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    if provedor not in PROVIDERS:
        raise SystemExit(f"Provedor '{provedor}' desconhecido. Use: {', '.join(PROVIDERS)}.")
    base_url, chave_env, modelo_padrao = PROVIDERS[provedor]
    chave = os.getenv(chave_env, "").strip()
    if not chave:
        raise SystemExit(f"Configure {chave_env} no arquivo .env.")
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL", modelo_padrao),
        api_key=chave,
        base_url=base_url,
        temperature=0,
        timeout=120,
        max_retries=2,
    )


def gerar_plano(llm: ChatOpenAI, operacao: str, log: Log) -> list[str]:
    try:
        resposta = llm.with_structured_output(Plano).invoke(PLANNING_PROMPT.format(operacao=operacao))
        etapas = [etapa.strip() for etapa in resposta.etapas if etapa.strip()]
        if etapas:
            return etapas
    except Exception as exc:
        log.evento("erro", mensagem=f"Falha ao gerar plano: {exc}. Usando plano padrão.")
    return list(PLANO_PADRAO)


def executar(operacao: str, max_iteracoes: int = MAX_ITERATIONS, rotulo: str = "operacao") -> dict:
    log = Log(rotulo)
    try:
        llm = criar_llm()
        contas = carregar_plano()
        plano = gerar_plano(llm, operacao, log)
        log.evento("plano", etapas=plano)

        estado = Estado(contas=contas, log=log)
        ferramentas = criar_ferramentas(estado)
        por_nome = {ferramenta.name: ferramenta for ferramenta in ferramentas}
        llm_com_tools = llm.bind_tools(ferramentas)

        plano_txt = "\n".join(f"{i}. {p}" for i, p in enumerate(plano, start=1))
        mensagens = [
            SystemMessage(content=SYSTEM_PROMPT.format(plano=plano_txt, operacao=operacao)),
            HumanMessage(content="Execute o plano agora. Use as ferramentas e registre o lançamento."),
        ]

        erros: list[str] = []
        iteracoes = 0

        for iteracoes in range(1, max_iteracoes + 1):
            log.evento("iteracao", n=iteracoes)
            try:
                resposta = llm_com_tools.invoke(mensagens)
            except Exception as exc:
                erros.append(f"Falha ao chamar o LLM na iteração {iteracoes}: {exc}")
                log.evento("erro", mensagem=erros[-1])
                break

            mensagens.append(resposta)

            if not resposta.tool_calls:
                texto = resposta.content if isinstance(resposta.content, str) else str(resposta.content)
                if estado.lancamento is None:
                    erros.append("O agente respondeu sem usar ferramentas e sem registrar lançamento.")
                break

            for chamada in resposta.tool_calls:
                nome = chamada.get("name", "")
                argumentos = chamada.get("args") or {}
                identificador = chamada.get("id", f"call_{iteracoes}")
                log.evento("tool", nome=nome, args=argumentos)

                ferramenta = por_nome.get(nome)
                if ferramenta is None:
                    conteudo = json_ok({"ok": False, "erro": f"Ferramenta '{nome}' não existe."})
                else:
                    try:
                        conteudo = ferramenta.invoke(argumentos)
                        if not isinstance(conteudo, str):
                            conteudo = json_ok({"ok": False, "erro": "Saída inválida da ferramenta."})
                    except Exception as exc:
                        conteudo = json_ok({"ok": False, "erro": f"Falha ao executar {nome}: {exc}"})

                try:
                    resultado = json.loads(conteudo)
                except json.JSONDecodeError:
                    resultado = {"ok": False, "erro": "Saída inválida da ferramenta."}
                log.evento("resultado", nome=nome, resultado=resultado)
                mensagens.append(ToolMessage(content=conteudo, tool_call_id=identificador, name=nome))

                if estado.erro_fatal:
                    break

            if estado.lancamento is not None:
                break
            if estado.erro_fatal:
                erros.append(estado.erro_fatal)
                break
        else:
            erros.append(f"Limite de {max_iteracoes} iterações atingido sem concluir o lançamento.")
            log.evento("erro", mensagem=erros[-1])

        sucesso = False
        if estado.lancamento is not None:
            erros.extend(validar_lancamento(estado.lancamento, contas))
            sucesso = not erros
        elif not erros:
            erros.append("Execução encerrou sem lançamento registrado.")

        mensagem = "Lançamento concluído." if sucesso else "Execução não concluída."
        log.evento("final", sucesso=sucesso, mensagem=mensagem, erros=erros)
        return {
            "sucesso": sucesso,
            "operacao": operacao,
            "lancamento": estado.lancamento,
            "erros": erros,
            "iteracoes": iteracoes,
            "plano": plano,
        }
    finally:
        log.fechar()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

DEMO = {
    "A": "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária.",
    "B": "Compra de material de escritório à vista, no valor de R$ 480,00, paga em dinheiro.",
    "C": "Recebimento de R$ 1.200,00 de um cliente, referente a uma duplicata, depositado na conta bancária.",
}


def resumo(resultado: dict) -> None:
    print("\n" + "=" * 60)
    print(f"RESULTADO: {'SUCESSO' if resultado['sucesso'] else 'FALHA'}")
    print(f"Operação: {resultado['operacao']}")
    print(f"Iterações: {resultado['iteracoes']}")
    lancamento = resultado["lancamento"]
    if lancamento:
        print("Lançamento:")
        for partida in lancamento.partidas:
            print(f"  {partida.tipo.upper():8} {partida.conta}  {brl(partida.valor)}")
        print(f"  Histórico: {lancamento.historico}")
        print(f"  Justificativa: {lancamento.justificativa}")
        print(f"  Débitos {brl(lancamento.total_debitos)} = Créditos {brl(lancamento.total_creditos)}")
    for erro in resultado["erros"]:
        print(f"  ERRO: {erro}")
    print("=" * 60)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="AccountingAgent 0.4")
    parser.add_argument("operacao", nargs="*", help="Operação contábil em texto livre.")
    parser.add_argument("--demo", action="store_true", help="Executa as operações A, B e C.")
    parser.add_argument("--max-iterations", type=int, default=MAX_ITERATIONS)
    args = parser.parse_args()

    if not args.demo and not args.operacao:
        parser.error("Informe a operação ou use --demo.")

    operacoes = DEMO if args.demo else {"unica": " ".join(args.operacao)}
    resultados = []
    for rotulo, operacao in operacoes.items():
        print(f"\n\n########## OPERAÇÃO {rotulo} ##########")
        resultado = executar(operacao, args.max_iterations, rotulo=f"operacao-{rotulo}")
        resultados.append(resultado)
        resumo(resultado)
    return 0 if all(r["sucesso"] for r in resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
