# AGENTS.md: `athena/src/athena/eval/`, o subpacote que mede

**Escopo:** o harness de medicao do auto-research (FASE 2 / REQ-AT-EVAL-01..05): **7** modulos, **1.426** linhas (contagem de bytes em disco em `athena/src/athena/eval/*.py`, 2026-11-03).
**Medido em:** 2026-11-03 nas contagens de arquivo e no conjunto dourado; as medidas de 2026-10-31 e de 2026-11-01 guardam a data original. **Re-medir:** `python -m athena eval cases` e a contagem de bytes de `athena/src/athena/eval/*.py`.
**Pai:** [`../AGENTS.md`](../AGENTS.md), as regras gerais do pacote; aqui so o subpacote `eval` e os desvios dele.

## OVERVIEW: a metade sem LLM do auto-research

O harness mede a recuperacao contra um conjunto dourado, com metricas deterministicas, e expoe o contrato numerico que um loop de melhoria tem de respeitar. As pecas sao sete: `cases` (o conjunto), `profile` (o espaco de acao), `measure` (a passagem), `metrics` (as formulas e o aceite), `hillclimb` (o loop), `log` (o registro) e `__init__` (a superficie publica).

## WHERE TO LOOK: os 7 modulos

### `cases.py` (165 linhas, contagem de bytes 2026-11-03): o conjunto dourado
- O que e: o JSONL de casos anotados a mao: `CaseSet.load` (`cases.py:81`), `validate` (`cases.py:104`), `content_hash` (`cases.py:136`), `render` (`cases.py:151`).
- Desvio do pai: `load` **levanta** `ValueError` numa linha quebrada (`cases.py:92`); `validate` **nunca** levanta e devolve a lista de problemas de uma vez.
- Do subpacote: o rotulo e o **caminho da nota**, nunca o `chunk_id` (`cases.py:3-9`), porque o chunking e um Eixo que o loop pode mexer; `relevant_chunk_ids` e anotacao opcional (`cases.py:37`).

### `metrics.py` (239 linhas, contagem de bytes 2026-11-03): as formulas e o aceite
- O que e: `recall_at_k` (`metrics.py:34`), `precision_at_k` (`metrics.py:42`), `hit_rate_at_k` (`metrics.py:53`), `mrr` (`metrics.py:59`), `ndcg_at_k` (`metrics.py:68`); `METRIC_K = 20` (`metrics.py:27`) (constantes lidas no codigo, 2026-11-03).
- Desvio do pai: ⚠️ recall conta por **NOTA** e precision por **CHUNK**, logo os dois nao vivem na mesma escala.
- O aceite: `ScoreVector.dominates` (`metrics.py:189-219`) exige `improved = any(primary > other + max(epsilon, tolerance))` e cada guarda sem regredir alem de `max(epsilon, tolerance)`; alvos PRIMARY recall@20 **0.80** · MRR **0.65** · hit_rate@20 **0.95** (`metrics.py:95-99`), GUARDRAIL precision tol **0.01** · p95 tol **250 ms** (`metrics.py:102-105`) (constantes lidas no codigo, 2026-11-03).
- Desvio do pai: ⚠️ `GENERATION_OBJECTIVE_ROLES` (`metrics.py:128-134`) **nao entra no loop** (`roles=None`, `hillclimb.py:200-203`) e `faithfulness` nunca e medida (`metrics.py:150`); ⚠️ `ndcg_at_k` e exportado e testado, mas `_score` nunca o calcula (2026-10-31, AST).

### `profile.py` (269 linhas, contagem de bytes 2026-11-03): o espaco de acao
- O que e: **11** Eixos em **7** camadas (`profile.LAYERS`, `profile.py:32`), **6** tunaveis e **5** bloqueados (AST, medido 2026-11-03); tunaveis: `bm25_weights`, `filters`, `top_k`, `graph_max_seeds`, `graph_max_notes`, `graph_weight`; bloqueados: `embedding_model`, `chunking`, `rrf_k`, `reranker`, `generation`.
- Desvio do pai: `Knob.grid()` (`profile.py:57`) poe o default na frente da varredura (`profile.py:63-64`); `blocked_knobs()` (`profile.py:267`) devolve os 5.
- ✅ Verificado no motor: o `reason` de `bm25_weights` (`profile.py:151-155`) diz que k1/b do FTS5 sao fixos, e a consulta passa so os pesos por campo (`athena/retrieval/vaultsearch.py:515`); a ordem das camadas esta em `profile.LAYERS` (`profile.py:32`) e um teste a trava.

