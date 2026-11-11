"""Auto-cura: as 4 superficies que podem cair.

Cada superficie tem DETECTOR -> REPARO -> PROVA.

**O mandato desta spec (C-2):** cada detector mede o **plano de dados**, nao a
superficie. *Um check que mede superficie e' pior que nenhum check* — porque da'
um verde falso. Este ficheiro nasceu exactamente por causa desse erro: em
2026-11-09 o `--check` do canal dizia "🟢 sintese MiniMax: disponivel" (a chave
existia, com 125 chars) enquanto a chamada devolvia `invalid api key`. O check
media a presenca do segredo; ninguem tinha medido a chamada.

**Semantica de `healed`** (que o nome nao deixa obvia):

| valor | quer dizer |
|---|---|
| `healed=True` | a superficie esta **saudavel** — nada a fazer |
| `healed=False` | a superficie esta **doente** — e' o gatilho do reparo |

O `Turn.healing` leva as superficies com `healed=False`, que e' o que o
`turn.schema.json` espera no `enum` (`SH-1`..`SH-4`).

SH-3 tem uma armadilha medida: o watchdog relanca o headless noutra porta, mas
a rota do `tailscale serve` NAO acompanha => 502 silencioso com o servidor vivo
no PC. Por isso a porta e PINADA e a rota e VERIFICADA — e a classificacao
(405 = vida, 401 = token, 502 = rota stale) vive no `core.mcp.probe_mcp`, nao
aqui, para nao haver duas verdades.

**Spec:** docs/specs/SPEC-06-health-selfhealing.md
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from .core import doctor, mcp, paths


class Surface(StrEnum):
    """As 4 superficies de falha."""

    SH1_INDEX = "SH-1"   # indice velho
    SH2_DENSE = "SH-2"   # braco denso caiu
    SH3_TRANSPORT = "SH-3"  # transporte MCP caiu
    SH4_QUALITY = "SH-4"  # qualidade desabou


@dataclass
class HealResult:
    """O que a auto-cura fez."""

    surface: Surface
    healed: bool
    detail: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------- afinacao

#: SH-1 — um indice mais velho que a nota mais recente esta' desactualizado.
#: A tolerancia existe porque o `mtime` de uma nota muda ao gravar e o reindex
#: pode estar a correr: sem ela, um turno durante a indexacao acusaria falha.
SH1_TOLERANCE_S = 300

#: SH-1 — o walk do vault e' caro num vault no Drive, e a deteccao nao precisa
#: de precisao ao segundo. O cache evita repetir o walk em cada turno.
SH1_CACHE_TTL_S = 60.0

#: SH-2 — a fraccao minima de chunks que tem de ter vector para o braco valer.
#: Abaixo disto o denso devolveria vizinhos de uma amostra, o que e' pior que
#: nao ter denso: o RRF fundiria um braco enviesado como se fosse um braco.
SH2_MIN_COVERAGE = 0.50

#: SH-4 — a janela e o piso da taxa. Q3 da spec fica decidida assim: a janela
#: e' de 32 turnos julgados (nao 50) para reagir mais cedo, e o piso e' 0.30 —
#: abaixo disto a maioria das respostas nao esta' sustentada.
SH4_WINDOW = 32
SH4_MIN_RATE = 0.30

_sh1_cache: tuple[str, float, HealResult] | None = None

#: directorios que nao sao conhecimento (o equivalente ao `.stignore`)
_SKIP_DIRS = frozenset({
    "node_modules", "__pycache__", ".git", ".obsidian", ".stfolder",
    ".stversions", ".trash", ".smart-env", ".makemd", ".space", ".claudian",
})


# ------------------------------------------------------------------- SH-1 indice


def _newest_note_mtime(root: Path) -> tuple[float, int]:
    """O `mtime` mais recente entre as notas do vault, e quantas foram vistas.

    Usa `os.scandir` e nao `os.walk` + `os.stat`: no Windows o `DirEntry`
    traz os metadados do proprio `FindFirstFile`, portanto `entry.stat()` nao
    faz uma syscall por ficheiro. Medido neste vault (2.427 notas num disco do
    Google Drive): **6.859 ms** com `os.walk`+`stat` contra **~600 ms** com
    `scandir`. A diferenca e' o que torna o detector utilizavel num turno.
    """
    newest = 0.0
    seen = 0
    stack = [str(root)]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            # o estado das ferramentas nao e' conteudo: ignora-se
                            # como o .stignore faz
                            name = entry.name
                            if name.startswith(".") or name in _SKIP_DIRS:
                                continue
                            stack.append(entry.path)
                            continue
                        if not entry.name.lower().endswith(".md"):
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        mtime = entry.stat(follow_symlinks=False).st_mtime
                    except OSError:
                        continue
                    seen += 1
                    if mtime > newest:
                        newest = mtime
        except OSError:
            continue
    return newest, seen


def detect_index() -> HealResult:
    """SH-1 — o indice e' mais velho que o vault?

    Mede o **plano de dados**: o `mtime` do ficheiro do indice contra o `mtime`
    da nota mais recente. Nao pergunta "o reindex correu?" (superficie) —
    pergunta "o indice reflecte o vault?" (dados).
    """
    global _sh1_cache
    now = time.time()
    cache_key = f"{paths.vault_root()}|{paths.index_path()}"
    if (
        _sh1_cache is not None
        and _sh1_cache[0] == cache_key
        and now - _sh1_cache[1] < SH1_CACHE_TTL_S
    ):
        return _sh1_cache[2]

    index = paths.index_path()
    vault = paths.vault_root()
    evidence: dict[str, Any] = {"index": str(index), "vault": str(vault)}

    if not index.exists():
        result = HealResult(
            Surface.SH1_INDEX, False,
            "o indice nao existe — sem indice a recuperacao nao devolve nada",
            evidence,
        )
        _sh1_cache = (cache_key, now, result)
        return result
    if not vault.exists():
        result = HealResult(
            Surface.SH1_INDEX, False,
            f"a raiz do vault nao existe ({vault}) — o indice nao pode ser comparado",
            evidence,
        )
        _sh1_cache = (cache_key, now, result)
        return result

    index_mtime = index.stat().st_mtime
    try:
        newest, seen = _newest_note_mtime(vault)
    except OSError as exc:
        result = HealResult(
            Surface.SH1_INDEX, False, f"walk do vault falhou: {type(exc).__name__}", evidence
        )
        _sh1_cache = (cache_key, now, result)
        return result

    lag = newest - index_mtime
    evidence.update({
        "index_mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(index_mtime)),
        "newest_note_mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(newest)),
        "lag_seconds": round(lag),
        "notes_seen": seen,
        "tolerance_seconds": SH1_TOLERANCE_S,
    })

    if seen == 0:
        result = HealResult(
            Surface.SH1_INDEX, False, "nenhuma nota encontrada no vault", evidence
        )
    elif lag > SH1_TOLERANCE_S:
        result = HealResult(
            Surface.SH1_INDEX, False,
            f"o indice esta {round(lag)}s atras da nota mais recente "
            f"(tolerancia {SH1_TOLERANCE_S}s) — reindex incremental",
            evidence,
        )
    else:
        result = HealResult(
            Surface.SH1_INDEX, True,
            f"indice em dia (atraso {round(max(0, lag))}s, {seen} notas)",
            evidence,
        )
    _sh1_cache = (cache_key, now, result)
    return result


# --------------------------------------------------------------- SH-2 braco denso


def detect_dense() -> HealResult:
    """SH-2 — o braco denso consegue servir?

    Mede o **plano de dados**: quantos chunks tem vector gravado, e se o modulo
    `vec0` carrega. Um `vec_chunk` com 0 linhas e' o estado medido em
    2026-11-09 — o indice declara a tabela mas nunca recebeu um vector.
    """
    import sqlite3

    index = paths.index_path()
    evidence: dict[str, Any] = {"index": str(index)}
    if not index.exists():
        return HealResult(Surface.SH2_DENSE, False, "sem indice: o denso nao tem onde ler",
                          evidence)

    try:
        con = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return HealResult(Surface.SH2_DENSE, False, f"abrir o indice: {exc}", evidence)

    try:
        try:
            chunks = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        except sqlite3.Error as exc:
            return HealResult(Surface.SH2_DENSE, False, f"contar chunks: {exc}", evidence)
        evidence["chunks"] = chunks

        module_ok = True
        try:
            import sqlite_vec  # type: ignore[import-untyped]

            con.enable_load_extension(True)
            sqlite_vec.load(con)
            con.enable_load_extension(False)
        except Exception as exc:
            module_ok = False
            evidence["vec_module_error"] = f"{type(exc).__name__}: {exc}"

        evidence["vec0_module"] = module_ok
        vectors = 0
        if module_ok:
            try:
                vectors = con.execute("SELECT COUNT(*) FROM vec_chunk").fetchone()[0]
            except sqlite3.Error as exc:
                evidence["vec_chunk_error"] = str(exc)
        evidence["vectors"] = vectors

        coverage = (vectors / chunks) if chunks else 0.0
        evidence["coverage"] = round(coverage, 4)
        evidence["min_coverage"] = SH2_MIN_COVERAGE

        if not module_ok:
            return HealResult(
                Surface.SH2_DENSE, False,
                "o modulo vec0 nao carrega — o denso nao pode servir",
                evidence,
            )
        if vectors == 0:
            return HealResult(
                Surface.SH2_DENSE, False,
                f"vec_chunk tem 0 linhas de {chunks} chunks — nenhum vector gravado; "
                "o RRF funde duas fontes em vez de tres",
                evidence,
            )
        if coverage < SH2_MIN_COVERAGE:
            return HealResult(
                Surface.SH2_DENSE, False,
                f"so {coverage:.0%} dos chunks tem vector (piso {SH2_MIN_COVERAGE:.0%}) — "
                "o denso devolveria vizinhos de uma amostra enviesada",
                evidence,
            )
        return HealResult(
            Surface.SH2_DENSE, True,
            f"denso operacional: {vectors} vectores para {chunks} chunks ({coverage:.0%})",
            evidence,
        )
    finally:
        con.close()


# ------------------------------------------------------------- SH-3 transporte MCP


def detect_transport(url: str | None = None, token: str | None = None) -> HealResult:
    """SH-3 — o transporte MCP responde?

    Manda um POST `initialize` e usa a classificacao do `core.mcp` — a mesma
    que o `doctor` usa, para nao haver duas verdades sobre o que e' "502".

    ⚠️ `usable` (nao `ok`): um 401 prova que o servico esta' de pe, mas nao
    serve uma resposta. Contar o 401 como saude foi o erro que a spec lista.

    ⚠️ **O token e' obrigatorio — correcao de 2026-11-09.** A sonda sem
    `Authorization` recebe **401** de um servidor que esta' sao: medido, o
    `state.json` do silo tem o bearer certo e a mesma URL responde **200**
    com ele. O detector mandava "renovar o bearer" — mas o bearer nunca
    tinha sido enviado. A origem canonica e' `doctor.load_mcp_token()`
    (env -> `ATHENA_MCP_TOKEN_FILE` -> `state.json` -> `mcpTransport.bearerToken`);
    o valor nao e' impresso, so' o facto de ter sido enviado.
    """
    target = url or paths.mcp_url()
    sent = (token or "").strip() or doctor.load_mcp_token()
    probe = mcp.probe_mcp(target, token=sent)
    evidence = {
        "url": target,
        "verdict": probe.verdict,
        "http_status": probe.http_status,
        "ok": probe.ok,
        "usable": probe.usable,
        "pinned_port": paths.mcp_port(),
        "com_token": bool(sent),
    }
    if probe.usable:
        return HealResult(Surface.SH3_TRANSPORT, True, f"canal vivo: {probe.detail}", evidence)
    if probe.verdict == mcp.TOKEN and not sent:
        # 401 SEM token nao e' "bearer errado": e' "nao ha bearer". O reparo
        # e' otro — renovar um bearer que existe seria caçar o problema errado.
        repair = (
            "nao ha bearer para enviar: o token nao foi encontrado "
            "(env -> ATHENA_MCP_TOKEN_FILE -> knowledge/logs/state.json)"
        )
    else:
        repair = {
            mcp.TOKEN: "o servico esta de pe: renovar o bearer, nao relancar o processo",
            mcp.STALE_ROUTE: "reaplicar a rota (a porta e' pinada em "
                             f"{paths.mcp_port()}); relancar nao repara o 502",
            mcp.WRONG_METHOD: "sinal de vida: o endpoint e' POST, nao GET",
            mcp.DOWN: "relancar o headless na porta pinada e verificar a rota",
            mcp.UNKNOWN: "classificar antes de reparar (nao reparar a cegas)",
        }.get(probe.verdict, "classificar antes de reparar")
    return HealResult(
        Surface.SH3_TRANSPORT, False, f"{probe.verdict}: {probe.detail} -> {repair}", evidence
    )


# ------------------------------------------------------------------ SH-4 qualidade


def detect_quality(window: int = SH4_WINDOW, min_rate: float = SH4_MIN_RATE) -> HealResult:
    """SH-4 — a taxa de grounding da janela caiu?

    Le o **journal** (o que ficou gravado), nao um contador em memoria. Um
    journal ilegivel levanta `healed=False` com o motivo — devolver "0%" seria
    dizer "o gate reprovou tudo" quando o que houve foi "nao consegui ler".
    """
    from .core.memory import TurnsJournal
    from .grounding import rate

    evidence: dict[str, Any] = {"window": window, "min_rate": min_rate}
    journal = paths.turns_path()
    evidence["journal"] = str(journal)
    try:
        turns = TurnsJournal(journal).read_all()
    except Exception as exc:
        return HealResult(
            Surface.SH4_QUALITY, False,
            f"journal ilegivel ({type(exc).__name__}): nao da' para medir a qualidade",
            evidence,
        )

    stats = rate(turns, window=window)
    evidence.update(stats)
    judged = int(stats.get("judged") or 0)
    if judged == 0:
        return HealResult(
            Surface.SH4_QUALITY, True,
            f"sem turnos julgados na janela (total {len(turns)}) — nada a avaliar",
            evidence,
        )
    current = float(stats.get("rate") or 0.0)
    if current < min_rate:
        return HealResult(
            Surface.SH4_QUALITY, False,
            f"grounding {current:.0%} abaixo do piso {min_rate:.0%} em {judged} turnos — "
            "degradar e, persistindo, admitir",
            evidence,
        )
    return HealResult(
        Surface.SH4_QUALITY, True,
        f"grounding {current:.0%} em {judged} turnos julgados (piso {min_rate:.0%})",
        evidence,
    )


# ------------------------------------------------------------------------ porta


def detect(surface: Surface) -> HealResult:
    """Detecta a falha de uma superficie, medindo o plano de dados.

    Nunca levanta: uma excepcao dentro de um detector nao pode derrubar o turno.
    O que ela pode fazer e' virar `healed=False` com o motivo — que e' o que o
    reparo precisa de saber.
    """
    try:
        if surface is Surface.SH1_INDEX:
            return detect_index()
        if surface is Surface.SH2_DENSE:
            return detect_dense()
        if surface is Surface.SH3_TRANSPORT:
            return detect_transport()
        if surface is Surface.SH4_QUALITY:
            return detect_quality()
        return HealResult(surface, False, f"superficie desconhecida: {surface!r}", {})
    except Exception as exc:
        return HealResult(
            surface, False, f"o detector falhou: {type(exc).__name__}: {exc}",
            {"error": type(exc).__name__},
        )


def detect_all() -> list[HealResult]:
    """As quatro superficies, cada uma isolada das outras."""
    return [detect(s) for s in Surface]


def healing_labels(results: list[HealResult] | None = None) -> list[str]:
    """Os rotulos que o `Turn.healing` leva — so as superficies doentes."""
    items = results if results is not None else detect_all()
    return [r.surface.value for r in items if not r.healed]


# ==================================================================== os reparos
#
# **A Fase 2b.** Os detectores medem; os reparos **agiem**; e a prova de um
# reparo e' a **re-medicao** — nunca a promessa de que o reparo fez o que
# devia. Um reparo sem re-medicao e' uma declaracao.
#
# | superficie | reparo | cura? |
# |---|---|---|
# | SH-1 indice | reindex (orcado) | sim, se o reindex correr |
# | SH-2 denso | desligar o denso e rotular | **nao** — contem o sintoma |
# | SH-3 transporte | o gancho do silo | sim, se o gancho funcionar |
# | SH-4 qualidade | degradar e, persistindo, admitir | **nao** — a qualidade volta sozinha |
#
# ⚠️ **Um reparo que nao consegue curar diz que nao curou.** O `healed=False`
# com "conter o sintoma" e' mais util que um "reparado" que nao reparou.

#: o custo medido de um rebuild completo (2026-11-09): 138 s para 2 428 notas.
REINDEX_COST_S = 138.0

#: quantas janelas seguidas de grounding baixo antes de **admitir** que a
#: qualidade caiu (a SPEC-06: "degrada e, persistindo, admite").
QUALITY_ADMIT_AFTER = 3

#: onde vive o streak da qualidade (estado de maquina, fora do git).
#: `ATHENA_QUALITY_STATE` redirecciona-o (mesma valvula do journal e do M4:
#: a suite nao le nem escreve no estado do dono).
_QUALITY_STATE_FILE = "health-quality.json"


def _quality_state_path() -> Path:
    return paths.quality_state_path()


def _read_quality_state() -> dict[str, Any]:
    try:
        data = json.loads(_quality_state_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_quality_state(data: dict[str, Any]) -> None:
    try:
        p = _quality_state_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass  # o streak e' um extra; nunca o motivo de uma falha


def _note_quality(result: HealResult) -> None:
    """Conta as janelas seguidas de qualidade baixa (o "persistindo")."""
    state = _read_quality_state()
    streak = int(state.get("streak") or 0)
    if result.healed:
        streak = 0
    else:
        streak += 1
    state.update({
        "streak": streak,
        "rate": float(result.evidence.get("rate") or 0.0),
        "min_rate": float(result.evidence.get("min_rate") or SH4_MIN_RATE),
        "updated": time.time(),
    })
    _write_quality_state(state)


def quality_admission() -> str:
    """A admissão de que a qualidade caiu — ou "" se ainda nao persistiu.

    A SPEC-06: *"degrada e, persistindo, admite"*. A degradação é o rótulo
    `grounding` no envelope; a **admissão** é o texto que diz o que está a
    acontecer, para o canal o poder mostrar.
    """
    state = _read_quality_state()
    streak = int(state.get("streak") or 0)
    if streak < QUALITY_ADMIT_AFTER:
        return ""
    rate = float(state.get("rate") or 0.0)
    floor = float(state.get("min_rate") or SH4_MIN_RATE)
    return (
        f"a qualidade do retrieval caiu: grounding {rate:.0%} abaixo do piso "
        f"{floor:.0%} em {streak} janelas seguidas"
    )


# ------------------------------------------------------------------ os 4 reparos


def repair_index(result: HealResult, builder=None) -> HealResult:
    """SH-1 — reindexar o indice velho.

    O motor so tem `build()` (rebuild completo). Um rebuild dentro de um turno
    e' uma recusa de servico ⇒ o reparo e' **orcado**:
    `ATHENA_HEAL_REINDEX_BUDGET_S` (por omissao 0 = nao reindexar no processo).
    Sem orcamento, o reparo diz quanto custa e nao mente.

    A SPEC-06 Q1 ("o reindex roda no processo do bot ou num watcher?") e' uma
    decisao de **implementacao** ⇒ a resposta aqui e' **watcher**: o processo
    do turno nao paga um rebuild de 138 s.
    """
    budget = float(os.environ.get("ATHENA_HEAL_REINDEX_BUDGET_S") or 0)
    evidence = dict(result.evidence)
    evidence["budget_s"] = budget
    evidence["custo_estimado_s"] = REINDEX_COST_S
    if budget < REINDEX_COST_S:
        return HealResult(
            Surface.SH1_INDEX, False,
            f"o reindex custa ~{REINDEX_COST_S:.0f}s e o orcamento e' {budget:.0f}s: "
            "pede o reindex ao watcher (a SPEC-06 Q1 responde 'watcher')",
            evidence,
        )
    if builder is None:
        from . import retrieve

        engine = retrieve.load_engine()
        builder = getattr(engine, "build", None) if engine else None
    if builder is None:
        return HealResult(
            Surface.SH1_INDEX, False,
            "o motor nao esta carregado: o reindex e' impossivel",
            evidence,
        )
    try:
        builder()
    except Exception as exc:  # um reparo que falha nao derruba o turno
        return HealResult(
            Surface.SH1_INDEX, False,
            f"o reindex falhou: {type(exc).__name__}: {exc}",
            evidence,
        )
    after = detect_index()
    evidence.update({f"apos_{k}": v for k, v in after.evidence.items()})
    return HealResult(
        Surface.SH1_INDEX, after.healed,
        f"reindex feito — {after.detail}" if after.healed
        else f"reindex feito mas o indice continua velho: {after.detail}",
        evidence,
    )


def repair_dense(result: HealResult) -> HealResult:
    """SH-2 — desligar o braco denso e **rotular** a resposta.

    O denso nao se cura: um indice sem vectores continua sem vectores. O que se
    faz e' **conter**: o turno deixa de pagar o embedder (que e' o que esta a
    falhar) e a resposta sai com `degraded: ["dense"]` — o rotulo ja existe no
    `retrieve`: o braco que nao dispara e' o braco que degrada.
    """
    from . import retrieve

    reason = result.detail
    retrieve.disable_dense(reason)
    after = detect_dense()
    evidence = dict(result.evidence)
    evidence["denso_desligado"] = True
    evidence["motivo"] = reason
    return HealResult(
        Surface.SH2_DENSE, after.healed,
        f"denso desligado — {reason}; a resposta sai rotulada degraded: dense"
        if not after.healed else f"denso ja' sao: {after.detail}",
        evidence,
    )


def repair_transport(result: HealResult, hook=None) -> HealResult:
    """SH-3 — o gancho do silo.

    O reparo do transporte **nao e' do produto**: o headless e' do silo
    (`knowledge/`), e quem sabe relanca-lo, reaplicar a rota ou rodar o bearer
    e' o dono. O que a Athena pode fazer e' **executar o gancho que o dono
    configurou** (`ATHENA_REPAIR_MCP_CMD`) e **provar** pela re-sonda.

    Sem gancho configurado, o reparo nomeia a accao e fica vermelho: mandar
    "renovar o bearer" sem o bearer seria a mesma mentira de antes.
    """
    evidence = dict(result.evidence)
    cmd = hook if hook is not None else os.environ.get("ATHENA_REPAIR_MCP_CMD")
    if not cmd:
        return HealResult(
            Surface.SH3_TRANSPORT, False,
            f"{result.detail} — sem gancho configurado (ATHENA_REPAIR_MCP_CMD): "
            "o reparo do transporte e' do dono",
            evidence,
        )
    evidence["gancho"] = cmd
    try:
        import shlex
        import subprocess

        # ⚠️ `shlex.split` em modo POSIX **come as barras** de um caminho
        # Windows (`C:\Python314\python.exe` -> `C:Python314python.exe`) ⇒ o
        # gancho rebentava com FileNotFoundError. Medido 2026-11-09.
        argv = shlex.split(cmd, posix=(os.name != "nt"))
        proc = subprocess.run(
            argv, capture_output=True, text=True, timeout=60, check=False
        )
        evidence["gancho_rc"] = proc.returncode
    except Exception as exc:  # um reparo que rebenta vira healed=False com o motivo
        evidence["gancho_erro"] = f"{type(exc).__name__}: {exc}"
        return HealResult(
            Surface.SH3_TRANSPORT, False,
            f"o gancho de reparo falhou: {type(exc).__name__}: {exc}",
            evidence,
        )
    after = detect_transport()
    evidence.update({f"apos_{k}": v for k, v in after.evidence.items()})
    return HealResult(
        Surface.SH3_TRANSPORT, after.healed,
        f"gancho executado — {after.detail}" if after.healed
        else f"o gancho correu mas o transporte continua de pe: {after.detail}",
        evidence,
    )


def repair_quality(result: HealResult) -> HealResult:
    """SH-4 — degradar e, persistindo, admitir.

    A qualidade nao se repara: ou a grounding sobe, ou nao sobe. O reparo e'
    de **rotulo**: enquanto a taxa estiver abaixo do piso a resposta sai
    degradada, e se persistir (varias janelas seguidas) o sistema **admite**
    que a qualidade caiu (`quality_admission()`).
    """
    evidence = dict(result.evidence)
    admission = quality_admission()
    evidence["admissao"] = admission
    return HealResult(
        Surface.SH4_QUALITY, False,
        f"{result.detail} — degradado; {admission}" if admission
        else f"{result.detail} — degradado; ainda nao persiste para admitir",
        evidence,
    )


_REPAIRS = {
    Surface.SH1_INDEX: repair_index,
    Surface.SH2_DENSE: repair_dense,
    Surface.SH3_TRANSPORT: repair_transport,
    Surface.SH4_QUALITY: repair_quality,
}


def heal(surface: Surface) -> HealResult:
    """Detecta, repara se preciso, e **re-mede**. A prova e' a re-medicao.

    Nunca levanta: uma excepcao dentro de um reparo vira `healed=False` com o
    motivo — o turno continua, e o motivo fica no `healing`.
    """
    before = detect(surface)
    if before.healed:
        _note_quality(before)
        if surface is Surface.SH2_DENSE:
            # o braco que voltou a sao volta a ligar — um desligamento e' um
            # estado do detector, nao uma sentenca
            from . import retrieve

            retrieve.enable_dense()
        return before
    try:
        after = _REPAIRS[surface](before)
    except Exception as exc:  # um reparo que rebenta vira healed=False com o motivo
        after = HealResult(
            surface, False,
            f"o reparo falhou: {type(exc).__name__}: {exc}",
            {"erro": type(exc).__name__},
        )
    _note_quality(after)
    return after


def heal_all() -> list[HealResult]:
    """As quatro superficies, cada uma **reparada** e **re-medida**."""
    return [heal(s) for s in Surface]
