# AccountingAgent 0.4

Agente contábil que recebe uma operação em texto livre, **planeja**, executa o
plano com ferramentas e entrega um lançamento em partidas dobradas validado por
código determinístico.

Desafio do Ciclo 1 — Engenharia de Agentes em Produção (I2A2 Brasil).

## O que ele faz

1. Recebe a operação em português.
2. Gera um plano explícito, em lista ordenada, e registra no log.
3. Consulta o plano de contas por ferramenta. O plano não fica no prompt.
4. Escolhe débitos e créditos, valida e registra o lançamento.
5. Encerra com limite de iterações e tratamento de falhas.

## Requisitos

- Python 3.10 ou superior.
- Uma chave de LLM. O projeto vem configurado para **Groq** (gratuita no limite
  diário). OpenRouter e OpenAI também funcionam.

## Instalação (Windows, uma vez)

Abra o PowerShell na pasta do projeto e rode:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
```

Depois edite o `.env` e preencha `GROQ_API_KEY` com sua chave.
Para trocar de provedor, mude `LLM_PROVIDER` para `openrouter` ou `openai` e
preencha a chave correspondente.

## Executar

Operação A (obrigatória):

```powershell
.\.venv\Scripts\python.exe -m accounting_agent "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária."
```

As três operações de uma vez:

```powershell
.\.venv\Scripts\python.exe -m accounting_agent --demo
```

Cada execução grava `logs/operacao-*.log` (legível) e `logs/operacao-*.jsonl`
(auditável). Esses arquivos são a evidência de execução.

## Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Os testes não chamam LLM: usam um modelo roteirizado. Portanto rodam offline.

## Estrutura

```text
accounting-agent/
├── data/plano_contas.json        # plano de contas consultado por ferramenta
├── src/accounting_agent/
│   ├── agent.py                  # planejamento + agent loop
│   ├── tools.py                  # function calling
│   ├── validator.py              # validação determinística
│   ├── chart.py                  # leitura/busca do plano
│   ├── prompts.py                # prompts sem o plano de contas
│   └── __main__.py               # CLI e modo demo
├── tests/                        # testes offline
├── docs/superpowers/             # design e plano
├── logs/                         # evidências de execução
└── relatorio.md                  # relatório de entrega
```

## Resultado esperado da Operação A

| Tipo | Conta | Valor |
|------|-------|-------|
| Débito | `4.1.2` Despesa com aluguel | R$ 2.500,00 |
| Crédito | `1.1.2` Bancos conta movimento | R$ 2.500,00 |

Histórico: pagamento de aluguel de novembro/2026 por transferência bancária.

## Segurança

O `.env` está no `.gitignore`. Nenhuma chave vai para o repositório. A chave
nunca aparece nos logs.

## Licença

MIT.
