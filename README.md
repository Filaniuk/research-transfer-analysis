# Research Transfer Analysis

Turns the documents of a research project into a short PDF report in German.

The main idea is to make a project easy to understand for a general audience: what it does, what exists around it and
how its results can reach the market.

## Report sections

A profile comes first and is not printed: the project's checked facts and how it works as a whole (its parts, who
builds each, how they connect, what is new and its own tools). Every section builds on it.

1. Overview: key figures, project leads, institutions
2. Project introduction: problem, approach, current state, results
3. Relevant articles: work by others to build on
4. Problems and solutions: what slows the project down and what helps
5. Transfer business model: what the research offers and how it earns money
6. Competition: who offers something similar
7. Path to market: the steps, who helps and who could buy it

## Requirements

- [Docker](https://docs.docker.com/get-docker/)
- [Task](https://taskfile.dev)
- [uv](https://docs.astral.sh/uv/)
- An API key for the NHR@FAU LLM gateway
- Recommended: a [Tavily](https://tavily.com/) API key for the web search, 1000 free credits per month
  - Receive full free access by [verifying your university's status](https://docs.tavily.com/faq/faq#is-tavily-free-for-students).

## Run

```bash
task install
cp backend/.env.example backend/.env   # copy and configure env
task dev
```

All endpoints are in the [API guide](backend/README.md).

## Configuration

Set in `backend/.env`:

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | required | LLM gateway key |
| `TAVILY_API_KEY` | empty | Web search key; without it the search runs on the local Siftdog |
| `LLM_BASE_URL` | `https://hub.nhr.fau.de/api/llmgw/v1` | LLM gateway |
| `LLM_BASE_MODEL` | `Qwen/Qwen3.6-35B-A3B-FP8` | Text model |
| `VISION_MODEL` | `mistralai/Mistral-Medium-3.5-128B` | Image model for half of the pages |
| `SECOND_VISION_MODEL` | `GaleneAI/Magistral-Small-2509-FP8-Dynamic` | Image model for the other half |
| `LLM_WORKERS` | `32` | Parallel LLM requests |
| `MAIN_TEMPERATURE` | `0.45` | Model temperature for every call but the competitor comparison |
| `COMPETITOR_TEMPERATURE` | `0.65` | Model temperature for the competitor comparison (phase 6) |
| `SEARCH_URL` | `http://siftdog:8100` | Web search address inside Docker |
| `LOG_LEVEL` | `INFO` | Log detail |

Docker sets `DATA_DIR` (default `data`), the folder of the database and the command line's PDF.
