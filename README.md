# it-llm-pseudoanonymizer

Reversible pseudonymization for Italian markdown/text using an OpenAI-compatible LLM endpoint (LM Studio or remote gateway).

## What it does

- Detects sensitive entities in text with an LLM.
- Replaces each entity with deterministic placeholders (for example `<PERSON_xxx>`).
- Stores forward/reverse mappings in JSON.
- Supports CLI, Python library, and HTTP API.

## Requirements

- Python 3.10+ (3.11 recommended)
- An OpenAI-compatible chat completions endpoint
  - Local LM Studio: `http://localhost:1234`
  - Or remote endpoint

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp runtime.config.example.json runtime.config.json
```

Edit `runtime.config.json` with your LLM endpoint/model.

## CLI usage

```bash
it-llm-pseudo anonymize input.md -o anonymized.md -m mapping.json -c runtime.config.json
it-llm-pseudo deanonymize anonymized.md -o restored.md -m mapping.json
```

## API usage (local, config file mode)

```bash
export RUNTIME_CONFIG_PATH=./runtime.config.json
uvicorn llm_pseudoanonymizer.api:app --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/healthz
```

## Docker deployment

### Option 1: docker compose (recommended)

```bash
cp env.example .env
docker compose up --build -d
```

The API is exposed on `http://localhost:${APP_PORT}` (default `8000`).

### Option 2: plain docker

```bash
docker build -t it-llm-pseudoanonymizer .
docker run --rm -p 8000:8000 \
  -e CONFIG_SOURCE=env \
  -e LLM_MODEL=gpt-oss-20b \
  -e LLM_BASE_URL=http://host.docker.internal:1234 \
  -e ENTITY_CONFIG_PATH=/app/config.json \
  it-llm-pseudoanonymizer
```

## API configuration modes

### 1) File-based (default)

- `RUNTIME_CONFIG_PATH` (default: `runtime.config.json`)

### 2) Environment-based (`CONFIG_SOURCE=env`)

Required:
- `LLM_MODEL`
- `LLM_BASE_URL`
- `ENTITY_CONFIG_PATH`

Optional:
- `LLM_API_KEY` (default empty)
- `LLM_TIMEOUT_S` (default `100`)
- `LOG_LEVEL` (default `INFO`)

## Minimal API example

```bash
curl -X POST http://localhost:8000/anonymize \
  -H "Content-Type: application/json" \
  -d '{"text":"Il mio nome è Mario Rossi e la mia email è mario@example.com"}'
```

## Development notes

- Runtime outputs like `mapping.json` and generated anonymized/restored files should not be committed.
- Keep `config.json` under version control as your entity taxonomy.

