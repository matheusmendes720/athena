# 04 — Exposição e enforcement: quanto do acervo é alcançável, por quem

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Porque este documento existe:** o dono respondeu à pergunta da exposição com
> *"don't know how at this point.. need to deep inspect and investigate what were really
> actually has"*. ⇒ **isto é a investigação**, não a decisão. A decisão fica em
> [`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-1**.

---

## 0. O resultado em uma linha

> ⚠️ **A read-only que o repo promete não é executada em lado nenhum do caminho de rede.**
> As 51 tools MCP — **22 das quais mutam o acervo** — já são alcançáveis de qualquer
> par do tailnet, com o **bearer** como única barreira. ⇒ **a pergunta não é "corpo bruto ou
> não", é "quem alcança as 51 tools".**

---

## 1. A superfície medida — o inventário

### 1.1 O que está no ar

| item | medido | evidência |
|---|---|---|
| o servidor MCP | `obsidian-mcp-headless.js` **3.2.0** · **2 387 704 bytes** · sha256 `807e8b89…` | [`../../knowledge/docs/REGISTRY.md`](../../../knowledge/docs/REGISTRY.md) **F-013** |
| onde corre | `node obsidian-mcp-headless.js --http --port 27201` ⇒ `127.0.0.1:27201` | idem · [`../../knowledge/README.md`](../../../knowledge/README.md) |
| a superfície | **51 tools**, protocolo `2025-06-18` | REGISTRY **F-013.1** |
| as que **mutam** | **22** (43%) pela allowlist da Athena · **23** (45%) pela F-037 | [`../../athena/contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json):6 · REGISTRY **F-037** |
| a rota no tailnet | **`/knowledge` → `http://127.0.0.1:27201`** — `tailscale serve --set-path` | [`../../knowledge/README.md`](../../../knowledge/README.md):83 |
| o que a rota é | um **proxy reverso puro**, sem filtro | [`../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1):50 |
| a barreira | o **bearer** do servidor HTTP (`--data FILE`, `--print-token`) | REGISTRY F-013 (`--help` medido) |

### 1.2 ⚠️ As três coisas que o repo **declara** e **não executa**

| a declaração | onde | o que a medição mostra |
|---|---|---|
| *"A allowlist de tools é read-only no v0"* | [`../../athena/contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json) · `REQ-AT-BASE-03` | **validada** (5 regras, 5 testes) e **sem consumidor** — *"o read-only vale por **ausência de chamador**"* ([`../DESIGN-drilldown.md`](../DESIGN-drilldown.md):121) |
| *"As 23 tools de escrita (de 51) sao **EXCLUIDAS por padrao no cliente**"* | [`../../knowledge/config/index-policy.json`](../../../knowledge/config/index-policy.json):138 | **zero consumidores** — o `read_only_tools` não é lido em `knowledge/scripts/` (grep de `read_only\|readOnly\|index-policy` ⇒ **0 ocorrências**) |
| *"o cliente MCP da Athena **não existe** ⇒ a allowlist é verificada e **não obedecida por ninguém**"* | [`../specs/SPEC-07-telegram-surface.md`](../specs/SPEC-07-telegram-surface.md):399 | ✅ **confirmado** — e o risco está marcado **alto** |

⚠️ **E a leitura do `knowledge/README.md` está errada.** Ela diz que a exclusão acontece *"por
padrão no cliente"* — mas **a rota do tailnet não passa por nenhum cliente**: ela vai
direto ao servidor. ⇒ **o cliente que faria a exclusão não está no caminho de rede.**

### 1.3 ⚠️ Por que a correcção **não** pode ser "uma flag"

O `--help` do servidor, **medido** (REGISTRY F-013):

```
Usage: obsidian-mcp-headless [vault-path] [options]
  --no-semantic   Do not offer search_vault_smart (it downloads a model on first use)
  --http          Serve over HTTP on 127.0.0.1 with a bearer token (default: stdio)
  --port N        HTTP port (default: the first free port from 27201)
  --data FILE     State file for the HTTP token
  --print-token   Print the HTTP bearer token and exit
```

