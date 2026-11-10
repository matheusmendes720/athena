#!/usr/bin/env python3
"""A sonda do **fornecedor de embeddings** — o que o portão da credencial não diz.

⚠️ **O buraco que esta sonda tapa.** O repo tem dois portões sobre o braço
denso, e **nenhum dos dois diz a causa**:

| portão | o que prova | o que NÃO prova |
|---|---|---|
| `deploy/check-credentials.sh` | a chave **está lá** (>= 20 chars) | que o fornecedor **responde** |
| `ci/check-dense-arm.py` | o índice tem (ou não tem) vectores | **porquê** que não tem |

⇒ ⇒ o resultado practical: a credencial passa, o braço denso está "desligado"
como declarado, e **ninguém sabe que o corpus não pode ser embebido**. São
quatro causas com o mesmo sintoma — a doutrina do repo já a escrevia para o
`degraded: ["dense"]`.

⚠️ **Medido a 2026-11-10 (a conta, não o código).** A chave desta conta é
**válida e com saldo**: a mesma chave responde `base_resp.status_code=0` no
endpoint do chat. E o endpoint de embeddings responde **HTTP 200** com
`base_resp.status_code=1002` (*"rate limit exceeded(RPM)"*) — em **todas** as
tentativas, inclusive num pedido único e num rajada de 15. ⇒ ⇒ **a cota de
embeddings da conta está a zero** (o limite documentado do `embo-01` é ~135
pedidos/minuto por conta ⇒ um pedido não é rajada).

⚠️ **A MiniMax responde HTTP 200 mesmo quando falha.** O erro vem no
`base_resp.status_code` ⇒ ⇒ uma sonda que só olhe para o HTTP diz *"ok"* e
depois falha em "sem vectores". Esta sonda olha para o **corpo**.

⚠️ **O probe é o mais barato possível**: um texto, `type="query"` (a cota é
medida em pedidos, não em tokens) ⇒ e ele **para** assim que o fornecedor
responde. Não é um indexador.

**O que esta sonda FAZ** — dar a **causa** com nome, para que a acção vá para
o sítio certo:

| causa | o que é | de quem é a acção |
|---|---|---|
| `cota` | `1002` — rate limit; a cota está a zero/esgotada | **da conta** (plano/quota) |
| `credencial` | `1004`/`2049` — a chave não é aceite | do dono (a chave) |
| `saldo` | `1008` — saldo insuficiente | **da conta** |
| `uso` | `2056` — limite de uso esgotado | **da conta** |
| `parametros` | `2013` — o pedido foi recusado | do código (o corpo) |
| `rede` / `http` / `resposta` | a rede ou o fornecedor | da rede |
| `dimensao` | o fornecedor devolveu outra dimensão | do código (o `EMBED_DIM`) |

⇒ ⇒ **falha fechada**: `rc=0` só quando o fornecedor devolveu vectores.

**Uso:**
```bash
python ci/check-embed-provider.py            # a sonda, e o veredicto
python ci/check-embed-provider.py --json     # envelope para máquina
python ci/check-embed-provider.py --texto "a sua pergunta"
```

⚠️ **Nunca imprime a chave.** O envelope leva o `codigo` e a `causa` — nunca
o segredo.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

#: ⚠️ **O `athena.llm` NÃO é importado aqui.** O job `dense` da CI corre este
#: auto-teste **sem instalar o produto** (o portão tem de ser stdlib puro) ⇒ ⇒
#: um import no topo do ficheiro rebentava com `ModuleNotFoundError: httpx`
#: (medido na run `42844515583`, 2026-11-10). ⇒ ⇒ o import é **tardio**, dentro
#: de `medir()`: a **decisão** tem de ser importável sem rede, sem chave e sem
#: dependências — é isso que a torna testável.

#: O texto do probe. Curto de propósito: a cota é medida em **pedidos**.
TEXTO_PADRAO = "uma pergunta de teste"

#: O que cada causa **significa** e **de quem** é a acção. ⚠️ O portão não
#: decide o que fazer — só diz **quem** tem de fazer o quê.
ACCOES: dict[str, str] = {
    "cota": "a cota de embeddings da conta esta a zero ou esgotada — isto e' uma accao da CONTA (plano/quota), nao do codigo",
    "credencial": "a chave foi recusada pelo fornecedor — accao do DONO (a credencial)",
    "saldo": "o saldo da conta nao chega — accao da CONTA",
    "uso": "o limite de uso da conta acabou — accao da CONTA",
    "parametros": "o fornecedor recusou o pedido (o corpo {model,texts,type}) — accao do CODIGO",
    "rede": "a rede nao deixou chegar ao fornecedor — accao da REDE",
    "http": "o fornecedor respondeu com um HTTP que nao e' 200 — accao do FORNECEDOR",
    "resposta": "a resposta nao era JSON — accao do FORNECEDOR",
    "vazio": "o fornecedor respondeu sem vectores — accao do FORNECEDOR",
    "dimensao": "o fornecedor devolveu outra dimensao — accao do CODIGO (o EMBED_DIM)",
    "desconhecido": "o fornecedor devolveu um codigo que o repo nao conhece",
}


# --------------------------------------------------------------------------
# a medição
# --------------------------------------------------------------------------


def medir(texto: str = TEXTO_PADRAO) -> dict[str, Any]:
    """Manda UM texto ao fornecedor. Devolve o estado — **sem** segredos."""
    #: ⚠️ Import tardio — ver a nota no topo do ficheiro.
    from athena import llm

    medido: dict[str, Any] = {
        "ok": False,
        "causa": None,
        "codigo": None,
        "modelo": None,
        "dim": None,
        "ms": None,
        "detalhe": None,
        "erro": None,
    }
    try:
        resultado = llm.embed([texto], kind="query")
    except llm.EmbedError as exc:
        medido["causa"] = exc.cause
        medido["codigo"] = exc.code
        medido["detalhe"] = str(exc)
        return medido
    except llm.LLMError as exc:
        #: A falta de credencial é um `LLMError` simples (`load_credentials`).
        medido["causa"] = "credencial"
        medido["detalhe"] = str(exc)
        return medido
    medido["ok"] = True
    medido["modelo"] = resultado.model
    medido["dim"] = resultado.dim
    medido["ms"] = round(resultado.ms, 1)
    return medido


# --------------------------------------------------------------------------
# a decisão (pura — testável sem rede e sem chave)
# --------------------------------------------------------------------------


def decidir(medido: dict[str, Any]) -> tuple[int, list[str]]:
    """Compara a medição com o esperado. Devolve `(rc, linhas)`.

    ⇒ A decisão é uma função pura: o auto-teste prova-a **sem rede e sem
    chave** (é assim que os outros portões do repo se provam).
    """
    if medido.get("erro"):
        return 2, [f"a sonda nem foi tentada: {medido['erro']}"]

    if medido.get("ok"):
        return 0, [
            f"o fornecedor respondeu: {medido.get('modelo')} · "
            f"{medido.get('dim')} dims · {medido.get('ms')} ms"
        ]

    causa = str(medido.get("causa") or "desconhecido")
    codigo = medido.get("codigo")
    onde = f"{codigo}" if codigo is not None else "sem codigo"
    accao = ACCOES.get(causa, ACCOES["desconhecido"])
    return 1, [
        f"o fornecedor NAO respondeu (causa: {causa}, {onde}) — {accao}",
    ]


# --------------------------------------------------------------------------
# a CLI
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="sonda do fornecedor de embeddings")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--texto", default=TEXTO_PADRAO)
    args = ap.parse_args(argv)

    medido = medir(args.texto)
    rc, linhas = decidir(medido)

    if args.json:
        print(
            json.dumps(
                {
                    "ok": rc == 0,
                    "rc": rc,
                    "medido": medido,
                    "linhas": linhas,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return rc

    print(
        f"[embed] ok={medido.get('ok')} modelo={medido.get('modelo')} "
        f"dim={medido.get('dim')} codigo={medido.get('codigo')} "
        f"causa={medido.get('causa')}"
    )
    for linha in linhas:
        print(f"[embed] {'✅' if rc == 0 else '⛔'} {linha}")
    if medido.get("detalhe"):
        print(f"[embed]   detalhe: {medido['detalhe']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
