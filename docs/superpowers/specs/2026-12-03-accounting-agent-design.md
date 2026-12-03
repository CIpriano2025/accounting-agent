# AccountingAgent 0.4 — Design

**Data:** 2026-12-03
**Curso:** Engenharia de Agentes em Produção (I2A2 Brasil) — Ciclo 1

## Intenção

Entregar o primeiro workflow agentic completo do AccountingAgent: recebe uma
operação contábil em texto livre, planeja, executa o plano com ferramentas e
entrega um lançamento de partidas dobradas validado por código determinístico.
O aluno não programa; o agente e os artefatos são construídos por um agente de
IA e o aluno revisa.

## Por que

O desafio avalia duas competências: **Agent loop** e **Tools**. A entrega precisa
rodar de verdade com um LLM real (LangChain como base), com evidências de
execução, repositório no GitHub e relatório.

## Objetivos

1. Resolver a Operação A (aluguel de novembro/2026, R$ 2.500,00, transferência).
2. Generalizar para as Operações B e C sem alterar o prompt com regras
   específicas de cada caso.
3. Plano explícito, em lista ordenada, gerado e registrado antes da execução.
4. Ferramentas por function calling; plano de contas consultado por ferramenta.
5. Loop com critério de encerramento, limite de iterações e tratamento de falha.
6. Lançamento validado por código: débitos = créditos e contas existentes.
7. Logs completos como evidência.

## Não objetivos

- Persistência em banco de dados.
- Interface web.
- Múltiplos exercícios contábeis além dos três do enunciado.
- Escolha de contas por regra determinística embutida no prompt (o LLM decide,
  o código apenas valida).

## Restrições

- Python 3.12, LangChain (`langchain-core` + `langchain-openai`).
- Provedor compatível com OpenAI: Groq (`https://api.groq.com/openai/v1`,
  modelo `openai/gpt-oss-120b`) ou OpenRouter por variável de ambiente.
- Chave apenas em `.env`, fora do Git.
- Plano de contas em `data/plano_contas.json`, sem cópia no prompt.
- Repositório público `CIpriano2025/accounting-agent`, tag `v0.4`.

## Decisões

- **Loop manual** em vez de agente pré-pronto: o log de cada passo e o limite
  de iterações ficam sob controle explícito.
- **Plano em JSON estruturado** (`{"etapas": [...]}`) para ser percorrível e
  registrável.
- **Validação em `validator.py`** com `Decimal`, separada do LLM.
- **Ferramentas devolvem JSON** com `ok: true|false`; erro volta ao LLM como
  observação, permitindo correção sem travar.
- **Idempotência**: um lançamento registrado não pode ser sobrescrito.
- **Provedor trocável** por `LLM_PROVIDER`, sem mudar código.

## Fora do escopo desta entrega

Explicações didáticas extensas no código. O README e o relatório carregam a
explicação.

## O que fica a cargo do construtor

Nomes internos, formatação de log, textos de erro e organização de testes.
