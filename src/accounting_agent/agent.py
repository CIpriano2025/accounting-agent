"""Planejamento e agent loop com limite de iterações e encerramento explícito."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from .chart import load_chart
from .config import Settings, load_settings
from .logging_utils import RunLogger
from .models import RunResult
from .prompts import PLANNING_PROMPT, SYSTEM_PROMPT
from .tools import AgentState, build_tools
from .validator import validate_entry

DEFAULT_PLAN = [
    "Consultar o plano de contas para identificar as contas exigidas pela operação.",
    "Classificar o fato contábil em débitos e créditos de igual valor.",
    "Validar o lançamento com a ferramenta determinística.",
    "Registrar o lançamento validado e encerrar.",
]


class Plan(BaseModel):
    etapas: list[str] = Field(description="Etapas ordenadas do plano de execução.")


def build_llm(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=0,
        timeout=120,
        max_retries=2,
    )


def make_plan(llm: ChatOpenAI, operacao: str, logger: RunLogger) -> list[str]:
    prompt = PLANNING_PROMPT.format(operacao=operacao)
    try:
        structured = llm.with_structured_output(Plan)
        plan = structured.invoke(prompt)
        steps = [step.strip() for step in plan.etapas if step.strip()]
        if steps:
            return steps
    except Exception as exc:
        logger.event("error", message=f"Falha ao gerar plano estruturado: {exc}. Usando plano padrão.")
    return list(DEFAULT_PLAN)


def _message_text(message) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, default=str)


def run_agent(
    operacao: str,
    max_iterations: int = 8,
    llm: ChatOpenAI | None = None,
    plan: list[str] | None = None,
    chart_path: Path | None = None,
    logger: RunLogger | None = None,
) -> RunResult:
    settings = load_settings() if llm is None else None
    llm = llm or build_llm(settings)
    owns_logger = logger is None
    logger = logger or RunLogger(run_label="accounting-agent")

    accounts = load_chart(chart_path)
    result = RunResult(success=False, operacao=operacao)

    try:
        result.plan = plan or make_plan(llm, operacao, logger)
        logger.event("plan", etapas=result.plan)

        state = AgentState(accounts=accounts, logger=logger)
        tools = build_tools(state)
        tool_map = {item.name: item for item in tools}
        bound_llm = llm.bind_tools(tools)

        plan_text = "\n".join(f"{i}. {step}" for i, step in enumerate(result.plan, start=1))
        messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(plano=plan_text, operacao=operacao)),
            HumanMessage(content="Execute o plano agora. Use as ferramentas e registre o lançamento."),
        ]

        for iteration in range(1, max_iterations + 1):
            result.iterations = iteration
            logger.event("iteration", n=iteration)

            try:
                response = bound_llm.invoke(messages)
            except Exception as exc:
                result.errors.append(f"Falha ao chamar o LLM na iteração {iteration}: {exc}")
                logger.event("error", message=result.errors[-1])
                break

            messages.append(response)

            if not response.tool_calls:
                result.final_message = _message_text(response)
                if state.entry is None:
                    result.errors.append(
                        "O agente respondeu sem usar ferramentas e sem registrar lançamento. "
                        f"Resposta: {result.final_message[:300]}"
                    )
                break

            for call in response.tool_calls:
                tool_name = call.get("name", "")
                tool_args = call.get("args") or {}
                call_id = call.get("id", f"call_{iteration}")

                logger.event("tool_call", tool=tool_name, args=tool_args)
                selected = tool_map.get(tool_name)
                if selected is None:
                    content = json.dumps(
                        {"ok": False, "erro": f"Ferramenta '{tool_name}' não existe."}, ensure_ascii=False
                    )
                else:
                    try:
                        content = selected.invoke(tool_args)
                        if not isinstance(content, str):
                            content = json.dumps(content, ensure_ascii=False, default=str)
                    except Exception as exc:
                        content = json.dumps(
                            {"ok": False, "erro": f"Falha ao executar {tool_name}: {exc}"}, ensure_ascii=False
                        )

                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError:
                    parsed = {"ok": False, "erro": f"Saída inválida da ferramenta: {content[:200]}"}
                logger.event("tool_result", tool=tool_name, result=parsed)

                messages.append(ToolMessage(content=content, tool_call_id=call_id, name=tool_name))

                if state.fatal_error:
                    break

            if state.entry is not None:
                result.final_message = "Lançamento registrado com sucesso."
                break

            if state.fatal_error:
                result.errors.append(state.fatal_error)
                break
        else:
            result.errors.append(
                f"Limite de {max_iterations} iterações atingido sem concluir o lançamento."
            )
            logger.event("error", message=result.errors[-1])

        if state.entry is not None:
            final_errors = validate_entry(state.entry, accounts)
            if final_errors:
                result.errors.extend(final_errors)
            else:
                result.success = True
                result.entry = state.entry
        elif not result.errors:
            result.errors.append("Execução encerrou sem lançamento registrado.")

        result.final_message = result.final_message or (
            "Lançamento concluído." if result.success else "Execução não concluída."
        )
        logger.event(
            "final",
            success=result.success,
            message=result.final_message,
            errors=result.errors,
        )
        return result
    finally:
        if owns_logger:
            logger.close()
