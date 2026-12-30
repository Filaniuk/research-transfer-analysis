# Model comparison

The models on the NHR@FAU gateway that accept more than 200,000 tokens, tested on 21 December 2026 (average of two
runs, 1,024 tokens per answer). Tokens per second of all requests together, higher is better:

| Model | 1 request | 8 parallel | 16 parallel | 24 parallel | 32 parallel | 95 % of 32 done after |
|---|---|---|---|---|---|---|
| **Qwen3.6-35B-A3B** | 101 | ≈ 440 | **1,017** | ≈ 1,450 | **1,787** | ≈ 4.5 s |
| Kolibri-1.1 | **163** | **719** | ≈ 810 | **1,546** | ≈ 1,510 | **≈ 3.4 s** |
| Mistral Medium 3.5 | 65 | ≈ 370 | ≈ 670 | ≈ 1,020 | ≈ 1,410 | ≈ 5.0 s |
| DeepSeek V4 Flash | 155 | ≈ 330 | ≈ 360 | ≈ 400 | ≈ 500 | ≈ 16.1 s |
| Kimi K2.6 | 14 | ≈ 90 | ≈ 160 | ≈ 230 | ≈ 250 | 30.1 s |

Source: figures 2 to 4 of the thesis; ≈ marks values read from the bars. One request: average with and without
thinking; parallel tokens per second: without thinking.

## Decision

- **Qwen3.6-35B-A3B** for every text task: most text in total at 16 and 32 parallel requests, and its thinking can be
  switched off for short helper tasks.
- **32 parallel requests** (`LLM_WORKERS`), where it writes the most.
- **Mistral Medium 3.5** and **Magistral Small 2509** for describing figures, half of the pages each.
