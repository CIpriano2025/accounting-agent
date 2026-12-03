---
name: rodar-accounting-agent
description: Executar, testar e diagnosticar o AccountingAgent 0.4 deste repositório (desafio I2A2). Use quando precisar rodar a operação A/B/C, gerar evidências, trocar de provedor LLM ou entender o fluxo planejamento-loop-tools.
---

# Rodar o AccountingAgent 0.4

## Ambiente

- Windows, PowerShell, Python 3.12.
- `.venv` na raiz do projeto.
- Chave em `.env` (`LLM_PROVIDER`, `GROQ_API_KEY` ou `OPENROUTER_API_KEY`).

## Comandos

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m accounting_agent --demo
```

Operação única:

```powershell
.\.venv\Scripts\python.exe -m accounting_agent "texto da operação"
```

## O que verificar na saída

1. Bloco `[PLANO]` aparece antes de qualquer `[TOOL]`.
2. Existe `[TOOL] consultar_plano_contas`.
3. Existe `[TOOL] registrar_lancamento` com `ok: true`.
4. Débitos iguais a créditos.
5. Operação A usa `4.1.2` no débito e `1.1.2` no crédito.

## Diagnóstico

- `Variável GROQ_API_KEY não configurada`: preencha `.env`.
- HTTP 401 OpenRouter: chave inválida ou revogada; use Groq ou gere outra chave.
- HTTP 403 Cloudflare na Groq: use a biblioteca `openai`/LangChain, não `urllib` puro.
- Loop sem lançamento: veja `logs/*.log`; o erro volta ao LLM como `ToolMessage`.
- `Limite de N iterações`: o LLM não fechou o lançamento; confira as contas e o valor.

## Trocar de provedor

```powershell
$env:LLM_PROVIDER="openrouter"
$env:OPENROUTER_API_KEY="..."
```

Ou edite `.env`. Modelos padrão: Groq `openai/gpt-oss-120b`, OpenRouter
`google/gemini-2.5-flash-lite`.
