# AccountingAgent 0.4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Entregar agente contábil com planejamento explícito, tools por function calling, loop com limite e validação determinística.

**Architecture:** Loop manual sobre `ChatOpenAI.bind_tools`, com estado de execução, log JSONL e validador em `Decimal`. Plano de contas em JSON lido apenas pela tool.

**Tech Stack:** Python 3.12, langchain-core, langchain-openai, python-dotenv, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-accounting-agent-design.md`

## Global Constraints

- Modelo padrão: `openai/gpt-oss-120b` via `https://api.groq.com/openai/v1`.
- `MAX_ITERATIONS=8`.
- Chave só em `.env`; `.env` no `.gitignore`.
- Contas exatas: `1.1.1`, `1.1.2`, `1.1.3`, `2.1.1`, `3.1.1`, `4.1.1`, `4.1.2`.
- Relatório em português, sem jargão desnecessário.

## Review Focus

- Operação com valor negativo ou zero deve ser recusada.
- Conta inexistente deve gerar erro devolvido ao LLM, nunca lançamento.
- Débitos diferentes de créditos devem falhar na validação.
- LLM que nunca chama ferramenta deve encerrar com erro claro.
- Segunda chamada de `registrar_lancamento` não pode duplicar o lançamento.

---

### Task 1: Esqueleto, dependências e dados

**Files:** `requirements.txt`, `.gitignore`, `.env.example`, `data/plano_contas.json`, `src/accounting_agent/__init__.py`

**Interfaces:** `data/plano_contas.json` = lista de `{codigo, nome, grupo}`.

- [ ] Criar os arquivos e instalar dependências em `.venv`.
- [ ] Verificar: `python -c "import langchain_openai"` sem erro.

### Task 2: Leitura e busca do plano de contas

**Files:** `src/accounting_agent/chart.py`, `tests/test_chart.py`

**Interfaces:** `load_chart(path: Path | None = None) -> list[Account]`; `search_accounts(term: str, accounts: list[Account]) -> list[Account]` (busca em nome sem acento e código).

- [ ] Teste: buscar `"aluguel"` retorna `4.1.2`; buscar `"xyz"` retorna `[]`.
- [ ] Rodar e ver falhar.
- [ ] Implementar `Account` (dataclass) e as funções.
- [ ] Rodar e ver passar.

### Task 3: Validador determinístico

**Files:** `src/accounting_agent/validator.py`, `tests/test_validator.py`

**Interfaces:** `validate_entry(entry: JournalEntry, accounts) -> list[str]`; `JournalEntry(partidas: list[Partida], historico: str, justificativa: str)`; `Partida(conta: str, tipo: Literal["debito","credito"], valor: Decimal)`.

- [ ] Testes: balanceado passa; desbalanceado falha; conta inexistente falha; valor zero falha; histórico vazio falha.
- [ ] Implementar somando com `Decimal` e comparando centavos.

### Task 4: Tools de function calling

**Files:** `src/accounting_agent/tools.py`, `tests/test_tools.py`

**Interfaces:** `build_tools(state: AgentState) -> list[BaseTool]`; nomes `consultar_plano_contas`, `registrar_lancamento`, `validar_lancamento`, `consultar_historico_execucao`. Toda tool devolve JSON string com `ok`.

- [ ] Teste: `registrar_lancamento` válido grava em `state.entry`; inválido devolve `ok=false` e não grava; segunda chamada devolve `ok=false`.
- [ ] Implementar tools com `@tool` e `args_schema` Pydantic.

### Task 5: Planejamento e loop

**Files:** `src/accounting_agent/agent.py`, `src/accounting_agent/prompts.py`, `tests/test_agent_loop.py`

**Interfaces:** `run_agent(operacao: str, max_iterations: int = 8, llm=None) -> RunResult`; `RunResult(success, entry, errors, iterations, plan, transcript)`.

- [ ] Teste com LLM falso: plano é logado; tool chamada; encerra quando lançamento válido; encerra com erro ao estourar iterações; encerra com erro se o LLM responde sem tool.
- [ ] Implementar planejamento estruturado e loop.

### Task 6: CLI, logging e evidências

**Files:** `src/accounting_agent/__main__.py`, `src/accounting_agent/logging_utils.py`, `src/accounting_agent/config.py`, `README.md`

**Interfaces:** `python -m accounting_agent "<texto>"`; `--demo` roda A, B e C; log em `logs/run-*.jsonl` e `logs/run-*.log`.

- [ ] Rodar `--demo` e salvar saída em `evidence/`.
- [ ] Conferir que a Operação A gera D `4.1.2` / C `1.1.2`, R$ 2.500,00.

### Task 7: Relatório, testes finais e publicação

**Files:** `relatorio.md`, `.opencode/skills/rodar-accounting-agent/SKILL.md`

- [ ] `pytest -q` verde.
- [ ] Preencher `relatorio.md` com as 7 seções do enunciado e trechos de log.
- [ ] `gh repo create`, commit, tag `v0.4`, push.
