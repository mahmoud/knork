# yllm scope

## Summary

yllm is a web application's own client for the three model providers it calls (Gemini
on AI Studio, Anthropic, Deepgram), cut from litellm to the surface
`app/llm.py` and `stt.py` use. litellm stays the reference: its
fixes, its tests and its price map keep coming in through `knork` sync.
The provider APIs are the spec when litellm and a provider disagree.

This directory is the worked example that ships with knork. It was written
from the application's research on 2026-12-16; no yllm code exists yet (stage
`baseline`).

## Tradeoff

Knorking is more work than depending. It is worth it here because every
process that imports `app.llm` (two uvicorn workers and the queue
worker) pays litellm's import cost, and because litellm's release pipeline
shipped a credential stealer as 1.107.0 on 2026-10-21.

<!-- knork:tradeoff -->
**What it buys**

| Measure | Upstream | Derived | Derived / upstream |
|---|---|---|---|
| `import_ms` (import time, ms) | 1,600 | not built yet |  |
| `import_rss_mb` (memory after import, MB) | 245 | target: at most 85.8 | target: at most 0.35 |
| `modules_loaded` (modules loaded on import) | 2,908 | not built yet |  |
| `installed_mb` (installed size with exclusive dependencies, MB) | not measured | not built yet |  |
| `exclusive_deps` (dependencies nothing else needs) | not measured | not built yet |  |

Upstream baseline measured 2026-12-16. litellm 1.113.3 in the application's api container; import time ranged 1400 to 1800 ms, recorded as 1600.

**What it costs**

- Upstream commits in scope (litellm): 94.7 a month in the used capabilities, 5.9 a month in the reserved ones (12-month average). Each one is triaged.
- Upstream test files in scope (litellm): 61. Each is ported or recorded with a reason, and kept passing.
- Upstream releases (litellm): 22.2 a month; the latest is v1.113.6 (2026-12-16).
- Sync: weekly, capped at $5 a run; ports over 80 changed lines wait for review.
- This is more work than a dependency; you will own every line in scope.
<!-- /knork:tradeoff -->

## Inventory

The scan finds three importing files. The research counted two
(`llm.py`, `stt.py`); the third is `test_llm.py`, which builds litellm
response and exception objects for its fakes. The main call is
`litellm.completion(**kwargs)`: the keyword names live in the functions
that build that dict (`completion_kwargs`, `tool_kwargs`), so read those
beside this table. litellm picks provider code from the model string at
run time, which a static scan cannot see; no coverage pass is recorded in
this example.

<!-- knork:inventory -->
`litellm`: 3 importing files (1 of them tests), 14 symbols, 18 call sites. No coverage pass recorded, so code reached only at runtime is not counted.

Importing files: `app/src/app/llm.py`, `app/src/app/stt.py`, `app/src/app/test_llm.py`.

| Symbol | Calls | Other references | Arguments |
|---|---|---|---|
| `APIConnectionError` | 0 | 1 |  |
| `AuthenticationError` | 1 | 0 | `llm_provider`, `message`, `model` |
| `ModelResponse` | 2 | 0 | `choices`, `usage` |
| `ServiceUnavailableError` | 1 | 0 | `llm_provider`, `message`, `model` |
| `Timeout` | 0 | 1 |  |
| `acompletion` | 1 | 0 | `stream`, `stream_options`; spread at llm.py:875 |
| `completion` | 5 | 1 | `api_key`, `max_tokens`, `messages`, `model`, `timeout`; spread at llm.py:549, llm.py:680, stt.py:200, test_llm.py:371, test_llm.py:383 |
| `cost_per_token` | 1 | 0 | `completion_tokens`, `model`, `prompt_tokens` |
| `get_max_tokens` | 3 | 0 |  |
| `get_supported_openai_params` | 1 | 0 | `custom_llm_provider`, `model` |
| `image_generation` | 1 | 0 | `api_key`, `imageConfig`, `model`, `prompt`, `timeout` |
| `model_cost` | 0 | 2 |  |
| `stream_chunk_builder` | 1 | 0 | `messages` |
| `transcription` | 1 | 0 | `api_key`, `file`, `model`, `timeout`; spread at stt.py:176 |

Upstream change in those parts (litellm, pin `a6bac0cd0284`):

