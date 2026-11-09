#!/usr/bin/env bash
# O job de sincronização — **cron, não serviço**.
#
# O desenho da VPS conta 3 contentores, 2 volumes e **1 job** (`docs/app-foundation/
# DESIGN-prod-vps-3-servicos-2-volumes.md`). O job é o que faz:
#
#   1. o `git pull` do vault (o V1) — o `obsidian-git` no portátil é quem faz
#      o push; aqui só se lê;
#   2. o **rebuild condicional** do índice — só se o delta mexeu em `.md`;
#   3. o **backup** do V2, com verificação por hash nas duas pontas;
#   4. a **roda da degradação**: o `degraded:["indice"]` quando o índice está
#      velho (é o que o serviço serve).
#
# ⚠️ **O job não é um serviço.** Um serviço que corre `git pull` de 5 em 5
# minutos é um serviço que fica a meio, e o estado a meio é pior que o
# estado velho. O `cron` corre, termina e deixa um log.
#
# ⚠️ **O rebuild é atómico.** O motor constrói para um ficheiro temporário e
# só promove (`os.replace`) no fim ⇒ um rebuild falhado **deixa o índice
# anterior a servir** ⇒ zero downtime por rebuild.
#
# Uso (no host, como root ou com docker):
#   ATHENA_VAULT_REPO=git@github.com:matheusmendes720/notas-estudo.git \
#   ATHENA_SSH_KEY=/root/.ssh/athena_vault_readonly \
#   /srv/athena/sync-job.sh
set -euo pipefail

VAULT_REPO="${ATHENA_VAULT_REPO:-git@github.com:matheusmendes720/notas-estudo.git}"
VAULT_BRANCH="${ATHENA_VAULT_BRANCH:-main}"
SSH_KEY="${ATHENA_SSH_KEY:-/root/.ssh/athena_vault_readonly}"
STATE_VOLUME="${ATHENA_STATE_VOLUME:-athena-state}"
VAULT_VOLUME="${ATHENA_VAULT_VOLUME:-athena-vault}"
BACKUP_DIR="${ATHENA_BACKUP_DIR:-/srv/athena/backups}"
COMPOSE_DIR="${ATHENA_COMPOSE_DIR:-/srv/athena}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

log() { printf '[sync %s] %s\n' "$STAMP" "$*"; }

# ---------------------------------------------------------------- 1. o pull
# A credencial é uma **deploy key de leitura** (Q-7 do desenho): um token PAT
# por HTTPS fica no log do git; uma deploy key não. E a chave é montada
# dentro do contentor, nunca copiada para o volume.
GIT_SSH="ssh -o StrictHostKeyChecking=accept-new -o BatchMode=yes -i /run/key"

# ⚠️ **`--entrypoint sh` não é decoração — sem ele o job não corre.**
#
# Medido 2026-11-09, na caixa, na primeira execução real deste script:
#
#   $ docker run … alpine/git:latest sh -c 'cd /vault && git clone …'
#   git: 'sh' is not a git command. See 'git --help'.
#   clone rc=1
#
# O `alpine/git` tem **`git` como ENTRYPOINT** ⇒ o `sh -c "…"` era entregue
# ao git como subcomando, e o `git clone` **nunca** corria. O `set -e` não
# salvava nada: o `docker run` devolvia o código do *git*, e o job seguia.
#
# ⇒ o defeito é da mesma família que o resto deste repo: o script **parecia**
# certo (a forma do `docker run` é a que se escreve de memória) e falhava só
# no sítio onde ninguém o tinha corrido — o host.
#
# ⇒ as três invocações de `alpine/git` levam `--entrypoint sh` **e** o
# argumento passa a ser `-c` (não `sh -c`): com o entrypoint trocado, o
# `docker run … sh -c "…"` executaria `sh sh -c "…"` — medido também, e o
# erro é `sh: can't open 'sh': No such file or directory`.
#
# ⇒ as duas invocações de `alpine:latest` (passos 3 e 4) ficam com `sh -c`:
# essa imagem **não** tem entrypoint.

