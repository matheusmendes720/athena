#!/usr/bin/env bash
# O portão do **canal** — mede se o bot do Telegram está mesmo a *ouvir*.
#
# ⚠️ **Porque isto é um ficheiro e não um `run:` na CI.** A mesma lição do
# `preflight.sh`: *"um portão que vive dentro do script que o usa não se pode
# testar sozinho"* ⇒ ⇒ o portão é versionado, e o `ci/bot-health-selftest.py`
# prova-o contra um `docker` **falso**, sem daemon, sem contentor, sem rede.
#
# ⚠️ **O que este portão fecha (medido 2026-11-09).** O `cd.yml` media **só**
# a `api` (`curl :27211/health`) ⇒ ⇒ declarava **verde** com o canal **mudo**:
# o `bot` não estava no `compose` do repo ⇒ ⇒ o `--remove-orphans` apagava o
# contentor ⇒ ⇒ e o veredicto não olhava para ele. Um portão que mede uma
# superfície julga as outras.
#
# ⚠️ **E o `bot-health.py` (o healthcheck do contentor) NÃO chega.** O próprio
# docstring dele diz: *"o que ele NAO prova: que o `getUpdates` esta a
# acontecer. Um segundo poller com o mesmo token daria `409 Conflict` e
# derrubaria o processo — esse modo de falha ve-se no **log**, nao aqui."*
# ⇒ ⇒ um portão que só lesse `healthy` repetiria o verde falso noutro sitio.
#
# ⇒ ⇒ **Este portão mede as DUAS coisas** que juntas provam que o canal vive:
#
#   A. o **contentor** está `healthy` — o `bot-health.py` (token + Bot API);
#   B. o **canal** não está a brigar — o log **não** tem `TelegramConflictError`,
#      e o bot chegou a *arrancar o polling* (`Run polling for bot @…`).
#
# ⚠️ **O marcador do conflito é o NOME DA CLASSE (`TelegramConflictError`), e
# não o "409".** Medido 2026-11-09 no `aiogram` 3.31 (na VPS): o polling
# escrevia `Failed to fetch updates - TelegramConflictError: Conflict:
# terminated by other getUpdates request` ⇒ ⇒ o **código 409 nunca chega ao
# log** ⇒ ⇒ um portão que procurasse "409 Conflict" **passaria verde com o
# canal a brigar** ⇒ ⇒ e o auto-teste deste portão **apanhou exactamente
# esse erro** (o caso "healthy mas com 409 no log" passava) ⇒ ⇒ **a lição:** *o
# sintoma de um docstring do repo pode ser a descrição da **API**, e não o que
# fica escrito no **log** — e um portão que copia a descrição caça o
# vazio.*
#
# ⚠️ **Porque o `Up` não chega:** o `Up` diz que o *processo* existe; o
# conflito é o modo de falha **medido** em que o canal fica mudo **sem
# diagnóstico** (dois pollers, o mesmo token). E o `TelegramConflictError` no
# log é **definitivo**: ninguém contesta um erro de polling do aiogram.
#
# Regras (as mesmas do `wait-healthy.sh`, porque é a mesma métrica):
#   * `healthy` ⇒ segue para a medição do canal;
#   * `unhealthy` ⇒ só conta depois de `UNHEALTHY_SEGUIDOS_MAX` leituras
#     **seguidas** (uma oscilação isolada não derruba um deploy);
#   * `starting`/`unknown` ⇒ continua a esperar até ao prazo, e sai 1 no fim;
#   * sem contentor ⇒ sai 1 **imediatamente** (o serviço nem existe).
#
# Uso:
#   bash deploy/bot-health.sh <compose-file> [contentor] [exigido]
#
# ⚠️ **O `exigido` é a diferença entre "o canal devia estar aqui" e "o canal
# NÃO está aqui".** Medido 2026-11-09, com a decisão do dono: o token do
# `@HefestoX540bot` passou a ter dono **no PC**, e o canal do `@athenas8bot`
# fica **na caixa**. ⇒ ⇒ os dois produtos precisam do **mesmo** portão, e com
# expectativas **opostas**:
#
#   * `exigido=1` (a Athena) ⇒ o canal **tem** de estar aqui ⇒ ⇒ se não
#     estiver, é **falha** (o veredicto é mudo por ausência, e ausência não é
#     verde);
#   * `exigido=0` (o Hefesto) ⇒ este produto **não** tem canal na caixa ⇒ ⇒
#     a ausência é o **estado esperado** e o portão diz isso com todas as
#     letras; ⇒ ⇒ mas se o serviço aparecer, é **falha**: o token tem um dono
#     só, e o canal mudou de sítio sem ninguém o ter decidido.
#
# ⇒ ⇒ **a ausência nunca é um verde mudo**: ou é a ausência **esperada** (e
# diz-se), ou é uma **falha** (e diz-se).
#
# ⚠️ **E o `exigido=0` tem TRÊS perguntas, não uma** — porque "o canal não
# está aqui" tem **três** maneiras de ser verdade, e cada uma merece o seu
# veredicto (medido 2026-11-09 na VPS):
#
#   1. **o compose DECLARA o serviço** ⇒ ⇒ o `up -d` vai arrancá-lo ⇒ ⇒ dois
#      donos do mesmo token ⇒ ⇒ `409` ⇒ ⇒ **falha**;
#   2. **o compose NÃO declara, mas há um contentor A CORRER** do mesmo
#      projecto e serviço (um **órfão** vivo, de um compose anterior) ⇒ ⇒ ele
#      está a pollar o token **agora** ⇒ ⇒ **falha**;
#   3. **o compose NÃO declara, e o que sobrou está PARADO** ⇒ ⇒ é **inerte**
#      ⇒ ⇒ o `--remove-orphans` apaga-o ⇒ ⇒ **passa**, mas **dito**.
#
# ⚠️ **Porque as perguntas 1 e 2 são diferentes** (e foi medido que são):
# `docker compose ps -q --all <servico>` devolve **vazio** para um órfão
# (o compose só lista os serviços que o ficheiro declara) ⇒ ⇒ e devolve
# **erro** ("no such service") quando o serviço não existe ⇒ ⇒ um portão que
# tratasse "não vem nada" como "o compose não declara" **confundiria um órfão
# vivo com o estado saudável** ⇒ ⇒ e o órfão vivo é justamente o modo de
# falha que dá `409` sem diagnóstico. ⇒ ⇒ aqui a pergunta 1 faz-se ao
# **ficheiro** (`docker compose config --services`) e a pergunta 2 aos
# **labels** do contentor.
set -uo pipefail

