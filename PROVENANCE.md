# PROVENANCE — de onde veio este repo

> **Medido em:** 2026-11-08, PC `flytwist` (`100.119.110.9`)
> **A decisão:** [`ADR-0046`](https://github.com/matheusmendes720/mobile-harness/blob/main/docs/adr/ADR-0046-os-produtos-sao-para-repos-proprios-com-ci-cd-para-a-vps.md)
> (o produto sai do monorepo; o `mobile-harness` fica com o substrato e os contratos transversais)

## O código

| | |
|---|---|
| **Origem** | `matheusmendes720/mobile-harness`, o escopo `athena/` |
| **Ref declarado** | `8b57383e3b60c35b9acf29d08b4ad5cfcf477b25` |
| **Como saiu** | `git subtree split --prefix=athena` ⇒ a **história do produto** (10 commits, desde `4b234e9`, 2026-10-26) |
| **O conteúdo** | a **working tree** do `mobile-harness` em 2026-11-08, não o commit |

⚠️ **O conteúdo veio da working tree, não do commit.** O `mobile-harness` tem
**88 ficheiros do produto por versionar** (incluindo **11 ADRs** da Athena, as
*requirements*, as *specs* e o conjunto dourado do eval) que viviam **só na
árvore** ⇒ ⇒ a ADR-0040 D-9 (*"a espinha de decisões é versionada antes de
migrar"*) estava **por fechar** ⇒ ⇒ este repo **fecha-a**: o que estava na
árvore passou a estar **no git**.

## O que **não** vem

⚠️ **Os ancestrais pré-monorepo não vêm.** O `git subtree split` começa no
commit que **moveu** o produto para o monorepo (`4b234e9`, 2026-10-26). Os
esqueletos de antes — 3 commits por produto — vivem **só em disco**, em
`code_space/athena` e `code_space/hefesto` (sem remote), e **continuam lá**.
⇒ **não são perdidos**: são simply *anteriores* a este repo.

## O que foi **acrescentado** na migração (2026-11-08)

Estas são as mudanças que a migração exigiu — cada uma com arazão:

| Ficheiro | O que mudou | Porquê |
|---|---|---|
| `pyproject.toml` | **`websockets>=12` declarado** | o `/v1/ws` (ADR-0044 D-1) **não sobe** num contentor limpo sem a dependência declarada |
| `src/athena/__main__.py` | **`serve-http` aceita `--host`** | o default continua a ser loopback (o tailnet), mas **no contentor** o loopback é a rede do contentor ⇒ a publicação passa a ser do servidor (ADR-0043 D-6) |
| `retrieval/vaultsearch.py` | **o vault e o índice são lidos por env** | o caminho estava **fixo** (`G:\...`) ⇒ num contentor Linux o rebuild construía um **índice vazio em silêncio** |
| `retrieval/vaultsearch.py` | **o rebuild promove com `os.replace`** | o `build()` apagava o índice **antes** de construir ⇒ um rebuild falhado deixava o serviço **sem índice** (a D-9 da ADR-0045) |
| `deploy/` | o `Dockerfile`, o `compose.yml`, o healthcheck, o job e o deploy | o repo **não tinha** nenhum artefacto de deploy (ADR-0040: 0 `Dockerfile`, 0 compose, 0 workflow) |
| `ci/` | o portão de dívida (`ruff` + `mypy` com base datada) | o lint **não está verde** ⇒ uma CI a exigir zero seria ruído desde o primeiro dia |
| `.github/workflows/` | a CI (4 portões) e o CD (com portão de runtime e rollback) | *"o gate que não é gate precede o deploy"* (ADR-0040 D-10) |
| `tools/contract-drift-check.py` + `contracts/` | o portão de drift e a **cópia** do contrato | o que se herda viaja como **dependência versionada** (ADR-0040 D-5) |

## O contrato herdado

A cópia vive em `contracts/vendor/` e a **proveniência** no
`contracts/MANIFEST.json` (sha256 por ficheiro + o ref de origem).

```bash
# o portão: a cópia ainda é a mesma coisa que o canónico?
python tools/contract-drift-check.py --manifest contracts/MANIFEST.json --check-latest

# o auto-teste do portão (prova que ele reprova o que tem de reprovar)
python tools/contract-drift-check.py --self-test
```

⚠️ O portão **falha fechado**: sem um token de leitura do canónico (repo
privado), ele **reprova** e diz porquê — porque *"não consegui verificar"* não é
*"não há drift"*.

## O que **não** está aqui

- **Nenhum segredo.** Os tokens são ficheiros no host (`deploy/README.md`).
- **O `index.sqlite`** (112 MB) — é **derivado** e vive no volume 2.
- **O `telegram/`** — é **transporte partilhado** e fica no `mobile-harness`
  (ADR-0046 D-1).
- **O corpus** — o clone do vault é feito pelo **job**, no servidor.
