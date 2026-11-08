# ADR-0042 — O artefacto com a forma da árvore: o núcleo não depende do transporte

> **Status:** 🟡 **proposto** — decisão do dono **em aberto**; **implementado e medido em 2026-11-04** · **Data:** 2026-11-04 · **Decisor:** dono
> **Escopo:** `athena/` (V2.2) · **Complementa:** [ADR-0039](./ADR-0039-o-caminho-do-produto.md) (o caminho do produto) · [ADR-0041](./ADR-0041-o-portao-da-memoria-com-limite-declarado.md) (o portão da memória) · [ADR-0040](../../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) D-5 (a herança pelo método, não pelo código)
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`

---

## Contexto

A [ADR-0039](./ADR-0039-o-caminho-do-produto.md) D2 fechou o **journal**: o runtime sobe ao
schema e um `Turn` válido é gravado. ⇒ **o artefacto passou a existir** — e um artefacto
que não sabe fazer o que a árvore faz não é um artefacto: é um **zip**.

O que separava os dois foi medido **por execução** (2026-11-04), construindo o `wheel` e
correndo o runtime **a partir dele**:

| o que | medido no artefacto (antes) | o que devia ser |
|---|---|---|
| `contracts.validate_all()` | `[False, False, False]` | `[True, True, True]` |
| `contracts.validate_turn_instance(turn)` | `['arquivo ausente: .../contracts/turn.schema.json']` | `[]` |
| o turno gravado | **nenhum** (o journal ficava vazio ⇒ o portão lê `ok=None`) | **1**, gravado e legível |
| a síntese | **vazia**, com `degraded: ["llm"]` | a resposta do modelo |

⇒ **o produto nunca correu como artefacto** — só como árvore, onde o caminho de recursos
dava certo **por acaso**.

Havia **duas** causas, e a segunda esconde a primeira:

1. **O empacotamento.** O `pyproject.toml` empacotava `packages = ["src/athena"]` e mais
   nada ⇒ o wheel não levava o contrato, nem o motor, nem o conjunto dourado.
2. **A resolução.** `core/paths.py` ancorava o pacote em `parents[0]` (= `athena/core`)
   em vez de `parents[1]` (= `athena`) ⇒ **mesmo com o empacotamento correcto, o recurso
   empacotado não era encontrado**. E o `_ROOT` (`parents[3]`) assume a profundidade da
   **árvore**: lá `src/athena/core/paths.py` ⇒ `parents[3]` = o escopo; no wheel
   `athena/core/paths.py` ⇒ `parents[3]` = **um nível acima** ⇒ a mesma expressão aponta
   para coisas diferentes nos dois.

⇒ ⇒ **a lição que governa esta ADR:** *uma dependência entre camadas que só funciona na
árvore não é uma dependência — é um acidente de layout.* O `paths.py` lia a árvore
corretamente **por acaso** (o `parents[3]` dava certo na árvore) ⇒ o bug ficou invisível
até alguém **executar** o artefacto.

E havia a terceira: **o núcleo importava o transporte.** O `answer.py` fazia
`from telegram_channel.llm import chat` ⇒ uma seta que aponta para **cima**, que o wheel
não levava ⇒ no artefacto a resposta saía vazia ⇒ e a dependência custava **três remendos
de `PYTHONPATH`** (a suite, o supervisor, a superfície HTTP) para se manter de pé.

---

## Decisões

### D1 · **O cliente do modelo vive dentro do pacote**

O `athena/src/athena/llm.py` é **cópia** do cliente que vivia no escopo do canal
(`telegram/src/telegram_channel/llm.py`) — a **mesma** credencial, o **mesmo** endpoint.

⇒ o **núcleo** do produto (`answer`, `retrieve`, `pipeline`, `gate`, `service`) não importa
**nada** do escopo do canal ⇒ medido 2026-11-04 por AST sobre `athena/src/athena/**`:
**0** imports de `telegram_channel` fora de `channel.py`.

### D2 · **A dependência que resta é a *superfície*, e resolve-se no lado do transporte**

`channel.py` importa **4** tipos do canal (`apps.miniapp_url` · `bot.Button`/`Reply` ·
`context.Context` · `render.excerpt`) ⇒ é o **seam documentado** (ADR-0039 D1), e vive no
lado do **canal** — que carrega as *apps* — ⇒ **a direcção certa: o transporte chama o
produto**. ⇒ os **três** remendos de `PYTHONPATH` saíram (a suite · o supervisor · a
superfície HTTP); o quarto (o remendo **morto** da superfície HTTP, que já não importava
nada do canal) também.

### D3 · **O wheel leva exactamente o que o runtime lê**

O `pyproject.toml` empacota com `force-include` **três** coisas: o contrato (a pasta
inteira) · o motor (um ficheiro) · o conjunto dourado (um ficheiro).

⇒ e **nada mais**: o `index.sqlite` (112 MB) é **estado**, não versão; a `docs/` e a `ops/`
são da **árvore** (a prosa e a operação), não do runtime.

### D4 · **A resolução de caminhos não pode depender da profundidade**

⇒ o **pacote** é `parents[1]` **nos dois** (a árvore e o wheel) ⇒ e o **escopo** só existe
na árvore, detectado pelo `src/`. ⇒ `_asset()` resolve **a fonte primeiro, o pacote
depois** ⇒ ⇒ o artefacto tem **a mesma forma** que a árvore.

### D5 · **O estado é gravável, e vive fora do pacote**

O `site-packages` não é gravável ⇒ a env `ATHENA_STATE_DIR` diz onde vive o estado (o
journal · a política · o feedback · o índice); sem ela, o escopo (árvore) ou `~/.athena`
(artefacto) — **nunca** o pacote.

### D6 · **O gate: o `force-include` *é* a lista do que o runtime lê**

`athena/tests/test_packaging.py` fecha a decisão em **duas direcções**: um recurso novo
que o runtime lê e o wheel não leva ⇒ **reprova**; um recurso que o wheel leva e ninguém
lê (peso morto) ⇒ **reprova**. ⇒ o invariante é **verificável** e **barato** (sem
construir o wheel).

---

## Consequências

**Gains**

- **O artefacto faz o que a árvore faz** — medido 2026-11-04 **por execução**: o wheel
  construído e extraído dá `validate_all() -> [True, True, True]`,
  `validate_turn_instance -> []`, **1 turno gravado e legível**, `athena.llm` importável e
  `telegram_channel` **ausente** do `path`.
- **A forma é a mesma**: o sha256 do contrato, do motor e do conjunto dourado é **igual** na
  fonte e no wheel (`contracts/turn.schema.json` `311c1d54b8d57388` ·
  `retrieval/vaultsearch.py` `42f568e9788cade1` · `eval/cases.jsonl` `1306a0faed6698b6`).
- **O contentor passa a ser possível** — e o caminho para lá é o mesmo: o `wheel` é a
  unidade, e o `state` é o que se monta por fora.
- **A suite deixou de depender do transporte** ⇒ ela corre com `PYTHONPATH=src` **e só**.

**Ruins**

- ⚠️ **Há DUAS cópias do cliente do modelo** (`athena/src/athena/llm.py` e
  `telegram/src/telegram_channel/llm.py`) ⇒ e o **gate de divergência entre elas
  (ADR-0040 D-5) NÃO EXISTE** ⇒ as duas podem divergir em silêncio (modelo · timeout ·
  formato do erro) ⇒ ⇒ **pendência aberta**, não um esquecimento: enquanto o gate não
  existir, uma correcção no cliente do canal **não chega** à Athena.
  ⇒ E **não há cópia a remover**: o canal usa a sua no health
  (`telegram/ops/telegram_channel.service.py:90`) ⇒ as duas são **as duas** necessárias.
- ⚠️ **A resolução de caminhos ficou mais explícita, não mais simples**: o `paths.py` passou
  de 133 para **199** linhas e de 23 para **20** helpers ⇒ e o `motor` passou a ser um
  resolver de **ficheiro** (`motor_path()`), porque `athena/retrieval/` tem **5** ficheiros
  na árvore e **1** no wheel ⇒ um resolver de directório daria ao artefacto uma forma
  diferente (o mesmo desalinhamento, outra vez).
- ⚠️ **O token da superfície HTTP** (`service.py`) continua a resolver-se pela
  convenção `repo_root().parents[0]` ⇒ no artefacto esse caminho não existe ⇒ a env
  `ATHENA_SERVICE_TOKEN_FILE` passa a ser **obrigatória** lá.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o **gate de divergência** (ADR-0040 D-5) existir | as duas cópias passarem a ser comparadas | a cópia deixa de ser um risco e passa a ser uma convenção |
| a separação dos repos happen (ADR-0040 D-2) **executar-se** | o `telegram/` sair deste repo | passa a haver **um** cliente (o do canal) e a cópia some |
| o contentor ganhar o seu `state` | o `ATHENA_STATE_DIR` deixar de ser uma env | o estado passa a ser um volume |

---

## Referências

- [`../../src/athena/llm.py`](../../src/athena/llm.py) — o cliente do modelo, dentro do pacote
- [`../../src/athena/core/paths.py`](../../src/athena/core/paths.py) — a resolução (a fonte
  primeiro, o pacote depois; o pacote é `parents[1]` nos dois)
- [`../../pyproject.toml`](../../pyproject.toml) — o `force-include`: **é** a lista do que o
  runtime lê
- [`../../tests/test_packaging.py`](../../tests/test_packaging.py) — o gate (as duas direcções)
- [`../../contracts/AGENTS.md`](../../contracts/AGENTS.md) — o contrato que o wheel transporta
- [`../../../docs/CORRECTION-LOG.md`](../../../docs/CORRECTION-LOG.md) — as 4 entradas de
  2026-11-04 que medem esta decisão