⇒ **Não existe modo read-only.** E o binário é um **artefacto de release pré-compilado**
(2,3 MB, sha256 fixo) ⇒ **o repo não o pode patchar** ⇒ a enforcement **tem de viver à frente
dele**.

---

## 2. Os três candidatos — e o que cada um custa

O que seria uma "rota pública de leitura"? Três formas de servir o acervo.

| | **A · projeção** | **B · corpo cifrado no cliente** | **C · corpo em claro** |
|---|---|---|---|
| **o que serve** | respostas, citações, títulos | o corpo das notas, **em ciphertext** | o corpo das notas, **em claro** |
| **o que o servidor vê** | o acervo inteiro (ele calcula) | **nada** — só bytes | o acervo inteiro, e **qualquer um** |
| **custo medido** | **≈ 0** — a projeção **já existe**: `POST /v1/ask` devolve `answer` + `cited` + `evidence[]` ([`../../athena/src/athena/service.py`](../../src/athena/service.py)) | um **protocolo de sincronização** inteiro: construtor de snapshot, versionamento, rotação de chave, delta | **≈ 0** |
| **o que permite ler tudo, offline** | ❌ não | ✅ **sim** | ✅ sim |
| **o risco principal** | o acervo continua atrás do tailnet | a chave está no telefone (perde-se com ele) | o acervo pessoal fica **legível a quem tiver o token** |
| **o risco de hoje** | — | — | ⚠️ **é MENOR do que o risco já existente**: o MCP já lê (`get_vault_file`) e **escreve** |

### 2.1 A medição que decide o tamanho do problema

```
acervo: G:\Other computers\My Laptop\notas_estudo
RESULT arquivos md/canvas: 2229
RESULT bytes: 60555103 (57.7 MiB)
RESULT diretorios: 1765  erros: 0
```
— `node logs/measure-vault.js`, 2026-11-02, leitura seule, 0 erros.

⇒ **57,7 MiB** de markdown num acervo de **2 229** notas em **1 765** pastas.

⚠️ **1 765 pastas para 2 229 ficheiros = 1,26 ficheiros por pasta.** O acervo é **extremamente
fragmentado** ⇒ isso é um dado para o `dataview` pedido em **RQ-01** e para a navegação por
subpasta do Mini App (**RQ-18**), não um detalhe.

⇒ **O "ler tudo offline" é barato:** 57,7 MiB crus comprimem-se para ~15–20 MiB. Um snapshot
dessas dimensões **cabe num telefone** e **cabe num tailnet** (o `SPEC-transport-data-plane.md`
já mede a latência do canal).

---

## 3. Onde vive a enforcement — a única resposta possível

| opção | veredicto |
|---|---|
| **um cliente MCP novo na Athena** (a peça que falta) | ❌ **insuficiente** — protege a Athena, e **não** a rota `/knowledge`, que vai direto ao servidor |
| **uma flag no servidor** | ⛔ **não existe** (§1.3) |
| **patchear o binário** | ⛔ **não** — é um artefacto de release com sha256 fixo |
| **um gateway à frente do MCP** | ✅ **é a única** — e serve as duas rotas |

⇒ **Um gateway**, e a rota passa a apontar para ele:

```
   telefone  ──HTTPS──▶  /knowledge   ──▶  GATEWAY  ──▶  127.0.0.1:27201  (MCP)
                                 ▲           │
                                 │           ├─ tier `read`    → passa
                                 │           ├─ tier `guarded` → exige G0 (aprovação humana)
                                 │           └─ tier `write`   → 403, SEMPRE
```

⚠️ **A ordem importa:** o gateway vem **antes** de qualquer rota pública. Uma rota pública
publicada *antes* do gateway **publica uma superfície de escrita**.

---

## 4. Como o read-only se **prova**