COMPOSE_FILE="${1:?uso: bot-health.sh <compose-file> [contentor] [exigido]}"
#: O contentor a medir. Por omissão, o `bot` do compose — que é onde ele
#: **tem** de estar (o `api` é outra superfície).
CONTAINER="${2:-bot}"
#: `1` = o canal é **obrigatório** aqui; `0` = este produto **não** tem canal
#: na caixa (o token é de outro dono) ⇒ ⇒ a ausência é o estado esperado.
EXIGIDO="${3:-1}"
#: ⚠️ Parametrizável para o auto-teste poder injectar um `docker` falso.
DOCKER="${DOCKER:-docker}"
#: O intervalo entre leituras. O auto-teste encolhe-o.
INTERVALO="${INTERVALO:-3}"
#: Quantas leituras `unhealthy` **seguidas** antes de desistir.
UNHEALTHY_SEGUIDOS_MAX="${UNHEALTHY_SEGUIDOS_MAX:-3}"
#: O prazo total da espera pela saúde.
WAIT="${WAIT:-90}"
#: O prazo da espera pelo **polling arrancado**. ⚠️ **O `healthy` NÃO prova o
#: polling** (medido 2026-11-09 na VPS, CD 42694594629): o contentor ficou
#: `healthy` ~2 s **antes** de o `Run polling for bot` aparecer no log ⇒ ⇒ o
#: log tem de ser lido **em espera**, não uma vez.
#: ⚠️ **45 s, e não 60**: a CI dá 150 s ao passo inteiro, e a espera pela saúde
#: (`WAIT`, 90 s) vem antes ⇒ ⇒ 90 + 60 seria já 150 s, sem margem.
POLLING_WAIT="${POLLING_WAIT:-45}"

