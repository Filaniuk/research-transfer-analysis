# Agent README

Research Intelligence Report System (bachelor thesis): turns project documents into evidence-based
research reports. Backend only for now; a React frontend comes later.

## Structure

- `backend/src/report_generator/` : FastAPI app, one package per domain
  - `main.py` : app and router registration
  - `config.py` : settings from environment variables
  - `context/` : report request and uploaded files, stored as `data/contexts/<id>.zip`
  - `report/schemas.py` : Report IR (Source, Evidence, Claim, Section, Report)
  - `memory/`, `retrieval/`, `evidence/`, `llm/`, `rendering/` : empty until implemented
- `backend/tests/` : mirrors the package layout

Each domain owns its `router.py`, `schemas.py` and `service.py`. Routers stay thin; logic lives in the service.

## Commands

Run from the repo root with [Task](https://taskfile.dev); `task --list` shows everything.

- `task install` : `uv sync`
- `task dev` : API with reload, docs at http://127.0.0.1:8000/docs
- `task qa` : ruff format + ruff check
- `task test` : pytest

Run `task qa` and `task test` before every commit.

## Rules

- Use **uv** only, never pip or poetry. Avoid new dependencies unless necessary.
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
  (copy from `backend/.env.example`): `LLMAPI_KEY`, `LLM_BASE_URL`, `LLM_MODEL`.
- Only self-hosted models; `GET /models` lists what the key can use. No OpenAI or Claude models.
- Accepts text, images and audio only. No file, PDF or zip upload: extract text locally first.
- `deepseek-ai/DeepSeek-V4-Flash-0731` (1M context) is text-only. Models that see images:
  Mistral-Medium-3.5, Kimi-K2.6, Qwen3.6-35B, gemma-4 (31B, E4B), Mistral-Small-3.2, Magistral-Small.
- Experimental service: rate-limited, no availability guarantee, research use only.

## Product principles

- Every factual claim links to evidence, and evidence to a source with a locator (file, page).
- Never invent missing information; record it as a gap.
- Report language (`de` / `en`) is explicit configuration and never changes claims or values.
- Generation is phased and resumable, one section at a time, not one large prompt.
