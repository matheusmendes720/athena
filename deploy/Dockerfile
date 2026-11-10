# syntax=docker/dockerfile:1
#
# A Athena, como contentor.
#
# As decisões que este ficheiro carrega (e de onde vêm):
#   · ADR-0040 D-1 — **um** compose por produto: o ciclo de release de cada
#     produto é independente.
#   · ADR-0043 D-4 — o host-alvo é um servidor dedicado **Linux**; este PC
#     deixa de ser o host (é o cockpit).
#   · ADR-0044 C-1 — o `/v1/ws` vive no mesmo app FastAPI, mas o servidor WS
#     precisa de `websockets` **declarado** — sem isso, um contentor limpo
#     não sobe.
#   · `docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md` — o
#     desenho: 3 contentores, 2 volumes, 1 job.
#
# **UMA imagem, UM papel.** O papel é o **comando**, não o build.
#
#   api → python -m athena serve-http --host 0.0.0.0 --port 27210
#
# ⚠️ **O `bot` do Telegram não entra aqui.** `athena serve` ainda levanta
# `NotImplementedError` (SPEC-07) ⇒ um contentor `bot` seria um contentor em
# crash-loop, que é pior do que não existir. O canal (`telegram/`, V2.3) é
# **transporte partilhado** e fica no `mobile-harness` — decisão do dono em
# 2026-11-08. Quando o bot existir, é `command:` a mudar — **não** uma imagem
# nova: a api e o bot partilham os contratos, o cliente do store e a camada de
# serviço, e não podem divergir no build.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# `curl` para o healthcheck falar HTTP; `ca-certificates` para o TLS do
# Telegram e da MiniMax. ⚠️ uma imagem sem cacerts falha a **verificar** o
# certificado — e o sintoma aparece como "network is unreachable", que
# engana quem procura a rede.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# As dependências saem do **manifesto**, não de uma lista escrita aqui.
#
# Uma lista escrita à mão é uma segunda verdade: no dia em que o manifesto
# muda e a lista não, a imagem instala um mundo diferente do que o repo
# declara — e "instalado" não é prova de nada. O `tomllib` é do Python 3.11,
# que é a versão do contentor.
COPY pyproject.toml README.md ci/constraints-ci.txt /tmp/app/
RUN python -c "import pathlib, tomllib; \
d = tomllib.loads(pathlib.Path('/tmp/app/pyproject.toml').read_text(encoding='utf-8')); \
pathlib.Path('/tmp/app/requirements.txt').write_text('\n'.join(d['project']['dependencies']), encoding='utf-8')" \
 && pip install --no-cache-dir -c /tmp/app/constraints-ci.txt -r /tmp/app/requirements.txt

# O código. ⚠️ o `pyproject` empacota o motor e os contratos
# (`force-include`), e o `core/paths.py` resolve **a fonte primeiro, o pacote
# depois** ⇒ os três directórios vão para o workdir E para dentro do pacote.
COPY src/ /app/src/
COPY contracts/ /app/contracts/
COPY retrieval/ /app/retrieval/
COPY eval/ /app/eval/
COPY deploy/healthcheck.py /app/deploy/healthcheck.py
COPY README.md /app/README.md

# ⚠️ **O portão do braço denso entra na imagem.** Medido a 2026-11-09: o
# `Turn` devolvia `degraded: ["dense"]` em **todos** os turnos e ninguém sabia
# se a causa era o provider, a dimensão, a extensão ou o índice **vazio** —
# quatro causas com o mesmo sintoma. ⇒ o portão mede as três e compara com uma
# **declaração** versionada (`ci/dense-arm.json`), que também entra na imagem
# ⇒ ⇒ o CD pode correr o portão **dentro do contentor** e reprovar quando o
# estado deixar de bater com a declaração (ou quando alguém declarar o braço
# ligado e ele não estiver).
#
# ⇒ **dois ficheiros, versionados**: o portão (`ci/check-dense-arm.py`) e a
# declaração (`ci/dense-arm.json`). O `ci/` inteiro **não** vai para a imagem
# (os auto-testes são da CI, não do runtime).
COPY ci/check-dense-arm.py /app/ci/check-dense-arm.py
COPY ci/dense-arm.json /app/ci/dense-arm.json

# ⚠️ **A sonda do fornecedor entra na imagem pelo mesmo motivo.** O portão
# acima mede o **índice** e o `deploy/check-credentials.sh` mede se a chave
# **está lá** ⇒ ⇒ **ninguém perguntava ao fornecedor se ele responde** — e a
# resposta (medida a 2026-11-10) era `HTTP 200` com
# `base_resp.status_code=1002`: a cota de embeddings a zero. ⇒ ⇒ a sonda é a
# perna que falta: ela diz a **causa** (`cota`, `credencial`, `saldo`, …) e
# **de quem é a acção**.
#
# ⇒ ⇒ **é na caixa que ela corre**: é lá que há a credencial
# (`ATHENA_SECRETS_DIR=/run/secrets`) e há rede. Na CI só corre o
# **auto-teste** (a decisão é uma função pura ⇒ sem rede, sem chave e sem
# dependências instaladas).
#
#   docker exec athena-api-1 python3 /app/ci/check-embed-provider.py --json
COPY ci/check-embed-provider.py /app/ci/check-embed-provider.py

# ⚠️ O `pyproject.toml` tem de estar **também** em `/app`: o `pip install .`
# ⚠️ abaixo corre no workdir ⇒ ⇒ sem ele aqui, o build morre com
# ⚠️ `Directory '.' is not installable. Neither 'setup.py' nor
# ⚠️ 'pyproject.toml' found`. Medido 2026-11-08 na CI (run `42504250765`).
COPY pyproject.toml /app/pyproject.toml

# `--no-deps`: as dependências já vêm da camada de cima, pelo manifesto.
RUN pip install --no-cache-dir --no-deps .

# O healthcheck mede o **plano de dados**: o índice responde. Um contentor que
# diz "vivo" sem índice é uma mentira — e o envelope já traz `degraded` para
# dizer a verdade; o healthcheck é que decide se essa verdade é saúde ou não.
#
# ⚠️ **O healthcheck não reinicia o contentor.** Um `unhealthy` diz "isto
# está partido"; quem decide o que fazer com essa verdade é o operador (e o
# `degraded` no corpo da resposta diz o *quê*).
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD ["python", "/app/deploy/healthcheck.py", "http://127.0.0.1:27210/health"]

EXPOSE 27210

CMD ["python", "-m", "athena", "serve-http", "--host", "0.0.0.0", "--port", "27210"]