#: O caminho **absoluto** do compose — é o valor do label
#: `com.docker.compose.project.config_files` ⇒ ⇒ a chave que permite achar um
#: contentor **órfão** (um que o compose actual já não declara).
COMPOSE_ABS="$(cd "$(dirname "${COMPOSE_FILE}")" 2>/dev/null && pwd)/$(basename "${COMPOSE_FILE}")"

# --------------------------------------------------------------- 0 · o ficheiro
# ⚠️ **A pergunta 1 faz-se ao FICHEIRO, não ao contentor.** O que decide se o
# `up -d` vai arrancar um segundo dono do token é o que o **compose declara**.
# `docker compose config --services` responde exactamente a isso, e não depende
# de nenhum contentor existir.
#
# ⚠️ **E se a leitura falhar, o portão falha.** Um portão que não consegue
# ler o compose **não sabe** se o canal está lá ou não ⇒ ⇒ e a regra do repo é
# que um portão que não sabe **falha fechado**: um verde falso é o pior modo
# de falha.
SERVICOS="$("${DOCKER}" compose -f "${COMPOSE_FILE}" config --services 2>/dev/null)" || SERVICOS=""
if [ -z "${SERVICOS}" ]; then
  echo "⛔ não consegui ler os serviços do compose (docker compose config --services)"
  echo "   ⇒ sem esta leitura não se prova nada sobre o canal ⇒ ⇒ falha fechada."
  "${DOCKER}" compose -f "${COMPOSE_FILE}" config 2>&1 | tail -3 | sed 's/^/   /' || true
  exit 1
fi
if printf '%s\n' "${SERVICOS}" | grep -qx "${CONTAINER}"; then
  DECLARA=1
else
  DECLARA=0
fi

#: O nome do projecto, para achar contentores pela segunda chave. Vem do
#: próprio compose (`config --environment` ⇒ `COMPOSE_PROJECT_NAME=`), que é
#: o mesmo valor do `name:` no topo do ficheiro (medido: `hefesto`, `athena`).
PROJ="$("${DOCKER}" compose -f "${COMPOSE_FILE}" config --environment 2>/dev/null \
  | sed -n 's/^COMPOSE_PROJECT_NAME=//p' | head -1)"

#: Os contentores deste serviço neste projecto — **incluindo os órfãos**.
#: ⚠️ Duas chaves: o ficheiro de compose (medido) e o projecto (para o caso
#: de o compose ser montado a partir de vários ficheiros, em que o label
#: `config_files` leva uma lista separada por vírgulas).
conteineres_do_servico() {
  "${DOCKER}" ps -a \
    --filter "label=com.docker.compose.project.config_files=${COMPOSE_ABS}" \
    --filter "label=com.docker.compose.service=${CONTAINER}" \
    --format '{{.Names}}|{{.State}}' 2>/dev/null || true
  if [ -n "${PROJ}" ]; then
    "${DOCKER}" ps -a \
      --filter "label=com.docker.compose.project=${PROJ}" \
      --filter "label=com.docker.compose.service=${CONTAINER}" \
      --format '{{.Names}}|{{.State}}' 2>/dev/null || true
  fi
}

# ================================================ o modo `exigido=0` — a AUSÊNCIA
# ⚠️ **Este bloco corre ANTES do `up -d`** (ver o `deploy.sh`): o defeito que
# mede — o canal declarado — só se materializa **depois** do `up -d`. Um
# portão que corre depois já não impede o segundo dono; só o regista.
if [ "${EXIGIDO}" = "0" ]; then
  if [ "${DECLARA}" = "1" ]; then
    echo "⛔ o compose DECLARA o serviço '${CONTAINER}' — e este produto NÃO tem canal na caixa"
    echo "   ⇒ o token do Telegram tem UM dono só. O canal mudou de sítio sem"
    echo "     ninguém o ter decidido — e dois donos do mesmo token dão-se 409."
    echo '   ⇒ (o `up -d` arrancaria o bot ⇒ ⇒ o canal ficaria mudo.)'
    exit 1
  fi

  VIVOS=""
  PARADOS=""
  while IFS='|' read -r nome estado; do
    [ -n "${nome}" ] || continue
    if [ "${estado}" = "running" ]; then
      VIVOS="${VIVOS}${nome}"$'\n'
    else
      PARADOS="${PARADOS}${nome} (${estado})"$'\n'
    fi
  done <<< "$(conteineres_do_servico | sort -u)"

  if [ -n "${VIVOS}" ]; then
    echo "⛔ há um contentor do serviço '${CONTAINER}' A CORRER neste projecto:"
    printf '%s' "${VIVOS}" | sed 's/^/   · /'
    echo "   ⇒ ele está a pollar o token com o dono de fora ⇒ ⇒ 409, e o canal"
    echo "     fica mudo **sem diagnóstico** — o contentor parece saudável."
    exit 1
  fi
  if [ -n "${PARADOS}" ]; then
    echo "ⓘ sobrou um contentor PARADO do serviço '${CONTAINER}' (inerte — não polla):"
    printf '%s' "${PARADOS}" | sed 's/^/   · /'
    echo '   ⇒ o `--remove-orphans` apaga-o no próximo `up -d`.'
  fi

  echo "ⓘ este produto NÃO declara canal na caixa (exigido=0) — o token tem dono noutro sítio"
  echo "   ⇒ não há nada a medir aqui, e isso é o estado esperado — não é um verde mudo."
  exit 0
