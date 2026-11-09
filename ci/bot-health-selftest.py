#!/usr/bin/env python3
"""O auto-teste do `bot-health.sh` — o portão que mede o **canal**, não a api.

⚠️ **Porque este teste existe.** O `cd.yml` media **só** a `api`
(`curl :27211/health`) ⇒ ⇒ declarava **verde** com o canal **mudo**: o `bot`
não estava no `compose` do repo ⇒ ⇒ o `--remove-orphans` apagava o contentor
⇒ ⇒ e o veredicto não olhava para ele. Um portão que mede uma superfície julga
as outras.

⚠️ **E porque `bot-health.py` não chega.** O próprio docstring do healthcheck
do contentor diz que ele **não** prova que o `getUpdates` acontece: *"um
segundo poller com o mesmo token daria `409 Conflict` e derrubaria o processo —
esse modo de falha ve-se no **log**, nao aqui."* ⇒ ⇒ o portão tem de ler o
**log** — e o auto-teste tem de provar que o faz.

O `docker` é **falso**: um stub que devolve uma sequência de estados escrita à
mão. Sem daemon, sem contentor, sem rede — e por isso pode correr na CI.

⚠️ **E o stub reproduz o comportamento real do compose**, que foi medido na
VPS a 2026-11-09 (e que é a razão de o portão perguntar ao *ficheiro*):
  * `compose config --services` ⇒ a lista dos serviços declarados;
  * `compose ps -q --all <servico>` ⇒ o contentor, **mas só se o serviço
    estiver declarado** — senão responde `no such service` (e **erro**, não
    vazio). ⇒ ⇒ um órfão (um contentor de um compose anterior) **não** aparece
    no `ps` ⇒ ⇒ a pergunta "o canal está lá?" tem de ser feita ao *ficheiro*.

Os casos, todos medidos:
  1. `healthy` + log com polling e **sem** `409` ⇒ sai 0;
  2. `starting` três vezes e depois `healthy` ⇒ sai 0 (o `starting` não é falha);
  3. `unhealthy` três vezes **seguidas** ⇒ sai 1, e **depressa**;
  4. `unhealthy` intercalado com `starting` ⇒ **não** desiste (não são seguidos);
  5. `healthy` mas o log tem **`409 Conflict`** ⇒ sai 1  ⭐ *o caso que o
     `bot-health.py` **não** apanha*;
  6. `healthy` mas o log **não** tem `Run polling for bot` ⇒ sai 1;
  7. **sem contentor** (o compose não tem o serviço `bot`) ⇒ sai 1 **imediatamente**.

O caso 7 é o que o `cd.yml` mediu como "verde": o serviço não existia, e
portanto o canal não existia — e nada na CI dizia nada.

⚠️ **E os casos do `exigido=0`** (o token do `@HefestoX540bot` tem dono **no
PC** desde 2026-11-09 ⇒ ⇒ a caixa **não** o polla). Aqui a ausência é o estado
**esperado** — mas cada "maneira de o canal aparecer" tem o seu veredicto:
  8. o compose **não** declara o canal e não há órfão ⇒ sai 0 (**dito**);
  9. o compose **declara** o canal ⇒ sai 1 (dois donos do mesmo token);
 10. o compose não declara, mas há um **órfão a CORRER** ⇒ sai 1 (ele polla
     agora — é o `409` sem diagnóstico);
 11. o compose não declara, mas o órfão está **PARADO** ⇒ sai 0 (inerte);
 12. o compose **não se consegue ler** ⇒ sai 1 (falha **fechada**).

Uso: python ci/bot-health-selftest.py
"""

from __future__ import annotations

import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any, cast

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "deploy" / "bot-health.sh"

#: O prazo dos casos que devem desistir, em segundos. Curto de propósito: o
#: teste mede o veredicto, não a paciência.
PRAZO_CURTO = 6


def _bash() -> str:
    bash = os.environ.get("BASH") or shutil.which("bash")
    if bash is None:
        print("⛔ não há `bash` neste sistema — o auto-teste não pode correr")
        raise SystemExit(1)
    probe = subprocess.run(
        [bash, "-c", "echo __ok__"], capture_output=True, text=True, timeout=30
    )
    if probe.returncode != 0 or "__ok__" not in probe.stdout:
        print(f"⛔ o `bash` encontrado ({bash}) não é utilizável aqui")
        raise SystemExit(1)
    return bash


