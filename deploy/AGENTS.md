# AGENTS.md — `deploy/`

**Escopo:** a Athena como serviço na VPS — **10** ficheiros, **1.497** linhas (6 `.sh` + `healthcheck.py` + `Dockerfile` + `compose.yml` + `README.md`; `git ls-files` + `wc -l`, 2026-11-29). Domínio distinto (o ciclo de deploy), centralidade 24 refs nos workflows/README.
**Pai:** [`../AGENTS.md`](../AGENTS.md). **Irmão:** [`../ci/AGENTS.md`](../ci/AGENTS.md) — os selftests dos portões vivem lá.
**Repo:** standalone; as ADRs canónicas (0040/0043/0044/0046) vivem no **cockpit** `mobile-harness`, não aqui.

## OVERVIEW

**Uma caixa, um produto, dois volumes, um job.** Uma imagem (`python:3.11-slim`); o papel é o **comando**, não o build. As deps vêm do manifesto (`pyproject.toml` via tomllib), não de lista à mão; `pip -c ci/constraints-ci.txt`. As portas ligam a **loopback** de propósito — quem publica é o proxy TLS do servidor (prefixo `/athena`).

## WHERE TO LOOK

| Peça | Ficheiro | O que é |
|---|---|---|
| imagem | [`Dockerfile`](./Dockerfile) (118) | uma imagem, um papel |
| serviços | [`compose.yml`](./compose.yml) | `api` + `bot` + 2 volumes (V1 lê, V2 escreve) |
| deploy | [`deploy.sh`](./deploy.sh) (270) | runtime→pull→up→health→**rollback** |
| portão pré-SSH | [`preflight.sh`](./preflight.sh) (88) | nomeia os defeitos (~16 s) |
| healthcheck | [`healthcheck.py`](./healthcheck.py) | mede o **plano de dados** (`ok`+`degraded`), não o socket |
| canal | [`bot-health.sh`](./bot-health.sh) (332) | token + Bot API + conflito |
| credenciais | [`check-credentials.sh`](./check-credentials.sh) (114) | a chave do provider É portão, antes do `compose up` |
| job | [`sync-job.sh`](./sync-job.sh) (132) | cron: pull, rebuild condicional, backup |
| espera | [`wait-healthy.sh`](./wait-healthy.sh) (61) | espera o healthcheck (90 s) |

## CONVENTIONS

- **2 contentores, não 3**: `api` (`serve-http --host 0.0.0.0 --port 27210`) + `bot` (`python -m telegram_channel bot`). O MCP do vault **não** entra — o motor lê o SQLite directamente; o `knowledge/` fica no cockpit. O `bot` usa o **transporte** (montado em `/opt/telegram/src`), não o stub `athena serve` (esse ainda levanta `NotImplementedError`, SPEC-07). Medido 2026-11-10: `athena-bot-1` healthy, 0 `TelegramConflictError`.
- **Dois volumes**: V1 `vault:/vault:ro` (clone do notas-estudo, 36 MiB de `.md`); V2 `state:/state` (index.sqlite + journal + política). O índice é derivado, vive fora do repo.
- **Segredo em ficheiro, nunca em env** (aparece em `docker inspect`): `./secrets:/run/secrets:ro`. 4 secrets runtime: `athena_service_token`, `minimax.env`, `telegram-bot-token.env`, `telegram-owner-ids.env`. O caminho é `/srv/athena/deploy/secrets` (o `./` resolve contra a pasta do compose).
- **MCP pela via privada do tailnet**: `ATHENA_MCP_URL=https://flytwist.tail78a4a0.ts.net/knowledge/mcp` (o nome Docker `knowledge:27201` não resolvia). Medido 2026-11-11: responde **401** = o plano de dados existe e pede bearer.
- **stdout = veredicto, stderr = progresso**; o `rc` é o veredicto. Um portão é ficheiro versionado com selftest em `ci/`.
- **O marcador de conflito é `TelegramConflictError`, não "409"** — o código 409 nunca chega ao log (aiogram 3.31); caçar "409" passaria verde com o canal a brigar.

## ANTI-PATTERNS

- **Nunca** um deploy reverter a árvore viva: o `bot` vivia só no host e o CD (`scp -r deploy` + `up -d --remove-orphans`) apagou-o (2026-11-09). Uma definição que só existe na máquina é a próxima coisa que um deploy apaga.
- **Nunca** subir sem o token do serviço: o contentor arranca, `/health` 200 e todas as rotas autenticadas 401 — um produto que parece inteiro e não é.
- **Nunca** olhar para uma pasta adivinhada no portão: o compose monta um **volume nomeado** (`athena-vault`); o portão lê `docker volume inspect -f '{{.Mountpoint}}'`.
- **Nunca** segredo em env do compose; **nunca** PAT por HTTPS no job (fica no log do git) — deploy key de leitura.
- **Nunca** prometer 3 braços: o braço denso está desligado (cota 1002, ver `ci/dense-arm.json`); o eval mede 2 e diz isso.

## COMMANDS

```bash
# no host, a partir de /srv/athena:
echo "$GHCR_TOKEN" | docker login ghcr.io -u matheusmendes720 --password-stdin
docker compose pull && bash deploy/deploy.sh <tag>
DEPLOY_SSH_KEY=... DEPLOY_HOST=... bash deploy/preflight.sh
python deploy/healthcheck.py http://127.0.0.1:27210/health   # 0 ok/degradado-aceitável · 1 falha
```
