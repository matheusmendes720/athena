# AGENTS.md — `athena/scripts/`

**Escopo:** as duas ferramentas de mao do escopo — enumerar a superficie de tools do MCP e localizar o bearer. Medido 2026-11-03 (`splitlines()` sobre `athena/scripts/*.py`): `list_mcp_tools.py` **97** · `find_bearer.py` **48** = **145** linhas.
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este card nao as repete.
## TOPOLOGIA (local)
As 2 sondas manuais sao a **bateria de sondagem** da aplicacao de nuvem **Athena** — o bloco canonico da decisao do dono (**2026-11-02**) esta no [card raiz](../../AGENTS.md) e na [`ADR-0040`](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (🟡 **proposto**); localmente, sao **dela**.

❌ *"escopos deste repo"* — **falsificado em 2026-11-02**; enquanto o MCP nao for local, estes probes continuam **intra-repo** (ver o bloco canonico no card raiz).

## OVERVIEW

Sao **probes** do canal: uma pergunta ao MCP o que ele serve, a outra ao silo onde esta o segredo. Nenhum e importado pelo pacote (git grep por `list_mcp_tools|find_bearer` em `athena/`, `telegram/`, `knowledge/`, 2026-11-03: **2** mencoes, ambas em **prosa** — o docstring do proprio script e `athena/docs/specs/SPEC-07-telegram-surface.md:76` — e **0** call-sites) nem tem teste (AST sobre `athena/tests/*.py`, 2026-11-03: **0** modulos importam `athena.scripts`). **`find_bearer.py` mostra, `list_mcp_tools.py` escreve** — e o segundo toca **outro escopo**.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| Quantas tools o MCP serve, ao vivo | [`list_mcp_tools.py`](./list_mcp_tools.py) — 97 linhas, 3 funcoes (`token` 26 · `rpc` 31 · `main` 49) |
| Onde esta o bearer, sem mostrar o valor | [`find_bearer.py`](./find_bearer.py) — 48 linhas, 1 funcao (`walk` 19) |
| O token MCP, como o codigo o resolve | [`athena/src/athena/core/doctor.py`](../src/athena/core/doctor.py) — `load_mcp_token` (:194) · `check_secret_leak` (:254) |
| A superficie de tools ja registrada | [`../contracts/mcp-tools.snapshot.json`](../contracts/mcp-tools.snapshot.json) — **51** tools, `_date: 2026-10-26` |

## CONVENTIONS

### `list_mcp_tools.py`

- Run: `python scripts/list_mcp_tools.py` (a partir de `athena/`); o script insere `<athena>/src` no `sys.path` sozinho (linha 19) — nao precisa de `PYTHONPATH`.
- **Token**: o carregador canonico `doctor.load_mcp_token()` (linha 28); imprime so `token:    presente` / `AUSENTE` (linha 53). ✅ **O valor nunca e impresso.** `TOKEN_ENV_NAMES` (linha 23) e **codigo morto**; `import os` (linha 13) nao e usado (ruff `F401`).
- **Sonda antes de enumerar** (linha 55): `mcp.probe_mcp(...)` primeiro; se o plano de dados esta caido imprime *"O canal MCP nao responde — a lista de tools nao pode ser enumerada"* e devolve 1. ✅ nunca confiar na superficie, medir o caminho dos dados.
- **Efeito lateral — escreve em `contracts/`.** Em caso de sucesso sobrescreve `athena/contracts/mcp-tools.snapshot.json` (linhas 78-91). ⛔ `contracts/` pertence a outro escopo: **reescreve um ficheiro que outro agente dono**.

### `find_bearer.py`

- Run: `python scripts/find_bearer.py`. ⛔ **Sem guard `if __name__ == "__main__"`** — o loop de nivel de modulo (linhas 38-48) corre na importacao.
- Le **dois caminhos absolutos fixos** (linhas 11-14): `C:\Users\mathe\code_space\moblie_harness\knowledge\logs\state.json` e `...\knowledge\state.json`; a lista identica vive em `athena/src/athena/core/doctor.py:41-44` (`STATE_JSON_CANDIDATES`), mantida em sincronia a mao. ✅ batem hoje (2026-11-03).
- Percorre o JSON e imprime, por folha: o caminho pontilhado, o tipo Python e — para chaves cujo **nome** contenha `token`, `bearer`, `secret`, `key`, `password`, `auth` (`SENSITIVE`, linha 16) — **so o tamanho**. ⚠️ as chaves **nao** sensiveis sao impressas **com valor** (truncado a 60 chars, linha 32) ⇒ o script nunca mostra o bearer, mas mostra o resto do `state.json`.

### A regra do segredo, dita ao pe da letra

> **A viga do repo:** um token nunca e impresso — so **presenca** e **tamanho**. O `doctor` varre o repo **por valor** (`check_secret_leak`, `athena/src/athena/core/doctor.py:254-279`) e reporta *"token nao aparece em nenhum arquivo do repo"*.

⚠️ **`find_bearer.py` nao faz essa varredura** — e um *finder* sobre dois ficheiros de estado; a varredura do repo e do `doctor`.

## ANTI-PATTERNS

| Nunca | Por que (medido) |
|---|---|
| correr `list_mcp_tools.py` a Esmo | ele **reescreve** `athena/contracts/mcp-tools.snapshot.json` (linhas 78-91) — ficheiro de outro escopo |
| tratar `find_bearer.py` como o guard de fuga | o guard dele e **pelo nome da chave** (`SENSITIVE`, linha 16); o do `doctor` e **pelo valor** |
| importar `find_bearer.py` | ⛔ nao ha guard `__main__` ⇒ o loop de nivel de modulo corre na importacao (linhas 38-48) |
| esperar que `find_bearer.py` liste a lista inteira | `walk()` desce so em `obj[0]` (linhas 34-35) ⇒ um **segundo** token ficaria invisivel |
| citar o docstring do `find_bearer.py` | a linha 3 diz *"so os NOMES das chaves"*; o codigo imprime **valores** das chaves **nao** sensiveis (linha 32) — das sensiveis imprime so `len=` (linha 31) |
| chamar `tools/list` sem handshake | o `doctor` faz `initialize` (`athena/src/athena/core/mcp.py:23-32`); este script vai direto a `tools/list` (linha 62) — ⚠️ tolerado em 2026-10-26, nao verificado hoje |

## STATE

| Facto | Valor | Medido (comando) |
|---|---|---|
| Ficheiros | **2** — `list_mcp_tools.py` **97**, `find_bearer.py` **48** = **145** linhas | `splitlines()` sobre `athena/scripts/*.py`, 2026-11-03 |
| Chamadores dos 2 scripts | **0** call-sites (as **2** mencoes do `git grep` sao prosa: o docstring do script e `athena/docs/specs/SPEC-07-telegram-surface.md:76`) | git grep, 2026-11-03 |
| Testes para `scripts/` | **0** | AST sobre `athena/tests/*.py`, 2026-11-03 |
| `ruff check athena/ops athena/scripts` | **5** erros (`F401` + 4 × `RUF100`): `athena/scripts` **4** (`F401` `list_mcp_tools.py:13` + `RUF100` `:21`, `:66` + `find_bearer.py:45`) e `athena/ops` **1** (`RUF100` `athena.service.py:96`) — com `athena/tests` sao **6** | `python -m ruff check athena/ops athena/scripts athena/tests`, 2026-11-03 |
| Superficie de tools do MCP (ultimo run vivo) | **51** tools | `contracts/mcp-tools.snapshot.json` `_count`, `_date: 2026-10-26` |
| `find_bearer.py` (run de 2026-11-03) | `rc=0`, **49** linhas de stdout (**47** nao-vazias), `bearerToken` **len=43** e `token` **len=43** (o valor nunca sai: nenhuma linha `SENSIVEL` imprimiu valor) | run isolado: `C:/Python314/python.exe athena/scripts/find_bearer.py`, 2026-11-03 |

### O que nao foi medido

- ⛔ `list_mcp_tools.py` nao foi executado: escreve `athena/contracts/mcp-tools.snapshot.json`, que pertence a outro escopo; o comportamento vem do codigo e do snapshot de 2026-10-26.
- ⛔ Os **51** tools sao uma leitura de **2026-10-26**, nao de hoje: re-ler significa correr o script.
