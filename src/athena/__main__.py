"""CLI da Athena.

    athena --version
    athena validate-contracts
    athena doctor [--json]
    athena serve
    athena serve-http [--port 27210]   (a superficie HTTP, no tailnet)
    athena ask "<pergunta>"      (apos a W2)
    athena gate [--json]         (o portao da memoria — A-1, A-2, A-4)
    athena eval cases|measure|climb   (o harness que mede — FASE 2)

`doctor` e `validate-contracts` rodam em **stdlib + jsonschema**: nao importam
`aiogram`, nao tocam o vault e nao precisam do indice montado.
"""

from __future__ import annotations

import argparse
import json
import sys

from .core import contracts, doctor, paths
from .version import __version__


def _cmd_validate_contracts(args: argparse.Namespace) -> int:
    results = contracts.validate_all()
    for res in results:
        print(res.render())
    return 0 if all(r.ok for r in results) else 1


def _cmd_doctor(args: argparse.Namespace) -> int:
    rep = doctor.run_doctor()
    if args.json:
        print(
            json.dumps(
                {
                    "ok": rep.ok,
                    "checks": [
                        {
                            "name": c.name,
                            "ok": c.ok,
                            "severity": c.severity,
                            "detail": c.detail,
                        }
                        for c in rep.checks
                    ],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(rep.render())
    return 0 if rep.ok else 1


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        from .bot import run  # type: ignore[attr-defined]
    except ImportError as exc:
        print(f"bot indisponivel: {exc}", file=sys.stderr)
        print("instale as deps: pip install -e .", file=sys.stderr)
        return 2
    return int(run(dry_run=args.dry_run))


def _cmd_serve_http(args: argparse.Namespace) -> int:
    """Sobe a superficie HTTP (o canal do celular)."""
    import uvicorn

    host = getattr(args, "host", None) or "127.0.0.1"
    # Loopback por omissao: a rota publica e do tailnet (CONTRACT §1). Mas no
    # **contentor** o loopback e a propria rede do contentor ⇒ o `--host
    # 0.0.0.0` e obrigatorio la, porque a publicacao passa a ser do servidor
    # (ADR-0043 D-6) e nao do `tailscale serve` do cockpit.
    port = int(getattr(args, "port", 0) or 0) or 27210
    print(f"athena servindo em http://{host}:{port} (rota publica: /athena no tailnet)")
    uvicorn.run("athena.service:create_app", factory=True, host=host, port=port,
                log_level="info")
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    from .planner import plan_for
    from .retrieve import retrieve

    plan = plan_for(args.question, {})
    res = retrieve(args.question, plan)
    if not res.candidates:
        print("sem resultado", file=sys.stderr)
        for d in res.degraded:
            print(f"degraded: {d}", file=sys.stderr)
        return 1
    for i, c in enumerate(res.candidates, start=1):
        anchor = f"{c.note}#{c.heading}" if c.heading else c.note
        versao = f"  [{c.evidence_hash}]" if c.evidence_hash else ""
        print(f"{i:2d}. {c.fused:.5f}  {anchor}{versao}")
        if c.snippet:
            print(f"      {c.snippet[:160]}")
    if res.degraded:
        print("degraded: " + ", ".join(res.degraded), file=sys.stderr)
    return 0


def _cmd_gate(args: argparse.Namespace) -> int:
    """O portao da memoria (ADR-0040 D8): A-1, A-2 e A-4 sobre o registo real.

    Duas provas, uma verdade: aqui e a **verdade** (o journal vivo); a
    **regressao** corre na CI sobre a amostra versionada, com os mesmos testes.
    ⚠️ o portao sai **rc=1** quando nao ha prova — um gate que reprova e sai
    0 e pior do que um gate ausente.
    """
    from pathlib import Path

    from .core.memory import TurnsJournal
    from .gate import check_journal, check_ledger
    from .pipeline import journal_path

    path = Path(args.journal) if getattr(args, "journal", None) else journal_path()
    ledger = getattr(args, "ledger", None)
    expected = check_ledger(Path(ledger)) if ledger else None

    rep = check_journal(TurnsJournal(path), expected=expected)
    if getattr(args, "json", False):
        print(json.dumps(rep.as_dict(), indent=2, ensure_ascii=False))
    else:
        print(rep.render())
    return 0 if rep.ok else 1


def _cmd_alias(args: argparse.Namespace) -> int:
    """M4 — o dono ensina, esquece e lista os aliases (SPEC-05).

    `alias learn "o vault" 3_indice/00_INDICE.md` · `alias forget "o vault"` ·
    `alias list`. A remoção **não apaga** a linha: escreve um tombstone (a
    memória é append-only), e o comando diz isso em vez de fingir um DELETE.
    """
    from .core.memory import EntityMemory

    mem = EntityMemory(paths.entities_db_path())
    acao = getattr(args, "alias_cmd", None)

    if acao == "learn":
        try:
            mem.learn(args.alias, args.target)
        except ValueError as exc:
            print(f"nao aprendi: {exc}", file=sys.stderr)
            return 2
        print(f"alias `{EntityMemory.fold(args.alias)}` -> `{args.target}`")
        print(f"  em {mem.path}")
        return 0

    if acao == "forget":
        if not mem.forget(args.alias):
            print(f"nao havia alias `{EntityMemory.fold(args.alias)}`", file=sys.stderr)
            return 1
        print(f"esquecido: `{EntityMemory.fold(args.alias)}` (tombstone gravado)")
        return 0

    vivos = mem.entries()
    if not vivos:
        print(f"nenhum alias aprendido ({mem.path})")
        return 0
    largura = max(len(e["alias"]) for e in vivos)
    for e in vivos:
        print(f"{e['alias']:<{largura}}  ->  {e['target']}  [{e['source']} {e['ts'][:10]}]")
    return 0


def _cmd_paths(args: argparse.Namespace) -> int:
    print(f"repo        {paths.repo_root()}")
    print(f"vault       {paths.vault_root()}")
    print(f"mcp         {paths.mcp_url()}  (porta pinada: {paths.mcp_port()})")
    print(f"motor       {paths.motor_path()}")
    print(f"indice      {paths.index_path()}")
    print(f"memoria     {paths.memory_dir()}")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    """O harness que mede (FASE 2 do plano da Athena)."""
    from pathlib import Path

    from .core import paths
    from .eval import cases as eval_cases
    from .eval import hillclimb as eval_hillclimb
    from .eval import log as eval_log
    from .eval import profile as eval_profile
    from .eval.measure import measure as eval_measure

    action = getattr(args, "eval_action", None)
    if not action:
        print("use: athena eval cases|measure|climb", file=sys.stderr)
        return 2

    case_path = Path(args.cases) if getattr(args, "cases", None) else paths.eval_cases_path()
    if not case_path.exists():
        print(f"conjunto dourado ausente: {case_path}", file=sys.stderr)
        print("o harness mede contra o conjunto; sem ele nao ha numero.", file=sys.stderr)
        return 1

    cases = eval_cases.CaseSet.load(case_path)
    problems = cases.validate()
    if problems:
        print(f"conjunto invalido ({len(problems)} problemas):", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    if action == "cases":
        print(cases.render())
        return 0

    profile = eval_profile.TuningProfile()

    if action == "measure":
        meas = eval_measure(profile, cases)
        print(meas.render())
        # barra por omissao: um gate que reprova e sai 0 da confianca falsa ao
        # CI e ao dono (medido 2026-11-01: recall_at_20 0,3810 contra o alvo 0,80)
        if not getattr(args, "no_gate", False):
            return 0 if meas.scores.meets_targets() else 1
        return 0

    if action == "climb":
        ledger = eval_log.ExperimentLog(paths.experiments_path())
        stop = eval_hillclimb.StopCriterion(
            max_rounds=int(getattr(args, "rounds", 3)),
            max_measurements=int(getattr(args, "budget", 60)),
        )
        result = eval_hillclimb.climb(
            profile,
            lambda p: eval_measure(p, cases),
            ledger=ledger,
            stop=stop,
            case_set=cases.name,
        )
        print(result.render())
        print()
        print(result.promotion_note())
        return 0

    return 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="athena",
        description="RAG hibrido sobre o vault Obsidian, com memoria por turno.",
    )
    p.add_argument("--version", action="version", version=f"athena {__version__}")
    sub = p.add_subparsers(dest="command")

    vc = sub.add_parser("validate-contracts", help="valida os 3 contratos")
    vc.set_defaults(func=_cmd_validate_contracts)

    dc = sub.add_parser("doctor", help="o que esta de pe (medindo o plano de dados)")
    dc.add_argument("--json", action="store_true")
    dc.set_defaults(func=_cmd_doctor)

    sv = sub.add_parser("serve", help="sobe o bot do Telegram")
    sv.add_argument("--dry-run", action="store_true")
    sv.set_defaults(func=_cmd_serve)

    sh = sub.add_parser("serve-http", help="sobe a superficie HTTP (canal do celular)")
    sh.add_argument("--port", type=int, default=27210)
    # O contentor liga em 0.0.0.0 (la o loopback e a propria rede do
    # contentor). A omissao continua a ser loopback ⇒ o comportamento no PC
    # **nao muda** (ADR-0043 D-6: a publicacao passa a ser do servidor).
    sh.add_argument("--host", default="127.0.0.1")
    sh.set_defaults(func=_cmd_serve_http)

    ak = sub.add_parser("ask", help="pergunta ao vault (apos a W2)")
    ak.add_argument("question")
    ak.set_defaults(func=_cmd_ask)

    pa = sub.add_parser("paths", help="mostra os caminhos resolvidos")
    pa.set_defaults(func=_cmd_paths)

    # M4 — o alias aprendido, na mao do dono (SPEC-05). Sem esta superficie a
    # memoria so teria escritor dentro de um teste.
    al = sub.add_parser("alias", help="M4: os aliases aprendidos (learn/forget/list)")
    alsub = al.add_subparsers(dest="alias_cmd")
    all_ = alsub.add_parser("learn", help='aprende `alias` -> `nota`')
    all_.add_argument("alias")
    all_.add_argument("target")
    all_.set_defaults(func=_cmd_alias)
    alf = alsub.add_parser("forget", help="esquece um alias (tombstone, nao DELETE)")
    alf.add_argument("alias")
    alf.set_defaults(func=_cmd_alias)
    als = alsub.add_parser("list", help="lista os aliases vivos")
    als.set_defaults(func=_cmd_alias)

    gt = sub.add_parser("gate", help="o portao da memoria (A-1, A-2, A-4)")
    gt.add_argument("--json", action="store_true")
    gt.add_argument("--journal", default=None, help="o journal M1 (por omissao, o real)")
    gt.add_argument("--ledger", default=None,
                    help="o contra-ponto: um arquivo com uma linha por turno esperado")
    gt.set_defaults(func=_cmd_gate)

    ev = sub.add_parser("eval", help="o harness que mede (FASE 2)")
    evsub = ev.add_subparsers(dest="eval_action")

    ec = evsub.add_parser("cases", help="valida e resume o conjunto dourado")
    ec.add_argument("--cases", default=None, help="caminho do conjunto (JSONL)")
    ec.set_defaults(func=_cmd_eval)

    em = evsub.add_parser("measure", help="mede o perfil padrao contra o conjunto")
    em.add_argument("--cases", default=None, help="caminho do conjunto (JSONL)")
    em.add_argument("--no-gate", action="store_true", help="nao barra: rc=0 mesmo com os alvos por atingir")
    em.set_defaults(func=_cmd_eval)

    ecl = evsub.add_parser("climb", help="sobe o perfil por dominancia (auto-research)")
    ecl.add_argument("--cases", default=None, help="caminho do conjunto (JSONL)")
    ecl.add_argument("--rounds", type=int, default=3, help="rodadas maximas")
    ecl.add_argument("--budget", type=int, default=60, help="medicoes maximas (teto de custo)")
    ecl.set_defaults(func=_cmd_eval)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
