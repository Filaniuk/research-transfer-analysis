# Backend Agent README

## Structure

`src/report_generator/`, one package per domain; `tests/` mirrors it.

- `context/` : uploads (files, URLs) → documents
- `retrieval/` : text and images from each file type
- `sections/` : the report; `engine.py` runs the sections one after another in `SECTIONS` order, so each sees all
  earlier ones; each `phase_NN_<name>/` has `schemas`, `prompts`, `service` (`build(context, report)`), `utils` and,
  if printed, its `.typ` block; helpers of one phase live in its `utils`, shared ones in `sections/utils.py` and
  `sections/service.py` (those that call a model)
- `report/` : report API and command line
- `llm/` : the only way to a model or the web: `complete()`, `attempt()` (a failed call gives None), `condense()`, and
  `web.py` with `research()`, `gather()`, `searched()` and `extract()`
- `rendering/` : Typst PDF, bundled fonts only
- `db.py` : SQLite; a new column needs a `MIGRATIONS` step and a `SCHEMA_VERSION` bump

## Commands

- `task install` : `uv sync`
- `task dev` (repo root) : everything in Docker, no reload; docs at http://127.0.0.1:8000/docs
- `task dev:backend` (repo root) : only the backend container
- `docker compose up -d siftdog` : only the web search, on port 8100
- `task qa` : ruff format + check
- `task test` : pytest
- `docker compose run --rm --build backend uv run --no-sync python -m report_generator.report --id=<context id>
  [--fresh] [--phase=N [--rerun-last-phase]]` (repo root) : build `backend/data/report.pdf`; `--phase=N` stops after
  phase N (0 is the profile) and writes the PDF with what exists; `--rerun-last-phase` builds phase N again (the later
  ones are dropped, the earlier ones kept)

## Conventions

- Python 3.12+, 120 character lines, double quotes.
- Routers thin, logic in services; prompts in `prompts.py` as `str.format` templates, never inline.
- Model output is untrusted: formats, numbers, quotes and links are checked in code (not as schema patterns, the
  gateway may drop them); a failing field is dropped and logged, never the whole run.
- Text over its word limit goes through `fit()` / `llm.condense()`, never cut with '…'.
- Layout lives in the `.typ` blocks; the model fills short fields only, never numbering or layout.
- Add or adjust a test for new logic; tests stay offline (no real model or search calls) and deterministic.

## LLM gateway

- NHR@FAU, OpenAI-compatible (LiteLLM in front of vLLM): `https://hub.nhr.fau.de/api/llmgw/v1`; self-hosted models
  only, `GET /models` lists them. Text and images only: extract files locally first.
- Default model `Qwen/Qwen3.6-35B-A3B-FP8` for text, chosen in [docs/model-comparison.md](../docs/model-comparison.md);
  Mistral Medium 3.5 and Magistral Small 2509 describe the figures, half of the pages each.

## Environment

Copy `.env.example` to `.env`; the variables are listed in [README.md](../README.md).

## Web search

Siftdog (Tavily-style `/search`, `/extract`, `/map`) on SearXNG, both in Docker (`docker-compose.yml`); a report run
stops with an error if it is not running. `web.extract()` reads a page from its own HTML and a PDF with PyMuPDF; Siftdog
(advanced depth) reads only pages whose HTML gives no text.
SearXNG queries Google, Startpage, Yahoo, DuckDuckGo, Mojeek, Brave and Yandex (`docker/searxng/settings.yml`);
engines block an IP that searches a lot, and Siftdog answers 502 when all of them do. Each request is sent once, never
retried: a failed search finds nothing. With `TAVILY_API_KEY` set, searches go to Tavily only, and failed page reads and
site maps fall back to it.