⚠️ **Um read-only declarado não é um read-only provado.** A allowlist da Athena é *validada*
e ainda assim não é *obedecida* — e o `eval` media, reprovava e **saiia 0** até 2026-11-01.
O read-only é uma **propriedade negativa**: só se prova **tentando violá-la**.

⇒ **O gate (D-6) tem duas caras, e as duas têm de ser negativas:**

| # | o gate faz | o que exige |
|---|---|---|
| **G-1** | **tenta** chamar uma tool do tier `write` pela rota | **403 / recusa** — e o corpo diz *qual* tier e *porquê* |
| **G-2** | **tenta** chamar uma tool do tier `guarded` **sem** aprovação | **recusa** — e o registo mostra que a aprovação é o que a desbloqueia |

⚠️ **Um gate que só verifica o que *passa* não prova nada** — passa tanto com o gateway
presente como com ele ausente. É o mesmo defeito do **A-3**: *"passa" porque o grounding não
existe*.

---

## 5. A ★ recomendação — e porque ela muda a pergunta

**★ O que eu recomendo ao dono (e o que destrava):**

| # | recomendação | porquê | destrava |
|---|---|---|---|
| **1** | **Fechar a superfície de escrita primeiro** — o gateway à frente do 27201, com a rota a apontar para ele | é uma **exposição viva hoje**, independente de qualquer rota pública | D-2 · o `REQ-AT-BASE-03` passa de *"sem consumidor"* a **propriedade** |
| **2** | A rota pública serve a **projeção** (candidato **A**) | **já existe** (`/v1/ask`) e expõe **menos** do que o MCP já expõe ⇒ o custo é ≈ 0 e o risco é o menor | D-1 · o ciclo de leitura |
| **3** | O **"ler tudo offline"** resolve-se com um **snapshot local no telefone**, sincronizado pelo tailnet **quando ele está de pé** — **não** por uma rota pública de corpo cru | 57,7 MiB comprimem-se para ~15–20 MiB ⇒ cabe; e **não exige publicar nada** | RQ-28 (metade "ler") |
| **4** | A **escrita** fora do tailnet é pelo **Telegram**, como **rascunho** + aprovação do dono | o `CONTRACT.md` §2 já diz: *"`/write` cria **rascunho**; nada entra no vault sem aprovação do dono"*; e a perna PC↔Telegram **não depende da rede do telefone** | RQ-28 (metade "escrever") |

⇒ **A consequência:** as três operações de **RQ-28** (*ler, perguntar e escrever* fora do tailnet)
têm **três casas diferentes** — e **nenhuma delas exige publicar o corpo cru**:

| operação | casa | porquê |
|---|---|---|
| **ler** | snapshot local no telefone (57,7 MiB) | funciona **sem rede nenhuma** depois de sincronizado |
| **perguntar** | rota pública da **projeção** | o motor corre no PC; o telefone só precisa de pedir e receber |
| **escrever** | rascunho pelo **Telegram** + aprovação | a perna PC↔Telegram é independente do tailnet |

⇒ **O candidato C (corpo em claro) fica fora** — e o **B (cifrado no cliente) fica
dispensado para o "ler tudo"**, porque o snapshot local já o resolve sem publicar nada.

---

## 6. O que este documento **não** decide

- ❌ **O conteúdo da rota pública** — a recomendação é **A** (projeção), mas a assinatura é do
  dono ([`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-1**).
- ❌ **Onde vive o gateway** (outro processo? um proxy do `tailscale serve`? o `bridge`?) — é
  desenho, e o desenho é da fase de specs.
- ❌ **A chave do snapshot no telefone** — keystore, `initData` do Telegram, ou derivada — é
  **D-1** e depende do `initData` já previsto na ADR-0012 D3.
- ❌ **A autenticação da rota pública** — bearer, mTLS, ou *device binding* — e ⚠️ **o acervo
  é pessoal**: 23/51 tools mutam-no.
