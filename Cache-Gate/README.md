# CacheGate AI

CacheGate AI is a semantic caching and evaluation project for support-chat applications. It reduces repeated LLM calls by checking whether a new customer question is semantically similar to a previously answered question, while an evaluation pipeline verifies answer quality and detects regressions over time.

The project combines:

- A local embedding model for semantic similarity
- Redis semantic caching
- Groq and Mistral models for answer generation
- Gemini 2.5 Flash as an LLM-as-a-Judge evaluator
- SQLite for evaluation history and baseline comparisons
- A Typer and Rich command-line interface

## How It Works

```mermaid
flowchart LR
    Q["Incoming support question"] --> E["BAAI/bge-small-en-v1.5\nLocal embedder"]
    E --> C{"Redis semantic cache"}

    C -->|"Similarity meets threshold"| H["Return cached answer"]
    C -->|"Similarity misses threshold"| R["Generate a response"]

    R --> G["Groq primary provider"]
    G -->|"Failure or unavailable"| M["Mistral free-tier failover"]
    G --> A["RouteResult"]
    M --> A
    A --> S["Store answer in Redis cache"]
    S --> O["Return generated answer"]

    T["Golden test set"] --> P["Async threshold sweep"]
    P --> J["Gemini 2.5 Flash judge"]
    J --> V["Verdict: pass / fail"]
    V --> DB["SQLite evaluation history"]
    DB --> X["Baseline and regression gate"]
```

1. The embedder converts the incoming question into a vector.
2. The router compares the vector with entries in Redis.
3. A sufficiently similar question returns the cached answer.
4. If no suitable cache entry exists, Groq generates an answer.
5. Mistral acts as a free-tier failover provider.
6. The answer is cached for future semantically equivalent questions.
7. The evaluator runs test cases across similarity thresholds.
8. SQLite stores results and compares them with the previous baseline.

## Features

- Semantic cache hit detection for paraphrased questions
- Near-miss protection to prevent unrelated questions receiving cached answers
- Configurable similarity thresholds
- Primary-provider routing with Mistral failover
- Local embedding generation
- Asynchronous threshold sweeps
- Rate-limit pacing for external model providers
- LLM-as-a-Judge evaluation using Gemini 2.5 Flash
- Verdict caching to avoid repeated evaluation calls
- Retry handling for provider and judge failures
- SQLite run history and baseline regression checks
- Rich terminal reports

## Project Structure

```text
cachegate-ai/
├── config/
│   └── settings.py
├── data/
│   ├── seed_faqs.json
│   └── golden_set.json
├── src/
│   └── cachegate/
│       ├── __init__.py
│       ├── schemas.py
│       ├── embedder.py
│       ├── router.py
│       ├── judge.py
│       ├── runner.py
│       ├── storage.py
│       └── cli.py
├── tests/
│   ├── test_router.py
│   └── test_storage.py
├── .env.example
├── .gitignore
├── pyproject.toml
├── diagram.svg
└── README.md
```

### Component Overview

| Component | Responsibility |
|---|---|
| `config/settings.py` | Loads API keys, Redis configuration, model names, and evaluation thresholds with Pydantic settings. |
| `data/seed_faqs.json` | Contains canonical support FAQs preloaded into the semantic cache. |
| `data/golden_set.json` | Contains paraphrase hits, near-miss traps, and uncached test cases. |
| `src/cachegate/schemas.py` | Defines Pydantic models for test cases, routing results, judge verdicts, and reports. |
| `src/cachegate/embedder.py` | Provides a singleton local Hugging Face embedder using `BAAI/bge-small-en-v1.5`. |
| `src/cachegate/router.py` | Performs Redis semantic cache lookup and routes cache misses to Groq or Mistral. |
| `src/cachegate/judge.py` | Uses Gemini 2.5 Flash to judge generated answers and caches verdicts. |
| `src/cachegate/runner.py` | Runs asynchronous threshold sweeps and applies rate-limit pacing. |
| `src/cachegate/storage.py` | Saves runs in SQLite and compares results with stored baselines. |
| `src/cachegate/cli.py` | Exposes the `check`, `sweep`, and `history` commands. |

## Requirements

- Python 3.11 or newer
- Redis
- Internet access for Groq, Mistral, and Gemini API calls
- API credentials for the providers you enable

## Installation

Clone the repository and enter the project directory:

```bash
git clone <your-repository-url>
cd Cache-Gate
```

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the project:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

## Configuration

Create a local environment file:

```bash
cp .env.example .env
```

Example values:

