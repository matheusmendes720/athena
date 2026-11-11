"""A superficie da Athena no Telegram.

Os comandos: `/ask`, `/why`, `/sources`, `/stats`, `/write`.

O `/ask` e o unico que **sintetiza**: recupera do indice (BM25 + grafo),
manda os trechos para o modelo (MiniMax cloud) e devolve a resposta **com
citacao**. A citacao nao e enfeite: o grounding mecanico confere se os ids
citados existem nos trechos recuperados — se o modelo inventar um id, a
resposta sai rotulada como nao fundamentada, nao como resposta.

O `/write` **propoe**: cria um rascunho na inbox e espera o botao. Nada
entra no vault sem o dono apertar "Aprovar" (SPEC-07 da Athena).

**Spec:** docs/specs/SPEC-07-telegram-surface.md
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from telegram_channel.apps import miniapp_url
from telegram_channel.bot import Button, Reply
from telegram_channel.context import Context
from telegram_channel.render import excerpt

from . import painel, pipeline
from .answer import grounding_note, trecho
from .core import paths


async def ask(ctx: Context, args: str) -> Reply:
    """`/ask <pergunta>` — a pergunta, a resposta e a citacao."""
    question = (args or "").strip()
    if not question:
        return Reply(text="Uso: `/ask <pergunta>`")

    # A MESMA pipeline das duas superficies (ADR-0039 D1): intake -> plan ->
    # retrieve -> sintese -> grounding -> journal. O Telegram **adapta o
    # formato**; nao orquestra.
    out = pipeline.run(question)
    session = ctx.session
    session.turns += 1
    session.last_question = question
    session.degraded = list(out.turn.degraded)

    if not out.answer.passages:
        return Reply(text=(
            "Não achei nada no vault para essa pergunta.\n"
            f"_degradado: {', '.join(out.turn.degraded) or 'nenhum'}_"
        ))

    passages = out.answer.passages
    session.last_candidates = [p.as_dict() for p in passages]
    # o rank de cada braco vem do **turno** — o mesmo registo que o journal
    # gravou (o /why e o gate leem a mesma fonte).
    _ranks = out.turn.candidates[: len(passages)]
    session.last_ranks = [
        {"id": p.id, "note": p.note, "fused": p.fused, "graph": p.from_graph,
         "rank_bm25": c.get("rank_bm25"), "rank_dense": c.get("rank_dense"),
         "rank_graph": c.get("rank_graph")}
        for p, c in zip(passages, _ranks, strict=True)
    ]
    # o turno completo — o `/why` le o MESMO registo que o journal gravou
    session.extra["last_turn"] = out.turn.to_dict()

    res = out.answer
    total_ms = float(out.turn.cost.get("ms") or 0)
    session.last_latency_ms = total_ms
    session.degraded = list(res.degraded)

    if res.error:
        # sem modelo: devolve os trechos, sem fingir resposta
        linhas = "\n".join(f"[{p.id}] {p.note}" for p in passages)
        session.last_sources = [p.as_dict() for p in passages]
        art = ctx.store.publish("athena.passages",
                                f"# {question}\n\n{linhas}\n\n"
                                + "\n\n".join(f"## {p.note}\n{trecho(p)}" for p in passages),
                                {"question": question, "ns": "athena"})
        return Reply(
            text=(f"⚠️ sem síntese ({res.error}) — os trechos recuperados:\n{linhas}\n"
                  f"_recuperação em {total_ms:.0f} ms_"),
            artifact_id=art.id,
            artifact_kind="trechos",
            miniapp_url=miniapp_url(ctx.config.miniapp_base, "athena", art.id),
        )

    answer_text = res.text
    ok = res.grounded
    sources = res.sources
    session.last_answer = answer_text
    session.last_sources = [{"id": p.id, "note": p.note, "snippet": p.snippet}
                             for p in sources]

    art = ctx.store.publish("athena.answer",
                            f"# {question}\n\n{answer_text}\n\n## Trechos\n"
                            + "\n\n".join(f"### [{p.id}] {p.note}\n{trecho(p)}"
                                          for p in passages),
                            {"question": question, "ns": "athena", "grounded": ok})

    nota = grounding_note(res)
    header = f"\n\n{nota}" if nota else ""
    if not out.written:
        # o journal e best-effort: a resposta sai, mas o TURNO nao ficou
        # registado — e isso diz-se (ADR-0040 D9).
        header += f"\n\n⚠️ _turno não registado no journal: {out.write_error or 'erro desconhecido'}_"
    body = f"{answer_text}{header}\n\n**Fontes**\n" + "\n".join(
        f"`[{p.id}]` {p.note}" for p in sources
    )

    # S6: o dono marca a resposta — o sinal entra no log append-only e
    # pesa no re-rank (penaliza o "errado", expande o "incompleto").
    fb_action = ctx.registry.create(
        kind="athena.feedback",
        chat_id=ctx.chat_id,
        user_id=ctx.user_id,
        summary=question[:80],
        payload={"notes": [p.note for p in passages], "query": question},
        salt=question[:80],
    )
    return Reply(
        text=body,
        buttons=[[
            Button(label="👎 errado", callback_data=f"fb:{fb_action.id}:wrong"),
            Button(label="🧩 incompleto", callback_data=f"fb:{fb_action.id}:incomplete"),
        ]],
        artifact_id=art.id,
        artifact_kind="resposta",
        miniapp_url=miniapp_url(ctx.config.miniapp_base, "athena", art.id),
    )


async def why(ctx: Context, args: str) -> Reply:
    """`/why` — o turno inteiro: o plano, o rank de cada braco e o veredito.

    Le o **mesmo** registo que o journal gravou (nao uma copia em memoria):
    o que o dono ve e o que o gate prova.
    """
    turn = ctx.session.extra.get("last_turn")
    if not turn:
        return Reply(text="Ainda não houve busca nesta sessão. Use `/ask <pergunta>`.")

    plan = turn.get("plan") or {}
    grafo = turn.get("grounding") or {}
    sub = turn.get("subgraph") or {}

    linhas = [
        f"**turno** `{turn.get('turn_id')}` · intent `{turn.get('intent')}`",
        f"**plano** arms: {'+'.join(plan.get('arms') or [])} · k: {plan.get('k')}"
        f" · pesos: {', '.join(str(w) for w in (plan.get('weights') or []))}"
        f" · saltos: {plan.get('hops')}",
        f"**grafo** {sub.get('notes_reached', 0)} nota(s) alcançada(s) ·"
        f" {sub.get('edges_traversed', 0)} aresta(s) percorrida(s)"
        + (" · ⚠️ teto atingido" if sub.get("hub_capped") else ""),
        f"**grounding** `{grafo.get('verdict')}` (nível `{grafo.get('level')}`)"
        f" · cobertura {grafo.get('coverage')}",
    ]

    cands = turn.get("candidates") or []
    if cands:
        linhas.append("")
        linhas.append("**candidatos** (rank por braco)")
        for i, c in enumerate(cands[:6], start=1):
            bracos = [f"{arm}#{c.get(f'rank_{arm}')}"
                      for arm in ("bm25", "dense", "graph") if c.get(f"rank_{arm}")]
            score = float(c.get("fused") or 0.0)
            linhas.append(f"{i}. `{c.get('note')}` — {score:.5f}"
                          f" ({', '.join(bracos) or 'sem braco'})")

    hashes = [e for e in (turn.get("evidence") or []) if e.get("evidence_hash")]
    if hashes:
        linhas.append("")
        linhas.append("**versão lida** (sha256 do trecho)")
        for e in hashes[:6]:
            linhas.append(f"- `{e.get('anchor')}` · `{e.get('evidence_hash')}`")

    return Reply(text="\n".join(linhas))


async def sources(ctx: Context, args: str) -> Reply:
    """`/sources` — as notas citadas na ultima resposta."""
    session = ctx.session
    if not session.last_sources:
        return Reply(text="Sem fontes ainda (use `/ask`).")
    linhas = "\n".join(f"`[{s['id']}]` {s['note']}" for s in session.last_sources)
    return Reply(text=f"**Fontes da última resposta**\n{linhas}")


async def stats(ctx: Context, args: str) -> Reply:
    """`/stats` — latencia, bracos, degradacoes, turnos e o `grounding_rate`."""
    session = ctx.session
    linhas = [
        f"turnos nesta sessão: **{session.turns}**",
        f"última latência (recuperação+síntese): **{session.last_latency_ms:.0f} ms**",
        f"degradado: **{', '.join(session.degraded) or 'nenhum'}**",
        f"fontes da última resposta: **{len(session.last_sources)}**",
    ]
    if session.last_ranks:
        grafo = sum(1 for r in session.last_ranks if r["graph"])
        linhas.append(f"braços: bm25 + grafo ({grafo} nota(s) vinda(s) do grafo)")
    # SPEC-04 checkbox 4: a taxa de grounding da janela, lida do journal.
    janela = pipeline.grounding_window()
    if janela.get("judged"):
        linhas.append(
            f"grounding (últimos {janela['judged']} turnos julgados, nível "
            f"`{janela['level']}`): **{janela['rate']:.0%}** das respostas "
            f"sustentadas · cobertura média **{janela['coverage']:.0%}**"
        )
    else:
        linhas.append("grounding: **sem janela** (nenhum turno julgado no journal)")
    return Reply(text="**Estatísticas**\n" + "\n".join(linhas))


async def indice(ctx: Context, args: str) -> Reply:
    """`/indice` — o painel do job: o indice tem N notas e idade T.

    A **staleness** deixa de ser invisivel: o dono ve o numero que o bot
    serve, a idade do que serviu, e o veredito do SH-1 (o indice esta' atras
    da nota mais recente?). Sem este comando, um indice velho servia com cara
    saudavel (ADR-0002 D3).
    """
    return Reply(text=painel.medir().texto())


# --------------------------------------------------------------------- write
DRAFT_DIR = "_athena/inbox"


def _draft_path(title: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9 _-]", "", title).strip().replace(" ", "-")[:60] or "rascunho"
    return paths.vault_root() / DRAFT_DIR / f"{safe}.md"


async def write(ctx: Context, args: str) -> Reply:
    """`/write <proposta>` — **propoe**; grava so depois de `/approve`."""
    text = (args or "").strip()
    if not text:
        return Reply(text="Uso: `/write <a nota que você quer>`")
    action = ctx.registry.create(
        kind="athena.write",
        chat_id=ctx.chat_id,
        user_id=ctx.user_id,
        summary=excerpt(text, 80),
        payload={"text": text},
        salt=text[:80],
    )
    return Reply(
        text=("📝 **rascunho proposto**\n"
              f"_{excerpt(text, 300)}_\n\n"
              "Aprovar grava em `" + DRAFT_DIR + "/` (não no vault)."),
        buttons=[[
            Button(label="✅ Aprovar", callback_data=f"hil:{action.id}:yes"),
            Button(label="❌ Rejeitar", callback_data=f"hil:{action.id}:no"),
        ], [
            Button(label="🗂 abrir no app", web_app_url=miniapp_url(
                ctx.config.miniapp_base, "athena", None, action.id)),
        ]],
    )


async def feedback(ctx: Context, action: Any, verdict: str) -> Reply:
    """Efeito do botao de feedback (S6): o sinal entra no log append-only.

    O sinal **nao** reescreve nada: ele vai para
    `athena/memory/feedback.jsonl` (append-only) e o retrieve passa a pesar
    o "errado" e a expandir o "incompleto".
    """
    from . import feedback as fb_mod

    notes = list(action.payload.get("notes") or [])
    query = str(action.payload.get("query") or "")
    if verdict not in fb_mod.VERDICTS:
        return Reply(text=f"⚠️ veredito invalido: `{verdict}`.")
    if not notes:
        return Reply(text="⚠️ essa resposta nao tem fontes para marcar.")
    fb_mod.record(verdict, notes, query=query, source="telegram")
    feats = fb_mod.write_features()
    return Reply(text=(f"✅ anotado: **{verdict}** em {len(notes)} fonte(s).\n"
                       f"_o re-rank ja pesa o sinal (o indice e o vault seguem intactos)._"
                       + (f"\n_expansao: {len(feats.get('expand') or [])} nota(s)._")))


async def approved(ctx: Context, action: Any) -> Reply | None:
    """Efeito de `/write` aprovado: grava o rascunho na inbox do vault."""
    text = (action.payload.get("text") or "").strip()
    if not text:
        return None
    path = _draft_path(text)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.write_text(path.read_text(encoding="utf-8") + "\n\n" + text + "\n", encoding="utf-8")
    else:
        path.write_text(text + "\n", encoding="utf-8")
    ctx.registry.mark_done(action.id)
    return Reply(text=f"✅ rascunho gravado: `{path}`")
