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
#: O volume nomeado do V1 (o clone do vault). ⚠️ O compose monta
#: `vault:/vault:ro` — o contentor vê o **volume**, não uma pasta do host.
#: O portão tem de olhar para o mesmo sítio que o contentor.
VAULT_VOLUME="${VAULT_VOLUME:-athena-vault}"
#: O token do serviço, no host. O compose monta
#: `deploy/secrets:/run/secrets:ro` — o Docker **cria** a pasta se ela não
#: existir, mas **não** cria o ficheiro. Sem este portão, o contentor sobe,
#: o `/health` responde 200 e **todas as rotas autenticadas devolvem 401**:
#: um produto que parece inteiro e não é.
SERVICE_TOKEN_FILE="${SERVICE_TOKEN_FILE:-deploy/secrets/athena_service_token}"

cd "${DEPLOY_DIR}"

PREV="$(cat .current-tag 2>/dev/null || true)"
echo "→ tag actual: ${PREV:-<nenhuma>} · nova: ${TAG}"

# ---------------------------------------------- 0. o portão de runtime
# A ADR-0040 D-8: a camada de runtime é portada e re-medida no host-alvo
# **antes** de qualquer deploy. Para a Athena, o runtime é o vault clonado
# (o V1) e a credencial de leitura — não um binário.
# ⇒ o portão aqui é: o V1 existe e o token de leitura está montado.
#
# ⚠️ **Havia aqui um segundo portão, e estava morto.** Até 2026-11-09 este
# ficheiro começava por
#
#     if [ ! -d /srv/athena/vault/.git ] && [ "${SKIP_VAULT_GATE:-0}" != "1" ]
#
# — e `/srv/athena/vault` não existe em lado nenhum: o compose monta o
# **volume nomeado** `athena-vault`, não uma pasta do host. Medido 2026-11-09
# na caixa: o clone foi feito, o volume ficou com o `.git`, e este `-d`
# continuava a reprovar ⇒ o deploy nunca passaria, por um caminho que o
# contentor **não vê**. As duas verificações discordavam do mesmo objecto, e
# a errada corria primeiro.
#
# ⇒ removido. O portão que fica é o de baixo, que lê o `Mountpoint` **real**
# do volume — o mesmo sítio que o contentor vê.

# ⚠️ **O portão mede o volume, não um caminho adivinhado.** O `/srv/athena/vault`
# que se verifies é uma pasta do host que o compose **não** monta: o
# contentor vê o volume nomeado `${VAULT_VOLUME}`. Um portão que olha para
# um sítio diferente do contentor pode passar sem medir nada — ou falhar
# com um clone à mão. O `docker volume inspect` devolve o caminho **real**
# do volume no host, que é o mesmo que o contentor vê.
if [ "${SKIP_VAULT_GATE:-0}" != "1" ]; then
  if ! docker volume inspect -f '{{.Name}}' "${VAULT_VOLUME}" >/dev/null 2>&1; then
    echo "⛔ o volume '${VAULT_VOLUME}' não existe — o job de sync ainda não o criou"
    exit 1
  fi
  # ⚠️ **O teste é feito por dentro de um contentor, não pelo caminho do host.**
  #
  # Medido 2026-11-09, na caixa: o `.git` **estava** no volume (o clone correu,
  # 1355 notas) e este portão reprovava na mesma —
  # `ls -d /var/lib/docker/volumes/athena-vault/_data/.git` ⇒ **Permission
  # denied** para o `mathe`. A causa não é o clone: é o **pai**,
  # `/var/lib/docker/volumes/` (`drwx-----x root root`) — o utilizador do
  # deploy está no grupo `docker`, não no `root`, e o `docker volume inspect`
  # devolve um caminho que ele **não consegue abrir**.
  #
  # ⇒ um portão que mede um caminho que o seu utilizador não pode ler não
  # mede o vault: mede as permissões do Docker. Medir dentro de um contentor
  # com o volume montado é medir o **mesmo sítio que o serviço vê**, com o
  # mesmo utilizador (root) — e funciona para qualquer utilizador no grupo
  # `docker`, sem `sudo`.
  if ! docker run --rm -v "${VAULT_VOLUME}:/vault:ro" alpine:latest \
      test -d /vault/.git 2>/dev/null; then
    echo "⛔ o volume '${VAULT_VOLUME}' não tem um clone do vault (.git ausente em /vault)"
    echo "   (o job de sync tem de correr ANTES do deploy)"
    exit 1
  fi
  echo "→ V1 presente no volume ${VAULT_VOLUME} (medido dentro do contentor)"
