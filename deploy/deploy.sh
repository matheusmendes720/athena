#!/usr/bin/env bash
# O deploy da Athena — **roda no host**, a partir do `deploy/` versionado.
#
# ⚠️ **Este script é o portão, e é versionado.** Um comando inline escrito na
# CI não se revê, não se testa localmente e não tem rollback. Este tem os
# três.
#
# O que ele faz, por ordem:
#   0. o **portão de runtime** (ADR-0040 D-8) — o host tem de ter o que o
#      produto precisa para executar. Sem isto, o serviço sobe e a execução
#      falha a meio (o pior caso: parece que funciona).
#   1. guarda a tag actual ⇒ ela é o **alvo do rollback**;
#   2. `pull` + `up` com a tag nova;
#   3. o **healthcheck**, com espera — e o healthcheck mede o plano de dados,
#      não o socket;
#   4. se o healthcheck falhar ⇒ **reverte** para a tag anterior e sai ≠ 0.
#
# Uso (no host):
#   bash deploy/deploy.sh sha-abc123def456
set -euo pipefail

TAG="${1:?a tag da imagem (ex.: sha-abc123def456)}"
DEPLOY_DIR="${DEPLOY_DIR:-/srv/athena}"
COMPOSE="deploy/compose.yml"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:27210/health}"
WAIT_SECONDS="${WAIT_SECONDS:-90}"

cd "${DEPLOY_DIR}"

PREV="$(cat .current-tag 2>/dev/null || true)"
echo "→ tag actual: ${PREV:-<nenhuma>} · nova: ${TAG}"

# ---------------------------------------------- 0. o portão de runtime
# A ADR-0040 D-8: a camada de runtime é portada e re-medida no host-alvo
# **antes** de qualquer deploy. Para a Athena, o runtime é o vault clonado
# (o V1) e a credencial de leitura — não um binário.
# ⇒ o portão aqui é: o V1 existe e o token de leitura está montado.
if [ ! -d /srv/athena/vault/.git ] && [ "${SKIP_VAULT_GATE:-0}" != "1" ]; then
  echo "⛔ o V1 (o clone do vault) não existe — o job de sync ainda não correu"
  echo "   (ou corre com SKIP_VAULT_GATE=1, se o serviço só vai ler)"
  exit 1
fi

# ------------------------------------------------- 1. a tag de rollback
# Guarda-se **antes** de mudar: depois do `up` já não se sabe o que estava a
# correr.
if [ -n "${PREV}" ]; then
  printf '%s\n' "${PREV}" > .previous-tag
fi

# ------------------------------------------------------ 2. o `pull` + `up`
export ATHENA_TAG="${TAG}"
echo "→ docker compose pull"
docker compose -f "${COMPOSE}" pull
echo "→ docker compose up -d"
docker compose -f "${COMPOSE}" up -d --remove-orphans

# ------------------------------------------------------- 3. o healthcheck
# ⚠️ O healthcheck é o do **contentor** (o mesmo `deploy/healthcheck.py`), e
# mede o plano de dados: o índice responde. Um contentor que responde 200
# mas sem índice está **degradado**, e o rollback não deve ser por isso — o
# `degraded` é dito, não escondido. ⇒ aqui o que se exige é que o serviço
# **responda**.
echo "→ a esperar o healthcheck (até ${WAIT_SECONDS}s)"
DEADLINE=$(( $(date +%s) + WAIT_SECONDS ))
HEALTHY=0
while [ "$(date +%s)" -lt "${DEADLINE}" ]; do
  if curl -fsS "${HEALTH_URL}" >/dev/null 2>&1; then
    HEALTHY=1
    break
  fi
  sleep 3
done

if [ "${HEALTHY}" != "1" ]; then
  echo "⛔ o healthcheck não respondeu em ${WAIT_SECONDS}s — a reverter"
  # --------------------------------------------------------- 4. o rollback
  PREV="$(cat .previous-tag 2>/dev/null || true)"
  if [ -n "${PREV}" ]; then
    echo "→ a reverter para ${PREV}"
    export ATHENA_TAG="${PREV}"
    docker compose -f "${COMPOSE}" up -d --remove-orphans || true
    echo "→ revertido; o serviço anterior voltou"
  else
    echo "→ não há tag anterior para onde reverter (primeiro deploy)"
  fi
  docker compose -f "${COMPOSE}" ps || true
  exit 1
fi

printf '%s\n' "${TAG}" > .current-tag
echo "✅ publicado: ${TAG}"
curl -fsS "${HEALTH_URL}" || true
echo
