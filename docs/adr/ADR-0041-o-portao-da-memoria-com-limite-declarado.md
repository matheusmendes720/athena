# ADR-0041 — O portão da memória: duas provas, uma verdade, e um limite declarado

> **Status:** 🟡 **proposto** — decisões do dono em **2026-11-02** (grill da fase de requisitos) · **emendada 2026-11-04** (D10) · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** `athena/` (V2.2) · **Complementa:** [ADR-0039](./ADR-0039-o-caminho-do-produto.md) (D1–D7, o caminho do produto)
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`

---

## Contexto

A [ADR-0039](./ADR-0039-o-caminho-do-produto.md) D2 fechou o **journal**: o runtime sobe ao
schema e um `Turn` válido é gravado. ⇒ **o artefacto passou a existir** — e um artefacto
sem portão é um artefacto que ninguém lê.

O portão da memória (os gates **A-1**, **A-2**, **A-4** do
[`../../product.md`](../../product.md) §8) tinha **dois** problemas medidos:

| # | o problema | a medição (2026-11-02) |
|---|---|---|
| **1** | **O portão não tinha forma.** O `turns.jsonl` é um artefacto de **runtime** (`athena/.gitignore:20` ⇒ fora do git) ⇒ o ficheiro de prova "não existe" numa máquina nova, e a CI não tem o que ler | o repo media os gates como *promessa* — nenhum comando os verificava |
| **2** | **O que ele prova não está declarado.** Um portão que só pode reprovar pelo que está lá nunca reprova pela **ausência** — e "nada se perdeu" é uma propriedade que **não se mede** com um ficheiro | ⇒ sem um limite declarado, o portão é metade gate |

⚠️ E um terceiro achado, **do próprio portão a correr**: a primeira definição do A-4
("o candidato não tem `rank_bm25`") **reprovava um turno em que o grafo estava a
trabalhar**. A propriedade do `product.md` §8 é *"o grafo **adiciona** contexto que o
lexical não tinha"* — e o **lexical** aqui é o **top-k** (`k=20`), não o braço inteiro
(o `bm25_arm` devolve os **50** melhores). Um candidato que o lexical brought no rank 45
**não estava** no top-20 ⇒ o grafo **promoveu** ⇒ é A-4. ⇒ **a medicao estava errada, não
o motor** — e sem portão, ninguém teria visto.

---

## Decisões

### D8 · **Duas provas, uma verdade**

| prova | o que é | quem a corre | o que prova |
|---|---|---|---|
| **a verdade** | o registo real — `athena/memory/turns.jsonl` | `athena gate --json`, **na máquina** | o que **é** |
| **a regressão** | uma amostra **versionada** — `athena/tests/fixtures/turns.sample.jsonl` | a **CI**, sobre os **mesmos** testes | que **continua** a ser verdade |

⇒ **A CI não tem o registo** (é runtime, é pessoal) ⇒ a CI prova a **regressão** sobre uma
amostra; a máquina prova a **verdade**. ⇒ **as duas usam o mesmo código** (`athena.gate`) —
a CI não é um duble, é a **mesma aritmética** sobre outro input.

⇒ ⚠️ **A amostra é sintética e versionada**: perguntas e caminhos inventados
(`notas/zeta.md`), **nada** do vault real ⇒ ela pode estar no git sem vazar nada. E há um
teste que o garante: `test_a_amostra_nao_contem_o_turno_do_dono`
([`../../tests/test_turns.py`](../../tests/test_turns.py)).

### D9 · **O journal é best-effort, e o portão declara o seu limite**

| o quê | a decisão |
|---|---|
| **a escrita** | o journal **nunca** impede a resposta (a regra do escopo: *"degrada, nunca quebra"*). Se a escrita falhar, a **resposta sai** e o turno **não** existe — e isso é **dito** (a degradação de **serviço**, ADR-0039 D3) |
| **o portão** | prova as **PROPRIEDADES** do que foi gravado — A-1 · A-2 · A-4 — e **declara** o limite: *"prova o que foi gravado; não prova que nada se perdeu"* |
| **a ausência** | só é detetável contra um **contra-ponto** (uma linha por turno esperado). Sem ele, o portão **diz que não pode detetar** — em vez de passar em verde |
| **o verde** | `ok=False` quando **não há prova** (zero turnos ⇒ *inconclusivo*, `ok=None`) ⇒ **um portão que reprova e sai 0 é pior do que um portão ausente** |

⇒ ⇒ **um Turn que nunca chega ao disco é invisível** — e o portão **não finge** que o vê.

### D10 · **O A-1 cobra o sítio — o gate passa a exigir o que o contrato já declarava**

⚠️ **2026-11-04 — emendamento desta ADR (ainda 🟡, logo emendável, ADR-0017 D1).**

O `turn.schema.json` declara, no `citations[]`: *"Ancoras no formato
'caminho/nota.md#secao'"*. ⇒ o **runtime não cumpria o seu próprio contrato** — e o portão,
que só verificava que a âncora **existia**, não via.

| o que | medido (2026-11-04, índice vivo) |
|---|---|
| chunks sem `heading` | **767 de 13 509 (5,7%)** — **613** de *frontmatter* (nascem com `heading = NULL` por construção, `vaultsearch.py:314`) e **153** de *preâmbulo* (conteúdo antes do 1.º H1/H2, `vaultsearch.py:163`) |
| o que o motor devolvia | o `heading` cru e **sem** o `is_frontmatter` (`vaultsearch.py:661`) ⇒ o sinal era **destruído na costura** |
| a âncora resultante | `caminho` cru ⇒ **a citação aponta para o FICHEIRO, não para o SÍTIO** |
| a prova que o `PLAN-phases.md` citava | `cite.py::anchor_for` — um **TODO com ZERO chamadores** ⇒ a medição anterior mediu **código morto** |

⇒ **A decisão:** a secção passa a ser **resolvida em tempo de consulta**
(`retrieve._resolve_sections`, **sem re-index**): o *frontmatter* → `"frontmatter"` (o bloco
YAML é um sítio real); o *preâmbulo* → o **primeiro heading abaixo** (um heading que existe no
documento — a citação nunca inventa âncora, `cite.py`); uma nota **sem headings** → o **título**.

⇒ E **o A-1 passa a exigir o `#`** — o gate verifica o formato que o schema já declarava.