### `measure.py` (302 linhas, contagem de bytes 2026-11-03): a medicao
- O que e: `load_engine` (`measure.py:105`) carrega o motor **por caminho** em **instancia PRIVADA** (nao o cache global de `retrieve.py`); `measure` (`measure.py:207`) faz **duas** passadas e guarda a fria como `cold_p50_ms`/`cold_p95_ms` (`measure.py:249-250`).
- Desvio do pai: `apply_profile` (`measure.py:123`) mexe so em `GRAPH_WEIGHT`, `GRAPH_MAX_SEEDS` e `GRAPH_MAX_NOTES` (`measure.py:131-133`); o `RRF_K` fica no motor.
- Do subpacote: **duas** conexoes de proposito (`measure.py:231-232`), `con` cronometrada e `meta_con` de instrumentacao; `_fingerprint` (`measure.py:254`) e a impressao digital do chunking, e `_empty_measurement` (`measure.py:294`) separa "nao medido" de "medido e ruim".

### `hillclimb.py` (269 linhas, contagem de bytes 2026-11-03): o controlador
- O que e: `StopCriterion(max_rounds=3, max_measurements=60, epsilon=0.0)` (`hillclimb.py:48-50`, defaults lidos no codigo, 2026-11-03); o laco (`hillclimb.py:138`, `for _round` em `:173`) salta Eixo nao tunavel com o `reason` exato (`hillclimb.py:169-171`) e **loga** todo ponto medido, mesmo o nao dominante (`hillclimb.py:200-202`, `_log` em `:247`).
- Desvio do pai: ⚠️ "esgotado" compara **conjuntos**, nao ordem: `retrieved_paths` e `frozenset` (`measure.py:82`) e a comparacao e `!=` (`hillclimb.py:196`); um Eixo que so reordena some das rodadas seguintes, mesmo com o MRR (sensivel a ordem) mudando.
- Desvio do pai: ⚠️ `_pareto_best` (`hillclimb.py:114`) **nao escolhe pelo score**: vence `survivors[0]`, o primeiro da varredura (`hillclimb.py:135`).
- `stopped_because` (`hillclimb.py:238`) nao deixa o motivo mais fraco sobrescrever o mais forte (`hillclimb.py:164-165`, `hillclimb.py:222-224`); `promotion_note()` (`hillclimb.py:92`) avisa que o perfil foi otimizado contra o mesmo conjunto que mede (ADR-0008 D3).

### `log.py` (105 linhas, contagem de bytes 2026-11-03): o log de experimentos
- O que e: `Experiment` (`log.py:34`) com 12 campos (AST, medido 2026-11-03) e `kind` default `"athena.eval.measurement"`; `append` (`log.py:62`) faz `fsync` (`log.py:70`) e nunca reescreve; `read` (`log.py:73`) tolera a ultima linha truncada (`log.py:83-84`); `last()` (`log.py:100`) varre o log inteiro.
- Desvio do pai: ⚠️ `seq` **nao** e contador global: `self._seq` comeca em 0 **por instancia** (`log.py:60`); o que congela o gabarito e o `case_set_hash`.

### `__init__.py` (77 linhas, contagem de bytes 2026-11-03): a superficie publica
- O que e: `__all__` (`:49`) com **27** nomes (AST, medido 2026-11-03).
- Desvio do pai: ⚠️ o docstring diz "**Os tres bracos**" (`__init__.py:12`) e lista **seis** (`__init__.py:13-18`): o "ledger" do docstring e `log.py`. Drift de texto, nao de codigo.

## CONVENTIONS: o que e so deste subpacote