#: O `docker` falso. ⚠️ **Reproduz o comportamento real do compose** (medido na
#: VPS) — em especial: `ps -q --all <servico>` **falha** quando o serviço não
#: está declarado, e **não** devolve os órfãos.
_STUB = (
    "#!/usr/bin/env bash\n"
    'ARQ="$(dirname "$0")"\n'
    'if [ "$1" = "compose" ]; then\n'
    "  case \"$*\" in\n"
    # `compose ... config --services` ⇒ os serviços declarados no ficheiro
    '    *config*--services*)\n'
    '      if [ -f "$ARQ/ilegivel" ]; then echo "erro: variavel em falta" >&2; exit 1; fi\n'
    '      cat "$ARQ/servicos"; exit 0;;\n'
    # `compose ... config --environment` ⇒ o nome do projecto
    '    *config*--environment*) cat "$ARQ/project"; exit 0;;\n'
    "  esac\n"
    # `compose ... ps -q --all <servico>` ⇒ o cid — mas SÓ se o serviço
    # estiver declarado (o real responde "no such service", e ERRO).
    '  SERVICO="${@: -1}"\n'
    '  if ! grep -qx -- "$SERVICO" "$ARQ/servicos" 2>/dev/null; then\n'
    '    echo "no such service: $SERVICO" >&2; exit 1\n'
    "  fi\n"
    '  cat "$ARQ/cid"; exit 0\n'
    "fi\n"
    # `ps -a --filter ... --format ...` ⇒ os contentores do serviço (e órfãos)
    'if [ "$1" = "ps" ]; then cat "$ARQ/orfaos"; exit 0; fi\n'
    # `inspect -f <fmt> <id>` ⇒ a próxima linha da sequência de saúde
    'if [ "$1" = "inspect" ]; then\n'
    '  case "$*" in\n'
    '    *StartedAt*) echo "2026-11-09T00:00:00Z"; exit 0;;\n'
    '    *Running*) cat "$ARQ/running"; exit 0;;\n'
    '    *State.Status*) echo "exited"; exit 0;;\n'
    "  esac\n"
    '  PRIMEIRA=$(head -n 1 "$ARQ/estado")\n'
    '  RESTO="$(tail -n +2 "$ARQ/estado")"\n'
    '  if [ -n "$RESTO" ]; then printf \'%s\\n\' "$RESTO" > "$ARQ/estado"; '
    'else printf \'%s\\n\' "$PRIMEIRA" > "$ARQ/estado"; fi\n'
    '  printf \'%s\\n\' "$PRIMEIRA"\n'
    "  exit 0\n"
    "fi\n"
    # `logs --since <ts> <id>` ⇒ o log escrito à mão
    # ⚠️ **`log_tardio`**: o ficheiro `N|linha` faz o log só aparecer na Nª
    # leitura ⇒ ⇒ reproduz a **corrida** que o CD mediu (o contentor fica
    # `healthy` e o `Run polling for bot` só aparece segundos depois).
    'if [ "$1" = "logs" ]; then\n'
    '  if [ -f "$ARQ/log_tardio" ]; then\n'
    '    N=$(cat "$ARQ/log_contador" 2>/dev/null || echo 0)\n'
    '    N=$((N+1))\n'
    '    printf \'%s\' "$N" > "$ARQ/log_contador"\n'
    '    ALVO=$(cut -d\'|\' -f1 "$ARQ/log_tardio")\n'
    '    if [ "$N" -ge "$ALVO" ]; then\n'
    '      cut -d\'|\' -f2- "$ARQ/log_tardio" >> "$ARQ/log"\n'
    '      rm -f "$ARQ/log_tardio"\n'
    '    fi\n'
    '  fi\n'
    '  cat "$ARQ/log"; exit 0; fi\n'
    "exit 0\n"
)


