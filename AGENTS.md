# Agent README

Research Intelligence Report System (bachelor thesis): turns project documents into evidence-based
research reports. Backend only for now; a React frontend comes later.

## Structure

- `backend/src/report_generator/` : FastAPI app, one package per domain
  - `main.py` : app and router registration
  - `config.py` : settings from environment variables
  - `db.py` : SQLite at `backend/data/sqlite3.db` (stdlib `sqlite3`); `transaction()` for every query, schema in
    one place; a new column gets a `MIGRATIONS` step (keeps the rows) and a `SCHEMA_VERSION` bump
  - `context/` : `POST /contexts` stores files in `data/contexts/<id>/`, then a background task extracts text and
    describes visuals, then extracts and verifies claims; each step is saved to its own column (`user_text_json`,
    `user_visuals_json`, `user_context_json`, `claims_json`) and the files are deleted afterwards;
    `GET /contexts/{id}` returns status and result; `report_state_json` holds the report state the phases build up
  - `evidence/service.py` : DeepSeek extracts claims from the full context, then a separate call verifies each one
    against the documents (status + verbatim passages as evidence)
  - `report/schemas.py` : the report as data (`Report` with one field per phase); the model fills short fields,
    never layout or long prose
  - `sections/phase_NN_<name>/` : one folder per report phase with everything it needs (schemas, generation, its
    `.typ` block); `phase_01_overview` is page 1: the model reads the user context, searches the web for what is
    missing and picks 3 to 5 numeric KPIs, the period, the project leads (people only) and the participating
    institutions (at most 5 words each), then email and LinkedIn are searched per person and institution. Formats are
    checked in code, not as schema patterns (the gateway may drop them), so a bad field is dropped instead of failing
    the run; a KPI is kept only if its number appears in the documents or search results (a second KPI search runs
    when fewer than 3 remain), an email or LinkedIn link only if it appears there too.
    `phase_02_introduction` is section 02: 1 to 2 plain sentences on the project, then figures filled with short
    values: Projektlogik (Problem → Ansatz → Ziel), Aktueller Stand (start of each project in the documents and the
    end, evenly spaced, line coloured up to today; then one short sentence), 2 to 6 numbered steps in the order the
    project works, three per row (title, one sentence, real technology names as tags), Was dabei herauskommt (2 to 4
    kinds of results in the project's own terms; the model lists every item with name and URL and code counts them,
    so the number always matches the evidence; planned ones in grey and dropped once the project has ended; the
    project page below) and Wer profitiert (3 groups, what each gains); word limits are enforced in code. The timeline
    is shown only if the model is sure and every start date has a verbatim quote in the documents or search results,
    otherwise only the status sentence. An item or link is kept only if the model saw it there; drops are logged.
    Texts, timeline and results are three parallel research calls, each with its own prompt and search budget (10, 12,
    15). Subsections are numbered by the template (`subsection-title` in `style.typ`), never by the model. No sources
    yet: they come with the final section
  - Audience: the report is for a general audience. Text is plain German without jargon; an unavoidable technical
    term goes into the phase's `glossary` and `explain()` in `style.typ` footnotes its first use on the page
  - `report/service.py` : `build(context_id)` runs only the phases missing from the saved state and saves it to
    `report_state_json` after each; `python -m report_generator.report [context_id] [--fresh]` builds it and writes
    `data/report.pdf` (`--fresh` runs all phases again)
  - `rendering/` : `render(report) -> PDF` via Typst; `report.typ` is the page frame that imports the phase blocks,
    `style.typ` the shared look (colours, labels, `section-header`), `fonts/` the bundled Carlito + Liberation Serif
    (system fonts are ignored, so output is identical on every OS)
  - `llm/service.py` : `complete()`, the only way to call a model; schema-bound output, retries; invalid output goes
    back to the model with the validation error (a plain retry at temperature 0 repeats the same output)
  - `llm/web.py` : `research(task, schema, max_searches)`, the web tool for any step: each caller sets its search
    budget, the prompt states it and every result says how many are left; the model plans, runs up to 2 parallel
    `web_search` calls per turn (Tavily, `TAVILY_API_KEY`, 3 results each) and submits its
    answer through a `final_answer` tool shaped like `schema` as soon as it has enough; also returns every result it
    saw by URL, so callers can reject URLs the model did not see
  - `retrieval/service.py` : files -> per page: the full raw text + visuals (text and structure of every chart,
    diagram, table, photo), tied together by page number
  - `retrieval/pdf.py`, `retrieval/office.py` : per-format extractors returning `(pages, images)`
  - `memory/` : empty until implemented
