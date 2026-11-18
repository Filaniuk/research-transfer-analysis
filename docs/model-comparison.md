# Model comparison

> Measured 2026-11-18 on the NHR@FAU gateway, one run per model at temperature 0, one prompt per task. The numbers show
> orders of magnitude and clear failures, not statistics.

## Models

| Model | Context | Images | Decode (tokens/s) | Prefill at 97k tokens (tokens/s) | Total tokens/s at 16 parallel | Thinking switch |
|---|---|---|---|---|---|---|
| Qwen3.6-35B-A3B | 262,144 | yes | 228 | 28,100 | 1,376 | `enable_thinking` |
| gpt-oss-120b | 131,072 | **no, silently** | 122 | 13,300 (53k tokens) | 2,386 | `reasoning_effort` |
| Mistral Medium 3.5 | 262,144 | yes | 63 | 5,500 | 583 | `reasoning_effort` none or high |
| Mistral Small 3.2 | 128,000 | yes | 72 | 8,900 | 851 | none |
| Magistral Small | 131,072 | yes | 84 | 9,200 | 990 | none |
| Gemma 4 E4B | 131,072 | failed | 17 | 1,900 | 303 | `enable_thinking` |
| Kimi K2.6 | 262,144 | not tested | unstable (API is often unreachable) | - | - | - |
| GLM-5.2 | 293,568 | no (rejects images) | unstable (API is often unreachable) | - | - | - |
| Gemma 4 31B | 262,144 | not tested | unstable (API is often unreachable) | - | - | - |
| DeepSeek V4 Flash | 1,048,576 | not tested | unstable (API is often unreachable) | - | - | - |

No request failed at up to 16 parallel requests of about 400 tokens. Prefix cache: a prompt with the same beginning
and another last question had a 33 to 77 percent faster first token (sequential requests, 8,000 to 14,000 tokens).

## Tasks (seconds)

| Model (mode) | Plan | 3 texts within 12 words | Market answer | 5 verbatim quotes | Chart page |
|---|---|---|---|---|---|
| Qwen3.6, thinking off | **0.6** | **3 of 3**, 0.6 | **3.4**, 5 features | 5, 1.7 | pass, 2.8 |
| Qwen3.6, thinking on | 8.9 | 1 of 3, 23.8 | 31.0, 7 features | 5, 11.0 | pass, 2.0 |
| gpt-oss-120b, low | 1.1 | 3 of 3, 2.8 | 5.9, 6 features | 5, 1.6 | no image input |
| gpt-oss-120b, medium | 2.3 | 3 of 3, 5.9 | 13.4, 6 features | 5, 2.4 | no image input |
| Mistral Medium, none | 1.4 | 2 of 3, 2.7 | 11.7, 6 features | 5 of 6, 5.8 | pass, 2.9 |
| Mistral Medium, high | 37.5 | cut off at 8,000 tokens | cut off at 8,000 tokens | 5, 17.6 | 2 checks wrong, 54.9 |
| Mistral Small 3.2 | 1.5 | 0 of 3, 1.8 | 8.7, 6 features | 4 (one reworded), 3.9 | pass, 2.6 |
| Magistral Small | 1.2 | 0 of 3, 1.7 | 8.4, 5 features | 5, 3.4 | pass, 2.9 |
| Gemma 4 E4B, thinking on | 42.1 | 1 of 3, 54.7 | 113.8, 6 features | 8,000 tokens of whitespace | 8,000 tokens |

The prompt asks for 6 to 8 features; Qwen without thinking gave 5.

## Findings

- Thinking dominates the time: Qwen spends 1,900 tokens on a 5-query plan with it, 52 without.
- gpt-oss cannot read images and does not say so: the call succeeds with valid JSON that does not match the image.

## Real phases 0 to 3

| Base model | Time | Report |
|---|---|---|
| Qwen3.6, thinking on | 268 s (profile 101, overview 88, introduction and articles in parallel 79) | German texts, project lead with contact, results listed |
| gpt-oss-120b, low | not measurable: most replies came from the gateway cache | summary, logic and status in English; 31 facts dropped for quotes not in the source; no people; 5 of 6 results dropped |

With Qwen, 90 percent of the output tokens are thinking (52,000 of 58,000).

## Use

Qwen3.6 for everything: thinking on for answers and extraction, thinking off for query planning, shortening and
glossary terms. Images also on Qwen3.6.

Not measured: parallel requests with the same prefix, more than 16 parallel requests.