| Capability | Tier | Commits, 6 months | Commits, 12 months | Commits since pin | Test files | Authors, 90 days |
|---|---|---|---|---|---|---|
| `chat.json_schema` | used | 413 | 645 | 32 | 31 | 54 |
| `chat.tools` | used | 331 | 544 | 27 | 0 | 52 |
| `chat.stream` | used | 331 | 544 | 27 | 0 | 52 |
| `chat.vision` | used | 331 | 544 | 27 | 0 | 52 |
| `usage` | used | 335 | 546 | 28 | 0 | 52 |
| `stt` | used | 26 | 26 | 1 | 5 | 6 |
| `image` | used | 35 | 50 | 4 | 9 | 13 |
| `pricing` | used | 318 | 390 | 16 | 16 | 41 |
| `limits` | used | 17 | 26 | 2 | 0 | 6 |
| `errors` | used | 110 | 138 | 7 | 0 | 30 |
| `prompt_caching` | reserved | 58 | 71 | 5 | 2 | 19 |
<!-- /knork:inventory -->

## Surface and exclusions

Used, and held to verification:

- `chat.json_schema`: one OpenAI-shaped request with `response_format`
  json_schema, to Gemini and Anthropic.
- `chat.tools`: `tools` and `tool_choice`, including Anthropic web search.
- `chat.stream`: streaming and rebuilding the full response from chunks
  (the lab only).
- `chat.vision`: image and file parts in messages.
- `stt`: Deepgram transcription, unknown keyword arguments sent as query
  parameters.
- `image`: Gemini image generation with `imageConfig`.
- `pricing`: cost per response and per token count, from the price map.
- `limits`: a model's output-token limit and which OpenAI parameters it
  takes.
- `errors`: timeouts, connection errors and a status code, for the
  transient-or-fatal decision.
- `usage`: cached, audio and reasoning token counts in one shape.

Reserved (tracked, not built): `prompt_caching`.

Never: the proxy, the router, response caching, callbacks and
integrations, and `litellm/enterprise/` (unused, and under its own
license). The application has its own fallback chain and its own spend ledger.

## References

litellm is the anchor (the code read when porting), the oracle (its tests
are ported and its output is the differential baseline) and the source of
one data file, the price map. The Gemini and Anthropic API docs are the
spec and take precedence 1: when litellm and a provider disagree the
provider wins, and the difference is registered as a `fix` divergence.

Every capability is `adapt`: the same requests on the wire, in the application's own
shape.

## Verification and divergences

The standard is the wire: for every inventoried call shape yllm sends the
request body litellm sends and parses the same response into the same
text, tool calls, usage and finish reason. Two oracles: litellm's own
unit tests for the mapped providers, ported; and a differential run
against litellm behind a capturing transport. The test globs name the
chat, image and pricing tests one by one: the provider test directories
also hold tests for surfaces the application never calls (the Anthropic messages
API, Gemini realtime, batches, files), and a whole-directory glob made
those candidates on every sync. The differential job
installs litellm and therefore holds no secrets (`oracle_isolated`).

Intentional differences are in `DIVERGENCES.md`.

## Adoption policy

`balanced`: fixes and price-map updates port on their own after a short
soak; security fixes port and wait for review; features, deprecations and
redesigns arrive as briefs. Weekly, capped at $5 a run.

## Risk record

- Coupling guard: `go`. No other locked package depends on litellm, three
  files import it, nothing subclasses it.
- litellm is moving its core to Rust. The Python transformation code read
  for ports may go away; the differential oracle does not depend on it.
- Parity with litellm includes litellm's bugs until a spec says otherwise.
- The oracle still installs litellm in CI. It is pinned after a soak and
  runs without secrets.

## Publication

`internal`. yllm runs only on the application's servers. litellm is MIT outside
`litellm/enterprise/`, which is excluded.

## Amendments

- 2026-12-17: first version, written as knork's worked example from the
  the application research. Asked by: Mahmoud.

## Contract