- **So stdlib**, para o harness rodar onde o `doctor` roda; de primeira parte so `athena.applicability` e `athena.core.paths`.
- O motor da medicao e uma **instancia PRIVADA** por medicao (`measure.py:105`), e o espaco de acao e ordenado por camada L1→L7 (`profile.py:32`), com um teste que trava essa ordem.
- `log.py` nao e `ledger`: o dono do estado do turno e o journal M1 (em `athena/memory/`); este registra as **medicoes** (ADR-0002 D3). A metrica de geracao (RAGAS) nao esta aqui: exige LLM e o REQ-AT-EVAL-04 exige offline.

## ANTI-PATTERNS: as armadilhas do subpacote

- **Nunca** otimizar o perfil contra o mesmo conjunto que mede: a sugestao sai marcada e o G0 continua humano (ADR-0008 D3).
- **Nunca** escolher um escalar entre as metricas: e uma decisao, nao uma medicao.
- **Nunca** reler `athena/eval/cases.jsonl` com `json.load`: o arquivo tem cabecalho de comentarios `#` e e JSONL depois dele (21 objetos, 46 linhas fisicas, 2026-11-03); `CaseSet.load` (`cases.py:83-94`) e o leitor honesto.
- **Nunca** chamar o conjunto de "o vetor de metricas": o REQ-AT-EVAL-01 pede **≥30** casos anotados a mao e a semente tem **21** casos em **1** pasta (`3_indice`, com **5** caminhos distintos — medido 2026-11-03 por leitura de `athena/eval/cases.jsonl`).
- **Nunca** tratar o `seq` do log como ordem global (`log.py:60`) nem ler o indice de **106,9 MiB** sem necessidade (doctor, 2026-10-31): `measure` abre o `athena/retrieval/index.sqlite` em `mode=ro` (`measure.py:231-232`). Regras herdadas (mutacao de global de modulo, estado do git): ver [`../AGENTS.md`](../AGENTS.md).

## STATE: os numeros deste subpacote

| Medida | Numero | Medido em |
| - | - | - |
| Pacote | **7** modulos / **1.426** linhas (contagem de bytes em disco) | 2026-11-03 |
| Superficie publica | `__all__` (`:49`) com **27** nomes (AST) | 2026-11-03 |
| Espaco de acao | **11** Eixos · **6** tunaveis · **5** bloqueados (AST) | 2026-11-03 |
| Conjunto dourado | **21** casos (`q001`..`q021`) · **5** caminhos distintos · **11** tags · **1** pasta (`3_indice`) · 46 linhas fisicas (⚠️ o card anterior dizia "21 caminhos": sao 21 *referencias*, 5 arquivos) | 2026-11-03 (contagem de `athena/eval/cases.jsonl`) |
| Qualidade | recall@20 **0,3810** · MRR **0,2857** · hit-rate@20 **0,3810** · precision@20 **0,0500** · p95 **25,9 ms** quente / **43,5 ms** frio · `bracos: bm25, graph` · `degraded: dense` · **rc=1** | 2026-11-01 (`athena eval measure`) |
| Suíte | `pytest athena/tests` ⇒ **120 passed**, 1 warning, rc=0 (**19** arquivos de teste) | 2026-10-31 (⚠️ nao re-executada em 2026-11-03; `athena/tests/` tem **20** `.py` — medido por listagem em 2026-11-03) |

## THE GATE: o que destrava a proxima onda do pacote

O numero tem de ser reproduzivel por outra pessoa, de um clone. Tres pendencias (medidas em 2026-11-03):
1. O conjunto tem de sair de **1** pasta: os **21** casos apontam para a pasta `3_indice` do vault (**5** caminhos distintos, todos nela — medido 2026-11-03 por leitura de `athena/eval/cases.jsonl`), logo o recall medido e o recall de um canto do acervo; `promotion_note` (`hillclimb.py:103-106`) pede held-out **disjunto** e com mais de uma pasta.
2. O conjunto tem **21** casos e o REQ-AT-EVAL-01 pede **≥30**: a anotacao a mao nao se delega.
3. O pacote e o `athena/eval/cases.jsonl` estao no indice do git **sem commit** ⇒ o commit tem de levar tambem o `__main__.py`, que importa o pacote (`from .eval.measure import measure`), ou nenhum dos dois.