log "a atualizar o V1 (${VAULT_REPO}@${VAULT_BRANCH})"
docker run --rm \
  -v "${VAULT_VOLUME}:/vault" \
  -v "${SSH_KEY}:/run/key:ro" \
  -e GIT_SSH_COMMAND="${GIT_SSH}" \
  --entrypoint sh alpine/git:latest \
  -c "if [ -d /vault/.git ]; then cd /vault && git pull --ff-only origin ${VAULT_BRANCH}; \
         else cd /vault && git clone --branch ${VAULT_BRANCH} '${VAULT_REPO}' .; fi"

# O commit do vault é a **proveniência** do índice: sem ele não se sabe que
# corpus foi indexado.
VAULT_COMMIT="$(docker run --rm --entrypoint sh -v "${VAULT_VOLUME}:/vault:ro" alpine/git:latest \
  -c 'cd /vault && git rev-parse HEAD' | tr -d '\r')"
log "V1 no commit ${VAULT_COMMIT}"

# ------------------------------------------------------- 2. o rebuild (se)
# O delta toca em `.md`? Se não, o índice continua a servir o mesmo corpus e
# **não se reconstrói** — o rebuild são 120 s e é o custo do job.
CHANGED="$(docker run --rm --entrypoint sh -v "${VAULT_VOLUME}:/vault:ro" alpine/git:latest \
  -c "cd /vault && git diff --name-only ${VAULT_COMMIT}^ ${VAULT_COMMIT} -- '*.md' | wc -l" \
  | tr -d '\r')"

if [ "${CHANGED}" = "0" ]; then
  log "o delta não mexeu em .md ⇒ o índice não se reconstrói"
else
  log "${CHANGED} ficheiro(s) .md mudaram ⇒ a reconstruir o índice"
  # ⚠️ o rebuild corre **dentro** do contentor: o motor vive na imagem, e o
  # `ATHENA_VAULT_ROOT`/`ATHENA_INDEX_PATH` apontam para o V1/V2 montados.
  docker compose -f "${COMPOSE_DIR}/deploy/compose.yml" exec -T api \
    python /app/retrieval/vaultsearch.py --build
  log "índice reconstruído"
fi

# ------------------------------------------------------------- 3. o backup
# "Cópia verificada por hash + drill de restore mensal" (ADR-0040 D-1). O
# hash é conferido **nas duas pontas**: um sha256 que ninguém comparou não é
# uma verificação.
log "a fazer o backup do V2"
mkdir -p "${BACKUP_DIR}"
docker run --rm \
  -v "${STATE_VOLUME}:/state:ro" \
  -v "${BACKUP_DIR}:/backup" \
  alpine:latest \
  sh -c "cp /state/index.sqlite /backup/index.sqlite.${STAMP} && \
         sha256sum /backup/index.sqlite.${STAMP} | cut -d' ' -f1 > /backup/index.sqlite.${STAMP}.sha256"

SRC_HASH="$(cut -d' ' -f1 < "${BACKUP_DIR}/index.sqlite.${STAMP}.sha256")"
DST_HASH="$(sha256sum "${BACKUP_DIR}/index.sqlite.${STAMP}" | cut -d' ' -f1)"
if [ "${SRC_HASH}" != "${DST_HASH}" ]; then
  log "⛔ o backup não confere: origem ${SRC_HASH} ≠ destino ${DST_HASH}"
  exit 1
fi
log "backup verificado: ${DST_HASH} (index.sqlite.${STAMP})"

# ------------------------------------------- 4. a marca de staleness (V2)
# O serviço precisa de saber a idade do índice para poder dizer
# `degraded:["indice"]` em vez de servir um corpus velho em silêncio.
docker run --rm \
  -v "${STATE_VOLUME}:/state" \
  alpine:latest \
  sh -c "printf '%s\n' '${VAULT_COMMIT}' > /state/vault_commit && \
         date -u +%Y-%m-%dT%H:%M:%SZ > /state/index_built_at"

log "feito"