fi

# ================================================= o modo `exigido=1` — a MEDIÇÃO
if [ "${DECLARA}" != "1" ]; then
  echo "⛔ o compose não declara o serviço '${CONTAINER}' — não há canal para medir"
  echo "   ⇒ o veredicto é 'mudo' por ausência, e ausência não é verde."
  echo "   ⇒ os serviços declarados são:"
  printf '%s\n' "${SERVICOS}" | sed 's/^/     · /'
  exit 1
fi

# --------------------------------------------------------------- A · o contentor
# ⚠️ `--all`: sem ele, `ps -q` só devolve os contentores **a correr** ⇒ ⇒ um
# contentor parado seria indistinguível de um serviço inexistente ⇒ ⇒ e o
# portão diria a causa **errada** (a regra do repo: um portão que não nomeia o
# defeito ocupa o tempo de quem lê e aponta para o sítio errado).
CID="$("${DOCKER}" compose -f "${COMPOSE_FILE}" ps -q --all "${CONTAINER}" 2>/dev/null | head -1)"
if [ -z "${CID}" ]; then
  echo "⛔ o compose declara o serviço '${CONTAINER}' mas não há contentor — o \`up -d\` não o arrancou"
  "${DOCKER}" compose -f "${COMPOSE_FILE}" ps 2>/dev/null || true
  exit 1
fi
echo "→ contentor do canal: ${CID:0:12} (serviço '${CONTAINER}')"

CORRENDO="$("${DOCKER}" inspect -f '{{.State.Running}}' "${CID}" 2>/dev/null || echo unknown)"
if [ "${CORRENDO}" != "true" ]; then
  echo "⛔ o contentor do canal não está a correr"
  "${DOCKER}" inspect -f '   estado={{.State.Status}} exit={{.State.ExitCode}}' "${CID}" 2>/dev/null || true
  exit 1
fi

LIMITE=$(( $(date +%s) + WAIT ))
STATUS="unknown"
SEGUIDOS=0

while [ "$(date +%s)" -lt "${LIMITE}" ]; do
  STATUS="$("${DOCKER}" inspect -f '{{.State.Health.Status}}' "${CID}" 2>/dev/null || echo unknown)"
  if [ "${STATUS}" = "healthy" ]; then
    break
  fi
  if [ "${STATUS}" = "unhealthy" ]; then
    SEGUIDOS=$((SEGUIDOS + 1))
    if [ "${SEGUIDOS}" -ge "${UNHEALTHY_SEGUIDOS_MAX}" ]; then
      echo "⛔ o contentor do canal diz 'unhealthy' (${SEGUIDOS} leituras seguidas)"
      echo "   o último veredicto do healthcheck do Docker:"
      "${DOCKER}" inspect --format '{{json .State.Health.Log}}' "${CID}" 2>/dev/null \
        | tr ',' '\n' | grep -E 'Output|ExitCode' | tail -4 || true
      exit 1
    fi
  else
    SEGUIDOS=0
  fi
  echo "  · ${STATUS} (${SEGUIDOS}/${UNHEALTHY_SEGUIDOS_MAX} unhealthy seguidos)" >&2
  sleep "${INTERVALO}"
done

if [ "${STATUS}" != "healthy" ]; then
  echo "⛔ o contentor do canal nunca chegou a 'healthy' (ficou em '${STATUS}')"
  exit 1
