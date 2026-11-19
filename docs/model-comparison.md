# Model comparison

Models available on the NHR@FAU LLM gateway, tested in November 2026:

| Model | Context | Images | Thinking switch | Tokens/s | 8 parallel (s) | 16 parallel (s) | Plan (s) | Shorten | Market (s) | Quotes | Chart |
|---|---|--------|---|---|---|---|---|---|---|---|---|
| **Qwen3.6-35B-A3B (fast)** | 262,000 | yes    | yes | **228** | 6.5 | 8.0 | **0.6** | **3 of 3**, 0.6 s | **3.4** | 5 of 5 | yes |
| **Qwen3.6-35B-A3B (thinking)** | 262,000 | yes    | yes | 228 | 6.5 | 8.0 | 8.9 | 1 of 3, 23.8 s | 31.0 | 5 of 5 | yes |
| gpt-oss-120b | 131,000 | no     | yes | 122 | 3.6 | 4.2 | 1.1 | 3 of 3, 2.8 s | 5.9 | 5 of 5 | no |
| Mistral Medium 3.5 | 262,000 | yes    | yes | 63 | 17.1 | 22.7 | 1.4 | 2 of 3, 2.7 s | 11.7 | 5 of 6 | yes |
| Mistral Small 3.2 | 128,000 | yes    | no | 72 | 15.7 | 16.2 | 1.5 | 0 of 3, 1.8 s | 8.7 | 4 of 5 | yes |
| Magistral Small | 131,000 | yes    | no | 84 | 12.6 | 12.3 | 1.2 | 0 of 3, 1.7 s | 8.4 | 5 of 5 | yes |
| Gemma 4 E4B | 131,000 | no     | yes | 17 | 71.9 | 50.3 | 42.1 | 1 of 3, 54.7 s | 113.8 | failed | failed |
| Kimi K2.6 | 262,000 | yes    | – | partially unreachable | – | – | – | – | – | – | – |
| GLM-5.2 | 293,000 | no     | – | partially unreachable | – | – | – | – | – | – | – |
| Gemma 4 31B | 262,000 | –      | – | partially unreachable | – | – | – | – | – | – | – |
| DeepSeek V4 Flash | 1,048,000 | no     | – | mostly unreachable | – | – | – | – | – | – | – |

- **Context**: longest input in tokens. **Tokens/s**: writing speed of one request.
- **8 / 16 parallel**: seconds for a 1,000-token answer while 8 or 16 requests run at once.
- **Plan**: plan web searches. **Shorten**: 3 texts cut to 12 words. **Market**: write a market overview.
- **Quotes**: 5 quotes copied word for word. **Chart**: read a chart image.
- **–**: not tested. **Unreachable**: the gateway often did not answer for this model.

## Decision

- **Qwen3.6-35B-A3B** for every task, including images.
- Fastest of the models that read images; copies quotes exactly.
- Thinking mode for report texts, fast mode for helper tasks (search planning, shortening, glossary).
