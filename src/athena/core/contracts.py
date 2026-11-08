"""Validacao dos contratos da Athena.

Duas camadas, de proposito:

1. **Forma** — JSON Schema 2020-12 (`turn`, `policy`, e o proprio schema
   validado com `check_schema`). Uma instancia que nao bate na forma e
   invalida.
2. **Semantica** — regras que um JSON Schema nao expressa: o tier de escrita
   nao pode ter curinga, o default tem de ser `deny`, o escopo tem de ser
   derivado em runtime, o conteudo recuperado tem de ser dado.

A forma sem a semantica deixa passar um allowlist com `delete_*` — que e
exatamente o que nao pode passar.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import paths


class ContractError(RuntimeError):
    """Contrato ausente, ilegivel ou semanticamente invalido."""


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    target: Path
    errors: tuple[str, ...] = ()

    def render(self) -> str:
        if self.ok:
            return f"OK    {self.target}"
        linhas = [f"FALHA {self.target}"]
        linhas += [f"        - {e}" for e in self.errors]
        return "\n".join(linhas)


def load_json(path: Path) -> Any:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ContractError(f"arquivo ausente: {path}") from exc
    except OSError as exc:
        raise ContractError(f"nao foi possivel ler {path}: {exc}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ContractError(f"JSON invalido em {path}: {exc}") from exc


def schema_errors(instance: Any, schema: dict[str, Any]) -> list[str]:
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return ["jsonschema nao esta instalado (pip install -e '.[dev]')"]
    validator = Draft202012Validator(schema)
    erros: list[str] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: str(list(e.path))):
        loc = "/".join(str(p) for p in err.path) or "<raiz>"
        erros.append(f"{loc}: {err.message}")
    return erros


def validate_against_schema(instance_path: Path, schema_path: Path) -> ValidationResult:
    try:
        instance = load_json(instance_path)
    except ContractError as exc:
        return ValidationResult(ok=False, target=instance_path, errors=(str(exc),))
    try:
        schema = load_json(schema_path)
    except ContractError as exc:
        return ValidationResult(ok=False, target=instance_path, errors=(str(exc),))
    erros = schema_errors(instance, schema)
    return ValidationResult(ok=not erros, target=instance_path, errors=tuple(erros))


def validate_turn_instance(instance: dict[str, Any]) -> list[str]:
    """Os erros de um TURNO contra o `turn.schema.json` — a **instancia**, nao o schema.

    E o que fecha o DRIFT D-1: `validate_against_schema` so sabia validar um
    *ficheiro*; um turno vivo e um dicionario, e nao um caminho.
    """
    try:
        schema = load_json(paths.turn_schema_path())
    except ContractError as exc:
        return [str(exc)]
    return schema_errors(instance, schema)


def check_schema_is_valid(schema_path: Path) -> ValidationResult:
    """O proprio schema e um schema valido? (Draft 2020-12)"""
    try:
        schema = load_json(schema_path)
    except ContractError as exc:
        return ValidationResult(ok=False, target=schema_path, errors=(str(exc),))
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return ValidationResult(
            ok=False, target=schema_path, errors=("jsonschema nao esta instalado",)
        )
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:  # noqa: BLE001 - jsonschema lanca varios tipos
        return ValidationResult(ok=False, target=schema_path, errors=(f"schema invalido: {exc}",))
    return ValidationResult(ok=True, target=schema_path)


def validate_turn_schema() -> ValidationResult:
    return check_schema_is_valid(paths.turn_schema_path())


def validate_policy_schema() -> ValidationResult:
    return check_schema_is_valid(paths.policy_schema_path())


def validate_tool_allowlist() -> ValidationResult:
    """Regras semanticas do allowlist de tools MCP.

    Um JSON Schema diz que `patterns` e uma lista de strings. Nao diz que um
    `delete_*` curinga nao pode estar la. Aqui ele nao pode.
    """
    path = paths.tool_allowlist_path()
    try:
        data = load_json(path)
    except ContractError as exc:
        return ValidationResult(ok=False, target=path, errors=(str(exc),))

    erros: list[str] = []

    tiers = data.get("tiers")
    if not isinstance(tiers, dict):
        erros.append("tiers ausente ou nao e um objeto")
        tiers = {}
    for tier in ("read", "guarded", "write"):
        if tier not in tiers:
            erros.append(f"tier '{tier}' ausente")
        elif not isinstance(tiers[tier].get("patterns"), list):
            erros.append(f"tier '{tier}' sem lista de patterns")

    rules = data.get("rules")
    if not isinstance(rules, dict):
        erros.append("rules ausente")
        rules = {}
    else:
        if rules.get("default_action") != "deny":
            erros.append("rules.default_action tem de ser 'deny'")
        if rules.get("unknown_tool_action") != "deny":
            erros.append("rules.unknown_tool_action tem de ser 'deny'")
        if rules.get("wildcard_in_write_is_forbidden") is not True:
            erros.append("rules.wildcard_in_write_is_forbidden tem de ser true")

    for pat in tiers.get("write", {}).get("patterns", []) if isinstance(tiers, dict) else []:
        if "*" in pat:
            erros.append(
                f"curinga no tier 'write': '{pat}' — o conjunto que muta precisa ser explicito, tool por tool"
            )

    scope = data.get("scope")
    if not isinstance(scope, dict):
        erros.append("scope ausente")
    else:
        if scope.get("mode") != "runtime":
            erros.append("scope.mode tem de ser 'runtime' (nunca lista fixa de pastas)")

    cid = data.get("content_is_data")
    if not isinstance(cid, dict) or cid.get("enabled") is not True:
        erros.append("content_is_data.enabled tem de ser true (conteudo recuperado e DADO)")

    return ValidationResult(ok=not erros, target=path, errors=tuple(erros))


def validate_all() -> list[ValidationResult]:
    """Todos os contratos da Athena."""
    return [
        validate_turn_schema(),
        validate_policy_schema(),
        validate_tool_allowlist(),
    ]
