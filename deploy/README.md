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
| `deploy.sh` | o deploy **versionado**, com portão de runtime e **rollback** |
| `sync-job.sh` | o **job** (cron, não serviço): pull, rebuild condicional, backup |

## O que corre, e o que **não** corre

| | Estado | Porquê |
|---|---|---|
| `api` (`:27210`) | ✅ corre | a superfície HTTP existe e está medida |
| `bot` (Telegram) | ⛔ **não** entra | `athena serve` ainda levanta `NotImplementedError` (SPEC-07) ⇒ um contentor `bot` seria um contentor em crash-loop |
| MCP do vault | ⛔ **não** entra | o caminho de dados **não** o usa (o motor lê o SQLite directamente) ⇒ 3 contentores, não 4. O `knowledge/` fica no **cockpit** |
| `/v1/ws` | ⚠️ declarado, **por escrever** | `websockets` está declarado (ADR-0044 C-1) e o FastAPI já é WS-capable — mas o endpoint **ainda não existe** |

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
mkdir -p /srv/athena/secrets && chmod 700 /srv/athena/secrets
openssl rand -hex 32 > /srv/athena/secrets/athena_service_token
chmod 600 /srv/athena/secrets/athena_service_token

# 2. o registo do GHCR (para o host poder puxar a imagem)
echo "$GHCR_TOKEN" | docker login ghcr.io -u matheusmendes720 --password-stdin

# 3. o deploy
cd /srv/athena && bash deploy/deploy.sh <tag>
```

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
