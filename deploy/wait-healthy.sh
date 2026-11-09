#!/usr/bin/env bash
# Espera o contentor ficar **saudável** — e só aceita `healthy`.
#
# ⚠️ **Porque isto existe como ficheiro e não como um laço dentro do
# `deploy.sh`.** A lição do `preflight.sh`, aplicada outra vez: um portão que
# vive dentro do script que o usa não se pode testar sozinho. Aqui o comando
# `docker` é ** parametrizável** (`DOCKER=`), e o `ci/wait-healthy-selftest.py`
# prova-o contra um `docker` falso, com sequências de estado escritas à mão.
#
# O defeito que ele fecha, medido a 2026-11-09 no Hefesto: o `deploy.sh` exigia
# `2xx` do `/health` e **o `/health` responde 200 mesmo degradado** ⇒ o deploy
# declarou `✅ publicado` enquanto `docker inspect .State.Health.Status` dizia
# `unhealthy` com **43** falhas seguidas. Dois portões, dois veredictos para o
# mesmo objecto — e o que ficava registado era o verde.
#
# Regras:
#   * `healthy` ⇒ sai **0**, imediatamente;
#   * `unhealthy` ⇒ só conta depois de `UNHEALTHY_SEGUIDOS_MAX` leituras
#     **seguidas** (uma oscilação isolada não derruba um deploy), e aí sai 1;
#   * `starting`/`unknown` ⇒ continua a esperar até ao prazo, e sai 1 no fim;
#   * o **estado final** sai no stdout (o `deploy.sh` mostra-o); o progresso
#     vai para o stderr.
#
# Uso:
#   bash deploy/wait-healthy.sh <contentor> [segundos]
set -uo pipefail

CONTAINER="${1:?uso: wait-healthy.sh <contentor> [segundos]}"
WAIT="${2:-90}"
#: ⚠️ Parametrizável para o auto-teste poder injectar um `docker` falso.
DOCKER="${DOCKER:-docker}"
#: O intervalo entre leituras. O auto-teste encolhe-o para não esperar a sério.
INTERVALO="${INTERVALO:-3}"
#: Quantas leituras `unhealthy` **seguidas** antes de desistir.
UNHEALTHY_SEGUIDOS_MAX="${UNHEALTHY_SEGUIDOS_MAX:-3}"

LIMITE=$(( $(date +%s) + WAIT ))
STATUS="unknown"
SEGUIDOS=0

while [ "$(date +%s)" -lt "${LIMITE}" ]; do
  STATUS="$("${DOCKER}" inspect -f '{{.State.Health.Status}}' "${CONTAINER}" 2>/dev/null || echo unknown)"
  if [ "${STATUS}" = "healthy" ]; then
    echo "healthy"
    exit 0
  fi
  if [ "${STATUS}" = "unhealthy" ]; then
    SEGUIDOS=$((SEGUIDOS + 1))
    if [ "${SEGUIDOS}" -ge "${UNHEALTHY_SEGUIDOS_MAX}" ]; then
      echo "${STATUS}"
      exit 1
    fi
  else
    SEGUIDOS=0
  fi
  echo "  · ${STATUS} (${SEGUIDOS}/${UNHEALTHY_SEGUIDOS_MAX} unhealthy seguidos)" >&2
  sleep "${INTERVALO}"
done

echo "${STATUS}"
exit 1