⚠️ **O que fica de fora, por agora:** o `heading_path` ("H1 > H2" breadcrumb) está **declarado
no schema e é sempre NULL** (100% medido) ⇒ usá-lo exige **re-index** ⇒ fica para a fase
seguinte (a camada mais barata primeiro).

⇒ **Medido depois da mudança:** 20 de 20 candidatos com secção · 20 de 20 entradas de
`evidence[]` com `caminho#secao` · o turno valida contra o schema · **o envelope não mudou de
forma** (`passages[0]` com as mesmas 7 chaves) · **143 passed** · `ruff check src tests` = **40**
(= baseline) · `athena gate --json` ⇒ `"ok": true`.

---

## Consequências

**Gains**

- **A-1, A-2 e A-4 fecham** — pela primeira vez com prova viva (medido 2026-11-02, o journal real).
- ⚠️ **O A-1 passa a cobrar o sítio** (D10, 2026-11-04) ⇒ o gate verifica **o formato que o
  `turn.schema.json` já declarava** (`caminho#secao`) e que o runtime não cumpria — medido:
  **767 de 13 509 chunks (5,7%)** nasciam sem secção ⇒ a âncora degradava para o caminho cru.
- O `validate_against_schema` deixa de ter **zero** chamadores: o portão valida **cada** turno
  contra o `turn.schema.json` ⇒ o DRIFT D-1 do `athena/contracts/AGENTS.md` fecha.
- O `/why` passa a ler **o mesmo registo** que o portão lê ⇒ o que o dono vê e o que o gate
  prova são a mesma coisa.
- A CI ganha o que nunca teve: um portão da memória que **não** depende do vault.

**Ruins**

- ⚠️ **A suite escreve no journal real** se o isolamento falhar ⇒ o registo do dono enche-se
  de turnos de teste, indistinguíveis dos reais. ⇒ o isolamento é um `conftest` de sessão
  ([`../../tests/conftest.py`](../../tests/conftest.py)) e **foi verificado por medição**
  (o journal não cresceu com a suite).
- ⚠️ **O A-3 continua aberto** — o juiz **semântico** (`grounding.py`) é fail-closed e órfão ⇒
  o `grounding.level` dos turnos gravados é `mechanical` ⇒ o veredito prova que a **citação
  existe**, não que ela **sustenta** a frase.
- ⚠️ **A ausência não é detetável** sem um contra-ponto ⇒ e o contra-ponto natural (o `eval`)
  conta **casos**, não **turnos** ⇒ ainda não há uma fonte honesta de "quantos turnos deviam
  existir". ⇒ o mecanismo existe (`--ledger`), a fonte ainda não.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| a CI passar a ter acesso a um registo **anonimizado** | o portão puder correr em CI sobre a **verdade** | a regressão deixa de ser uma amostra e passa a ser o registo |
| o `eval` passar a contar **turnos** (e não casos) | o contra-ponto deixa de ser uma hipotese | a ausência fecha |
| o juiz semântico entrar no caminho | o `grounding.level` passar a `semantic` | o A-3 fecha |

---

## Referências

- [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) — as
  decisões que esta ADR **não** toca (as 8 adiadas)
- [`../../contracts/turn.schema.json`](../../contracts/turn.schema.json) — o contrato que o
  turno gravado satisfaz
- [`../../src/athena/gate.py`](../../src/athena/gate.py) — o portão (A-1 · A-2 · A-4, o limite
  e a ausência)
- [`../../src/athena/pipeline.py`](../../src/athena/pipeline.py) — a pipeline que produz o turno
- [`../../src/athena/core/memory.py`](../../src/athena/core/memory.py) — o `Turn` e o journal
- [`../../tests/test_turns.py`](../../tests/test_turns.py) · [`../../tests/fixtures/turns.sample.jsonl`](../../tests/fixtures/turns.sample.jsonl) — a regressão
- [`../../../product.md`](../../../product.md) §8 — a definição canónica dos gates
