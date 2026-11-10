# tui/ — o cliente de terminal da Athena

Um script de shell que pergunta ao vault e lê a resposta **num terminal de 40
colunas**, por cima de um `ssh`. Sem ncurses, sem runtime, sem `jq`.

```
  athena
  ──────────────────────────────────────
  P: o que é hiperfoco
  ──────────────────────────────────────
    [a síntese, com os ids citados]
  ──────────────────────────────────────
  1 estado 2 perguntar 3 fontes 4 saude  q sair
```

## Instalar

Nada a instalar. O ficheiro `tui` é o cliente inteiro:

```bash
chmod +x tui/tui
```

## Usar

```bash
tui/tui                          # o painel
tui/tui ask "o que é hiperfoco"  # UMA pergunta, sem teclado
tui/tui --once                   # estado (0 = saudável, 1 = degradado, 3 = sem serviço)
tui/tui --json                   # o envelope cru de /v1/status
```

No aparelho, o `127.0.0.1` da VPS não é alcançável — abre um túnel:

```bash
ssh -N -L 27210:127.0.0.1:27210 vps &
ATHENA_TUI_BASE=http://127.0.0.1:27210 tui/tui
```

## Teclas

| tecla | acção |
|---|---|
| `1` `2` `3` `4` | estado · perguntar · fontes · saúde |
| `j` `k` (ou `+` `-`, ou setas) | rolar |
| `r` | recarregar |
| `q` | sair |

`2` abre uma linha de input: escreve a pergunta e Enter.

## As duas regras que definem este cliente

**1. A degradação aparece, não desaparece.** Sem o braço denso, a Athena
devolve `degraded: ["dense"]` e **candidatos** em vez de uma síntese. O painel
mostra os candidatos *e diz que são candidatos* — nunca os apresenta como a
resposta sintetizada.

**2. Uma resposta não fundamentada é dita como tal.** O envelope traz
`grounded`; quando é falso, o cliente imprime `! nao fundamentada` em vez de
deixar o texto parecer citado. Uma citação inventada é pior do que nenhuma.

## O token

Nunca vem da linha de comando — apareceria no `ps`. O cliente lê, por ordem:

1. `$ATHENA_TUI_TOKEN_FILE`
2. `~/.config/mobile-harness/athena-token`
3. `/srv/athena/deploy/secrets/athena_service_token` (na VPS)

## O contrato que ele consome

| rota | auth | nota |
|---|---|---|
| `GET /health` | não | 200 mesmo degradado |
| `POST /v1/ask` | bearer | corpo `{"question": "..."}` |
| `GET /v1/status` | bearer | última pergunta + degradação |
| `GET /v1/sources` | bearer | caminhos das fontes |
| `GET /v1/events` | bearer | SSE (não usado por este cliente) |

Envelope único: `{ok, data, error, ms, degraded}`.

## Estado medido (2026-11-10)

⛔ → ✅ **A Athena está num contentor — e este cliente já falou com ele.**
Medido 2026-11-10 contra a **imagem implantada** na VPS
(`ghcr.io/matheusmendes720/athena:sha-840d2f38caee` = HEAD `840d2f3` deste
repo), contentor `athena-api-1` **healthy**, por um túnel SSH:

| comando | o que devolveu |
|---|---|
| `tui --once` | `ok=true  degradado=—` · **rc=0** |
| `tui --json` | `{"ok":true,"data":{"state":"idle","uptime_s":689.4,…,"degraded":[]}}` |
| `tui ask "o que é o ADR-0043"` | **rc=0** — síntese fundamentada (`[S1]`…`[S6]`) que diz, honestamente, que os trechos **não** definem o ADR-0043 |
| token errado | **HTTP 401** `{"detail":"bearer invalido"}` — a porta recusa a sério |

⇒ **A promessa de 2026-11-09 («quando a imagem subir, o cliente já fala com
ela») está cumprida.** E a frase que o painel mostrava quando o serviço não
respondia (*«a Athena ainda não está num contentor»*) era **FALSA** ⇒ ⇒ ⇒ foi
tirada: um texto de estado que leva data envelhece e acaba por **mentir** ⇒ ⇒
⇒ o painel diz agora só o que é verdade no momento: *«não respondeu»*.

⚠️ **Não testado no aparelho**: em 2026-11-10 o telefone continuava
inacessível (8022 e 5555 fechadas). O que está medido é a VPS, a partir do PC.