fi
echo "→ contentor saudável (${STATUS})"

# --------------------------------------------------------------- B · o canal
# O log **desde o arranque** do contentor: um conflito antigo (já resolvido)
# não pode reprovar um deploy novo, e um de agora tem de reprovar.
STARTED="$("${DOCKER}" inspect -f '{{.State.StartedAt}}' "${CID}" 2>/dev/null || echo "")"

# ⚠️ **O marcador é o NOME DA CLASSE, e não o "409".** Medido 2026-11-09 no
# `aiogram` 3.31 (na VPS): o polling apanha o `TelegramConflictError` e
# escrevia
#   ERROR aiogram.dispatcher: Failed to fetch updates - TelegramConflictError: Conflict: terminated by other getUpdates request
# ⇒ ⇒ o **código HTTP 409 nunca chega ao log** — a excepção leva só a
# `description` da API. ⇒ ⇒ procurar "409 Conflict" no log **nunca** encontraria
# o conflito ⇒ ⇒ e o portão passaria verde com o canal a brigar.
# ⇒ ⇒ o repo (o `supervisao.py`) descreve o sintoma como "409 Conflict: …" — e
# essa descrição é da **API**, não do **log**. É a diferença entre o que o
# Telegram diz e o que fica escrito.
#
# ⚠️ **O `healthy` NÃO prova o polling — e o log tem de ser lido EM ESPERA.**
# Medido 2026-11-09 (CD 42694594629, a Athena): o contentor ficou `healthy` às
# 20:38:34,5 e o `Run polling for bot` só apareceu no log às 20:38:36,87 — **2,2 s
# depois** ⇒ ⇒ ⇒ um portão que lê o log **uma vez**, assim que o contentor fica
# healthy, reprova um deploy **saudável** ⇒ ⇒ e a mensagem que a CI imprimiu foi
# a do **sintoma** ("o canal não chegou a arrancar o polling"), não a da
# **causa** (a corrida) ⇒ ⇒ a leitura passa a ser em espera, com prazo.
#
# ⚠️ **E o conflito é re-verificado a cada leitura**: um `TelegramConflictError`
# que chegue *depois* do polling também reprova (é o modo de falha que deixa o
# canal mudo sem diagnóstico).
LIMITE_POLLING=$(( $(date +%s) + POLLING_WAIT ))
#: O intervalo mínimo entre leituras — o auto-teste encolhe o `INTERVALO` para
#: 0, e um `sleep 0` seria uma roda-spin sem paragem.
DORMIR="${INTERVALO}"
if [ "${DORMIR}" -lt 1 ] 2>/dev/null; then DORMIR=1; fi
CONFLITOS=0
POLLING=0

while :; do
  LOGS="$("${DOCKER}" logs --since "${STARTED}" "${CID}" 2>&1 || true)"
  CONFLITOS="$(printf '%s' "${LOGS}" | grep -c 'TelegramConflictError' || true)"
  if [ "${CONFLITOS}" -ne 0 ]; then
    echo "⛔ o canal está a brigar: ${CONFLITOS} conflito(s) de polling no log desde o arranque"
    echo "   ⇒ dois pollers no mesmo token: o canal fica mudo sem diagnóstico."
    printf '%s' "${LOGS}" | grep 'TelegramConflictError' | tail -3 || true
    exit 1
  fi
  if printf '%s' "${LOGS}" | grep -q 'Run polling for bot'; then
    POLLING=1
    break
  fi
  if [ "$(date +%s)" -ge "${LIMITE_POLLING}" ]; then
    break
  fi
  echo "  · à espera do polling arrancar (prazo ${POLLING_WAIT}s)" >&2
  sleep "${DORMIR}"
done

if [ "${POLLING}" -ne 1 ]; then
  echo "⛔ o canal não chegou a arrancar o polling (sem 'Run polling for bot' no log)"
  echo "   ⇒ o contentor está de pé mas não está a ouvir o Telegram."
  echo "   ⇒ (esperou ${POLLING_WAIT}s pelo marcador: o 'healthy' não prova o polling)"
  printf '%s' "${LOGS}" | tail -5 || true
  exit 1
fi

echo "✅ canal saudável: sem conflito de polling e com o polling arrancado"
