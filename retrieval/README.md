# `retrieval/` — o motor (promovido na W2 — **feito em 2026-10-26**)

> **Status da W2:** ✅ **promovido e provado**. O motor esta aqui dentro do
> repo, o indice foi reconstruido **neste diretorio** e a casca
> (`src/athena/retrieve.py`) responde `athena ask "<pergunta>"`.

Este diretório **recebe** o motor de retrieval que hoje vive em
`code_space/vault-search-design/` (⚠️ workspace **sem git**).

## Por que promover

O motor já está **medido e funcionando** — 1.321 notas, 13.509 chunks, 6.231
arestas, 106,89 MiB, **1,25 ms** p50 (BM25+grafo) / **3,34 ms** (híbrido
completo). Ele não precisa ser reescrito; precisa **parar de depender de uma
pasta sem versionamento**.

O `DESIGN.md` do upstream vira **contrato** aqui: é a referência que o runtime
da Athena valida contra. Regressão de latência ou de recall é uma regressão
contra aquele documento.

## Passo de promoção (W2) — **executado em 2026-10-26**

```powershell
# 1. copiar o motor (o índice NÃO entra no git — é derivado e reconstruível)
Copy-Item ..\..\vault-search-design\vaultsearch.py   retrieval\
Copy-Item ..\..\vault-search-design\DESIGN.md        retrieval\
Copy-Item ..\..\vault-search-design\bench_final.py   retrieval\
Copy-Item ..\..\vault-search-design\test_dense.py    retrieval\

# 2. o índice é derivado: 106,89 MiB fora do git
#    (athena/.gitignore ja cobre retrieval/index.sqlite)

# 3. provar que a ordem nao mudou
python retrieval\vaultsearch.py --build
python retrieval\vaultsearch.py "embedding vector dimensions"
# esperado: o mesmo top-5 do DESIGN.md §9 (0.01639 / 0.01613 / 0.01587 ...)
```

### A prova (medida em 2026-10-26)

| Medida | Valor |
|---|---|
| build | **120 s** (o upstream mediu 341 s no build frio) |
| corpus | 2.172 arquivos → **1.321 notas** |
| indice | **13.509 chunks**, **6.231 arestas**, **106,89 MiB** — identico ao upstream |
| escada de scores | 0.01639 / 0.01613 / 0.01587 / 0.01562 / 0.01538 — **a mesma** do DESIGN.md §9 |
| latencia | 1,07 ms / 0,87 ms / 1,15 ms nas 3 consultas (alvo: p50 1,25 ms) |
| casca | `PYTHONPATH=src python -m athena ask "embedding vector dimensions"` → 20 candidatos com caminho real + `degraded: dense` |
| testes | `athena/tests/test_retrieve.py` — 2 passed (o segundo roda contra o indice real) |

⚠️ **O braco denso continua fora** (sem provider — D-3): a casca reporta
`degraded: dense` em vez de fingir resultado.

## O que **não** é promovido

| Artefato | Motivo |
|---|---|
| `index.sqlite` (106,89 MiB) | derivado e reconstruível; fora do git |
| `__pycache__` / `.pyc` | lixo |
| `DESIGN.md` **editado** | ele é **contrato**, não histórico — correção se faz por acréscimo, com data |

## Fonte

`code_space/vault-search-design/` — medido em 2026-10-25 contra o vault real
(`G:\Other computers\My Laptop\notas_estudo`).
