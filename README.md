# AI Novel Writing Agent

An advanced, production-grade AI agent designed to write professional-level novels. It features a sophisticated context management system, a multi-stage generation pipeline (Genesis -> Structure -> Prose), and supports multiple LLM providers (Google Gemini, OpenAI).

## Features

- **Hierarchical Context Management:** Smartly manages token limits by prioritizing system instructions, character profiles, plot structure, and recent history.
- **Microservices Architecture:** Built with FastAPI (Backend) and Typer (CLI).
- **Multi-Model Support:** Configured for Google Gemini 1.5 Pro/Flash and OpenAI GPT-4.
- **Structured Pipeline:**
    - **Phase 1: Story Genesis:** Creates a Story Bible (Premise, Characters, World).
    - **Phase 2: Narrative Architecture:** Generates detailed chapter outlines.
    - **Phase 3: Prose Generation:** Writes content scene-by-scene.
- **CLI Interface:** User-friendly command-line tool for managing novels.

## Setup

1.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

2.  **Environment Configuration:**
    Create a `.env` file in the root directory:
    ```env
    GOOGLE_API_KEY=your_gemini_key
    # Optional
    OPENAI_API_KEY=your_openai_key
    ```

## Usage

### CLI (Recommended)

Run the CLI module from the root directory:

```bash
# Initialize Database
PYTHONPATH=. python src/novel_agent/cli/main.py init

# Create a Novel
PYTHONPATH=. python src/novel_agent/cli/main.py create --genre "Sci-Fi" --idea "A robot learns to dream."

# List Novels
PYTHONPATH=. python src/novel_agent/cli/main.py list

# Manage & Write
PYTHONPATH=. python src/novel_agent/cli/main.py manage [NOVEL_ID]
```

### API Server

Start the backend server:

```bash
uvicorn src.novel_agent.api.main:app --reload
```

## Architecture

- **`src/novel_agent/core/`**: Core logic (Context Manager, Pipeline, Generators).
- **`src/novel_agent/database/`**: SQLAlchemy models and repositories.
- **`src/novel_agent/llm/`**: LLM Provider abstractions.
- **`src/novel_agent/api/`**: FastAPI endpoints.
- **`src/novel_agent/cli/`**: CLI implementation.

## Verification

Run the integration test script to verify the full flow (uses Mock LLM by default if no keys provided):

```bash
python verify_agent.py
```
