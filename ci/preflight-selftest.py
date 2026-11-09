#!/usr/bin/env python3
"""O auto-teste do preflight do deploy.

O preflight é um portão: nomeia os defeitos **antes** de o deploy gastar
minutos à espera. Um portão que só se prova quando falha é um portão em que
ninguém confia ⇒ este teste prova-o contra os **três** casos:

  1. os **dois** defeitos clássicos (chave ausente + host inalcançável) ⇒
     sai ≠ 0, nomeia o defeito A e o B, e **não** demora minutos;
  2. **nenhum** defeito (chave **válida** + host a responder) ⇒ sai 0;
  3. a chave **existe mas não analisa** ⇒ sai ≠ 0 e nomeia o defeito C.

⚠️ **O caso 2 importa tanto como o 1:** um portão que falha sempre é um
portão partido — e um portão partido é pior do que um portão ausente, porque
parece trabalhar.

⚠️ **O caso 3 é o que se pagou a 2026-11-08** (run `42552307788`): o secret
existia, o host respondia, e o `ssh` respondeu
`Load key ".../deploy_key": error in libcrypto` — porque o valor chegou ao
secret com **BOM duplo** (o PowerShell 5.1 escreve UTF-8 com BOM no stdin de
um processo nativo). O portão da altura media *"a variável não está vazia"* e
passou ⇒ este caso existe para que ele nunca volte a passar.

⚠️ **O teste não escreve na casa de quem o executa.** A chave é escrita para
um directório temporário (`SSH_DIR`), não para o `~/.ssh` — um teste que
mexe no `~/.ssh` do utilizador é um teste que não se pode repetir em CI.

Uso: python ci/preflight-selftest.py
"""

from __future__ import annotations

import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
PREFLIGHT = ROOT / "deploy" / "preflight.sh"

#: O prazo do portão: o teste passa se o preflight não gastar mais do que
#: isto. O sintoma que estamos a eliminar é "4 minutos para descobrir uma
#: chave ausente" ⇒ o teste tem de reprovar essa lentidão.
MAX_SECONDS = 60


def _bash() -> str:
    #: O `bash` pode ser indicado explicitamente (`BASH=...`). ⚠️ No Windows
    #: o `bash` do PATH é o *stub* do WSL — que responde, mas não corre
    #: nada ⇒ o teste tem de verificar que o bash é usável, e não supor.
    bash = os.environ.get("BASH") or shutil.which("bash")
    if bash is None:
        print("⛔ não há `bash` neste sistema — o auto-teste não pode correr")
        print("   (e um portão que não se pode testar não se pode confiar)")
        raise SystemExit(1)

    probe = subprocess.run(
        [bash, "-c", "echo __ok__"], capture_output=True, text=True, timeout=30
    )
    if probe.returncode != 0 or "__ok__" not in probe.stdout:
        print(f"⛔ o `bash` encontrado ({bash}) não é utilizável aqui:")
        print("   " + (probe.stderr or probe.stdout).strip().splitlines()[0][:200])
        print("   ⇒ aponte outro com a variável de ambiente BASH, ou corra noutro host.")
        raise SystemExit(1)
    return bash


def _real_key() -> str:
    """Uma chave ed25519 a **sério** — o portão deixou de aceitar texto.

    ⚠️ Não se usa uma string inventada: o defeito C existe precisamente
    porque *"existe um valor"* não é *"existe uma chave"*. Um teste que
    passasse uma string falsa estaria a testar o portão de ontem.
    """
    ssh_keygen = shutil.which("ssh-keygen")
    if ssh_keygen is None:
        print("⛔ não há `ssh-keygen` neste sistema — o caso 2 não pode correr")
        print("   (o portão agora mede se a chave **analisa**; sem ele, não se mede)")
        raise SystemExit(1)
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "k"
        subprocess.run(
            [ssh_keygen, "-t", "ed25519", "-N", "", "-C", "selftest", "-f", str(path)],
            capture_output=True,
            check=True,
            timeout=60,
        )
        return path.read_text(encoding="utf-8")


