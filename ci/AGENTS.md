# AGENTS.md — `ci/`

**Escopo:** os portões de qualidade da Athena — **13** ficheiros versionados, **2.648** linhas (9 `.py` + 3 `.json` + 1 `.txt`; `git ls-files` + `wc -l`, 2026-11-29). Score 8 — domínio distinto: os portões que a CI executa.
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do repo; este card não as repete.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`, main). Os workflows que invocam estes portões vivem em [`.github/workflows/`](../.github/workflows/) (`ci.yml` 286 · `cd.yml` 294).

## OVERVIEW

Um portão é um **ficheiro versionado**, nunca um `run:` inline na CI — *"um portão que vive dentro do script que o usa não se pode testar sozinho"*. Cada portão tem o seu `ci/*-selftest.py` (fake injetado: `docker`, `SECRETS_FILE=`, `SSH_DIR=` fora de `~/.ssh`). A CI arbitra em **Python 3.11** (a versão do contentor), não o 3.14 do PC.

## WHERE TO LOOK

| Portão | Ficheiro | O que mede |
|---|---|---|
| dívida de lint/type | [`baseline-check.py`](./baseline-check.py) (590) | conjunto de erros `ficheiro#código` vs [`baseline.json`](./baseline.json); só erros NOVOS |
| braço denso | [`check-dense-arm.py`](./check-dense-arm.py) (339) | declaração [`dense-arm.json`](./dense-arm.json) vs medição do índice (vec0, vectores, dimensão) |
| provider de embeddings | [`check-embed-provider.py`](./check-embed-provider.py) | sonda MiniMax `embo-01`; dá a CAUSA (`base_resp.status_code`) |
| selftests | `*-selftest.py` (6) | provam que o portão-pai reprova o que tem de reprovar |
| dívida versionada | [`baseline.json`](./baseline.json) · [`code-drift-baseline.json`](./code-drift-baseline.json) | ruff **34** · mypy **4** chaves (medido 2026-11-08, PC 3.11.16 + CI 3.11.18) |
| deps pinadas | [`constraints-ci.txt`](./constraints-ci.txt) | verdes de ontem ≠ de hoje |

## CONVENTIONS

- **Contagem não é baseline**: `baseline-check.py` compara o CONJUNTO de erros (chave `ficheiro#código`), não um teto numérico. O baseline guarda data + versões das ferramentas; a CI é a árbitra. `rc=0` verde · `rc=1` dívida nova · `rc>=2` não mediu.
- **stdout = veredicto, stderr = progresso**; o `rc` é o veredicto. *"Um portão que reprova e sai 0 é pior do que um portão ausente."*
- **Falha fechada**: `check-embed-provider.py` só `rc=0` se o provider devolveu vectores; nunca imprime a chave (só `codigo`/`causa`/comprimento). Taxonomia: `cota` (1002) · `credencial` (1004/2049) · `saldo` · `parametros` · `dimensao` · `rede`.
- **O braço denso está DESLIGADO** ([`dense-arm.json`](./dense-arm.json), medido 2026-11-10 na VPS `athena-api-1`): `vec_chunk` **0** vectores contra 13.109 chunks; vec0 v0.1.9 carrega, dimensão 1536 bate; a causa é a **cota** (1002), não a RAM. Decisão do dono 2026-11-10: nuvem `embo-01`, 1536d. Para LIGAR: `estado=ligado` ⇒ o portão EXIGE extensão + vectores + dimensão.
- **Âncora de símbolo, não de prosa**: o gate de drift ([`../tools/contract-drift-check.py`](../tools/contract-drift-check.py)) exige token que pareça símbolo (`_`/UPPER/CamelCase) — a 1ª versão gerou 229 findings falsos, virou 23 reais.

## ANTI-PATTERNS

- **Nunca** exigir zero erros na CI: a dívida é real (ruff 34 / mypy 4) e o portão compara contra a baseline datada, não contra o zero.
- **Nunca** olhar só para o HTTP 200 do provider: o corpo `base_resp.status_code=1002` (cota zero) passa no HTTP e mata o braço denso.
- **Nunca** mover um portão para um `run:` inline: perde o selftest.
- **Nunca** deixar o baseline ancorar em prosa (229 falsos).
- **Nunca** instalar o transporte `telegram_channel` no job do mypy: muda o número; só no job do pytest, por ref pinado (`SUBSTRATE_REF`, default `0430518…`).

## COMMANDS

```bash
python ci/baseline-check.py ruff --paths src tests ci deploy
python ci/baseline-check.py mypy --paths src ci deploy --config pyproject.toml
python ci/check-dense-arm.py --json          # declaração vs medição
python ci/check-embed-provider.py            # a CAUSA do braço denso morto
python ci/preflight-selftest.py              # + os outros 5 selftests
```
