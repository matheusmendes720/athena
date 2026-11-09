#!/usr/bin/env python3
"""O auto-teste do `wait-healthy.sh` — o portão que lê a saúde do contentor.

⚠️ **Porque este teste existe.** O `deploy.sh` exigia `2xx` do `/health` — e o
`/health` responde **200 mesmo degradado**. Medido a 2026-11-09: o deploy
declarou `✅ publicado` enquanto o contentor dizia `unhealthy` com **43** falhas
seguidas. Passou a exigir o mesmo veredicto que o Docker dá; este teste prova
que ele **não** aceita o que não deve.

O `docker` é **falso**: um stub que devolve uma sequência de estados escrita à
mão. Sem daemon, sem contentor, sem rede — e por isso pode correr na CI.

Os casos, todos medidos:
  1. `healthy` à primeira ⇒ sai 0;
  2. `starting` três vezes e depois `healthy` ⇒ sai 0 (o `starting` não é falha);
  3. `unhealthy` três vezes **seguidas** ⇒ sai 1, e **depressa**;
  4. `unhealthy` intercalado com `starting` ⇒ **não** desiste (não são seguidos);
  5. preso em `starting` até ao prazo ⇒ sai 1.

Uso: python ci/wait-healthy-selftest.py
"""

from __future__ import annotations

import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "deploy" / "wait-healthy.sh"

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


def _fake_docker(tmp: pathlib.Path, sequencia: list[str]) -> pathlib.Path:
    """Um `docker` falso que devolve `sequencia` uma vez por chamada.

    Depois do fim da lista repete o **último** estado — é o que o Docker faz
    quando o serviço fica preso.
    """
    estado = tmp / "estado"
    estado.write_text("\n".join(sequencia) + "\n", encoding="utf-8")
    stub = tmp / "docker"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        # `inspect -f <fmt> <id>` ⇒ devolve a próxima linha da sequência.
        'ARQ="$(dirname "$0")/estado"\n'
        "PRIMEIRA=$(head -n 1 \"$ARQ\")\n"
        'RESTO="$(tail -n +2 "$ARQ")"\n'
        'if [ -n "$RESTO" ]; then printf \'%s\\n\' "$RESTO" > "$ARQ"; '
        'else printf \'%s\\n\' "$PRIMEIRA" > "$ARQ"; fi\n'
        'printf \'%s\\n\' "$PRIMEIRA"\n',
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return stub


def _run(bash: str, stub: pathlib.Path, prazo: int) -> tuple[int, str, str, float]:
    """Corre o portão e devolve `(rc, stdout, stderr, segundos)`.

    ⚠️ **Os dois fluxos separados, e não concatenados.** A primeira versão
    juntava-os e lia «a última linha» — que era uma linha de **progresso** do
    stderr, não o veredicto do stdout. Metade dos casos passava por acidente:
    a palavra `unhealthy` aparecia no progresso mesmo quando o veredicto era
    outro. Um teste que passa pelo motivo errado é pior do que nenhum.
    """
    import time

    env = dict(os.environ)
    env.update(
        {
            "DOCKER": str(stub),
            "INTERVALO": "0",  # sem espera: mede-se o veredicto
            "UNHEALTHY_SEGUIDOS_MAX": "3",
        }
    )
    inicio = time.time()
    proc = subprocess.run(
        [bash, str(GATE), "contentor-de-teste", str(prazo)],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip(), time.time() - inicio


def main() -> int:
    bash = _bash()
    falhas: list[str] = []

    casos = [
        # (nome, sequência, prazo, rc esperado, substring esperada no estado)
        ("healthy à primeira", ["healthy"], 10, 0, "healthy"),
        ("starting e depois healthy", ["starting", "starting", "starting", "healthy"], 15, 0, "healthy"),
        ("unhealthy seguido", ["unhealthy", "unhealthy", "unhealthy"], PRAZO_CURTO, 1, "unhealthy"),
        # ⚠️ intercalado: são 3 unhealthy, mas **não** seguidos ⇒ não desiste
        ("unhealthy intercalado não desiste", ["unhealthy", "starting", "unhealthy", "starting", "unhealthy", "starting", "healthy"], 20, 0, "healthy"),
        ("preso em starting", ["starting"], PRAZO_CURTO, 1, "starting"),
    ]

    for nome, sequencia, prazo, rc_esperado, marca in casos:
        with tempfile.TemporaryDirectory() as tmp:
            stub = _fake_docker(pathlib.Path(tmp), sequencia)
            rc, stdout, stderr, dt = _run(bash, stub, prazo)
        #: O veredicto final é o **stdout**; o stderr é progresso e não conta.
        veredicto = stdout.strip()
        ok = rc == rc_esperado and veredicto == marca
        print(
            f"  {'✅' if ok else '❌'} {nome:<36} exit={rc} (esperado {rc_esperado}) "
            f"· veredicto={veredicto!r} · {dt:.1f}s"
        )
        if not ok:
            #: O stderr é o **progresso** do portão; quando o caso falha, é ele
            #: que diz em que estado o portão ficou preso.
            progresso = " | ".join(stderr.splitlines()[-2:]) if stderr else "(sem progresso)"
            falhas.append(
                f"{nome}: exit={rc}, veredicto={veredicto!r} "
                f"(esperava {rc_esperado}/{marca!r}) · progresso: {progresso}"
            )

    if falhas:
        print("\n[self-test] ❌ FALHOU")
        for falha in falhas:
            print(f"  · {falha}")
        return 1
    print(
        "\n[self-test] ✅ o portão aceita só `healthy` · não desiste por um `unhealthy` "
        "isolado · e desiste dos seguidos antes do prazo"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
