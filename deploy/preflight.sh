#!/usr/bin/env bash
# O preflight do deploy — **o portão que diz o que está errado, antes de
# gastar minutos à espera**.
#
# ⚠️ **Porque isto é um ficheiro e não um `run:` na CI.** A lição já está
# escrita no `deploy.sh`: *"um comando inline escrito na CI não se revê, não
# se testa localmente e não tem rollback"*. O mesmo vale para o preflight:
# se vive na CI, ninguém o consegue testar ⇒ vive aqui, é versionado, e o
# `ci/preflight-selftest.py` prova-o contra os **dois** casos.
#
# O que mede — e são **dois defeitos independentes**:
#   A. a chave de autenticar existe (`DEPLOY_SSH_KEY`)? Sem ela o `ssh`
#      falha com "Permission denied", que é o sintoma de outro defeito;
#   B. o host aceita TCP? Sem isso o `ssh` falha com "Connection timed out",
#      que também é o sintoma de outro defeito.
#
# ⚠️ **Medido em 2026-11-08** (run `42505219726`, hefesto): os **dois**
# faltavam e o log dizia só `Connection timed out` ⇒ 4 minutos para descobrir
# uma chave que nunca existiu. Este portão diz os dois, e diz em ~16 s
# (medido: `ci/preflight-selftest.py`, caso 1).
#
# Uso (na CI): bash deploy/preflight.sh
set -uo pipefail

HOST="${DEPLOY_HOST:-167.233.192.242}"
PORT="${DEPLOY_PORT:-22}"
USER_NAME="${DEPLOY_USER:-root}"
#: Onde se escreve a chave. ⚠️ Parametrizado para que o auto-teste possa
#: correr **fora** do `~/.ssh` de quem o executa — um teste que escreve na
#: casa do utilizador é um teste que não se pode repetir.
SSH_DIR="${SSH_DIR:-${HOME}/.ssh}"
KEY_FILE="${SSH_DIR}/deploy_key"
#: O `connect` tem de caber num prazo: o portão existe para poupar tempo.
TCP_TIMEOUT="${TCP_TIMEOUT:-15}"

FALHAS=0

# ---------------------------------------------------------------- DEFECTO A
if [ -z "${DEPLOY_SSH_KEY:-}" ]; then
  echo "⛔ DEFEITO A — o secret DEPLOY_SSH_KEY não está definido neste repo"
  echo "   (sem ele não há autenticação; 'Permission denied' seria o sintoma)"
  FALHAS=$((FALHAS+1))
fi

# ---------------------------------------------------------------- DEFECTO B
if ! timeout "${TCP_TIMEOUT}" bash -c "cat < /dev/null > /dev/tcp/${HOST}/${PORT}" 2>/dev/null; then
  echo "⛔ DEFEITO B — ${HOST}:${PORT} não aceita TCP (host fora do ar ou filtrado)"
  FALHAS=$((FALHAS+1))
fi

# ---------------------------------------------------------------- DEFECTO C
# ⚠️ **Medido em 2026-11-08 23:4x** (run `42552307788`): o secret **existia**, o
# host **respondia**, e o `ssh` respondeu
#   `Load key ".../deploy_key": error in libcrypto`
# ⇒ o valor chegou ao secret com **BOM duplo** (`\xEF\xBB\xBF\xEF\xBB\xBF`),
# porque o PowerShell 5.1 escreve UTF-8 com BOM no stdin de um processo
# nativo (medido: `Get-Content -Raw | gh secret set` ⇒ 419 bytes para uma
# chave de 411, dois BOM; com `-RedirectStandardInput <ficheiro>` ⇒ 411
# bytes, zero BOM).
#
# O portão da altura media *"a variável não está vazia"* ⇒ **passou**, e o
# defeito apareceu no `ssh`, um passo depois, com a mensagem de outro sítio —
# a mesma família do DEFEITO A.
#
# ⇒ **uma chave que existe não é uma chave que autentica.** O `ssh-keygen -y`
# lê a chave e imprime a pública: se não a souber ler, o portão falha **aqui**.
if [ -n "${DEPLOY_SSH_KEY:-}" ]; then
  install -m 700 -d "${SSH_DIR}"
  printf '%s\n' "${DEPLOY_SSH_KEY}" > "${KEY_FILE}"
  chmod 600 "${KEY_FILE}"
  if ! ssh-keygen -y -f "${KEY_FILE}" >/dev/null 2>&1; then
    echo "⛔ DEFEITO C — o DEPLOY_SSH_KEY não é uma chave que o ssh saiba ler"
    echo "   (medido 2026-11-08: chegou com BOM duplo e o ssh disse"
    echo "    'Load key ...: error in libcrypto')"
    echo "   → repor o secret SEM BOM. No PowerShell 5.1 o pipe de uma string"
    echo "     acrescenta um: usa Start-Process -RedirectStandardInput <ficheiro>"
    FALHAS=$((FALHAS+1))
  fi
fi

if [ "${FALHAS}" -ne 0 ]; then
  echo "⛔ ${FALHAS} defeito(s) de preflight — o deploy não chega ao host."
  echo "   Publicar a chave e/ou repor o host são actos externos ao repo;"
  echo "   o repo não pode fingir que o deploy passou."
  exit 1
fi

echo "✓ preflight ok: chave preparada e ${USER_NAME}@${HOST}:${PORT} responde"
