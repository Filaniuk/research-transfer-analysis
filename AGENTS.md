# Agent README

Research Transfer Analysis (bachelor thesis): turns project documents into evidence-based research reports
(PDF). Backend only for now; a React frontend comes later.

- [README.md](README.md) : what it does, how to run it, configuration
- [backend/README.md](backend/README.md) : API guide
- [backend/AGENTS.md](backend/AGENTS.md) : FastAPI backend (uv, ruff, pytest, Typst)

@backend/AGENTS.md

## Product principles

- Every factual claim links to evidence, and evidence to a source with a locator (file and page, or URL).
- Never invent missing information; record it as a gap.
- The report is for a general audience: plain German, no jargon; report language (`de` / `en`) never changes facts.
- Generation is phased and resumable, one section at a time, never one large prompt.

## Tooling

- Task runner: [Task](https://taskfile.dev), run from the repo root; `task --list` shows everything.
- Python via **uv** only, never pip or poetry.
- Must run on any OS from a fresh clone: no hard-coded system paths, no external programs or services beyond Python
  packages, the LLM gateway and Docker. `docker-compose.yml` runs the API and the web search (Siftdog on SearXNG),
  started with `task dev`; Tavily is optional. Siftdog is built from a pinned commit; change the commit only after
  reading its diff.

## Commits

- Only when the user asks; run `task qa` and `task test` first.
- Subject line only: a prefix (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`) and a few descriptive words, imperative
  (e.g. "feat: Add the project profile"). No body, no `Co-Authored-By` or other trailers.
- One logical change per commit; never commit commented-out code.

## Secrets

- Never commit `.env` files or API keys, never print keys in logs or output, never read them from local config.

## GitHub

- Use the `gh` CLI as documented in [.claude/skills/gh/SKILL.md](.claude/skills/gh/SKILL.md).

## Coding standards

- Keep it minimal: no abstractions, files or config for needs that do not exist yet.
- Avoid comments; when one is really needed, one short line.
- Keep the READMEs short; a changed endpoint, setting or report section is updated there too.
