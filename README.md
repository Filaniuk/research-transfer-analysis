# Research Intelligence Report System

Turns the documents of a research project into a short PDF report in German.

The main idea is to make a project easy to
understand for a general audience: what it does, what exists around it and how its results can reach the market.

## Report sections

1. Overview: key figures, project leads, institutions
2. Project introduction: problem, approach, current state, results
3. Relevant articles: work by others to build on
4. Problems and solutions: what slows the project down and what helps
5. Transfer business model: what the research offers and how it earns money
6. Competition: who offers something similar
7. Path to market: the steps and who helps

## Requirements

- [Docker](https://docs.docker.com/get-docker/)
- [Task](https://taskfile.dev)
- [uv](https://docs.astral.sh/uv/)
- An API key for the NHR@FAU LLM gateway
- A [Tavily](https://tavily.com) API key gives 1000 free tokens monthly: Receive a 4000 monthly tokens by [verifying your university's status](https://help.tavily.com/articles/6606514713-student-account). Enough for 6-7 reports per month.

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
| `TAVILY_API_KEY` | required | Web search key |
| `LLM_BASE_URL` | `https://hub.nhr.fau.de/api/llmgw/v1` | LLM gateway |
| `LLM_BASE_MODEL` | `Qwen/Qwen3.6-35B-A3B-FP8` | Text model |
| `VISION_MODEL` | `Qwen/Qwen3.6-35B-A3B-FP8` | Image model |
| `SECOND_VISION_MODEL` | `GaleneAI/Magistral-Small-2509-FP8-Dynamic` | Image model for half of the pages |
| `LLM_WORKERS` | `16` | Parallel LLM requests |
| `SEARCH_URL` | `http://siftdog:8100` | Web search address inside Docker |
| `LOG_LEVEL` | `INFO` | Log detail |
