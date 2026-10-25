# Agent README

Research Intelligence Report System (bachelor thesis): turns project documents into evidence-based
research reports. Backend only for now; a React frontend comes later.

## Structure

- `backend/src/report_generator/` : FastAPI app, one package per domain
  - `main.py` : app and router registration
  - `config.py` : settings from environment variables
  - `db.py` : SQLite at `backend/data/sqlite3.db` (stdlib `sqlite3`); `transaction()` for every query, schema in
    one place; a new column gets a `MIGRATIONS` step (keeps the rows) and a `SCHEMA_VERSION` bump
  - `context/` : `POST /contexts` (title, optional `project_url` that anchors the web research, up to 10
    `context_urls` and files; at least one file or context URL) stores files in `data/contexts/<id>/`, then a
    background task extracts text and describes visuals, and reads every context URL in full (Tavily extract) as one
    more document named by its URL; each step is saved to its own
    column (`user_text_json`, `user_visuals_json`, `user_context_json`) and the files are deleted afterwards;
    `GET /contexts/{id}` returns status and result; `report_state_json` holds the report state the phases build up
  - `evidence/service.py` : claim extraction and verification (a model extracts claims from the full context, a
    separate call verifies each one against the documents); paused: not run on upload, so `claims_json` stays empty
  - `report/schemas.py` : the report as data (`Report` with one field per phase); the model fills short fields,
    never layout or long prose
  - `sections/phase_NN_<name>/` : one folder per report phase with everything it needs (schemas, generation, its
    `.typ` block); `phase_00_profile` is the project fact sheet every later phase reads (no page of its own): one
    call reads the documents (their kind, project facts on fixed topics with a verbatim quote and page), then the
    project page (the uploaded `url`, a URL in the documents, or a short search) is read in full via Tavily extract,
    and one research call fills only the missing topics plus newer outputs and status; a fact is kept only if its
    quote appears verbatim in its source and a last call confirms the quote states it (a thanked institution is
    no partner, a dataset the project only uses no output); topics still unknown are listed as gaps.
    `phase_01_overview` is page 1: the model reads the user context, searches the web for what is
    missing and picks 3 to 5 numeric KPIs, the period, the project leads (people only) and the participating
    institutions (at most 5 words each), then email, LinkedIn and staff page are searched per person (the staff page is
    shown when no email is found) and a contact email per institution; the project page and, if the model leaves
    it out, the period come from the fact sheet. KPIs never count results (section 02 lists them). Formats are
    checked in code, not as schema patterns (the gateway may drop them), so a bad field is dropped instead of failing
    the run; a KPI is kept only if its number appears in the documents or search results (a second KPI search runs
    when fewer than 3 remain), an email or LinkedIn link only if it appears there too.
    `phase_02_introduction` is section 02: 1 to 2 plain sentences on the project, then figures filled with short
    values: Projektlogik (Problem → Ansatz → Ziel), Aktueller Stand (one or two short sentences), 2 to 6 numbered
    steps in the order the project works, three per row (title, one sentence, real technology names as tags), Was
    dabei herauskommt (2 to 4 kinds of results in the project's own terms; the model lists every item with name and
    URL and code counts them, so the number always matches the evidence; planned ones in grey and dropped once the
    project has ended) and Wer profitiert (3 groups, what each gains). An item or link is kept only if the model saw
    it there, and a result needs a year from the project start on, or, undated, must be listed as an output in the
    fact sheet (planned ones excepted); drops are logged. Texts and results are two parallel research calls, each
    with its own prompt and search budget (10, 15). Subsections are numbered by the template (`subsection-title` in `style.typ`), never by the model. No sources
    yet: they come with the final section
  - Word limits: a text longer than its place is rewritten by the model (`llm.condense()`, one call for all of a
    phase's texts), never cut off with '…'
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
    saw by URL, so callers can reject URLs the model did not see (`shown()`); every model reply is streamed, so the
    90 s timeout means 90 s without new text (the gateway sometimes never answers; the retry usually does within
    seconds) and a long answer is never cut off; a turn that still gets no reply ends the searching; with the budget
    used up the model answers in the same conversation (`final_answer` forced), and only if that fails, separately
    from all results so far (one large request, the one that hung most); each finished answer is kept in
    `data/research/` until the report is done (`forget()`), so a rerun after a crash repeats only the failed calls;
    `extract(url)` returns a page's full text via Tavily extract
  - Quotes are checked with `plain()` in `evidence/service.py` (letters and digits only), so PDF line breaks,
    hyphenation, ligatures and quote marks do not make a true quote fail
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
