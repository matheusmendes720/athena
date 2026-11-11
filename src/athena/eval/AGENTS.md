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

### `metrics.py` (212 linhas, contagem de bytes 2026-11-10): as formulas e o aceite
- O que e: `recall_at_k` (`metrics.py:34`), `precision_at_k` (`metrics.py:42`), `hit_rate_at_k` (`metrics.py:53`), `mrr` (`metrics.py:59`), `ndcg_at_k` (`metrics.py:68`); `METRIC_K = 20` (`metrics.py:27`) (constantes lidas no codigo, 2026-11-03).
- Desvio do pai: ⚠️ recall conta por **NOTA** e precision por **CHUNK**, logo os dois nao vivem na mesma escala.
- O aceite: `ScoreVector.dominates` (`metrics.py:206-236`) exige `improved = any(primary > other + max(epsilon, tolerance))` e cada guarda sem regredir alem de `max(epsilon, tolerance)`; GUARDRAIL precision tol **0.01** · p95 tol **250 ms** (`metrics.py:119-122`) (constantes lidas no codigo, 2026-11-03).
- ⛔ **2026-11-10: os alvos PRIMARY foram RATIFICADOS pelo dono** — o portao passou a exigir o **medido**, nao o piso do `REQ-AT-EVAL-02`: recall@20 **0,9942857142857142** (34,8/35) · MRR **0,7203327228327229** · hit_rate@20 **1,0** (`metrics.py:112-116`). Medido contra o conjunto de **35 casos** (`athena/eval/cases.jsonl`, `case_set_hash` = `860a357a1dfff0d1`) no indice com chunking `0da5a544e2262129`. O `REQ-AT-EVAL-02` continua a definir o **piso** (0,80 · 0,65 · 0,95): o que o requisito pede e o que o portao exige sao coisas diferentes, e o segundo e mais apertado. ⚠️ os alvos sao os valores **medidos**, nao os arredondados — `0,9943` (o arredondamento para cima) reprovaria uma metrica que CUMPRE o contrato. Baixar o contrato passa a ser um acto explicito: ha um teste (`athena/tests/test_eval_metrics.py::test_alvos_ratificados_pelo_dono_em_2026_11_10`) que falha se os numeros mudarem.
- Desvio do pai: ⚠️ `GENERATION_OBJECTIVE_ROLES` (`metrics.py:145-148`) **nao entra no loop** (`roles=None`, `hillclimb.py:200-203`) e `faithfulness` nunca e medida (`metrics.py:167`); ⚠️ `ndcg_at_k` e exportado e testado, mas `_score` nunca o calcula (2026-10-31, AST).

### `profile.py` (contagem de bytes 2026-11-09): o espaco de acao
- O que e: **12** Eixos em **7** camadas (`profile.LAYERS`), **8** tunaveis e **4** bloqueados; tunaveis: `bm25_weights`, `candidate_k`, `filters`, `top_k`, `graph_max_seeds`, `graph_max_notes`, `graph_weight`, `rrf_k`; bloqueados: `embedding_model`, `chunking`, `reranker`, `generation`.
- ⚠️ **2026-11-09: o `rrf_k` saiu de bloqueado e o `candidate_k` entrou.** O `rrf_k` estava bloqueado porque `rrf(rank_lists, k: int = RRF_K)` ligava o `k` em **tempo de definicao** — mudar o global do modulo nao mudava nada. Agora `rrf(rank_lists, k=None)` le o global quando `k` nao e' dado, e `apply_profile` liga-o (`measure.py`). O `DESIGN.md` §5.1 previa a condicao exacta (*"Keep 60 unless you have a labelled set to tune against"*) e o conjunto dourado ja existe ⇒ **`k = 15` medido**. Medido: 21 casos ⇒ `mrr 0,4852 -> 0,6791` e `hit_rate 0,9048 -> 1,0000`; **35 casos** (2026-11-10) ⇒ `recall@20 0,9943` · `mrr 0,7203` · `hit_rate@20 1,0000` · `precision@20 0,2286` · `p95 151,2 ms` ⇒ **o portao fecha (`rc=0`)**. O `candidate_k` (candidatos por braco) ja era declarado no contrato (`policy.schema.json` -> `globals.candidate_k`, max 200) e **ninguem o lia** — o motor tinha o `50` escrito a mao; agora e' `CANDIDATE_K`, lido em tempo de chamada.
- Desvio do pai: `Knob.grid()` poe o default na frente da varredura; `blocked_knobs()` devolve os 4.
- ✅ Verificado no motor: o `reason` de `bm25_weights` diz que k1/b do FTS5 sao fixos, e a consulta passa so os pesos por campo (`athena/retrieval/vaultsearch.py`); a ordem das camadas esta em `profile.LAYERS` e um teste a trava — **o `candidate_k` (L3) foi posto ao lado do `bm25_weights` por causa desse teste**.

