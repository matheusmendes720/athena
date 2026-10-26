"""CLI da Athena.

    athena --version
    athena validate-contracts
    athena doctor [--json]
    athena serve
    athena serve-http [--port 27210]   (a superficie HTTP, no tailnet)
    athena ask "<pergunta>"      (apos a W2)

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

    host = "127.0.0.1"  # nunca 0.0.0.0: a rota publica e do tailnet (CONTRACT §1)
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
        print(f"{i:2d}. {c.fused:.5f}  {c.note}")
        if c.snippet:
            print(f"      {c.snippet[:160]}")
    if res.degraded:
        print("degraded: " + ", ".join(res.degraded), file=sys.stderr)
    return 0


def _cmd_paths(args: argparse.Namespace) -> int:
    print(f"repo        {paths.repo_root()}")
    print(f"vault       {paths.vault_root()}")
    print(f"mcp         {paths.mcp_url()}  (porta pinada: {paths.mcp_port()})")
    print(f"motor       {paths.retrieval_dir()}")
    print(f"indice      {paths.index_path()}")
    print(f"memoria     {paths.memory_dir()}")
    return 0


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
    sh.set_defaults(func=_cmd_serve_http)

    ak = sub.add_parser("ask", help="pergunta ao vault (apos a W2)")
    ak.add_argument("question")
    ak.set_defaults(func=_cmd_ask)

    pa = sub.add_parser("paths", help="mostra os caminhos resolvidos")
    pa.set_defaults(func=_cmd_paths)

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
