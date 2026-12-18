# Research Intelligence Report System

Turns a research project's documents into a short, evidence-based PDF report for a general audience (in German).

Every fact in the report is checked against its source (document page or URL). Information that cannot be found is
recorded as a gap (won't be invented).

## How it works

1. **Upload** files and links (`POST /contexts`); they become text and numbers. Images, visuals are recognized and included.
2. **Build** the sections one by one from the documents and web research; a failed run resumes.
3. **Render** the PDF with Typst.

| # | Section | Content |
|---|---|---|
| 00 | Profile | Fact sheet with sources and gaps; used by all sections, not printed |
| 01 | Overview | Title, period, key figures, project leads with contacts, institutions |
| 02 | Introduction | Problem, approach and goal, current state, steps, results, who benefits |
| 03 | Relevant articles | The most relevant work by other researchers and why it helps |
| 04 | Problems and solutions | Problem map, status and solution of each problem, possible future difficulties |

## Requirements

- [Docker](https://docs.docker.com/get-docker/): runs the API and the web search
  ([Siftdog](https://github.com/khsarvar/siftdog) on [SearXNG](https://github.com/searxng/searxng), self-hosted, no key
  or credits)
- [Task](https://taskfile.dev)
- [uv](https://docs.astral.sh/uv/) for development and the command line (installs Python 3.12+ and all packages)
- An API key for the NHR@FAU LLM gateway

## Quick start

```bash
cp backend/.env.example backend/.env   # set LLM_API_KEY
task dev                               # everything, in Docker
```

The API docs are at http://127.0.0.1:8000/docs, the data in `backend/data`. Ctrl+C stops it.

To run only the backend container:

```bash
task dev:backend
```

Reports also need the web search:

```bash
docker compose up -d siftdog   # stop: docker compose down
```

Upload a project:

```bash
curl http://127.0.0.1:8000/contexts \
  -F title=AInspect2Twin \
  -F project_url=https://example.org/project \
  -F context_urls=https://example.org/news \
  -F context_urls=https://example.org/partners \
  -F files=@proposal.pdf \
  -F files=@slides.pptx
```

| Field | Required | Content |
|---|---|---|
| `title` | yes | The project's name |
| `project_url` | no | The project's own web page; anchors the web research |
| `context_urls` | no* | Further web pages read as documents, up to 10; repeat the field for each |
| `files` | no* | PDF, Word, PowerPoint, Excel, images, text, Markdown, CSV, JSON, HTML, XML; repeat for each |

\* At least one file or context URL.

One context is processed at a time: a `POST` while another is `processing` returns 409.

The response contains the context `id`. Once `GET /contexts/{id}` shows `"context_status": "done"`, build the report:

| Request | Result |
|---|---|
| `POST /contexts/{id}/report` | Starts the report and returns its status; `?fresh=true` builds all sections again |
| `GET /contexts/{id}/report/status` | Report status, exact error and the executed phases |
| `GET /contexts/{id}/report` | The PDF, once the status is `done` |
| `GET /reports` | All started or saved reports with their status and error |

The command line builds it too (web search running, API not building) and writes `backend/data/report.pdf`:

```bash
task install
cd backend
uv run python -m report_generator.report --id=<id>
```

## Configuration

Set in `backend/.env`. Docker passes it to the backend container; the command line reads it itself.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | – | Key for the LLM gateway |
| `LLM_BASE_URL` | `https://hub.nhr.fau.de/api/llmgw/v1` | OpenAI-compatible gateway |
| `LLM_BASE_MODEL` | `Qwen/Qwen3.6-35B-A3B-FP8` | Model for text; planning, shortening and glossary calls run with thinking off |
| `VISION_MODEL` | `Qwen/Qwen3.6-35B-A3B-FP8` | Model for images and figures; must read images |
| `SECOND_VISION_MODEL` | `GaleneAI/Magistral-Small-2509-FP8-Dynamic` | Describes the second half of the page images |
| `LLM_WORKERS` | `16` | Parallel gateway requests |
| `SEARCH_URL` | `http://127.0.0.1:8100` | Web search (Siftdog); the container sets its own |
| `TAVILY_API_KEY` | – | Optional: [Tavily](https://tavily.com) answers the searches Siftdog cannot, e.g. when search engines block it |
| `DATA_DIR` | `data` | Database, uploads and reports; the container always uses `backend/data` |
| `LOG_LEVEL` | `INFO` | Log detail |

## Development

```bash
task --list   # all tasks
task qa       # format and lint (ruff)
task test     # tests (pytest, offline)
```

```
backend/src/report_generator/
├── context/     upload API: files and URLs → documents
├── retrieval/   text and image extraction per file type
├── sections/    the report: engine.py runs phase_NN_<name>/ in order
├── llm/         model calls and web research
├── rendering/   Typst layout and PDF
└── db.py        SQLite storage
```

Conventions for contributors and coding agents: [AGENTS.md](AGENTS.md), [backend/AGENTS.md](backend/AGENTS.md).