fi

# ⚠️ **O token também é runtime.** Se o token faltar, o contentor arranca,
# responde `/health` 200 e recusa tudo o que exija autenticação — o
# sintoma "parece que funciona" que o repo trata como o pior caso.
if [ ! -s "${SERVICE_TOKEN_FILE}" ]; then
  echo "⛔ falta o token do serviço em ${DEPLOY_DIR}/${SERVICE_TOKEN_FILE}"
  echo "   (o compose monta a pasta mas não o ficheiro — sem ele as rotas"
  echo "   autenticadas devolvem 401 e o serviço parece saudavel)"
  exit 1
fi
echo "→ token do serviço presente"

# ⚠️ **A credencial do provider é o SEGUNDO runtime — e faltava.**
#
# Medido na caixa a 2026-11-09: o journal tinha **12 de 18** turnos com
# `verdict: "stuck"`, todos com `degraded: ["llm"]`, todos em 20-2890 ms
# (recusa imediata, não timeout). O `deploy.sh` exigia o token e **não**
# exigia `deploy/secrets/minimax.env` ⇒ o contentor sobe, o `/health` devolve
# 200 (só mede o índice), o Docker diz `healthy`, o deploy declara
# `✅ publicado` — e cada pergunta volta `answer: ""`.
#
# As duas credenciais são o mesmo tipo de coisa: sem elas o serviço **parece**
# inteiro e não serve. O portão vive em `deploy/check-credentials.sh` (para se
# poder testar sozinho) e o `ci/check-credentials-selftest.py` prova-o.
if ! SECRETS_FILE="${SECRETS_FILE:-deploy/secrets/minimax.env}" \
     bash deploy/check-credentials.sh; then
  echo "   ⇒ sem a chave, NENHUMA resposta tem síntese: o veredicto sai"
  echo "     'stuck' com answer vazio, e o contentor continua 'healthy'."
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

# ------------------------------------------- 3b. a saúde do CONTENTOR
#
# ⚠️ **O `/health` responde 200 mesmo degradado** — é o desenho. Mas isso fazia
# o `curl` acima ser um portão **mais fraco** do que o do próprio contentor, e
# a divergência foi medida a 2026-11-09 no Hefesto: o deploy declarou
# `✅ publicado` enquanto `docker inspect .State.Health.Status` dizia
# `unhealthy` com **43** falhas seguidas. **Dois portões, dois veredictos para o
# mesmo objecto** — e o que ficava registado era o verde.
#
# ⇒ aqui exige-se o **mesmo veredicto que o contentor dá**: `starting` não é
#   saudável, e `unhealthy` também não.
# ⇒ ⚠️ o `unhealthy` só conta depois de **3 leituras seguidas** — uma oscilação
#   isolada não deve derrubar um deploy.
CONTAINER="$(docker compose -f "${COMPOSE}" ps -q api 2>/dev/null | head -1)"
if [ -z "${CONTAINER}" ]; then
  echo "⛔ o compose não subiu o serviço 'api' — não há contentor para medir"
  docker compose -f "${COMPOSE}" ps || true
  exit 1
fi
echo "→ a esperar a saúde do contentor ${CONTAINER:0:12} (até ${WAIT_SECONDS}s)"
STATUS=""
if ! STATUS="$(bash deploy/wait-healthy.sh "${CONTAINER}" "${WAIT_SECONDS}")"; then
  echo "⛔ o contentor diz '${STATUS}' — e o ${HEALTH_URL} tinha respondido 2xx"
  echo "   ⇒ o /health responde 200 mesmo degradado; quem sabe se serve é o contentor."
  echo "   o último veredicto do healthcheck do Docker:"
  docker inspect --format '{{json .State.Health.Log}}' "${CONTAINER}" 2>/dev/null \
    | tr ',' '\n' | grep -E 'Output|ExitCode' | tail -4 || true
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
echo "→ contentor saudável (${STATUS})"

printf '%s\n' "${TAG}" > .current-tag
echo "✅ publicado: ${TAG}"
curl -fsS "${HEALTH_URL}" || true
echo
