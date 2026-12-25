# AI Novel Writer

AI Novel Writer is a small Python app for outlining and drafting novels in three stages, backed by a local SQLite database with both a command-line interface and a FastAPI server.

The workflow splits generation into three steps:

1. **Story Bible**: turns a genre and rough idea into a novel title, premise, themes, characters, and world details.
2. **Structure**: generates plot threads and a chapter outline with chapter summaries and POV characters.
3. **Prose**: drafts a chapter one page (scene) at a time, writes a condensed summary after each page, and updates chapter and novel word counts automatically.

It defaults to a built-in **mock provider**, so you can try the whole workflow right away without an API key, then switch to Google Gemini or OpenAI when you're ready.

## Quick Start

Requires Python 3.10+.

### With `uv`

```bash
uv venv
# Linux / macOS
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

uv pip install -e ".[dev]"
```

### With `pip`

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\Activate.ps1 on Windows
pip install -e ".[dev]"
```

Installing in editable mode registers the `novel-agent` console script and makes `novel_agent` importable from anywhere—no `PYTHONPATH=.` needed.

## Zero-Key Demo (Mock Mode)

Out of the box, `DEFAULT_PROVIDER` is set to `mock`, which returns deterministic placeholder responses so you can walk through every step locally:

```bash
novel-agent init
novel-agent create --genre "Sci-Fi" --idea "A quiet orbital station hears a strange signal."
novel-agent list
novel-agent manage <NOVEL_ID>
```

Inside `manage`, if the novel doesn't have chapters yet, you'll be asked to generate the structure. From there you can loop between:

- `write` — pick a chapter number, add an optional scene instruction, and generate the next page.
- `read` — print the written pages for any chapter (or a friendly notice if it hasn't been drafted yet).
- `exit` — leave the interactive session.

## Using Gemini or OpenAI

Copy `.env.example` to `.env` and pick your provider:

```env
DEFAULT_PROVIDER=google
GOOGLE_API_KEY=your_google_api_key_here
```

or for OpenAI (or an OpenAI-compatible endpoint):

```env
DEFAULT_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key_here
# Optional:
# OPENAI_BASE_URL=https://api.openai.com/v1
```

If you set `DEFAULT_PROVIDER` to `google` or `openai` without its matching API key, the CLI and API fail fast with a clear error instead of silently falling back to mock output.

### Overriding Models

Each provider picks its own default models across every task (so Gemini mode never tries to call an OpenAI model for quality assessment, and mock mode stays completely offline):

| Provider | Planning / Prose / Assessment | Context Compression |
| --- | --- | --- |
| `google` | `gemini-3.8-flash` | `gemini-3.5-flash-lite` |
| `openai` | `gpt-6.2-sol` | `gpt-6-luna` |
| `mock` | `mock-model` | `mock-model` |

You can override any task individually in `.env` with `MODEL_STORY_PLANNING`, `MODEL_CHARACTER_DEV`, `MODEL_PROSE_GENERATION`, `MODEL_DIALOGUE`, `MODEL_QUALITY_ASSESSMENT`, or `MODEL_CONTEXT_COMPRESSION`.

## API Server

Start the FastAPI server (tables are created automatically on startup):

```bash
uvicorn novel_agent.api.main:app --reload
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

Main endpoints:

- `GET /` — basic health check.
- `POST /novels/` — create a novel concept (`{"genre": "...", "rough_idea": "...", "target_length": 60000}`). `target_length` is optional.
- `GET /novels/` — list all novels.
- `GET /novels/{novel_id}` — fetch a novel with its chapters and summaries.
- `POST /novels/{novel_id}/structure` — generate plot threads and chapter outlines.
- `POST /chapters/{chapter_id}/write` — draft the next page for a chapter. Accepts an optional JSON body `{"scene_instruction": "..."}`.
- `GET /chapters/{chapter_id}/pages` — list drafted pages for a chapter.

Example with `curl`:

```bash
curl -X POST http://127.0.0.1:8000/novels/ \
  -H "Content-Type: application/json" \
  -d '{"genre": "Mystery", "rough_idea": "A librarian finds a book that rewrites itself."}'

curl -X POST http://127.0.0.1:8000/novels/<NOVEL_ID>/structure

curl -X POST http://127.0.0.1:8000/chapters/<CHAPTER_ID>/write \
  -H "Content-Type: application/json" \
  -d '{"scene_instruction": "Open during a late-night thunderstorm."}'
```

## Running Tests

Tests run against an isolated in-memory SQLite database in mock mode, so they won't touch `novel_agent.db` or require network access:

```bash
pytest
```

## Project Layout

```text
pyproject.toml                  Package metadata, dependencies, and console script
requirements.txt                Runtime dependencies mirror
.env.example                    Sample environment configuration
src/novel_agent/
  config.py                     Settings and per-provider model defaults
  core/
    context.py                  Context assembly and page summarization
    generators.py               Prompts and generation modules for each stage
    pipeline.py                 Orchestrator tying generation to persistence
  database/
    connection.py               SQLAlchemy engine and session helpers
    models.py                   ORM models (Novel, Chapter, Page, Character, etc.)
    repository.py               Query helpers (including eager-loaded chapters)
  llm/
    provider.py                 Gemini, OpenAI, and Mock provider adapters
    service.py                  Provider selection, validation, and caching
  api/
    main.py                     FastAPI routes and lifespan startup
    schemas.py                  Pydantic v2 request/response models
  cli/
    main.py                     Typer + Rich CLI (`novel-agent`)
  utils/
    parsing.py                  JSON extraction from LLM responses
tests/                          Pytest suite (pipeline, providers, API, CLI)
```

## Current Scope & Limitations

- The default SQLite schema has no migrations yet (if you had an older `novel_agent.db` from before `premise`, `themes`, and `chapter.summary` were added, recreate it or point `DATABASE_URL` at a new file).
- Chapter generation currently writes one scene/page per call; it doesn't yet stream output or run automatic multi-page revision passes.
- `GeminiProvider` uses the existing `google-generativeai` package. If you need a newer SDK or specific model version, swap the model string via `.env` or adapt `src/novel_agent/llm/provider.py`.
- Quality assessment and dialogue task slots are wired into config and provider resolution, though dedicated pipeline passes for them haven't been built yet.
- Token counts for OpenAI and mock providers use a simple character-based estimate rather than a model-specific tokenizer.

## License

This project is licensed under the [MIT License](LICENSE).