def _fake_docker(
    tmp: pathlib.Path,
    sequencia: list[str],
    log: str,
    cid: str = "",
    a_correr: bool = True,
    servicos: str = "api\n",
    orfaos: str = "",
    ilegivel: bool = False,
    log_tardio: str = "",
) -> pathlib.Path:
    """Um `docker` falso: a sequência de saúde, o log e o contentor.

    ⚠️ **O `cid` é parametrizado porque o caso 7 é «não há contentor»** — e é
    exactamente esse o caso que o `cd.yml` mediu como verde.

    ⚠️ **`servicos` e `orfaos` são a parte nova**: o portão pergunta ao
    *ficheiro* o que o compose declara, e aos *labels* se sobrou algum
    contentor. Um stub que não os distinguisse passaria o caso do órfão vivo
    (o modo de falha que dá `409` sem diagnóstico).
    """
    (tmp / "estado").write_text("\n".join(sequencia) + "\n", encoding="utf-8")
    (tmp / "log").write_text(log, encoding="utf-8")
    (tmp / "cid").write_text(cid, encoding="utf-8")
    (tmp / "running").write_text("true" if a_correr else "false", encoding="utf-8")
    (tmp / "servicos").write_text(servicos, encoding="utf-8")
    (tmp / "orfaos").write_text(orfaos, encoding="utf-8")
    (tmp / "project").write_text("COMPOSE_PROJECT_NAME=produto-de-teste\n", encoding="utf-8")
    if ilegivel:
        (tmp / "ilegivel").write_text("sim\n", encoding="utf-8")
    if log_tardio:
        #: `N|linha` ⇒ o log só ganha a linha na Nª leitura (a corrida)
        (tmp / "log_tardio").write_text(log_tardio, encoding="utf-8")
    stub = tmp / "docker"
    stub.write_text(_STUB, encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return stub


def _run(bash: str, stub: pathlib.Path, prazo: int, exigido: str = "1") -> tuple[int, str, str, float]:
    """Corre o portão e devolve `(rc, stdout, stderr, segundos)`.

    ⚠️ **Os dois fluxos separados, e não concatenados** — a mesma razão do
    auto-teste do `wait-healthy.sh`: o stdout é o **veredicto** e o stderr é o
    **progresso**. Um teste que passa pelo motivo errado é pior do que nenhum.
    """
    env = dict(os.environ)
    env.update(
        {
            "DOCKER": str(stub),
            "INTERVALO": "0",  # sem espera: mede-se o veredicto
            "UNHEALTHY_SEGUIDOS_MAX": "3",
            "WAIT": str(prazo),
            #: O prazo da espera pelo polling — curto, para o teste medir o
            #: veredicto e não a paciência.
            "POLLING_WAIT": "5",
        }
    )
    inicio = time.time()
    proc = subprocess.run(
        [bash, str(GATE), "compose.yml", "bot", exigido],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip(), time.time() - inicio


#: O log real de um bot **saudável** (medido na VPS, 2026-11-09).
LOG_BOM = (
    "2026-11-09 08:46:28,171 INFO telegram_channel: canal no ar: api=https://api.telegram.org owner(s)=1\n"
    "2026-11-09 08:46:28,884 INFO aiogram.dispatcher: Run polling for bot @HefestoX540bot id=9056900253 - 'Hefesto'\n"
)
#: ⚠️ **O log real de um CONFLITO** — medido na VPS, no `aiogram` 3.31, às
#: 05:31:07 (havia dois pollers do mesmo token). ⚠️ **O "409" NÃO aparece**:
#: o `aiogram` escreve a **classe** da excepção e a `description` da API ⇒ ⇒
#: o código HTTP nunca chega ao log ⇒ ⇒ um portão que procurasse "409
#: Conflict" passaria verde com o canal a brigar. (Este caso foi o que
#: apanhou o erro no portão.)
#:
#: ⚠️ **O polling ARRANCA antes do conflito** — e é isso que torna o caso
#: honesto: o log tem `Run polling for bot` ⇒ ⇒ a **única** condição que pode
#: reprovar é o conflito ⇒ ⇒ um portão que procurasse "409 Conflict" passaria
#: **inteiro** (rc=0) ⇒ ⇒ e o teste apanha a mutação.
LOG_COM_CONFLITO = (
    "2026-11-09 05:30:58,171 INFO telegram_channel: canal no ar: api=https://api.telegram.org owner(s)=1\n"
    "2026-11-09 05:30:58,884 INFO aiogram.dispatcher: Run polling for bot @HefestoX540bot id=9056900253 - 'Hefesto'\n"
    "2026-11-09 05:31:07,201 ERROR aiogram.dispatcher: Failed to fetch updates - TelegramConflictError: Conflict: terminated by other getUpdates request\n"
    "2026-11-09 05:31:08,646 WARNING aiogram.dispatcher: Sleep for 3.817210 seconds and try again... (tryings = 5, bot id = 8843973520)\n"
)
#: ⚠️ **Uma falha de REDE, que NÃO é conflito** — medido 2026-11-09 na VPS
#: ("send_chat_action falhou: … Connection reset by peer"). ⇒ ⇒ o portão tem de
#: a **aceitar** (o canal não está a brigar com outro poller) ⇒ ⇒ é o caso que
#: prova que o marcador é específico, e não "qualquer erro no log".
LOG_COM_REDE = (
    "2026-11-09 08:46:28,171 INFO telegram_channel: canal no ar: api=https://api.telegram.org owner(s)=1\n"
    "2026-11-09 08:46:28,884 INFO aiogram.dispatcher: Run polling for bot @HefestoX540bot id=9056900253 - 'Hefesto'\n"
    "2026-11-09 09:14:02,010 ERROR aiogram.dispatcher: Failed to fetch updates - ClientConnectorError: Cannot connect to host api.telegram.org:443 ssl:default [Connection reset by peer]\n"
)
#: O contentor de pé mas **sem** o polling arrancado.
LOG_SEM_POLLING = (
    "2026-11-09 08:46:28,171 INFO telegram_channel: canal no ar: api=https://api.telegram.org owner(s)=1\n"
    "2026-11-09 08:46:29,010 ERROR aiogram.dispatcher: Failed to fetch updates - ClientConnectorError: Cannot connect to host api.telegram.org:443\n"
)
#: ⚠️ **A linha do polling, medida na VPS** (2026-11-09 20:38:36,873) — o
#: contentor ficou `healthy` às 20:38:34,5 ⇒ ⇒ **2,2 s antes** ⇒ ⇒ a corrida
#: que reprovou o CD (run 42694594629).
LOG_POLLING = (
    "2026-11-09 20:38:36,873 INFO aiogram.dispatcher: Run polling for bot @athenas8bot id=8843973520 - 'Athenas'\n"
)

#: Os contentores do serviço — `nome|estado`, o formato que o portão lê.
ORFAO_VIVO = "hefesto-bot-1|running\n"
ORFAO_PARADO = "hefesto-bot-1|exited\n"


def main() -> int:
    bash = _bash()
    falhas: list[str] = []

    # (nome, sequência, log, cid, prazo, rc esperado, a_correr, exigido,
    #  servicos, órfãos, compose ilegível)
    # ⚠️ **Cada caso tem um `motivo`: o texto que o portão TEM de dizer.**
    # ⚠️ **Sem isto, o teste passa pelo motivo errado** — e o repo já mediu
    # esse defeito duas vezes (noutros portões): um caso que sai 1 pelo motivo
    # A também passa quando o portão está quebrado pelo motivo B. ⇒ ⇒ o
    # veredicto é o `exit code` **e** a **razão** — e a mutação que troca
    # "TelegramConflictError" por "409 Conflict" só é apanhada assim.
    casos: list[dict[str, Any]] = [
        {
            "nome": "healthy e o canal a ouvir",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "cid-de-teste",
            "prazo": 10, "rc": 0, "a_correr": True, "exigido": "1",
            "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "canal saudável",
        },
        {
            "nome": "starting e depois healthy",
            "sequencia": ["starting", "starting", "starting", "healthy"], "log": LOG_BOM,
            "cid": "cid-de-teste", "prazo": 15, "rc": 0, "a_correr": True, "exigido": "1",
            "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "canal saudável",
        },
        {
            "nome": "unhealthy seguido",
            "sequencia": ["unhealthy", "unhealthy", "unhealthy"], "log": LOG_BOM,
            "cid": "cid-de-teste", "prazo": PRAZO_CURTO, "rc": 1, "a_correr": True,
            "exigido": "1", "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "unhealthy",
        },
        {
            "nome": "unhealthy intercalado não desiste",
            "sequencia": ["unhealthy", "starting", "unhealthy", "starting", "unhealthy",
                          "starting", "healthy"],
            "log": LOG_BOM, "cid": "cid-de-teste", "prazo": 20, "rc": 0, "a_correr": True,
            "exigido": "1", "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "canal saudável",
        },
        {
            # ⭐ o caso que o `bot-health.py` NÃO apanha
            "nome": "healthy mas com conflito no log",
            "sequencia": ["healthy"], "log": LOG_COM_CONFLITO, "cid": "cid-de-teste",
            "prazo": 10, "rc": 1, "a_correr": True, "exigido": "1",
            "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "a brigar",
        },
        {
            # ⭐ o marcador tem de ser ESPECÍFICO: uma falha de rede não é conflito
            "nome": "healthy mas com falha de rede",
            "sequencia": ["healthy"], "log": LOG_COM_REDE, "cid": "cid-de-teste",
            "prazo": 10, "rc": 0, "a_correr": True, "exigido": "1",
            "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "canal saudável",
        },
        {
            "nome": "healthy mas sem polling",
            "sequencia": ["healthy"], "log": LOG_SEM_POLLING, "cid": "cid-de-teste",
            "prazo": 10, "rc": 1, "a_correr": True, "exigido": "1",
            "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "arrancar o polling",
        },
        {
            # ⭐⭐ **A CORRIDA que o CD mediu** (run 42694594629, 2026-11-09):
            # o contentor fica `healthy` às 20:38:34,5 e o `Run polling for bot`
            # só aparece no log às 20:38:36,87 ⇒ ⇒ um portão que lê o log
            # **uma vez** reprova um deploy **saudável** ⇒ ⇒ ⇒ o portão tem de
            # **esperar** pelo marcador — e o auto-teste tem de reproduzir a
            # corrida, senão a mutação (tirar a espera) passa sem ninguém ver.
            "nome": "o polling chega DEPOIS do healthy (a corrida)",
            "sequencia": ["healthy"], "log": LOG_SEM_POLLING,
            "log_tardio": "2|" + LOG_POLLING,
            "cid": "cid-de-teste", "prazo": 10, "rc": 0, "a_correr": True,
            "exigido": "1", "servicos": "api\nbot\n", "orfaos": "", "ilegivel": False,
            "motivo": "canal saudável",
        },
        {
            # ⭐ o caso que o `cd.yml` mediu como "verde"
            "nome": "o compose não tem o serviço bot",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 1,
            "a_correr": True, "exigido": "1", "servicos": "api\n", "orfaos": "",
            "ilegivel": False, "motivo": "não declara o serviço",
        },
        {
            # ⭐ o contentor existe mas está PARADO (o `Exited (0)` de 2026-11-09)
            "nome": "o contentor do canal está parado",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "cid-de-teste", "prazo": 10,
            "rc": 1, "a_correr": False, "exigido": "1", "servicos": "api\nbot\n",
            "orfaos": "", "ilegivel": False, "motivo": "não está a correr",
        },
        {
            # ⭐ o compose DECLARA o serviço, mas não há contentor ⇒ ⇒ o `up -d`
            #    não o arrancou — e o veredicto tem de dizer **isso**, e não
            #    "o serviço não existe" (a causa errada).
            "nome": "o compose declara mas nao ha contentor",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10,
            "rc": 1, "a_correr": True, "exigido": "1", "servicos": "api\nbot\n",
            "orfaos": "", "ilegivel": False, "motivo": "não há contentor",
        },
        {
            # ⭐ o compose não se consegue ler ⇒ ⇒ falha FECHADA (nada de verde)
            "nome": "o compose nao se consegue ler",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "cid-de-teste", "prazo": 10,
            "rc": 1, "a_correr": True, "exigido": "1", "servicos": "api\nbot\n",
            "orfaos": "", "ilegivel": True, "motivo": "não consegui ler os serviços",
        },
        # ─────────────────────────── `exigido=0` — o canal NÃO está na caixa
        {
            # ⭐ a ausência é o ESTADO ESPERADO ⇒ ⇒ passa, mas **dito**.
            "nome": "exigido=0 e nao ha canal (esperado)",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 0,
            "a_correr": True, "exigido": "0", "servicos": "api\n", "orfaos": "",
            "ilegivel": False, "motivo": "NÃO declara canal na caixa",
        },
        {
            # ⭐ o compose DECLARA o canal ⇒ ⇒ o `up -d` arrancaria um segundo dono
            "nome": "exigido=0 mas o compose declara o canal",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 1,
            "a_correr": True, "exigido": "0", "servicos": "api\nbot\n", "orfaos": "",
            "ilegivel": False, "motivo": "DECLARA o serviço",
        },
        {
            # ⭐ um ÓRFÃO A CORRER ⇒ ⇒ ele polla o token AGORA ⇒ ⇒ 409 sem diagnóstico
            "nome": "exigido=0 com um orfao a correr",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 1,
            "a_correr": True, "exigido": "0", "servicos": "api\n", "orfaos": ORFAO_VIVO,
            "ilegivel": False, "motivo": "A CORRER",
        },
        {
            # ⭐ um órfão PARADO é inerte ⇒ ⇒ passa (e é dito)
            "nome": "exigido=0 com um orfao parado",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 0,
            "a_correr": True, "exigido": "0", "servicos": "api\n", "orfaos": ORFAO_PARADO,
            "ilegivel": False, "motivo": "PARADO",
        },
        {
            # ⭐ sem a leitura do ficheiro, nada se prova ⇒ ⇒ falha fechada
            "nome": "exigido=0 mas o compose nao se le",
            "sequencia": ["healthy"], "log": LOG_BOM, "cid": "", "prazo": 10, "rc": 1,
            "a_correr": True, "exigido": "0", "servicos": "api\n", "orfaos": "",
            "ilegivel": True, "motivo": "não consegui ler os serviços",
        },
    ]

    for caso in casos:
        with tempfile.TemporaryDirectory() as tmp:
            stub = _fake_docker(
                pathlib.Path(tmp),
                cast("list[str]", caso["sequencia"]),
                caso["log"],
                caso["cid"],
                caso["a_correr"],
                caso["servicos"],
                caso["orfaos"],
                caso["ilegivel"],
                cast("str", caso.get("log_tardio", "")),
            )
            rc, stdout, stderr, dt = _run(bash, stub, caso["prazo"], caso["exigido"])
        ok_rc = rc == caso["rc"]
        # ⚠️ **O motivo também tem de estar no stdout** — senão o caso passa
        # pelo motivo errado (e a mutação escapa).
        ok_motivo = cast("str", caso["motivo"]) in stdout
        ok = ok_rc and ok_motivo
        print(
            f"  {'✅' if ok else '❌'} {caso['nome']:<38} exit={rc} (esperado {caso['rc']}) · {dt:.1f}s"
        )
        if not ok:
            progresso = " | ".join(stderr.splitlines()[-2:]) if stderr else "(sem progresso)"
            falhas.append(
                f"{caso['nome']}: exit={rc} (esperava {caso['rc']}) · "
                f"motivo {caso['motivo']!r} {'presente' if ok_motivo else 'AUSENTE'} · "
                f"stdout={stdout[:160]!r} · progresso: {progresso}"
            )

    if falhas:
        print("\n[self-test] ❌ FALHOU")
        for falha in falhas:
            print(f"  · {falha}")
        return 1
    print(
        "\n[self-test] ✅ o portão mede o **canal**: contentor a correr e saudável **e** sem "
        "conflito de polling **e** com o polling arrancado — e reprova quando o serviço "
        "não existe, o contentor está parado, ou o compose não se lê"
    )
    print(
        "[self-test] ✅ e no modo `exigido=0` a ausência é o estado **esperado** (dito), "
        "mas o compose que declara o canal, o órfão a correr, ou um compose ilegível "
        "reprovam — a ausência nunca é um verde mudo"
    )
    print(
        "[self-test] ✅ e o portão ESPERA pelo polling: o `healthy` não o prova "
        "(medido 2026-11-09 na VPS: 2,2 s entre o `healthy` e o `Run polling for bot`)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