```toml
schema = 1
name = "yllm"
kind = "replace"
stage = "baseline"
distribution = "internal"
code = ["app/src/app/providers/**"]
tests = ["app/src/app/test_providers*.py"]
check = "poetry -C app run pytest"

[tools]
inventory = "python3 .knork/yllm/tools/inventory.py --upstream litellm=litellm --root app/src"

[motive]
reasons = ["size", "speed", "security", "control"]
note = "Buys back about 150 MB per worker and removes a package that shipped a credential stealer."

[[measure]]
name = "import_ms"
unit = "import time, ms"
motives = ["speed"]
upstream = "python3 .knork/yllm/tools/measure.py import_ms litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py import_ms app.providers --python \"docker compose exec -T api python\""

[[measure]]
name = "import_rss_mb"
unit = "memory after import, MB"
motives = ["size"]
upstream = "python3 .knork/yllm/tools/measure.py import_rss_mb litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py import_rss_mb app.providers --python \"docker compose exec -T api python\""

[[measure]]
name = "modules_loaded"
unit = "modules loaded on import"
motives = ["speed"]
upstream = "python3 .knork/yllm/tools/measure.py modules_loaded litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py modules_loaded app.providers --python \"docker compose exec -T api python\""

[[measure]]
name = "installed_mb"
unit = "installed size with exclusive dependencies, MB"
motives = ["size"]
upstream = "python3 .knork/yllm/tools/measure.py installed_mb litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py installed_mb app.providers --python \"docker compose exec -T api python\""

[[measure]]
name = "exclusive_deps"
unit = "dependencies nothing else needs"
motives = ["size", "security"]
upstream = "python3 .knork/yllm/tools/measure.py exclusive_deps litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py exclusive_deps app.providers --python \"docker compose exec -T api python\""

[[target]]
metric = "import_rss_mb"
max_ratio = 0.35

[[exit]]
kind = "rejoin"
when = "a core distribution imports in under 0.3 s and 80 MB"
probe = ""

[[exit]]
kind = "detach"
when = "litellm removes the Python provider transformations and its tests stop describing the wire"
probe = ""

[[capability]]
name = "chat.json_schema"
tier = "used"

[[capability]]
name = "chat.tools"
tier = "used"

[[capability]]
name = "chat.stream"
tier = "used"

[[capability]]
name = "chat.vision"
tier = "used"

[[capability]]
name = "stt"
tier = "used"

[[capability]]
name = "image"
tier = "used"

[[capability]]
name = "pricing"
tier = "used"

[[capability]]
name = "limits"
tier = "used"

[[capability]]
name = "errors"
tier = "used"

[[capability]]
name = "usage"
tier = "used"

[[capability]]
name = "prompt_caching"
tier = "reserved"
why = "provider-side caching is a request parameter we may start sending"

[[exclude]]
area = "proxy"
upstream = "litellm"
paths = ["litellm/proxy/**"]
why = "we run no gateway"

[[exclude]]
area = "router"
upstream = "litellm"
paths = ["litellm/router*"]
why = "The application has its own fallback chain and cooldowns"

[[exclude]]
area = "caching"
upstream = "litellm"
paths = ["litellm/caching/**"]
why = "no response caching"

[[exclude]]
area = "integrations"
upstream = "litellm"
paths = ["litellm/integrations/**"]
why = "spend and tracing go through the application's own chokepoint"

[[exclude]]
area = "enterprise"
upstream = "litellm"
paths = ["litellm/enterprise/**"]
why = "unused, and under its own license (litellm/enterprise/LICENSE.md)"

[[upstream]]
id = "litellm"
roles = ["anchor", "oracle", "data"]
kind = "git"
url = "https://github.com/BerriAI/litellm"
package = "PyPI:litellm"
license = "MIT"
precedence = 2
release_tags = "v*"

[[upstream.map]]
capability = "chat.json_schema"
code = [
  "litellm/llms/gemini/chat/**",
  "litellm/llms/gemini/common_utils.py",
  "litellm/llms/vertex_ai/gemini/**",
  "litellm/llms/anthropic/chat/**",
  "litellm/llms/anthropic/common_utils.py",
]
tests = [
  "tests/unit/llms/gemini/test_gemini_client_setup.py",
  "tests/unit/llms/gemini/test_gemini_common_utils.py",
  "tests/unit/llms/gemini/test_gemini_streaming.py",
  "tests/unit/llms/vertex_ai/gemini/**",
  "tests/unit/llms/anthropic/chat/**",
  "tests/unit/llms/anthropic/test_anthropic_common_utils.py",
  "tests/unit/llms/anthropic/test_anthropic_output_format_filter.py",
  "tests/unit/llms/anthropic/test_anthropic_reasoning_effort.py",
  "tests/unit/llms/anthropic/test_anthropic_schema_filter.py",
  "tests/unit/llms/anthropic/test_anthropic_structured_output.py",
  "tests/unit/llms/anthropic/test_message_sanitization.py",
]
local = []
transform = "adapt"

[[upstream.map]]
capability = "chat.tools"
code = [
  "litellm/llms/gemini/chat/**",
  "litellm/llms/vertex_ai/gemini/**",
  "litellm/llms/anthropic/chat/**",
]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "chat.stream"
code = [
  "litellm/llms/gemini/chat/**",
  "litellm/llms/vertex_ai/gemini/**",
  "litellm/llms/anthropic/chat/**",
]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "chat.vision"
code = [
  "litellm/llms/gemini/chat/**",
  "litellm/llms/vertex_ai/gemini/**",
  "litellm/llms/anthropic/chat/**",
]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "usage"
code = [
  "litellm/llms/vertex_ai/gemini/**",
  "litellm/llms/anthropic/chat/**",
  "litellm/litellm_core_utils/llm_cost_calc/usage_object_transformation.py",
]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "stt"
code = ["litellm/llms/deepgram/**"]
tests = ["tests/unit/llms/deepgram/**"]
local = []
transform = "adapt"

[[upstream.map]]
capability = "image"
code = [
  "litellm/llms/gemini/image_generation/**",
  "litellm/llms/vertex_ai/image_generation/**",
]
tests = [
  "tests/unit/llms/gemini/image_generation/**",
  "tests/unit/llms/gemini/test_gemini_image_generation_transformation.py",
  "tests/unit/llms/gemini/test_empty_image_response.py",
  "tests/unit/llms/gemini/test_image_usage_transformation.py",
  "tests/unit/llms/vertex_ai/image_generation/**",
]
local = []
transform = "adapt"

[[upstream.map]]
capability = "pricing"
code = [
  "litellm/cost_calculator.py",
  "litellm/litellm_core_utils/llm_cost_calc/**",
  "litellm/llms/gemini/cost_calculator.py",
  "litellm/llms/anthropic/cost_calculation.py",
]
tests = [
  "tests/unit/litellm_core_utils/llm_cost_calc/**",
  "tests/unit/llms/gemini/test_cost_calculator.py",
  "tests/unit/llms/anthropic/test_cost_calculation_dict_safety.py",
]
local = []
transform = "adapt"

[[upstream.map]]
capability = "limits"
code = ["litellm/litellm_core_utils/get_supported_openai_params.py"]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "errors"
code = [
  "litellm/exceptions.py",
  "litellm/litellm_core_utils/exception_mapping_utils.py",
]
tests = []
local = []
transform = "adapt"

[[upstream.map]]
capability = "prompt_caching"
code = [
  "litellm/llms/anthropic/prompt_cache_*.py",
  "litellm/llms/gemini/context_caching/**",
  "litellm/llms/vertex_ai/context_caching/**",
]
tests = ["tests/unit/llms/anthropic/test_anthropic_prompt_cache_*.py"]
local = []
transform = "adapt"

[[upstream.data]]
upstream = "model_prices_and_context_window.json"
local = "app/src/app/model_prices.json"
validate = "python3 -m json.tool app/src/app/model_prices.json > /dev/null"

[[upstream]]
id = "gemini-api"
roles = ["spec"]
kind = "docs"
url = "https://aistudio.google.com/docs/changelog"
license = "CC-BY-4.0"
precedence = 1

[[upstream]]
id = "anthropic-api"
roles = ["spec"]
kind = "docs"
url = "https://platform.claude.com/docs/en/release-notes/overview"
license = "NOASSERTION"
precedence = 1

[verify]
level = "wire"
oracle = ["ported-tests", "differential"]
oracle_isolated = true

[policy]
preset = "balanced"

[policy.limits]
max_auto_lines = 80
max_run_usd = 5
lag_days = { security = 2, bugfix = 30 }

[cadence]
schedule = "weekly"
review = ["@mahmoud"]
```
