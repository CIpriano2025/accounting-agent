# AccountingAgent 0.4

Agente contábil do Desafio do Ciclo 1 (I2A2 Brasil). Recebe uma operação em
texto livre, planeja, executa o plano com ferramentas e entrega um lançamento
em partidas dobradas validado por código determinístico.

## O que ele faz

1. Recebe a operação em português.
2. Gera um plano explícito em lista ordenada e registra no log.
3. Consulta o plano de contas por ferramenta. O plano não fica no prompt.
4. Valida e registra o lançamento com débitos iguais aos créditos.
5. Encerra com limite de iterações e tratamento de falhas.

## Instalação

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite o `.env` e preencha `GROQ_API_KEY`. Para trocar de provedor, mude
`LLM_PROVIDER` para `openrouter` ou `openai` e preencha a chave correspondente.

## Executar

Operação única:

```powershell
.\.venv\Scripts\python.exe agente.py "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária."
```

As três operações do desafio:

```powershell
.\.venv\Scripts\python.exe agente.py --demo
```

Cada execução grava `logs/*.log` (legível) e `logs/*.jsonl` (auditável).

## Arquivos

```text
agente.py            # planejamento, loop, ferramentas e validação
plano_contas.json    # plano de contas consultado por ferramenta
requirements.txt
.env.example
README.md
relatorio.md
evidence/            # saída completa das execuções
```

## Resultado esperado da Operação A

| Tipo | Conta | Valor |
|------|-------|-------|
| Débito | `4.1.2` Despesa com aluguel | R$ 2.500,00 |
| Crédito | `1.1.2` Bancos conta movimento | R$ 2.500,00 |

## Segurança

O `.env` está no `.gitignore`. Nenhuma chave entra no repositório nem nos logs.

## Licença

MIT.