```dotenv
GROQ_API_KEY=your-groq-api-key
MISTRAL_API_KEY=your-mistral-api-key
GEMINI_API_KEY=your-gemini-api-key
REDIS_URL=redis://localhost:6379/0

CACHE_THRESHOLD=0.82
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
GROQ_MODEL=your-selected-groq-model
MISTRAL_MODEL=your-selected-mistral-model
GEMINI_MODEL=gemini-2.5-flash
```

Do not commit `.env`, API credentials, SQLite databases, or local model/verdict cache files.

## Redis Setup

Start Redis locally with Docker:

```bash
docker run --name cachegate-redis \
  -p 6379:6379 \
  -d redis:7-alpine
```

Verify that Redis is available:

```bash
redis-cli ping
```

The expected response is:

```text
PONG
```

Alternatively, set `REDIS_URL` to a managed Redis instance and ensure its network access and credentials are configured.

## CLI Usage

Once the project is implemented and installed, the CLI alias is:

```bash
cachegate --help
```

### Check a Single Question

```bash
cachegate check "How can I reset my account password?"
```

This command performs an embedding lookup, reports whether Redis produced a semantic hit or miss, and shows the selected response provider.

### Run a Threshold Sweep

```bash
cachegate sweep
```

This runs the golden test set across configured similarity thresholds. It measures cache behavior and answer quality, then writes an evaluation report and SQLite history entry.

### Inspect Run History

```bash
cachegate history
```

This displays previous evaluation runs and their baseline or regression status.

## Evaluation Design

The golden set should contain separate classes of queries:

| Test category | Purpose | Expected route |
|---|---|---|
| Paraphrase hits | Verify semantically equivalent questions reuse the correct answer | Cache hit |
| Near-miss traps | Prevent similar but different questions from receiving an incorrect answer | Cache miss |
| Uncached queries | Confirm legitimate new questions reach the LLM provider | Cache miss |

The threshold sweep identifies a value that balances:

- Precision: incorrect cached answers avoided
- Recall: valid repeated questions served from the cache
- Latency: reduced provider calls
- Cost: fewer paid model requests

Gemini 2.5 Flash produces an independent verdict for response quality. Verdict caching is used to prevent repeated judging of identical inputs and outputs.

## Regression Gate

After a run, CacheGate compares the new results with the stored baseline in `eval_history.db`.

A run may fail the regression gate if it causes one or more significant degradations, such as:

- A reduction in cache precision
- A reduction in correct-answer coverage
- An increase in near-miss cache hits
- A decrease in judged pass rate
- A new provider failover or error pattern

The exact thresholds and pass criteria are configurable in `config/settings.py`.

## Testing

Run the unit tests:

```bash
pytest
```

Target the router tests:

```bash
pytest tests/test_router.py
```

Target the storage tests:

```bash
pytest tests/test_storage.py
```

## Development Status

The repository currently contains the initial project structure and diagram. The source modules and test suite shown in the structure are intended implementation surfaces and may still need to be completed.

Before release, verify that the following implementation files are present:

- `pyproject.toml`
- `config/settings.py`
- `src/cachegate/router.py`
- `src/cachegate/judge.py`
- `src/cachegate/runner.py`
- `src/cachegate/storage.py`
- `src/cachegate/cli.py`
- `data/seed_faqs.json`
- `data/golden_set.json`
- `.env.example`
- Router and storage unit tests

## Architecture Diagram

The original diagram source is available at [diagram.svg](diagram.svg). It documents the repository layout and planned module responsibilities.

## Troubleshooting

### Redis connection fails

Check that Redis is running and confirm the URL:

```bash
redis-cli -u redis://localhost:6379/0 ping
```

### Embedding model download fails

Ensure that network access is available because Hugging Face may need to download `BAAI/bge-small-en-v1.5` on the first run.

### Provider API requests fail

Verify the matching API key and model name in `.env`. If Groq is unavailable, the router should fall back to Mistral when failover credentials and configuration are present.

### Judge rate limits occur

Reduce evaluation concurrency or increase pacing in the runner. Repeated identical verdict checks should reuse cached judge results where configured.

## Security

- Keep all API keys in `.env`.
- Never place secrets in source files or test fixtures.
- Restrict Redis access in production.
- Add Redis authentication and TLS for remote deployments.
- Review cached support answers for sensitive or personally identifiable information.

## Contributing

1. Create a focused feature branch.
2. Follow the existing Pydantic and async patterns.
3. Add or update tests for behavioral changes.
4. Run the test suite before submitting a pull request.
5. Do not commit generated databases, environment files, or caches.

## License

Add the project license here before publishing or distributing the repository.
