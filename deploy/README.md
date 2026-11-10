# `deploy/` — a Athena, como serviço na VPS

> **Uma caixa, um produto, dois volumes, um job.** O desenho é de
> [`../../docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md`](../../docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md)
> (12 secções) e as decisões são de
> [`../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md`](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md)
> (D-1) · [`ADR-0043`](../../docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md) ·
> [`ADR-0044`](../../docs/adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md).

| Peça | O que é |
|---|---|
| `Dockerfile` | **uma** imagem, **um** papel. O papel é o **comando**, não o build. |
| `compose.yml` | a `api` + os **dois volumes** (V1 lê, V2 escreve) |
| `healthcheck.py` | o healthcheck — mede o **plano de dados**, não a superfície |
| `preflight.sh` | o portão que **nomeia os defeitos** antes de o deploy |
| `deploy.sh` | o deploy **versionado**, com portão de runtime e **rollback** |
| `sync-job.sh` | o **job** (cron, não serviço): pull, rebuild condicional, backup |

## O que corre, e o que **não** corre

| | Estado | Porquê |
|---|---|---|
| `api` (`:27210`) | ✅ corre | a superfície HTTP existe e está medida |
| `bot` (Telegram) | ✅ **corre** | `python -m telegram_channel bot` — é o **transporte** que chama o produto (`TELEGRAM_NAMESPACES=athena`), e o `telegram_channel` entra por **montagem** (`/opt/telegram/src`), não pelo build ⇒ ⇒ o produto **não** depende do transporte no build (a direcção é o transporte chamar o produto). Medido 2026-11-10 na caixa: `athena-bot-1` **healthy**, `Run polling for bot @athenas8bot`, **0** `TelegramConflictError` — e o CD **mede-o**: o portão do canal (`deploy/bot-health.sh`, modo `exigido=1`) espera pelo polling **antes** de o deploy ser verde |
| MCP do vault | ⛔ **não** entra | o caminho de dados **não** o usa (o motor lê o SQLite directamente) ⇒ **2** contentores (`api` + `bot`), não 3 — medido no `compose config --services` de 2026-11-10. O `knowledge/` fica no **cockpit** |
| `/v1/ws` | ✅ **existe e está medido** | medido 2026-11-10 **na imagem implantada** (`athena-api-1`): sem bearer ⇒ **401**; com bearer ⇒ **1 frame** `hello` (`payload.data.protocol = ws.v1`, `service = athena`); um **2.º cliente com o mesmo token** ⇒ **409** (um token, uma sessão); o token na **query string** ⇒ **401** (o bearer vai no *header*, nunca na URL). E pela rota pública (`wss://…/athena/v1/ws`) o *upgrade* **passa** — o 401 do servidor chega intacto |

## Os dois volumes

| Volume | Montagem | O que lá vive | Porquê |
|---|---|---|---|
| **V1** | `/vault` (ro) | o clone do `notas-estudo` | o `G:` do portátil é inalcançável do servidor ⇒ o corpus sobe como **clone git verificado** (36 MiB de `.md`, não 1,37 GiB de anexos) |
| **V2** | `/state` (rw) | o `index.sqlite` (112 MB) + o journal + a política | o índice é **derivado** ⇒ vive fora do repo e reconstrói-se |

## O portão de deploy (a ordem importa)

1. **runtime** — o V1 tem de existir (o clone). Sem ele, o serviço sobe e
   responde "sem resultado", que é a mentira mais cara do produto.
2. **imagem** — `docker compose pull` + `up -d`.
3. **healthcheck** — com espera (90 s). Mede o plano de dados: o índice
   responde.
4. **rollback** — se o healthcheck falhar, volta à tag anterior e sai ≠ 0.

## O primeiro deploy, à mão

```bash
# 1. o token do serviço (o bearer do /v1/ask) — ficheiro, nunca env
#    ⚠️ o caminho é `/srv/athena/deploy/secrets` — o compose monta
#    `./secrets:/run/secrets:ro` e o `./` resolve-se **contra a pasta do
#    compose** (`deploy/`), não contra a pasta de trabalho. (O README dizia
#    `/srv/athena/secrets` — o contentor subia sem token e as rotas
#    autenticadas devolviam 401. Corrigido em 2026-11-08.)
mkdir -p /srv/athena/deploy/secrets && chmod 700 /srv/athena/deploy/secrets
openssl rand -hex 32 > /srv/athena/deploy/secrets/athena_service_token
chmod 600 /srv/athena/deploy/secrets/athena_service_token

# 2. o registo do GHCR (para o host poder puxar a imagem)
echo "$GHCR_TOKEN" | docker login ghcr.io -u matheusmendes720 --password-stdin

# 3. o deploy
cd /srv/athena && bash deploy/deploy.sh <tag>
```

⚠️ **O passo 1 não é opcional.** O `deploy.sh` **exige** o ficheiro do token
(§ o portão de deploy): sem ele o contentor arrancava, o `/health` respondia
200 e **todas** as rotas autenticadas devolviam 401 — um produto que parece
inteiro e não é.

⚠️ **O portão olha para o *volume*, não para uma pasta adivinhada.** O
compose monta `vault:/vault:ro` — um **volume nomeado** (`athena-vault`), não
`/srv/athena/vault`. O portão lê o caminho real com
`docker volume inspect -f '{{.Mountpoint}}'` ⇒ mede o mesmo sítio que o
contentor vê. (O portão anterior olhava para `/srv/athena/vault/.git`, um
sítio que o compose nunca monta ⇒ podia passar sem medir nada.)

## O preflight (o que o deploy diz antes de tentar)

O `preflight.sh` é o portão que corre **antes** do SSH, e existe por causa de
uma medição: em 2026-11-08 o secret `DEPLOY_SSH_KEY` **não existia** e o host
**não aceitava TCP** — dois defeitos independentes — e o log dizia só
`Connection timed out` (o sintoma de um deles). A falha levava 4 minutos a
aparecer, e apontava para o sítio errado.

Agora o portão diz os **dois**, e diz em ~16 s:

```bash
DEPLOY_SSH_KEY=... DEPLOY_HOST=... bash deploy/preflight.sh
# ⛔ DEFEITO A — o secret DEPLOY_SSH_KEY não está definido neste repo
# ⛔ DEFEITO B — 167.233.192.242:22 não aceita TCP (host fora do ar ou filtrado)
# ⛔ 2 defeito(s) de preflight — o deploy não chega ao host.
```

⚠️ O preflight é um **ficheiro versionado**, não um `run:` na CI — a mesma
lição do `deploy.sh`. E é testado: `ci/preflight-selftest.py` prova-o contra
os dois casos (os defeitos e o caminho limpo) — um portão que só se prova
quando falha é um portão em que ninguém confia.

⚠️ **O job de sync precisa da deploy key de leitura** (uma chave SSH de
leitura do repo privado `notas-estudo`) — nunca um PAT por HTTPS, que fica no
log do git. Ver `sync-job.sh`.

## O que **não** está aqui, e porquê

- **O `docker` no PC** — o `compose` é a primeira coisa a existir na caixa;
  o produto vem depois (o dia zero é **um** contentor provado, não três
  escritos).
- **O proxy TLS** — quem publica a superfície é o servidor (ADR-0043 D-6), e
  o proxy (prefixo `/athena`) é a **decisão de exposição** (Q-5 da ADR-0043),
  não um ficheiro deste produto.
- **O braço denso** — o provider e o `sqlite-vec` não estão resolvidos
  (ADR-0004 D-2) ⇒ prometer 3 braços é ficção; o eval mede 2 e diz isso.