- `backend/tests/` : mirrors the package layout

Each domain owns its `router.py`, `schemas.py` and `service.py`. Routers stay thin; logic lives in the service.
Prompts live in a `prompts.py` next to the service that uses them, as `str.format` templates; never inline in code.

## Commands

Run from the repo root with [Task](https://taskfile.dev); `task --list` shows everything.

- `task install` : `uv sync`
- `task dev` : API with reload, docs at http://127.0.0.1:8000/docs
- `task qa` : ruff format + ruff check
- `task test` : pytest

Run `task qa` and `task test` before every commit.

## Rules

- Use **uv** only, never pip or poetry. Avoid new dependencies unless necessary.
- Must run on any OS from a fresh clone: never hard-code system paths, and never depend on external programs or
  services (e.g. LibreOffice) beyond Python packages, the LLM gateway and Tavily web search (`llm/web.py` only).
- Keep it minimal: no abstractions, files or config for needs that do not exist yet.
- Avoid comments; when one is really needed, keep it to one short line.
- Python 3.12+, 120 character lines, double quotes.
- Add or adjust a test for new logic; keep tests deterministic and offline (no real LLM calls).
- Commit only when the user asks.
- Commit messages: subject line only, a few really descriptive words. No body, no long description,
  no `Co-Authored-By` or other trailers.
- Never commit `.env` files or API keys, and never print keys in logs or output.
- GitHub: use the `gh` CLI as documented in [.claude/skills/gh/SKILL.md](.claude/skills/gh/SKILL.md).

## LLM gateway

- NHR@FAU, OpenAI-compatible: `https://hub.nhr.fau.de/api/llmgw/v1`. Config in `backend/.env`
  (copy from `backend/.env.example`): `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_BASE_MODEL`, `VISION_MODEL`,
  `LLM_WORKERS` (parallel gateway requests, default 8; the shared client's connection pool enforces it), `TAVILY_API_KEY`, `LOG_LEVEL` (our loggers only, default INFO).
- Main reasoning model: DeepSeek-V4-Flash. Its backend is flaky (sporadic HTTP 500), so always go through `complete()`.
- Only self-hosted models; `GET /models` lists what the key can use. No OpenAI or Claude models.
- Accepts text, images and audio only. No file, PDF or zip upload: extract text locally first.
- `deepseek-ai/DeepSeek-V4-Flash-0731` (1M context) is text-only. Models that see images:
  Mistral-Medium-3.5, Kimi-K2.6, Qwen3.6-35B, gemma-4 (31B, E4B), Mistral-Small-3.2, Magistral-Small.
- Vision model: Kimi-K2.6 (29/30 in our 13-page vision probe, about 42 s/page). Qwen3.6-35B scored the same at
  half the time. gemma-4-E4B breaks structured output; gpt-oss-120b accepts images but cannot see them.
- Experimental service: rate-limited, no availability guarantee, research use only.

## Product principles

- Every factual claim links to evidence, and evidence to a source with a locator (file, page).
- Never invent missing information; record it as a gap.
- Report language (`de` / `en`) is explicit configuration and never changes claims or values.
- Generation is phased and resumable, one section at a time, not one large prompt.
