#!/usr/bin/env python3
"""O auto-teste do `check-credentials.sh` — o portão da credencial do provider.

⚠️ **Porque este teste existe.** Medido a 2026-11-09 na caixa: **12 dos 18**
turnos do journal da Athena tinham `verdict: "stuck"`, **todos** com
`degraded: ["llm"]`, **todos** em 20-2890 ms. O `deploy.sh` exigia o token do
serviço e **não** exigia a chave do provider ⇒ o contentor ficava `healthy`,
o `/health` devolvia 200, o deploy dizia `✅ publicado` — e cada pergunta
voltava `answer: ""`.

O portão passou a exigir a chave; este teste prova que ele **não** aceita o
que não deve, e que **aceita** as formas que o `llm.py` sabe ler.

Nenhum segredo é usado: os ficheiros são escritos num `tmp_path`, com valores
inventados. Sem rede, sem contentor, sem `docker` — corre na CI.

Os casos:
  1. ficheiro ausente ⇒ `DEFEITO A`;
  2. ficheiro de 0 bytes ⇒ `DEFEITO B`;
  3. chave presente mas **curta** (19) ⇒ `DEFEITO C` — o limiar é 20;
  4. chave com 20 ⇒ **passa** (o limiar é inclusivo, como o `_plausible()`);
  5. `export `, aspas e comentário de fim de linha ⇒ **passa** (a gramática
     do `_read_secrets()`);
  6. uma chave que o `llm.py` **não** conhece ⇒ `DEFEITO C`, e o portão diz
     qual é (o nome, nunca o valor).

E a verificação que impede o par de divergir: a lista de nomes aceites no
**shell** tem de ser a mesma do `athena/llm.py` (`KEY_NAMES`).
"""

from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "deploy" / "check-credentials.sh"
LLM = ROOT / "src" / "athena" / "llm.py"

#: Um valor com o comprimento típico de uma chave (65 caracteres, como o
#: `athena_service_token` medido na caixa). Inventado: não é credencial.
CHAVE = "x" * 65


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


def _corre(bash: str, secrets: pathlib.Path | None) -> tuple[int, str]:
    """Corre o portão contra um ficheiro (ou contra a sua ausência)."""
    env = dict(os.environ)
    env["SECRETS_FILE"] = str(secrets) if secrets is not None else str(
        pathlib.Path(tempfile.gettempdir()) / "nao-existe-minimax.env"
    )
    proc = subprocess.run(
        [bash, str(GATE)], capture_output=True, text=True, env=env, timeout=60
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def _nomes_do_llm() -> list[str]:
    """Os `KEY_NAMES` do `athena/llm.py`, sem importar o pacote.

    ⚠️ **Sem `import`**: o `llm.py` importa `httpx`, e este teste corre no job
    do preflight, que não instala dependências. Ler a fonte é o que mantém o
    teste barato — e é igualmente uma prova: a lista que o shell usa tem de
    ser a que o Python procura, senão o portão vigia outro nome.
    """
    if not LLM.exists():
        # ⚠️ **Falha alto, não com um traceback.** Medido ao subir só dois
        # ficheiros para uma caixa de teste: sem o `llm.py`, o
        # `read_text()` levantava `FileNotFoundError` e o teste morria com o
        # rasto do Python em vez de dizer o que faltava. *"Um instrumento
        # precisa de ser testado contra o caso que ele vai encontrar"* — e o
        # caso «o ficheiro não está onde eu penso» também acontece.
        raise SystemExit(
            f"⛔ não achei {LLM} — sem ele o cruzamento das listas de chaves "
            f"não pode correr (e um cruzamento que não correu não é um verde)"
        )
    fonte = LLM.read_text(encoding="utf-8")
    m = re.search(r"^KEY_NAMES\s*=\s*\(([^)]*)\)", fonte, re.MULTILINE)
    if m is None:
        raise SystemExit(f"⛔ não achei KEY_NAMES em {LLM}")
    return re.findall(r'"([^"]+)"', m.group(1))


def main() -> int:
    bash = _bash()
    falhas: list[str] = []

    casos: list[tuple[str, str | None, int, str]] = [
        # (nome, conteúdo do ficheiro (None = não existe), rc, marca esperada)
        ("ficheiro ausente", None, 1, "DEFEITO A"),
        ("ficheiro vazio", "", 1, "DEFEITO B"),
        ("chave curta (19)", f"MINIMAX_API_KEY={'y' * 19}\n", 1, "DEFEITO C"),
        ("chave no limiar (20)", f"MINIMAX_API_KEY={'y' * 20}\n", 0, "credencial do provider presente"),
        (
            "export + aspas + comentário de fim de linha",
            'export MINIMAX_API_KEY="' + CHAVE + '"  # a chave do plano\n',
            0,
            "credencial do provider presente",
        ),
        ("chave desconhecida", f"OPENAI_API_KEY={'y' * 65}\n", 1, "DEFEITO C"),
    ]

    for nome, conteudo, rc_esperado, marca in casos:
        with tempfile.TemporaryDirectory() as tmp:
            alvo = pathlib.Path(tmp) / "minimax.env"
            if conteudo is None:
                secrets = None  # o caminho aponta para um sítio que não existe
            else:
                alvo.write_text(conteudo, encoding="utf-8")
                secrets = alvo
            rc, saida = _corre(bash, secrets)

        ok = rc == rc_esperado and marca in saida
        print(f"  {'✅' if ok else '❌'} {nome:<40} exit={rc} (esperado {rc_esperado})")
        if not ok:
            falhas.append(
                f"{nome}: exit={rc} (esperava {rc_esperado}), "
                f"procurei {marca!r} · saída: {saida.splitlines()[:2]}"
            )

    # ------------------------------------------------ o par não pode divergir
    do_llm = _nomes_do_llm()
    with tempfile.TemporaryDirectory() as tmp:
        alvo = pathlib.Path(tmp) / "minimax.env"
        alvo.write_text(f"{do_llm[0]}={CHAVE}\n", encoding="utf-8")
        rc, saida = _corre(bash, alvo)
    ok = rc == 0 and do_llm[0] in saida
    print(f"  {'✅' if ok else '❌'} {'o nome do llm.py é aceite pelo portão':<40} exit={rc}")
    if not ok:
        falhas.append(
            f"o shell não aceita {do_llm[0]!r} (o primeiro KEY_NAMES do llm.py): "
            f"exit={rc} · {saida.splitlines()[:2]}"
        )

    #: O shell declara a lista por omissão; ela tem de ser **a mesma**.
    fonte = GATE.read_text(encoding="utf-8")
    m = re.search(r'KEY_NAMES="\$\{KEY_NAMES:-([^}]*)\}"', fonte)
    do_shell = m.group(1).split() if m else []
    ok = do_shell == do_llm
    print(f"  {'✅' if ok else '❌'} {'a lista do shell = a lista do llm.py':<40} "
          f"shell={do_shell} llm={do_llm}")
    if not ok:
        falhas.append(
            f"as listas divergiram: o shell procura {do_shell}, o llm.py procura "
            f"{do_llm} ⇒ uma chave válida para o produto seria recusada no deploy"
        )

    if falhas:
        print("\n[self-test] ❌ FALHOU")
        for falha in falhas:
            print(f"  · {falha}")
        return 1
    print(
        "\n[self-test] ✅ o portão recusa o ausente, o vazio e o curto · aceita as "
        "formas do llm.py · e as duas listas de chaves são a mesma"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
