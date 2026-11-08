# AGENTS.md — `athena/ops/`

**Escopo:** o supervisor Windows e o runbook que o dono segue — a manutencao continua do servico no PC. **3** ficheiros de conteúdo, **280** linhas (`.gitkeep` 0 · [`athena.service.py`](./athena.service.py) **178** · [`runbook.md`](./runbook.md) **102**; medido 2026-11-08 por `splitlines()` sobre `athena/ops/*`; com este card a pasta soma **350** linhas em 4 ficheiros).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este card nao as repete.
## TOPOLOGIA (local)
O supervisor e o runbook sao a **operacao** da aplicacao de nuvem **Athena** — o bloco canonico da decisao do dono (**2026-11-02**) esta no [card raiz](../../AGENTS.md) e na [`ADR-0040`](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (🟡 **proposto**); localmente, o que corre hoje e **dela**.

❌ *"escopos deste repo"* — **falsificado em 2026-11-02**; nada foi movido para fora deste repo (ver o bloco canonico no card raiz).

> **Marcas de evidencia:** `✅ verificado` · `⚠️ crido, nao provado` · `❌ ausente/falsificado` · `⛔ escopo/pendencia`. **Todo numero leva data e o comando que o reproduz.**

## OVERVIEW

O `ops/` e onde mora a pergunta *"e se eu deixar isso ligado?"* — e a resposta honesta (2026-11-03) e: **o supervisor existe e supervisiona a coisa errada**. O default e a superficie `bot`, que e um **stub** (`python -m athena serve` ⇒ `NotImplementedError`, `athena/src/athena/bot.py:31` — e so com `PYTHONPATH=athena/src`; sem isso, `No module named athena.__main__`), enquanto o que esta de pe e a superficie **HTTP**. O supervisor tem **0** testes (nenhum ficheiro de `athena/tests/` menciona `athena/ops/athena.service.py`; as 2 referencias a `athena.service` em `athena/tests/test_cite.py:104` e `athena/tests/test_service.py:15` sao do modulo HTTP `athena/src/athena/service.py`) e o `doctor` nao o exercita: o `doctor` mede o plano de dados, nao o processo.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| o que mantem o servico de pe (e o que ele quebra) | [`athena.service.py`](./athena.service.py) — **178** linhas, **6** funcoes de topo (`log` 48 · `run_doctor` 57 · `child_command` 74 · `supervise` 85 · `install_task` 144 · `main` 161) |
| o procedimento que o dono segue | [`runbook.md`](./runbook.md) — **102** linhas, **6** secoes, *Atualizado: 2026-10-26* |
| os supervisores irmaos que **ja** trazem as correcoes | [`../../telegram/ops/telegram_channel.service.py`](../../telegram/ops/telegram_channel.service.py) · [`../../hefesto/ops/hefesto.service.py`](../../hefesto/ops/hefesto.service.py) |

## CONVENTIONS (o que o codigo faz, nao o que o docstring promete)

| Flag | Efeito real (medido 2026-11-02, reconfirmado em 2026-11-03) |
|---|---|
| `--check` | corre `python -m athena doctor` em sub-processo e devolve o **exit code dele** (`run_doctor`, :57) |
| `--run` | **no-op** — `main()` ignora `args.run` e cai sempre em `supervise(args.surface)` (:173) |
| `--install` | **nao instala nada** — imprime uma proposta `schtasks` e devolve 0 (`install_task`, :143) |
| `--surface {bot,http}` | `bot` ⇒ `python -m athena serve` · `http` ⇒ `python -m athena serve-http` (`child_command`, :74) |

- **Janela de estabilidade:** `STABLE_SECONDS = 60` (:38) · `MAX_RESTARTS = 5` (:40) · `RESTART_DELAY = 10` (:42). Viveu >= 60 s ⇒ contador a zero; abaixo ⇒ conta a falha e, as 5, desiste com *"desistindo: crash loop. LEIA O RUNBOOK."* (:137) e rc=1.
- **Ambiente do filho:** `PYTHONPATH = <athena>/src` (:88-92). ⚠️ **2026-11-04: a entrada `<repo>/telegram/src` saiu daqui** — o cliente do modelo passou para dentro do pacote (`athena/src/athena/llm.py`), logo o **nucleo** do produto nao depende do transporte e o `wheel` leva-o. ⇒ a dependencia que resta (`athena.channel` importa `telegram_channel.*`) e a **superficie Telegram**, e resolve-se no lado do **canal** (que carrega as apps) — a direcao certa: o transporte chama o produto.
- **Log:** as linhas do supervisor vao para `athena/config/logs/athena.service.log` (append) **e** stdout (:48-54); a saida do **filho** e **herdada**, sem redireccao (:108) ⇒ no arranque pela pasta Startup (sem consola) **perde-se**. `athena/config/logs/` e git-ignored (`athena/.gitignore:26` `logs/`, `:27` `*.log`).
- **O runbook nao escreve nenhuma porta** ⇒ quem opera tem de as ler no codigo: MCP em `athena/src/athena/core/paths.py:52-53`, HTTP em `athena/src/athena/__main__.py:74`, e o bind em `127.0.0.1` no mesmo sitio (:73).

## DERIVAS (F1..F10)

| # | Deriva | Medido |
|---|---|---|
| **F1** | a superficie default e um stub: `python -m athena serve` morre com `NotImplementedError: SPEC-07...` (`athena/src/athena/bot.py:31`), porque `_cmd_serve` so apanha `ImportError` (`athena/src/athena/__main__.py:59`) | ✅ 2026-11-03, `PYTHONPATH=athena/src python -m athena serve` ⇒ rc=1 · o crash-loop de 64 s / 5 falhas foi medido em 2026-10-31 |
| **F2** | o sinal de saude e **liveness**, nao o plano de dados: `run_doctor` so e referenciado no `def` (:57) e no `main` (:170) — `supervise()` **nunca** o chama ⇒ um servico que responde 401/502 fica "saudavel" para sempre | ✅ 2026-11-02, AST sobre `athena/ops/athena.service.py` |
| **F3** | o `Popen` (:108) **sem `stdout=`/`stderr=`** e **sem `PYTHONUNBUFFERED`** ⇒ o log diz *"servico caiu em 4s"* e **nao diz porquê**; os dois supervisores irmaos ja corrigiram isto | ✅ 2026-11-02, AST · `telegram/ops/telegram_channel.service.py:148-155,82` · `hefesto/ops/hefesto.service.py:143,170-171` |
| **F4** | o comando de reinicio do runbook (`runbook.md:33`) e `python ops\Athena.service.py --run`: `--run` nao faz nada e o ficheiro real e `athena.service.py` (minusculo) — num filesystem sensivel a caixa isso e fatal | ✅ 2026-11-02, leitura |
| **F5** | o deploy real e a pasta **Startup** (`athena-service-http.cmd`), nao a tarefa `Athena` do runbook: **302** tarefas na maquina e **0** com "athena"/"telegram" ⇒ `Get-ScheduledTask Athena` da erro; e o arranque por Startup e `Interactive`, ou seja, num reboot sem logon **o watchdog nao existe** (`runbook.md:45-47`) | ✅ 2026-11-03, `schtasks /Query /FO CSV /NH` · a linha `schtasks` impressa (:151) usa `/RU SYSTEM` = `ServiceAccount`, **nao** `S4U` como o docstring promete (:9-12) |
| **F6** | o runbook resolve o token por `~/.config/mobile-harness/secrets.env` (`runbook.md:54`) — ficheiro que o `doctor` **nunca** le: a cadeia real e env → `ATHENA_MCP_TOKEN_FILE` → `knowledge/logs/state.json` → `bearerToken` (`athena/src/athena/core/doctor.py:194`); e o §4 cobre **1 de 2** segredos (o HTTP e `athena/config/logs/service-token`, `athena/src/athena/service.py:45`) | ✅ 2026-11-03, leitura |
| **F7** | §2 linha 1 diz *"falta dependencia de runtime → `pip install -e .`"* | ❌ **falsificado** 2026-11-03: a causa real e o `NotImplementedError` de `athena/src/athena/bot.py:31` |
| **F8** | §5 linha 65 manda *"apague e comece"* a memoria | ❌ **falsificado** 2026-11-03: a memoria e **append-only** (`athena/src/athena/core/memory.py:6`); M2 existe (`PolicyStore`, `athena/src/athena/core/memory.py:118`), M3 (`NoteMemory.bump`, :144) e M4 (`EntityMemory.learn`, :159) levantam `NotImplementedError` ⇒ nao ha nada para reconstruir |
| **F9** | §2 linha 5 manda o operador correr `hefesto doctor` para ver "os 4 harnesses" | ⛔ **contaminacao entre verticais**: o router de harness e do Hefesto, e um portao fechado e *ignore*, nao "depois" |
| **F10** | o §6 do runbook esta certo — e contradiz o §2: manda ler o log antes de reiniciar, mas (F3) **nao ha log** que diga a causa | ✅ 2026-11-02, leitura |

## STATE (medido 2026-11-03)

| Fact | Valor | Comando |
|---|---|---|
| Ficheiros do escopo | **3** de conteúdo — `.gitkeep` 0 · `athena.service.py` **178** · `runbook.md` **102** = **280** (com este card: 4 ficheiros, 350 linhas) | `splitlines()` sobre `athena/ops/*`, 2026-11-08 |
| Funcoes de topo do supervisor | **6** (`log` 48 · `run_doctor` 57 · `child_command` 74 · `supervise` 85 · `install_task` 144 · `main` 161) | AST, 2026-11-08 |
| Testes para `ops/` | **0** — nenhuma mencao a `athena/ops/athena.service.py`; as 2 referencias a `athena.service` (`athena/tests/test_cite.py:104`, `athena/tests/test_service.py:15`) sao do modulo HTTP `athena/src/athena/service.py` | grep sobre `athena/tests/*.py`, 2026-11-03 |
| `ruff check athena/ops` | **1** erro (`RUF100`, `athena/ops/athena.service.py:97`) | `python -m ruff check athena/ops`, 2026-11-08 |
| Suite do escopo | **153 passed**, **1** warning, rc=0, **7,33 s** (o card pai mediu **120** — de 2026-10-31; este card mediu **137** em 2026-11-03) | `python -m pytest athena/tests -q`, 2026-11-08 |
| Portas | so **27201** escuta (**1** listener em `127.0.0.1`, PID 31028 = `node.exe`); **27210** **nao** escuta — as **27212**/**27213** sao de outras verticais (Telegram/bridge) | `netstat -ano -p TCP`, 2026-11-03 |
| Tarefa `Athena` | **nao existe** — **302** tarefas, 0 com "athena"/"telegram" | `schtasks /Query /FO CSV /NH`, 2026-11-03 |

### O que nao foi medido

- ⛔ A proposta de `schtasks` **nunca foi executada** (mudaria o estado da maquina) ⇒ o comportamento exacto da linha colada nao esta verificado.
- ⛔ A superficie `bot` nunca foi implantada: so o stub medido acima; se `bot.py` for implementado, o supervisor passa a vigiar outra coisa — pergunta sobre codigo que ainda nao existe.
- ⛔ A rota `/athena` do `tailscale serve` nao foi sondada (leitura apenas); a sua instalacao esta documentada em `athena/README.md:81-83`.

