# Relatório — Desafio do Ciclo 1 (Planning e Execução)

**Projeto:** AccountingAgent 0.4
**Curso:** Engenharia de Agentes em Produção — I2A2 Brasil

## 1. Identificação

| Campo | Valor |
|---|---|
| Nome | Cipriano |
| E-mail de inscrição | *(preencher com o e-mail usado na inscrição)* |
| Repositório | https://github.com/CIpriano2025/accounting-agent |
| Tag entregue | `v0.4` |

## 2. Operação resolvida

| Operação | Entrada | Resultado esperado |
|---|---|---|
| A (obrigatória) | "Pagamento do aluguel do escritório referente a novembro de 2026, no valor de R$ 2.500,00, por transferência bancária." | D `4.1.2` / C `1.1.2`, R$ 2.500,00 |
| B (opcional) | "Compra de material de escritório à vista, no valor de R$ 480,00, paga em dinheiro." | D `4.1.1` / C `1.1.1`, R$ 480,00 |
| C (opcional) | "Recebimento de R$ 1.200,00 de um cliente, referente a uma duplicata, depositado na conta bancária." | D `1.1.2` / C `1.1.3`, R$ 1.200,00 |

As três operações foram executadas com LLM real em 05/12/2026 e encerraram com
sucesso. A saída completa está em `evidence/demo-terminal.txt`; os logs, em
`evidence/operacao-*.log` e `.jsonl`.

## 3. O plano do agente

O plano é gerado **antes** de qualquer ferramenta, em uma chamada separada ao
LLM com saída estruturada (`Plano.etapas: list[str]`, Pydantic). O prompt pede
de 3 a 5 etapas, começando pela consulta ao plano de contas e terminando no
registro validado. O plano é impresso no log (`[PLANO]`) e repassado ao prompt
de execução.

Plano gerado para a Operação A:

1. Consultar o plano de contas.
2. Identificar a conta de despesa de aluguel e a conta de banco.
3. Preparar o lançamento de débito e crédito.
4. Registrar e validar o lançamento em partidas dobradas.

A ordem é intencional: descobrir as contas oficiais, classificar o fato, depois
registrar. Nenhum código de conta é escolhido no plano; o agente só os conhece
pela ferramenta. Se o planejamento falhar, o código usa um plano padrão
equivalente e registra o erro no log.

**Se uma etapa falha:** a ferramenta devolve JSON com `ok: false` e os erros. O
loop devolve esse conteúdo ao LLM como `ToolMessage`, e o LLM corrige a chamada
seguinte. Se o LLM responder sem ferramenta, se estourar o limite de iterações
ou se atingir 3 tentativas de registro inválidas, o loop encerra com mensagem
clara e `sucesso=false`.

## 4. Execução

### Ferramentas (function calling)

| Ferramenta | Entrada | Saída |
|---|---|---|
| `consultar_plano_contas` | `termo: str` (busca sem acento em código, nome e grupo) | `{ok, total, contas[]}` |
| `validar_lancamento` | `debitos[]`, `creditos[]`, `historico`, `justificativa` | `{ok, valido, erros[]}` |
| `registrar_lancamento` | os mesmos campos | `{ok, mensagem, lancamento}` ou `{ok:false, erros[], fatal}` |
| `consultar_historico_execucao` | — | `{ok, lancamento_registrado, tentativas_registro}` |

O plano de contas fica em `plano_contas.json` e é lido **somente** dentro da
ferramenta. O prompt não contém a lista de contas.

### Loop

1. `executar()` gera o plano e registra no log.
2. Monta as mensagens e chama `llm.bind_tools(...)`.
3. A cada iteração, invoca o LLM:
   - com `tool_calls`, executa cada ferramenta, loga entrada e saída e devolve
     o resultado como `ToolMessage`;
   - sem `tool_calls`, o agente respondeu em linguagem natural e o loop
     encerra.
4. **Encerramento:** lançamento registrado e aprovado pelo validador
   determinístico. O loop para imediatamente após o registro válido.
5. **Limite:** `MAX_ITERATIONS=8`, configurável no `.env` ou por
   `--max-iterations`.
6. Ao final, `validar_lancamento()` roda de novo como trava independente do
   LLM.

### Tratamento de falhas implementado

- Débito diferente de crédito: ferramenta recusa e devolve os erros; o LLM
  recebe o erro e corrige.
- Conta inexistente, valor zero ou negativo, histórico vazio: recusados.
- LLM que responde sem ferramenta: encerra com erro explícito.
- Limite de iterações: encerra com erro explícito.
- Três registros inválidos: encerra com erro fatal.
- Registro duplicado: recusado pela idempotência.
- Exceção dentro de ferramenta: capturada e devolvida como `ok: false`.

## 5. Resultado

### Operação A

| Tipo | Conta | Valor |
|---|---|---|
| Débito | `4.1.2` — Despesa com aluguel | R$ 2.500,00 |
| Crédito | `1.1.2` — Bancos conta movimento | R$ 2.500,00 |

Histórico: pagamento do aluguel do escritório referente a novembro de 2026.
Justificativa: despesa de aluguel debitada e saída bancária creditada.

### Operação B

Débito `4.1.1` R$ 480,00 / Crédito `1.1.1` R$ 480,00.

### Operação C

Débito `1.1.2` R$ 1.200,00 / Crédito `1.1.3` R$ 1.200,00. O crédito é em
`Clientes`, não em receita, porque o recebimento liquida uma duplicata já
existente.

### Validação

`validar_lancamento()` confere, com `Decimal`:

1. ao menos duas partidas;
2. contas existentes no plano;
3. valor maior que zero em cada partida;
4. histórico e justificativa preenchidos;
5. `total_debitos == total_creditos`.

Saída: `Débitos: R$ 2.500,00 | Créditos: R$ 2.500,00`, sem erros.

## 6. Evidências de execução

- `evidence/demo-terminal.txt` — execução completa das operações A, B e C, com
  plano, chamadas de ferramentas, lançamento e resultado.
- `evidence/operacao-A-*.log` — log legível da operação A.
- `evidence/operacao-*.jsonl` — log estruturado com cada evento.

Modelo: `openai/gpt-oss-120b` via Groq. Data: 05/12/2026.

## 7. O que resolvi e o que não resolvi

**Resolvi**

- As três operações, com planejamento explícito antes da execução.
- Function calling real com quatro ferramentas e plano de contas fora do prompt.
- Agent loop com limite, encerramento, correção de erro e idempotência.
- Validação determinística independente do LLM.
- Evidências de execução em log.

**Limitações**

- Cada execução trata de um único lançamento; não há persistência em banco.
- O validador confere forma (contas, valor, balanceamento), não a classificação
  contábil semântica. Duas contas válidas mas erradas não são detectadas.
- Depende de serviço externo de LLM; latência e disponibilidade são do provedor.

**O que faria diferente**

- Consultar uma tabela de regras contábeis por tipo de evento, para reduzir a
  dependência do conhecimento do LLM.
- Guardar cada lançamento em SQLite, com trilha de auditoria.
