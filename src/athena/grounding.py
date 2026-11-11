"""Gate de grounding: por chunk, nao por resposta.

Cada chunk citado e avaliado sozinho: (a) responde a pergunta? (b) a
resposta esta grounded no chunk?

Se nenhum chunk sustenta a resposta, a resposta NAO SAI — o bot diz
que nao achou. Isso e o que separa um produto de uma demo.

**Spec:** docs/specs/SPEC-04-grounding.md

## O que este modulo e, e o que NAO e (medido 2026-11-09)

O contrato (`athena/contracts/turn.schema.json`) declara o campo `level` com
dois valores — `mechanical` (*os ids citados existem*) e `semantic` (*um chunk
SUSTENTA a frase*) — e avisa: *"a mesma palavra nunca muda de significado"*.

Este juiz **nao** e nenhum dos dois: nao ha modelo avaliador (o dono nao
decidiu — `OQ-4`, e o provider externo esta fora de escopo). O que ele faz e
uma coisa nova, e por isso ganhou um nome novo no contrato (`lexical`):

- parte a resposta em **frases**;
- tira das frases as palavras de funcao (stopwords) e os acentos;
- uma frase **cita** chunks (`[S1]`) e e sustentada se as palavras de conteudo
  dela estao nesses chunks (razao >= `THRESHOLD_SENTENCE`);
- **numeros sao regra dura**: um numero que nao aparece em nenhum chunk citado
  derruba a frase, seja qual for a razao de palavras. E a alucinacao que mais
  custa (uma cifra inventada passa por qualquer limiar de similaridade);
- frase de **recusa** ("nao encontrei nos trechos") e **neutra** — nao e uma
  afirmacao, e o bot a dizer que nao achou. Some-la seria punir a honestidade.

⇒ O `lexical` prova **suporte lexical**, nao sentido. Uma frase que parafraseia
o chunk com outras palavras fica **sem suporte** e e removida: o modo de falha
e o de sempre — perde-se uma frase boa, nunca se deixa passar uma ma. E o que
o `coverage` mede, e o registo diz **quem** mediu.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: o limiar de `coverage` para a resposta sair (SPEC-04 Q2)
#:
#: **Medido e decidido** — `OQ-5` **fechada pelo dono em 2026-11-09**. 0,5 e o
#: ponto em que metade das afirmacoes esta sustentada: abaixo disso a resposta
#: e mais alucinacao do que sintese, e o regime certo e mostrar os trechos e
#: calar a sintese.
#:
#: Medido 2026-11-09 (21 turnos reais, 160 s, juiz de fronteira corrigida): a
#: 0,50 passam **10/21 (48%)**; a 0,60 passariam **5/21 (24%)** — o salto e' o
#: ponto de queda da curva, e o dono fixou o limiar que **mantem** as respostas
#: a cobertura exactamente 0,5 (5 das 21). ⇒ o `grounding_rate` alvo **deste
#: corpus** e' **48%** — e nao os 89,6% da referencia de industria (DocuSearch),
#: que aqui nunca foi alcancado: o maximo medido e' 62%, a 0,20.
THRESHOLD_ANSWER = 0.5

#: o limiar de suporte de UMA frase (a razao de palavras de conteudo presentes)
THRESHOLD_SENTENCE = 0.5

#: quantas vezes a AD-1 re-consulta antes de desistir
MAX_REPLAN = 1

#: o `level` que este juiz escreve no registo — o contrato ganhou-o em 2026-11-09
LEVEL = "lexical"

_CITE = re.compile(r"\[S(\d+)\]")

#: um separador de milhar (`1.027`, `2,239`) — 3 digitos e fim
_THOUSANDS = re.compile(r"(?<=\d)[.,](?=\d{3}(?!\d))")

#: as palavras de conteudo: 4+ letras (`que`, `nao`, `dos` ficam de fora)
_WORD = re.compile(r"[a-z]{4,}")

_DIGITS = re.compile(r"\d+")

#: o corte de uma frase: fim de pontuacao seguido de espaco, ou linha nova
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

#: a **recusa**: uma frase destas nao afirma nada sobre o mundo, e por isso nao
#: e' uma afirmacao a julgar. ⚠️ **alargada em 2026-11-09**, com dados reais: a
#: versao anterior exigia `os trechos nao` colados, e por isso **apagou** a frase
#: *«Os trechos **fornecidos** nao explicam como funciona o sistema de arquivos do
#: Android»* — o modelo a ser honesto, e o gate a punir a honestidade. Medido nos
#: 3 primeiros turnos reais: 2 das 4 frases removidas eram recusa ou ressalva.
_REFUSAL = re.compile(
    # "os trechos (fornecidos|recuperados|...) nao ..." — o adjectivo no meio
    r"((os|as) (trechos|fontes|citacoes|passagens|chunks)( \w+){0,3} nao)|"
    # "nada disso descreve", "nada nisto explica"
    r"(nada (disso|nisso|aqui|deles) (descreve|explica|responde|cobre|trata|diz))|"
    # "nao encontrei / nao ha / nao consta / nao sei / nao tenho / nao foi possivel"
    r"((nao|na) (encontrei|achei|ha|consta|sei|tenho|cobre|cobrem|responde|respondem))|"
    r"(nenhum (trecho|chunk|trecho recuperado))|"
    r"(nao (foi|e) possivel (responder|determinar|saber))"
)

#: a **ressalva sobre o corpus**: a frase fala *sobre* os trechos, nao sobre o
#: mundo — e por isso nao e' afirmacao a julgar.
#:
#: ⚠️ **Reescrita em 2026-11-09 com 21 turnos reais.** A 1.a versao listava
#: verbos («os trechos **trazem** variacoes») e exigia o verbo colado ao sujeito.
#: Medido: **63% das 38 frases removidas** eram ressalvas que a lista nao apanhava
#: — *«Os trechos, **porem**, **nao detalham**…»* (o adverbio parte a adjacencia),
#: *«Os trechos **so permitem** identificar uma…»*, *«os demais riscos **nao estao
#: nos trechos fornecidos**»*. ⇒ a regra passou a ser o **sujeito** (ou o objecto
#: locativo), nao o verbo:
#:
#: 1. o sujeito da frase e' o corpus (`os trechos`, `as fontes`, `o material`…); ou
#: 2. a frase **localiza** o que diz (`... nos trechos`, `... no material`).
#:
#: Nos dois casos a frase fala do material, nao do mundo. A excepcao e' a **forma
#: reportiva** («os trechos **indicam que** X»), que usa o corpus como *fonte* de um
#: facto e por isso e' julgada — ver `_REPORTING`.
_META_SUBJECT = re.compile(
    # no inicio (ou depois de pontuacao/lista): um DETERMINANTE e, ate' 30
    # caracteres depois, o substantivo do corpus. Cobre "os trechos", mas tambem
    # "Nenhum dos demais trechos" e "O unico trecho" — as duas formas que a
    # medicao de 2026-11-09 mostrou a escapar de uma lista de verbos.
    r"(^|[.;:!?]\s+|[-*]\s+)"
    r"((os|as|o|a|um|uma|nenhum|nenhuma|cada|todo|toda|estes|estas|esses|essas|"
    r"alguns|algumas)\b[^.;:!?]{0,30}\b"
    r"(trechos?|fontes?|citacoe?s|passage[mn]s?|chunks?|material|corpus))\b"
)
_META_OBJECT = re.compile(
    r"\b(nos|nas|no|na) (trechos?|fontes|material|corpus|passagens)\b"
)

#: a **forma reportiva** — «os trechos **indicam que** X» — e' o caso em que o
#: corpus e' a FONTE de um facto do mundo: isso e' afirmacao (e cita, e julga-se).
#: Sem este veto, a ressalva engolia o caso mais importante de todos.
_REPORTING = re.compile(
    r"(traz|trazem|apresenta|apresentam|mostra|mostram|indica|indicam|diz|dizem|"
    r"revela|revelam) que\b"
)


def is_meta(norm_body: str, cites: int = 0) -> bool:
    """A frase fala **sobre** o corpus (ressalva), ou afirma **a partir** dele?

    O `norm_body` ja' vem sem acento e em minusculas. Verdadeiro = ressalva =
    neutra (fica no texto, nao conta como afirmacao).

    ⚠️ **`cites` decide antes do sujeito.** Uma frase que **cita** um trecho esta'
    a afirmar — o modelo esta' a dar a fonte. Sem esta precedencia, *«O trecho de
    apoio confirma [S1]»* (sujeito = corpus) virava ressalva e o juiz deixava de
    julgar o que mais importa. Medido 2026-11-09: 3 testes do proprio escopo
    apanharam-no antes de mim — e' para isso que eles existem.
    """
    if cites:
        return False
    if _REPORTING.search(norm_body):
        # «os trechos indicam QUE X» — X e' um facto do mundo: nao e' ressalva
        return False
    return bool(_META_SUBJECT.search(norm_body) or _META_OBJECT.search(norm_body))

#: um titulo markdown (`## Resumo`) — estrutura, nao afirmacao
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s")

#: PT + EN — as palavras de funcao que nao carregam conteudo
#:
#: O texto multi-linha e' mais legivel do que 120 itens numa lista literal, e
#: a lista e' DADO (nao codigo): fica como esta.
STOPWORDS: frozenset[str] = frozenset("""
para porque quando onde qual quais como sobre entre desde durante depois antes
tambem ainda apenas mesmo muito pouco mais menos todo toda todos todas outro
outra outros outras este esta estes estas esse essa esses essas aquele aquela
isso isto aquilo seu sua seus suas meu minha nosso nossa dele dela deles delas
foi eram sera seriam esta estao estava estavam estar tendo sido seja sejam
pode podem podia pode-se devem deve fazer faz fez feito dando dado dada
aqui ali assim entao portanto contudo porem embora enquanto cada qualquer
the that this these those with from have been will would could should there
their them they what when where which while about into than then some more
""".split())  # noqa: SIM905 — a lista e' dado legivel, nao codigo


class Verdict(str, Enum):
    """Os cinco vereditos do `turn.schema.json` — a mesma grafia."""

    GROUNDED = "grounded"
    PARTIALLY = "partially_grounded"
    UNGROUNDED = "ungrounded"
    NEEDS_MORE = "needs_more_context"
    STUCK = "stuck"


@dataclass
class ChunkJudgement:
    """O veredito de um chunk."""

    chunk_id: int
    note: str
    verdict: Verdict
    reason: str = ""


@dataclass
class GroundingReport:
    """O veredito agregado do turno."""

    verdict: Verdict = Verdict.UNGROUNDED
    #: a fracao das **frases-afirmacao** com chunk que as sustente
    coverage: float = 0.0
    judgements: list[ChunkJudgement] = field(default_factory=list)
    #: as frases removidas (o texto delas, cortado — o journal nao e um dump)
    unsupported: list[str] = field(default_factory=list)
    replan_count: int = 0
    #: a resposta **filtrada**: sem as frases que nenhum chunk sustenta
    kept_text: str = ""
    #: quantas frases-afirmacao existiam (o denominador do `coverage`)
    claims: int = 0

    def may_answer(self) -> bool:
        """A resposta pode sair?"""
        return self.verdict in {Verdict.GROUNDED, Verdict.PARTIALLY}

    @property
    def removed(self) -> int:
        """Quantas frases foram removidas."""
        return len(self.unsupported)


def _norm(text: str) -> str:
    """Sem acentos, minusculo — a comparacao e lexical, nao ortografica."""
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def content(text: str) -> set[str]:
    """As palavras de conteudo (4+ letras, sem stopwords), normalizadas."""
    return {w for w in _WORD.findall(_norm(text)) if w not in STOPWORDS}


def numbers(text: str) -> set[str]:
    """Os numeros (2+ digitos, sem o separador de milhar)."""
    return {n for n in _DIGITS.findall(_THOUSANDS.sub("", _norm(text))) if len(n) >= 2}


def sentences(text: str) -> list[str]:
    """As frases, na ordem — e as linhas contam (um bullet e uma afirmacao)."""
    out: list[str] = []
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        out.extend(s.strip() for s in _SENTENCE.split(line) if s.strip())
    return out


def _short(text: str, limit: int = 200) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _chunk_body(chunk: Any) -> str:
    """O texto de um chunk — tudo o que o dono leria dele."""
    return " ".join(
        str(getattr(chunk, k, "") or "")
        for k in ("note", "heading", "section", "snippet")
    )


@dataclass
class _Unit:
    """Uma frase e o seu destino (para reconstruir o texto na ordem)."""

    line: int
    text: str
    kept: bool


def judge(
    chunks: Sequence[Any],
    answer: str,
    *,
    replan_count: int = 0,
    max_replan: int = MAX_REPLAN,
    threshold: float = THRESHOLD_ANSWER,
    sentence_threshold: float = THRESHOLD_SENTENCE,
) -> GroundingReport:
    """Julga a resposta **frase a frase** contra os chunks que ela cita.

    Nunca levanta: sem chunks, a resposta fica `stuck` (nada a sustentar) e
    sem texto, `stuck` tambem. Um juiz que nao correu **nunca** aprova.
    """
    text = (answer or "").strip()
    if not text:
        return GroundingReport(verdict=Verdict.STUCK, replan_count=replan_count)

    words_of: dict[str, set[str]] = {}
    nums_of: dict[str, set[str]] = {}
    notes: dict[str, str] = {}
    for i, chunk in enumerate(chunks or [], start=1):
        cid = str(getattr(chunk, "id", "") or f"S{i}")
        body = _chunk_body(chunk)
        words_of[cid] = content(body)
        nums_of[cid] = numbers(body)
        notes[cid] = str(getattr(chunk, "note", "") or "")

    valid = set(words_of)
    units: list[_Unit] = []
    unsupported: list[str] = []
    supported = 0
    claims = 0
    hits: dict[str, list[bool]] = {cid: [] for cid in valid}
    bogus_reason: dict[str, str] = {}

    for index, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        for sentence in _SENTENCE.split(line.strip()):
            sentence = sentence.strip()
            if not sentence:
                continue
            cites = sorted({f"S{n}" for n in _CITE.findall(sentence)})
            body = _CITE.sub(" ", sentence)
            words = content(body)
            nums = numbers(body)

            if _HEADING.match(sentence) and len(words) <= 4:
                # `## Resumo` e estrutura; uma *frase disfarcada de titulo* nao:
                # um titulo de 5+ palavras de conteudo e julgado como afirmacao
                units.append(_Unit(index, sentence, True))
                continue

            if not words and not nums:
                # sem conteudo: um conector — nao e afirmacao
                units.append(_Unit(index, sentence, True))
                continue

            if body.rstrip().endswith(":") and len(words) <= 2:
                # uma etiqueta (`Fontes:`), nao uma afirmacao
                units.append(_Unit(index, sentence, True))
                continue

            if _REFUSAL.search(_norm(body)):
                # o bot a dizer que nao achou: nao e afirmacao, e o veredito
                units.append(_Unit(index, sentence, True))
                continue

            if is_meta(_norm(body), len(cites)):
                # a ressalva sobre o corpus: fica no texto e nao conta como
                # afirmacao — e' o que o material permite dizer, nao um facto.
                # Quem **cita** nao esta' nesse caso: citar e' afirmar com fonte.
                units.append(_Unit(index, sentence, True))
                continue

            claims += 1
            reason = ""
            bogus = [c for c in cites if c not in valid]
            if bogus:
                reason = "citacao inexistente: " + ", ".join(bogus)
            elif not cites:
                # o prompt manda citar o que se usa; afirmar sem citar nao passa
                reason = "frase sem citacao"
            else:
                pool_words: set[str] = set()
                pool_nums: set[str] = set()
                for cid in cites:
                    pool_words |= words_of[cid]
                    pool_nums |= nums_of[cid]
                missing = sorted(nums - pool_nums)
                if missing:
                    reason = "numero sem fonte: " + ", ".join(missing[:5])
                elif words:
                    ratio = len(words & pool_words) / len(words)
                    if ratio < sentence_threshold:
                        reason = f"suporte lexical {ratio:.2f} < {sentence_threshold:.2f}"

            kept = not reason
            units.append(_Unit(index, sentence, kept))
            for cid in cites:
                hits.setdefault(cid, []).append(kept)
            if kept:
                supported += 1
            else:
                unsupported.append(_short(sentence))
                for cid in cites:
                    bogus_reason.setdefault(cid, reason)

    coverage = (supported / claims) if claims else 0.0

    if coverage >= 1.0 and claims:
        verdict = Verdict.GROUNDED
    elif claims and coverage >= threshold:
        verdict = Verdict.PARTIALLY
    elif claims:
        # ha afirmacoes e poucas (ou nenhuma) se sustentam — vale re-consultar?
        # `ungrounded` e a resposta que existe e nao se sustenta; `stuck` fica
        # reservado a quem NAO afirmou nada (a recusa).
        verdict = Verdict.NEEDS_MORE if replan_count < max_replan else Verdict.UNGROUNDED
    else:
        # nenhuma afirmacao: ou a resposta e uma recusa honesta, ou esta vazia
        verdict = Verdict.STUCK

    judgements: list[ChunkJudgement] = []
    for cid in sorted(valid, key=lambda c: int(c[1:]) if c[1:].isdigit() else 0):
        results = hits.get(cid) or []
        if not results:
            judgements.append(ChunkJudgement(
                chunk_id=int(cid[1:]) if cid[1:].isdigit() else 0,
                note=notes.get(cid, ""),
                verdict=Verdict.UNGROUNDED,
                reason="nao citado por nenhuma frase",
            ))
        elif all(results):
            judgements.append(ChunkJudgement(
                chunk_id=int(cid[1:]) if cid[1:].isdigit() else 0,
                note=notes.get(cid, ""),
                verdict=Verdict.GROUNDED,
            ))
        elif any(results):
            judgements.append(ChunkJudgement(
                chunk_id=int(cid[1:]) if cid[1:].isdigit() else 0,
                note=notes.get(cid, ""),
                verdict=Verdict.PARTIALLY,
                reason=bogus_reason.get(cid, "sustenta algumas frases, nao todas"),
            ))
        else:
            judgements.append(ChunkJudgement(
                chunk_id=int(cid[1:]) if cid[1:].isdigit() else 0,
                note=notes.get(cid, ""),
                verdict=Verdict.UNGROUNDED,
                reason=bogus_reason.get(cid, "nenhuma frase sustentada"),
            ))

    return GroundingReport(
        verdict=verdict,
        coverage=round(coverage, 4),
        judgements=judgements,
        unsupported=unsupported,
        replan_count=replan_count,
        kept_text=rebuild(text, units),
        claims=claims,
    )


def rate(turns: Sequence[Any], *, window: int = 50) -> dict[str, Any]:
    """A `grounding_rate` de uma janela de turnos — o que o `/stats` mostra.

    Le o **registo** (o `grounding` de cada Turn), nao um contador em memoria:
    o numero que o dono ve e o numero que ficou gravado.

    ⚠️ **So contam os turnos julgados por ESTE juiz** (`level == LEVEL`). Um
    turno gravado antes de 2026-11-09 traz `level: mechanical`, e o veredito
    dele responde a **outra pergunta** (os ids existem?) — somar os dois numa
    taxa so seria exactamente o pecado que o `turn.schema.json` proibe: *"a
    mesma palavra nunca muda de significado"*. Esses turnos vao contados em
    `legacy` e ficam **fora** da taxa; os que nem veredito tem vao em
    `unmeasured`. `judged + legacy + unmeasured == turns`.
    """
    todos = list(turns or [])
    recentes = todos[-window:] if window and window > 0 else todos
    medidos = 0
    legado = 0
    sem_medida = 0
    sustentados = 0
    coberturas: list[float] = []
    for turn in recentes:
        dados = turn.get("grounding") if isinstance(turn, dict) else getattr(turn, "grounding", None)
        if not isinstance(dados, dict) or not dados.get("verdict"):
            sem_medida += 1
            continue
        if dados.get("level") != LEVEL:
            legado += 1
            continue
        medidos += 1
        if dados.get("verdict") in {Verdict.GROUNDED.value, Verdict.PARTIALLY.value}:
            sustentados += 1
        with suppress(TypeError, ValueError):
            coberturas.append(float(dados.get("coverage") or 0.0))
    return {
        "turns": len(recentes),
        "judged": medidos,
        "legacy": legado,
        "unmeasured": sem_medida,
        "grounded": sustentados,
        "rate": round(sustentados / medidos, 4) if medidos else 0.0,
        "coverage": round(sum(coberturas) / len(coberturas), 4) if coberturas else 0.0,
        "level": LEVEL,
    }


def rebuild(text: str, units: Sequence[_Unit]) -> str:
    """O texto sem as frases removidas — linhas preservadas, vazias caem.

    A reconstrucao e por **linha**: um bullet que perde a unica frase sai
    inteiro, e uma lista mantem a forma (nao vira um paragrafo corrido).
    """
    lines = text.splitlines()
    by_line: dict[int, list[str]] = {}
    dropped: set[int] = set()
    for unit in units:
        if unit.kept:
            by_line.setdefault(unit.line, []).append(unit.text)
        else:
            dropped.add(unit.line)

    out: list[str] = []
    for index, raw in enumerate(lines):
        if index in by_line:
            prefix = ""
            stripped = raw.strip()
            # preserva o marcador do bullet: `- ` ou `1. `
            marker = re.match(r"^(\s*(?:[-*+]|\d+[.)])\s+)", raw)
            if marker and not stripped.startswith(tuple(by_line[index])):
                prefix = marker.group(1)
            out.append((prefix + " ".join(by_line[index])).strip())
        elif index in dropped:
            continue
        else:
            # linha sem unidades (vazia, ou so espaco): mantem, e o paragrafo
            out.append(raw.rstrip())
    return "\n".join(out).strip()
