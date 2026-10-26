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
| `athena doctor` diz "canal caido" | o processo morreu | reinicie o supervisor |
| o bot responde mas nao executa | perfil sem workspace / harness nao roteado | `hefesto doctor` mostra os 4 harnesses |
| o bot responde e **nao devolve citacao** | grounding reprovou | e o comportamento correto: ele diz que nao achou |

## 3. Reiniciar

```powershell
# foreground (para depurar)
python ops\Athena.service.py --run

# como tarefa (producao)
Get-ScheduledTask Athena | Start-ScheduledTask
```

**Ao reiniciar, confira o privilegio (C-3):**

```powershell
Get-ScheduledTask Athena | Select -Expand Principal | Select LogonType
```

`Interactive` = o supervisor so vive enquanto alguem esta logado. Num reboot
sem logon, **o watchdog nao existe** — e ele nao reporta falha. O correto e
`S4U`.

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
