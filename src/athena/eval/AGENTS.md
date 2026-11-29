# AGENTS.md: `src/athena/eval/`, o subpacote que mede

**Escopo:** o harness de medição do auto-research (FASE 2 / REQ-AT-EVAL-01..05): **7** módulos, **1.511** linhas (`cat src/athena/eval/*.py | wc -l`, 2026-11-29; era 1.426 em 2026-11-03).
**Pai:** [`../AGENTS.md`](../AGENTS.md), as regras gerais do pacote; aqui só o subpacote `eval` e os desvios dele.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`). **Re-medir:** `python -m athena eval cases` + `wc -l src/athena/eval/*.py`.

## OVERVIEW: a metade sem LLM do auto-research

O harness mede a recuperacao contra um conjunto dourado, com metricas deterministicas, e expoe o contrato numerico que um loop de melhoria tem de respeitar. As pecas sao sete: `cases` (o conjunto), `profile` (o espaco de acao), `measure` (a passagem), `metrics` (as formulas e o aceite), `hillclimb` (o loop), `log` (o registro) e `__init__` (a superficie publica).

## WHERE TO LOOK: os 7 módulos (factos densos; `:NN` = linha do módulo)

### `cases.py` (165 L): o conjunto dourado
`CaseSet.load` (:81, **levanta** `ValueError` em linha quebrada :92) · `validate` (:104, nunca levanta, devolve os problemas de uma vez) · `content_hash` (:136) · `render` (:151). Rótulo = **caminho da nota**, nunca `chunk_id` (:3-9, o chunking é Eixo mexível); `relevant_chunk_ids` opcional (:37).

### `metrics.py` (265 L; era 212): fórmulas + aceite
`recall_at_k` (:34) · `precision_at_k` (:42) · `hit_rate_at_k` (:53) · `mrr` (:59) · `ndcg_at_k` (:68); `METRIC_K=20` (:27). ⚠️ recall por **NOTA**, precision por **CHUNK** (escalas diferentes). Aceite: `ScoreVector.dominates` (:206-236) exige `improved=any(primary>other+max(eps,tol))` + cada guarda sem regredir além de `max(eps,tol)`; GUARDRAIL precision tol **0.01** · p95 tol **250 ms** (:119-122).
⛔ **PRIMARY ratificados pelo dono 2026-11-10** — o portão exige o **medido**, não o piso do REQ-AT-EVAL-02: recall@20 **0,9942857142857142** (34,8/35) · MRR **0,7203327228327229** · hit **1,0** (:112-116), contra **35 casos** (`case_set_hash 860a357a1dfff0d1`, chunking `0da5a544e2262129`). O REQ define o **piso** (0,80·0,65·0,95); o portão é mais apertado. Usar o valor **medido**, não o arredondado (`0,9943` reprovaria quem CUMPRE); o teste `test_eval_metrics.py::test_alvos_ratificados_pelo_dono_em_2026_11_10` trava os números. ⚠️ `GENERATION_OBJECTIVE_ROLES` (:145-148) não entra no loop (`roles=None`, hillclimb:200-203); `faithfulness` nunca medida (:167); `ndcg_at_k` exportado/testado mas `_score` nunca o calcula (AST 2026-10-31).

### `profile.py`: o espaço de ação
**12** Eixos em **7** camadas (`LAYERS`), **8** tunáveis (`bm25_weights`, `candidate_k`, `filters`, `top_k`, `graph_max_seeds`, `graph_max_notes`, `graph_weight`, `rrf_k`) e **4** bloqueados (`embedding_model`, `chunking`, `reranker`, `generation`). `Knob.grid()` põe o default à frente; `blocked_knobs()` devolve os 4.
⚠️ **2026-11-09: `rrf_k` saiu de bloqueado, `candidate_k` entrou.** `rrf(k: int=RRF_K)` ligava o k em tempo de **definição**; agora `rrf(k=None)` lê o global e `apply_profile` liga-o. DESIGN.md §5.1 previa a condição (*"Keep 60 unless you have a labelled set"*) e o conjunto existe ⇒ **k=15 medido**: 21 casos `mrr 0,4852→0,6791`, `hit 0,9048→1,0`; 35 casos (2026-11-10) `recall@20 0,9943 · mrr 0,7203 · hit 1,0 · precision@20 0,2286 · p95 151,2 ms` ⇒ **rc=0**. O `candidate_k` já estava no contrato (`policy.schema.json globals.candidate_k`, max 200) e ninguém o lia (motor tinha 50 à mão); agora `CANDIDATE_K` lido em tempo de chamada. ✅ k1/b do FTS5 fixos (só pesos por campo passam); a ordem L1→L7 é travada por teste — `candidate_k` (L3) posto ao lado de `bm25_weights` por causa dele.

### `measure.py`: a medição
`load_engine` carrega o motor **por caminho** em instância **PRIVADA** (não o cache global de `retrieve.py`); `measure` faz **duas** passadas e guarda a fria (`cold_p50_ms`/`cold_p95_ms`). `apply_profile` mexe em `GRAPH_WEIGHT`, `GRAPH_MAX_SEEDS`, `GRAPH_MAX_NOTES`, **`RRF_K`**, **`CANDIDATE_K`** (globais lidos no corpo das funções). **Duas** conexões (:231-232): `con` cronometrada + `meta_con` de instrumentação; `_fingerprint` (:254) = impressão digital do chunking; `_empty_measurement` (:294) separa "não medido" de "medido e ruim".

### `hillclimb.py` (269 L): o controlador
`StopCriterion(max_rounds=3, max_measurements=60, epsilon=0.0)` (:48-50); o laço (:138, `for _round` :173) salta Eixo não tunável com o `reason` exato (:169-171) e **loga** todo ponto medido, mesmo não dominante (:200-202, `_log` :247). ⚠️ "esgotado" compara **conjuntos** não ordem (`retrieved_paths` frozenset, measure:82; `!=` :196) ⇒ um Eixo que só reordena some das rodadas seguintes mesmo com MRR a mudar. ⚠️ `_pareto_best` (:114) **não escolhe pelo score**: vence `survivors[0]` (:135). `stopped_because` (:238) não deixa o motivo fraco sobrescrever o forte (:164-165, :222-224); `promotion_note()` (:92) avisa que o perfil foi otimizado contra o conjunto que mede (ADR-0008 D3).

### `log.py` (105 L): o log de experimentos
`Experiment` (:34) com 12 campos (AST), `kind` default `"athena.eval.measurement"`; `append` (:62) faz `fsync` (:70) e nunca reescreve; `read` (:73) tolera a última linha truncada (:83-84); `last()` (:100) varre o log inteiro. ⚠️ `seq` **não** é contador global: `_seq` começa em 0 **por instância** (:60); o que congela o gabarito é o `case_set_hash`.

### `__init__.py` (77 L): a superfície pública
`__all__` (:49) com **27** nomes (AST). ⚠️ o docstring diz "**Os três braços**" (:12) e lista **seis** (:13-18); o "ledger" do docstring é `log.py` — drift de texto, não de código.

## CONVENTIONS: o que e so deste subpacote

- **So stdlib**, para o harness rodar onde o `doctor` roda; de primeira parte so `athena.applicability` e `athena.core.paths`.
- O motor da medicao e uma **instancia PRIVADA** por medicao (`measure.py:105`), e o espaco de acao e ordenado por camada L1→L7 (`profile.py:32`), com um teste que trava essa ordem.
- `log.py` nao e `ledger`: o dono do estado do turno e o journal M1 (em `athena/memory/`); este registra as **medicoes** (ADR-0002 D3). A metrica de geracao (RAGAS) nao esta aqui: exige LLM e o REQ-AT-EVAL-04 exige offline.

## ANTI-PATTERNS: as armadilhas do subpacote

- **Nunca** otimizar o perfil contra o mesmo conjunto que mede: a sugestao sai marcada e o G0 continua humano (ADR-0008 D3).
- **Nunca** escolher um escalar entre as metricas: e uma decisao, nao uma medicao.
- **Nunca** reler `eval/cases.jsonl` com `json.load`: tem cabeçalho de comentários `#` antes do JSONL (**35** casos, **81** linhas, 2026-11-29); `CaseSet.load` (`cases.py:81`) é o leitor honesto.
- **Nunca** chamar o conjunto de "o vetor de métricas": o REQ-AT-EVAL-01 pede **≥30** casos anotados à mão — são **35** em **6** pastas. Um rótulo pode estar **incompleto** sem estar errado (`q014` tinha 1 nota de 5); o critério: *uma nota responde se tem uma secção cujo tema é a pergunta*.
- **Nunca** tratar o `seq` do log como ordem global (`log.py:60`) nem ler o indice de **106,9 MiB** sem necessidade (doctor, 2026-10-31): `measure` abre o `athena/retrieval/index.sqlite` em `mode=ro` (`measure.py:231-232`). Regras herdadas (mutacao de global de modulo, estado do git): ver [`../AGENTS.md`](../AGENTS.md).

## STATE: os numeros deste subpacote

| Medida | Numero | Medido em |
| - | - | - |
| Pacote | **7** módulos / **1.511** linhas (measure 322 · profile 308 · metrics 265 · hillclimb 269 · cases 165 · log 105 · __init__ 77) | wc -l, 2026-11-29 |
| Superfície pública | `__all__` com **27** nomes (AST) | 2026-11-29 |
| Espaço de ação | **12** Eixos em 7 camadas · **8** tunáveis · **4** bloqueados | profile.py, 2026-11-29 |
| Conjunto dourado | **35** casos (`q001`..`q035`) · **39** referencias · **22** caminhos distintos · **33** tags · **6** pastas (`3_indice` · `2_projeto` · `5_atomicas` · `6_permanentes` · `4_leitura` · `research`) · 81 linhas fisicas · 1 caso com >1 nota (`q014`, 5) | 2026-11-10 (contagem de `athena/eval/cases.jsonl`) |
| Qualidade | recall@20 **0,9943** · MRR **0,7203** · hit-rate@20 **1,0000** · precision@20 **0,2286** · p95 **142,0 ms** quente · `bracos: bm25, dense, graph` · `degraded: ()` · **rc=0** · **35/35** casos com HIT | 2026-11-10 (`athena eval measure`) — ⚠️ o `0,3810` de 2026-11-01 ficou obsoleto (mede o conjunto de 21 casos, antes do `qvec`) |
| Suíte | **333** testes coletados (`pytest tests -q --collect-only`) | 2026-11-29 |

## THE GATE

O número tem de ser reproduzível de um clone. ✅ **As 3 pendências de 2026-11-03 fecharam em 2026-11-10**: o conjunto tem **35** casos em **6** pastas (22 caminhos distintos), ≥30 cumprido, e o pacote + `cases.jsonl` estão **rastreados** no git. A medição passou os 3 alvos: recall@20 **0,9943** · MRR **0,7203** · hit **1,0** · **rc=0**.
⚠️ **Aberto para a próxima onda:** (a) o held-out **disjunto** que `promotion_note` pede ainda não existe (os 35 são o conjunto de medida); (b) a **auditoria** dos 35 rótulos contra o corpus inteiro não foi feita (`q014` provou que um rótulo pode estar incompleto sem estar errado); (c) a ratificação do dono (OQ-10) continua aberta. ⚠️ O `REPORT-eval-golden-set.md` citado pelo card anterior **não existe** neste repo standalone.
