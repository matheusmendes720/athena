# Runbook — Athena

> **Escopo:** `athena/` · **Supervisor:** `ops/Athena.service.py`
> **Atualizado:** 2026-10-26

## 1. Ver o estado (primeiro passo, sempre)

```powershell
cd C:\Users\mathe\code_space\moblie_harness\athena
$env:PYTHONPATH = 'src'
python -m athena doctor
```

O `doctor` mede o **plano de dados** onde existe. Ele sai com `1` se ha
bloqueio e com `0` se nao. **Nao** leia so as ultimas linhas: leia o check que
falhou.

## 2. Sintoma -> causa -> acao

| Sintoma | Causa provável | Ação |
|---|---|---|
| `athena serve` morre ao iniciar | falta dependencia de runtime | `pip install -e .` no escopo |
| `athena doctor` diz que o token nao esta na env | token ausente | `secrets.env` (ver §4) — o valor **nao** vai no repo |
| `athena doctor` diz "plano de dados: 502" | **rota stale** (o servico foi relancado noutra porta) | repin a porta e reaplica a rota |
| o telefone leva **502** em `/athena` | o **servico** morreu (a rota continua instalada) | `GET http://127.0.0.1:27210/health` ⇒ se nao responde, e o servico ⇒ §3 — **nao** reapliques a rota |
| `athena doctor` diz "canal caido" | o processo morreu | reinicie o supervisor |
| o bot responde mas nao executa | perfil sem workspace / harness nao roteado | `hefesto doctor` mostra os 4 harnesses |
| o bot responde e **nao devolve citacao** | grounding reprovou | e o comportamento correto: ele diz que nao achou |

## 3. Reiniciar

> ⚠️ **2026-11-04 — o arranque automatico foi removido.** A pasta Startup tem um
> `_disabled-20261104` **vazio**: a entrada da Athena foi **apagada** (nao movida) ⇒ ⇒
> **a superficie ja nao sobrevive a um reboot** ⇒ ⇒ quem a quiser de pe **depois de um
> reboot** tem de a levantar a mao (abaixo) — ou a decisao do dono e repor a persistencia.

```powershell
# foreground (para depurar)
python ops\Athena.service.py --run --surface http

# detached (producao, como o Startup fazia)
Start-Process -FilePath 'C:\Python314\python.exe' `
  -ArgumentList 'ops\athena.service.py','--run','--surface','http' `
  -WorkingDirectory '<repo>\athena' -WindowStyle Hidden

# como tarefa (producao) — a tarefa 'Athena' NAO EXISTE hoje (medido 2026-11-04)
Get-ScheduledTask Athena | Start-ScheduledTask
```

⚠️ **Use `--surface http`.** A superficie `bot` (`python -m athena serve`) chama
`bot.run()`, que **levanta `NotImplementedError`** (`athena/src/athena/bot.py:31`) ⇒ ⇒
o supervisor entra em **crash loop** e desiste ("desistindo: crash loop. LEIA O RUNBOOK.")
⇒ ⇒ **isto nao e um bug do supervisor — e o stub do bot** ⇒ ⇒ o bot vivo e o do
**canal** (`telegram/src/telegram_channel/apps.py`), que carrega a Athena como app.

**Ao reiniciar, confira o privilegio (C-3):**

```powershell
Get-ScheduledTask Athena | Select -Expand Principal | Select LogonType
```

`Interactive` = o supervisor so vive enquanto alguem esta logado. Num reboot
sem logon, **o watchdog nao existe** — e ele nao reporta falha. O correto e
`S4U`.

**Provar que subiu (nao "esta a correr" — que respondeu):**

```powershell
Invoke-WebRequest http://127.0.0.1:27210/health -UseBasicParsing   # 200
Invoke-WebRequest https://<host>.tail78a4a0.ts.net/athena/health -UseBasicParsing   # 200
```

⚠️ **A rota e o servico sao duas coisas:** a rota (`tailscale serve`) pode estar
instalada e o servico morto ⇒ o telefone leva **502** ⇒ ⇒ se o `/athena/health` local
nao responde, o problema **nao e a rota** (é o servico) ⇒ ⇒ nao reapliques a rota.

## 4. Segredos

O token **nao** vai no repo. Ordem de resolucao:

1. variavel de ambiente (`ATHENA_MCP_TOKEN`)
2. `~/.config/mobile-harness/secrets.env`
3. (Athena) `knowledge/logs/state.json` -> `mcpTransport.bearerToken`

O `doctor` **nunca** imprime o valor — so a presenca e o tamanho.

## 5. Recovery

| Situacao | O que fazer |
|---|---|
| athena parou no meio de uma tarefa | o ledger preserva o estado; o bot **nao** retoma sozinho |
| indice do vault velho | reconstrua (derivado, pode ser jogado fora) |
| memoria da Athena corrompida | M1 e append-only: apague e comece; M2/M4 sao reconstruiveis |

## 6. O que **nao** fazer

- **Nao** reinicie o servico "para ver se resolve" sem ler o log antes.
  (A lição: o gateway travava ~1 min por transacao lenta no SQLite, e o
  watchdog acusava a causa errada.)
- **Nao** reinicie o MCP noutra porta sem reaplicar a rota.
- **Nao** edite o ledger para "limpar". E append-only.
- **Nao** cole um token no chat do bot para "testar rapido".
