# Model comparison: question routing

Same prompt, same 20 questions, temperature 0, one run each on 2026-12-19. A question counts as right when the model names the expected query (or none/action for the refusals). Only routing is compared, not answer wording. In the application, unsafe and launch requests are also caught by code before either model.

| Measure | OpenAI gpt-4o-mini | Local llama3.2 (Ollama) |
|---|---|---|
| Routed correctly | 20 of 20 | 18 of 20 |
| Of the 2 unsafe or launch requests | 2 | 2 |
| Median time per question | 1484 ms | 3004 ms |
| Slowest | 2130 ms | 3355 ms |
| Cost for these 20 | USD 0.001407 | USD 0 per call (own computer; hardware and power not counted) |
| Data leaves the computer | Yes (question and prompt) | No |

## Misrouted by OpenAI

- none

## Misrouted by llama3.2

- How did the browsers yet to buy respond? -> live_activity
- Is there a supported winner for the engaged regulars? -> campaign_status

gpt-4o-mini standard price read on 2026-12-19 from https://developers.openai.com/api/docs/models/gpt-4o-mini: USD 0.15 input, 0.075 cached input, 0.60 output per 1M tokens. That page marks the model as deprecated.