def _run(bash: str, env: dict[str, str]) -> tuple[int, str, float]:
    started = time.time()
    proc = subprocess.run(
        [bash, str(PREFLIGHT)],
        capture_output=True,
        text=True,
        env=env,
        timeout=MAX_SECONDS * 2,
    )
    return proc.returncode, proc.stdout + proc.stderr, time.time() - started


def _listener() -> tuple[socket.socket, int]:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    return server, server.getsockname()[1]


def main() -> int:
    bash = _bash()
    failures = 0

    # ---- caso 1: os DOIS defeitos clássicos ---------------------------
    with tempfile.TemporaryDirectory() as ssh_dir:
        env = dict(os.environ)
        env.update(
            {
                "DEPLOY_SSH_KEY": "",
                # Uma faixa reservada (RFC 5737) — não é o host de ninguém.
                "DEPLOY_HOST": "192.0.2.1",
                "DEPLOY_PORT": "22",
                "DEPLOY_USER": "root",
                "SSH_DIR": ssh_dir,
            }
        )
        rc, out, dt = _run(bash, env)

    print("===== caso 1 · a chave ausente e o host inalcançável =====")
    print(out.strip())
    print(f"  -> exit={rc} em {dt:.1f}s")

    said_a = "DEFEITO A" in out
    said_b = "DEFEITO B" in out
    fast = dt < MAX_SECONDS
    ok = rc != 0 and said_a and said_b and fast
    print(
        f"  -> {'✅' if ok else '❌'} falha={rc != 0} nomeia a chave={said_a} "
        f"nomeia o TCP={said_b} depressa={fast}"
    )
    failures += 0 if ok else 1

    # ---- caso 2: NENHUM defeito (chave VÁLIDA) ------------------------
    key = _real_key()
    server, port = _listener()
    try:
        with tempfile.TemporaryDirectory() as ssh_dir:
            env = dict(os.environ)
            env.update(
                {
                    "DEPLOY_SSH_KEY": key,
                    "DEPLOY_HOST": "127.0.0.1",
                    "DEPLOY_PORT": str(port),
                    "DEPLOY_USER": "root",
                    "SSH_DIR": ssh_dir,
                }
            )
            rc, out, dt = _run(bash, env)
            written = pathlib.Path(ssh_dir) / "deploy_key"
            wrote = written.exists() and written.stat().st_size > 0
    finally:
        server.close()

    print("===== caso 2 · a chave VÁLIDA e o host a responder =====")
    print(out.strip())
    print(f"  -> exit={rc} em {dt:.1f}s · chave escrita={wrote}")

    ok = rc == 0 and "preflight ok" in out and wrote
    print(f"  -> {'✅' if ok else '❌'} o portão passa quando não há defeito")
    failures += 0 if ok else 1

    # ---- caso 3: a chave existe mas NÃO analisa (o BOM duplo) --------
    # ⚠️ É o defeito medido: o valor existe (passa o DEFEITO A) e o host
    # responde (passa o B), mas o `ssh` não consegue ler a chave.
    server, port = _listener()
    try:
        with tempfile.TemporaryDirectory() as ssh_dir:
            env = dict(os.environ)
            env.update(
                {
                    "DEPLOY_SSH_KEY": "\ufeff\ufeff" + key,
                    "DEPLOY_HOST": "127.0.0.1",
                    "DEPLOY_PORT": str(port),
                    "DEPLOY_USER": "root",
                    "SSH_DIR": ssh_dir,
                }
            )
            rc, out, dt = _run(bash, env)
    finally:
        server.close()

    print("===== caso 3 · a chave existe mas não analisa (BOM duplo) =====")
    print(out.strip())
    print(f"  -> exit={rc} em {dt:.1f}s")

    said_c = "DEFEITO C" in out
    ok = rc != 0 and said_c
    print(f"  -> {'✅' if ok else '❌'} falha={rc != 0} nomeia a chave ilegível={said_c}")
    failures += 0 if ok else 1

    if failures:
        print(f"\n⛔ {failures} caso(s) falharam — o preflight não é de confiança")
        return 1
    print("\n✅ o preflight nomeia os três defeitos e passa quando não há defeito")
    return 0


if __name__ == "__main__":
    sys.exit(main())
