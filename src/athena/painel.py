"""O painel do job — o indice em numeros, no chat.

**O que e':** o componente que o `DESIGN-prod-vps-3-servicos-2-volumes.md` §1.6
descreve e marca ⛔ *"nao existe"*: o dono ve *«o indice tem N notas · idade T»*.
Sem ele, a **staleness** e' invisivel — o `/ask` serve um indice velho com cara
saudavel, que e' o modo de falha que o ADR-0002 D3 proibe.

**De onde vem cada numero (e de quem NAO vem):**

| numero | fonte | porquê |
|---|---|---|
| **N** (notas no indice) | `SELECT COUNT(*) FROM notes` no `index.sqlite` | e' o que o bot **serve** — o que o dono encontra |
| **T** (idade do indice) | o `mtime` do `index.sqlite` | a idade do que foi servido |
| **o veredito** (em dia / atras) | `health.detect_index()` | **a fonte unica** — este modulo nao reimplementa o SH-1 |
| **M** (notas no vault) | `detect_index().evidence["notes_seen"]` | o outro lado da comparacao |

⚠️ **N e M nao sao o mesmo numero, e a diferenca e' informacao.** Medido
2026-11-09: o indice tem **2428** notas e o vault tem **2427** ficheiros `.md` ⇒
um `.md` foi removido depois do ultimo reindex ⇒ o painel mostra a diferenca em
vez de a esconder.

⚠️ **O `sqlite3` simples abre o indice** (medido 2026-11-09: 24,7 ms para contar
notas + chunks + arestas num ficheiro de 142 MB) ⇒ o painel **nao** precisa do
`sqlite-vec` nem de carregar o motor.

**Spec:** docs/specs/SPEC-07-telegram-surface.md (§1, o comando `/indice`).
"""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .core import paths
from .health import detect_index


@dataclass(frozen=True)
class IndexPanel:
    """O painel, medido. `None` = *nao sei*, nunca `0` (= *zero*)."""

    #: N — as notas que o indice serve (contagem do `index.sqlite`)
    notas: int | None
    #: os trechos indexados
    chunks: int | None
    #: o indice medido (o mesmo `paths.index_path()` que o `retrieve` le)
    index_path: Path
    #: T — a idade do indice, em segundos
    idade_s: int | None
    #: o atraso do indice face a nota mais recente (negativo = mais novo)
    lag_s: int | None
    #: M — as notas `.md` que o walk do vault viu
    vault_notas: int | None
    #: o veredito do SH-1 (`True` = o indice esta' em dia)
    em_dia: bool
    #: o detalhe do veredito, tal como o SH-1 o escreve
    detalhe: str
    #: porque nao ha numeros (o indice nao existe / nao abre)
    erro: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """O painel como envelope (o mesmo formato do resto do produto)."""
        return {
            "notas": self.notas,
            "chunks": self.chunks,
            "index_path": str(self.index_path),
            "idade_s": self.idade_s,
            "lag_s": self.lag_s,
            "vault_notas": self.vault_notas,
            "em_dia": self.em_dia,
            "detalhe": self.detalhe,
            "erro": self.erro,
        }

    def linhas(self) -> list[str]:
        """O painel em linhas de chat (Markdown do Telegram)."""
        if self.notas is None:
            return [
                "**o índice não existe** — não há nada que o bot sirva",
                f"- `{self.index_path}`",
                f"- {self.detalhe}",
            ]
        linhas = [
            f"**o índice tem {self.notas} notas · idade {duracao(self.idade_s)}**",
            f"- `{self.index_path.name}` · {self.chunks} chunks",
        ]
        if self.vault_notas is not None:
            linhas.append(f"- vault: {self.vault_notas} {_plural('nota', self.vault_notas)} `.md`")
        if self.lag_s is not None and self.lag_s > 0:
            linhas.append(f"- ⚠️ o índice está {duracao(self.lag_s)} **atrás** da nota mais recente")
        linhas.append(f"- {'✅' if self.em_dia else '⚠️'} {self.detalhe}")
        return linhas

    def texto(self) -> str:
        return "\n".join(self.linhas())


def _plural(termo: str, n: int) -> str:
    """`1 nota` · `2 notas` — o portugues nao aceita «1 notas»."""
    return termo if n == 1 else f"{termo}s"


def duracao(segundos: int | None) -> str:
    """A idade em texto legivel: `45 s` · `1 min 30 s` · `2 h 00 min`."""
    if segundos is None:
        return "—"
    if segundos < 60:
        return f"{segundos} s"
    if segundos < 3600:
        return f"{segundos // 60} min {segundos % 60:02d} s"
    return f"{segundos // 3600} h {(segundos % 3600) // 60:02d} min"


def _contar(index: Path) -> tuple[int | None, int | None, str | None]:
    """As notas e os trechos do indice — em modo `ro`, como o `retrieve` le.

    O `sqlite3` simples chega (medido 2026-11-09): a tabela `vec_chunk` e' uma
    virtual, mas conta-la nao e' preciso ⇒ o painel nao carrega o `sqlite-vec`.
    """
    try:
        con = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return None, None, f"o índice não abre: {type(exc).__name__}"
    try:
        notas = int(con.execute("SELECT COUNT(*) FROM notes").fetchone()[0])
        chunks = int(con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0])
    except sqlite3.Error as exc:
        return None, None, f"o índice não abre: {type(exc).__name__}"
    finally:
        con.close()
    return notas, chunks, None


def medir() -> IndexPanel:
    """Mede o painel. **Nao levanta**: um painel que falha e' um painel incerto."""
    index = paths.index_path()

    notas = chunks = None
    erro = None
    if index.exists():
        notas, chunks, erro = _contar(index)
    else:
        erro = "o índice não existe"

    # o veredito: a fonte unica (SH-1). O cache de 60 s evita repetir o walk.
    res = detect_index()
    evidencia = res.evidence or {}
    lag = evidencia.get("lag_seconds")

    idade = None
    if index.exists():
        try:
            idade = int(time.time() - index.stat().st_mtime)
        except OSError:
            idade = None

    return IndexPanel(
        notas=notas,
        chunks=chunks,
        index_path=index,
        idade_s=idade,
        lag_s=int(lag) if isinstance(lag, (int, float)) else None,
        vault_notas=evidencia.get("notes_seen"),
        em_dia=res.healed,
        detalhe=res.detail,
        erro=erro,
    )
