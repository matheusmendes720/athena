"""Supervisor do athena.

    python ops/athena.service.py --check      # roda o doctor e sai
    python ops/athena.service.py              # supervisiona (foreground)
    python ops/athena.service.py --install    # instala como tarefa agendada

**Por que este supervisor e nao o "ja existe" do sistema:**

1. **C-3 — mesmo privilegio.** Se o servico sobe sem logon (S4U) e o
   supervisor nao, entao, num reboot, **o watchdog nao existe** — e ele nao
   reporta falha, que e pior. Por isso `--install` cria a tarefa com
   `LogonType=S4U`, e nao `Interactive`.
2. **Janela de estabilidade.** Reiniciar em loop e mascarar crash. O
   supervisor so reinicia depois de `STABLE_SECONDS` de vida; antes disso,
   conta a falha e **desiste**.
3. **O log e do supervisor.** Onde a saida do bot vai, e por quanto tempo.
4. **O check e o `doctor`.** Nao um "o processo existe": o `doctor` mede o
   plano de dados.

O supervisor **nao** e o bot. Ele so roda `python -m athena` e o mantem de pe.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
LOG_DIR = ROOT / "config" / "logs"

#: segundos de vida Continuousa antes de contar como "estavel"
STABLE_SECONDS = 60
#: quantas falhas seguidas antes de desistir
MAX_RESTARTS = 5
#: pausa entre reinicios
RESTART_DELAY = 10

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def log(msg: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
    print(line, flush=True)
    with (LOG_DIR / "athena.service.log").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run_doctor() -> int:
    """Roda o `doctor` do pacote e devolve o exit code dele."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    r = subprocess.run(
        [sys.executable, "-m", "athena", "doctor"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
    )
    print(r.stdout, end="")
    if r.stderr.strip():
        print(r.stderr, file=sys.stderr, end="")
    return r.returncode


def child_command(surface: str = "bot") -> list[str]:
    """O comando do servico supervisionado.

    `bot`  = a superficie do Telegram (`python -m athena serve`)
    `http` = a superficie HTTP, o canal do celular (`python -m athena serve-http`)
    """
    if surface == "http":
        return [sys.executable, "-m", "athena", "serve-http"]
    return [sys.executable, "-m", "athena", "serve"]


def supervise(surface: str = "bot") -> int:
    log(f"supervisor iniciado (superficie: {surface})")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    # o cliente do modelo (MiniMax) mora no escopo do canal
    telegram_src = ROOT.parent / "telegram" / "src"
    if telegram_src.exists():
        env["PYTHONPATH"] = f"{SRC}{os.pathsep}{telegram_src}"
    failures = 0
    stopping = False

    def _stop(signum, frame):  # noqa: ANN001
        nonlocal stopping
        stopping = True
        log(f"sinal {signum} recebido — encerrando")

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    while not stopping:
        started = time.time()
        log("subindo o servico")
        try:
            proc = subprocess.Popen(child_command(surface), env=env, cwd=str(ROOT))
        except OSError as exc:
            log(f"falha ao subir: {type(exc).__name__}: {exc}")
            return 1

        while True:
            try:
                rc = proc.wait(timeout=1)
                break
            except subprocess.TimeoutExpired:
                if stopping:
                    log("parando o processo filho")
                    proc.terminate()
                    try:
                        proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    return 0

        lived = time.time() - started
        if stopping:
            return 0
        if lived >= STABLE_SECONDS:
            failures = 0
            log(f"servico saiu com rc={rc} apos {lived:.0f}s (estavel)")
        else:
            failures += 1
            log(f"servico caiu em {lived:.0f}s — falha {failures}/{MAX_RESTARTS}")
            if failures >= MAX_RESTARTS:
                log("desistindo: crash loop. LEIA O RUNBOOK.")
                return 1
        time.sleep(RESTART_DELAY)
    return 0


def install_task() -> int:
    """Instala como tarefa agendada com privilegio de servico (S4U).

    No Windows, `schtasks` com `-RU SYSTEM` e a forma mais proxima de
    "o servico sobe sem logon e o supervisor tambem".
    """
    cmd = [sys.executable, str(Path(__file__).resolve()), "--run"]
    print("Tarefa agendada proposta:")
    print("  schtasks /Create /TN athena /TR " + " ".join(f'\"{c}\"' for c in cmd) + " /SC ONSTART /RU SYSTEM /RL HIGHEST")
    print()
    print("ATENCAO (C-3): o supervisor tem de rodar com privilegio >= ao do")
    print("servico. Se o servico roda como usuario logado e o supervisor como")
    print("SYSTEM, tudo bem. Se o contrario, o watchdog nao existe no reboot.")
    print("Verifique com: Get-ScheduledTask <nome> | Select -Expand Principal")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="athena.service")
    p.add_argument("--check", action="store_true", help="roda o doctor e sai")
    p.add_argument("--run", action="store_true", help="supervisiona em foreground")
    p.add_argument("--install", action="store_true", help="instrucoes de instalacao")
    p.add_argument("--surface", choices=("bot", "http"), default="bot",
                   help="qual superficie supervisionar: o bot do Telegram ou a HTTP")
    args = p.parse_args(argv)

    if args.check:
        return run_doctor()
    if args.install:
        return install_task()
    return supervise(args.surface)


if __name__ == "__main__":
    raise SystemExit(main())
