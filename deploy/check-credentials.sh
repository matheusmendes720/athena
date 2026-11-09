#!/usr/bin/env bash
# O portão da **credencial do provider** — o ficheiro sem o qual a Athena
# responde trechos e nunca uma síntese.
#
# ⚠️ **Porque isto existe como ficheiro próprio.** A mesma lição do
# `preflight.sh` e do `wait-healthy.sh`, outra vez: um portão dentro do script
# que o usa não se pode testar sozinho. Aqui o caminho do segredo é
# **parametrizável** (`SECRETS_FILE=`), e o `ci/check-credentials-selftest.py`
# prova-o contra ficheiros escritos à mão — sem segredo nenhum, sem rede.
#
# ⚠️ **O que ele fecha, medido a 2026-11-09 na caixa.** O `deploy.sh` exigia o
# **token do serviço** (`deploy/secrets/athena_service_token`) e **não** exigia
# a credencial do provider (`deploy/secrets/minimax.env`). As duas são runtime,
# e a segunda é a que decide se o produto responde:
#
#   * sem o token    ⇒ as rotas autenticadas devolvem 401 (o repo já sabia);
#   * sem a chave    ⇒ `answer.py` apanha o `LLMError`, deixa `text=""`, e o
#                      `pipeline._grounding` carimba `verdict: "stuck"`.
#
# O contentor fica **healthy** (o `/health` só mede o índice), o `/health`
# devolve **200**, o deploy declara `✅ publicado` — e **todas** as perguntas
# voltam com `answer: ""`. Medido: 12 dos 18 turnos do journal, todos com
# `degraded: ["llm"]`, todos em 20-2890 ms (recusa, não timeout).
#
# ⇒ a chave tem de ser um portão, ao lado do token e antes do `compose up`.
#
# Uso (no host, a partir de `/srv/athena`):
#   bash deploy/check-credentials.sh
#   SECRETS_FILE=/outro/sitio/minimax.env bash deploy/check-credentials.sh
#
# ⚠️ **Nunca imprime o valor.** Só nomes de chave e comprimentos — o mesmo
# contrato dos logs do `llm.py` ("chamou o modelo e voltou em N ms", nunca o
# texto da chave).
set -uo pipefail

SECRETS_FILE="${SECRETS_FILE:-deploy/secrets/minimax.env}"
#: As chaves que o `athena.llm` aceita, na ordem em que ele as procura
#: (`athena/llm.py`, `KEY_NAMES`). Duplicadas aqui de propósito: o shell não
#: importa Python, e o auto-teste é que garante que as duas listas concordam.
KEY_NAMES="${KEY_NAMES:-ANTHROPIC_AUTH_TOKEN ANTHROPIC_API_KEY MINIMAX_API_KEY}"
#: O mesmo limiar do `_plausible()` do `llm.py`. Um valor curto é lixo: o
#: ambiente do portátil já teve `VAR=  # nota` ⇒ a variável ficava com "ascii".
MIN_LEN="${MIN_LEN:-20}"

# ---------------------------------------------------------------- DEFEITO A
if [ ! -e "${SECRETS_FILE}" ]; then
  echo "⛔ DEFEITO A — não existe ${SECRETS_FILE}"
  echo "   (sem ela o contentor sobe, o /health devolve 200, o contentor fica"
  echo "    'healthy' — e todas as respostas saem vazias: verdict 'stuck')"
  echo "   → ./secrets export | grep -E '^(MINIMAX_API_KEY|ANTHROPIC_BASE_URL)=' \\"
  echo "     > deploy/secrets/minimax.env && chmod 600 deploy/secrets/minimax.env"
  exit 1
fi

# ---------------------------------------------------------------- DEFEITO B
if [ ! -s "${SECRETS_FILE}" ]; then
  echo "⛔ DEFEITO B — ${SECRETS_FILE} existe e está VAZIO"
  echo "   (um ficheiro de 0 bytes satisfaz o '-e' e não satisfaz o produto)"
  exit 1
fi

# ---------------------------------------------------------------- DEFEITO C
# A mesma gramática do `llm._read_secrets()`: `export ` opcional, `#` é
# comentário, e o valor pode vir entre aspas.
ENCONTRADA=""
while IFS= read -r linha || [ -n "${linha}" ]; do
  case "${linha}" in
    export\ *) linha="${linha#export }" ;;
  esac
  case "${linha}" in
    ''|'#'*) continue ;;
  esac
  case "${linha}" in
    *=*) : ;;
    *) continue ;;
  esac
  nome="${linha%%=*}"
  valor="${linha#*=}"
  # o comentário de fim de linha só conta depois de um espaço (uma chave pode
  # ter '#' dentro) — a mesma regra do `_clean()`
  case "${valor}" in
    *' #'*) valor="${valor%% #*}" ;;
  esac
  valor="${valor%\"}"; valor="${valor#\"}"
  valor="${valor%\'}"; valor="${valor#\'}"
  # o comprimento sai do valor **sem aspas nem espaços**, como o `_plausible()`
  valor="${valor//[[:space:]]/}"
  for aceite in ${KEY_NAMES}; do
    if [ "${nome}" = "${aceite}" ] && [ "${#valor}" -ge "${MIN_LEN}" ]; then
      ENCONTRADA="${nome}"
    fi
  done
done < "${SECRETS_FILE}"

if [ -z "${ENCONTRADA}" ]; then
  echo "⛔ DEFEITO C — ${SECRETS_FILE} não define nenhuma chave utilizável"
  echo "   (procurado: ${KEY_NAMES} — com valor de pelo menos ${MIN_LEN} caracteres)"
  # ⚠️ os NOMES que o ficheiro tem, nunca os valores: é o que se precisa para
  # saber se o defeito é o nome ou o valor.
  presentes=""
  while IFS= read -r linha || [ -n "${linha}" ]; do
    case "${linha}" in
      export\ *) linha="${linha#export }" ;;
    esac
    case "${linha}" in
      ''|'#'*) continue ;;
      *=*) presentes="${presentes} ${linha%%=*}" ;;
    esac
  done < "${SECRETS_FILE}"
  echo "   o ficheiro define:${presentes:- (nenhuma chave)}"
  exit 1
fi

echo "✓ credencial do provider presente (${ENCONTRADA} em ${SECRETS_FILE})"