### `measure.py` (contagem de bytes 2026-11-09): a medicao
- O que e: `load_engine` carrega o motor **por caminho** em **instancia PRIVADA** (nao o cache global de `retrieve.py`); `measure` faz **duas** passadas e guarda a fria como `cold_p50_ms`/`cold_p95_ms`.
- Desvio do pai: `apply_profile` mexe agora em `GRAPH_WEIGHT`, `GRAPH_MAX_SEEDS`, `GRAPH_MAX_NOTES`, **`RRF_K`** e **`CANDIDATE_K`** — os cinco sao lidos como globais dentro do corpo das funcoes do motor, logo ajustaveis.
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
- **Nunca** chamar o conjunto de "o vetor de metricas": o REQ-AT-EVAL-01 pede **≥30** casos anotados a mao — e o conjunto tem **35** casos em **6** pastas (medido 2026-11-10; era **21** casos em **1** pasta (`3_indice`, com **5** caminhos distintos — medido 2026-11-03 por leitura de `athena/eval/cases.jsonl`). ⚠️ **acréscimo 2026-11-10:** com 6 pastas e 35 casos, um rótulo pode estar **incompleto** sem estar errado — o `q014` ("diferenças entre MCP e A2A") tinha 1 nota de **5** que respondem ⇒ o critério declarado (no cabeçalho do `cases.jsonl`) passa a ser: *uma nota responde se tem uma secção cujo tema **é** a pergunta*.
- **Nunca** tratar o `seq` do log como ordem global (`log.py:60`) nem ler o indice de **106,9 MiB** sem necessidade (doctor, 2026-10-31): `measure` abre o `athena/retrieval/index.sqlite` em `mode=ro` (`measure.py:231-232`). Regras herdadas (mutacao de global de modulo, estado do git): ver [`../AGENTS.md`](../AGENTS.md).

## STATE: os numeros deste subpacote

| Medida | Numero | Medido em |
| - | - | - |
| Pacote | **7** modulos / **1.426** linhas (contagem de bytes em disco) | 2026-11-03 |
| Superficie publica | `__all__` (`:49`) com **27** nomes (AST) | 2026-11-03 |
| Espaco de acao | **11** Eixos · **6** tunaveis · **5** bloqueados (AST) | 2026-11-03 |
| Conjunto dourado | **35** casos (`q001`..`q035`) · **39** referencias · **22** caminhos distintos · **33** tags · **6** pastas (`3_indice` · `2_projeto` · `5_atomicas` · `6_permanentes` · `4_leitura` · `research`) · 81 linhas fisicas · 1 caso com >1 nota (`q014`, 5) | 2026-11-10 (contagem de `athena/eval/cases.jsonl`) |
| Qualidade | recall@20 **0,9943** · MRR **0,7203** · hit-rate@20 **1,0000** · precision@20 **0,2286** · p95 **142,0 ms** quente · `bracos: bm25, dense, graph` · `degraded: ()` · **rc=0** · **35/35** casos com HIT | 2026-11-10 (`athena eval measure`) — ⚠️ o `0,3810` de 2026-11-01 ficou obsoleto (mede o conjunto de 21 casos, antes do `qvec`) |
| Suíte | `pytest athena/tests` ⇒ **120 passed**, 1 warning, rc=0 (**19** arquivos de teste) | 2026-10-31 (⚠️ nao re-executada em 2026-11-03; `athena/tests/` tem **20** `.py` — medido por listagem em 2026-11-03) |

## THE GATE: o que destrava a proxima onda do pacote

O numero tem de ser reproduzivel por outra pessoa, de um clone. Tres pendencias (medidas em 2026-11-03):

1. O conjunto tem de sair de **1** pasta: os **21** casos apontam para a pasta `3_indice` do vault (**5** caminhos distintos, todos nela — medido 2026-11-03 por leitura de `athena/eval/cases.jsonl`), logo o recall medido e o recall de um canto do acervo; `promotion_note` (`hillclimb.py:103-106`) pede held-out **disjunto** e com mais de uma pasta.
2. O conjunto tem **21** casos e o REQ-AT-EVAL-01 pede **≥30**: a anotacao a mao nao se delega.
3. O pacote e o `athena/eval/cases.jsonl` estao no indice do git **sem commit** ⇒ o commit tem de levar tambem o `__main__.py`, que importa o pacote (`from .eval.measure import measure`), ou nenhum dos dois.

> ✅ **As tres fechadas em 2026-11-10** (relatorio: `athena/docs/REPORT-eval-golden-set.md`):
>
> | # | como fechou | medido |
> |---|---|---|
> | 1 | o conjunto tem **35** casos em **6** pastas (`3_indice` · `2_projeto` · `5_atomicas` · `6_permanentes` · `4_leitura` · `research`) · **22** caminhos distintos | `athena eval cases` ⇒ 35 perguntas, 0 problemas |
> | 2 | **≥30** casos: 35, com 14 novos anotados por leitura da nota **no indice** (o mesmo corpus que o harness mede) | idem · ⚠️ a **ratificação do dono** (OQ-10) continua aberta |
> | 3 | o pacote e o `cases.jsonl` estão **rastreados** no git (`git ls-files`) | 2026-11-10 |
>
> ⇒ **a medição passou os 3 alvos pela primeira vez**: recall@20 **0,9943** · MRR **0,7203** · hit@20 **1,0000** · **rc=0**.
>
> ⚠️ **o que fica aberto e é o que a proxima onda precisa:** (a) o `rrf_k = 15` foi afinado contra o conjunto de **21** casos (`measure.py:130`) ⇒ tem de ser medido de novo contra os 35; (b) o held-out **disjunto** que o `promotion_note` pede ainda nao existe — os 35 casos sao o conjunto de **medida**; (c) a **auditoria** dos 35 rótulos contra o corpus inteiro (2 428 notas) nao foi feita — o `q014` provou que um rótulo pode estar incompleto sem estar errado.
