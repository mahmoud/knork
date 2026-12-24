# Examples

Two worked examples ship in the repository, each a complete
`.knork/<name>/` directory that `knork validate` accepts. A third, a
finished library, has a repository of its own.

## litellm, cut down (`replace`)

`examples/litellm-app/`: a Python web application uses 14 symbols and
three providers of litellm, which costs 245 MB and 1.4 to 1.8 s per
process on import. The example is at the `baseline` stage: scope doc,
inventory and upstream measures, no derived code yet. Its `tools/` are
the Python recipes, and the Contract records their commands. No other
package in the application's lockfile requires litellm, so the coupling
guard says `go`.

The Contract:

```{literalinclude} ../examples/litellm-app/SCOPE.md
:language: toml
:start-after: "```toml"
:end-before: "```"
```

Its register of intended differences:

```{literalinclude} ../examples/litellm-app/DIVERGENCES.md
:language: markdown
```

## literllm, built from references (`synthetic`)

[literllm](https://github.com/mahmoud/literllm) is litellm's API for
four providers (OpenAI, Anthropic, Gemini, Deepgram) with one runtime
dependency, `httpx`. It is a library of its own, scoped without an
application, at the `shadow` stage. Its records are in
[`.knork/literllm/`](https://github.com/mahmoud/literllm/tree/master/.knork/literllm):

- **Scope.** Seven used capabilities (chat, transcription, images,
  pricing, limits, errors, callbacks), four reserved, and five excluded
  areas (proxy, router, caching, enterprise, the Rust core).
- **Tests.** 3,146 of litellm's tests triaged: 1,488 ported, 1,658 not
  applicable, each with its reason. Every call shape also runs through
  both libraries against one local server and must match.
- **Cost.** $177 at the harness's token prices and about 2.5 hours: the
  tests $111, four providers $36, the main session $30. The scope doc
  took $12 before that.

| Measure, each alone in a clean environment | litellm 1.113.3 | literllm |
|---|---|---|
| Import time, ms | 1,202.8 | 0.8 |
| Memory after import, MB | 236.1 | 0.4 |
| Installed size with exclusive dependencies, MB | 237.1 | 2.7 |

What it does not show in that table: its first application gained none
of it. The port took 89 minutes and $15.99, and the application also
uses dspy, which required litellm up to 3.4, so litellm stayed
installed. dspy 3.5 dropped the requirement; the application frees
litellm when it moves to that release. The coupling guard finds this in
seconds, and it had not been run, because a library built on its own used
to skip it. That is why it now runs per application, and why each package
that requires the upstream needs a way out before any work starts (see
"Coupling guard" in the [concept doc](concept.md)).

## bq, a fork that keeps changing (`fork`)

`examples/bq-fork/`: a fork of LaunchPlatform/bq whose owner reworks the
worker's threading and performance paths and still wants to take
selected upstream work. There is no inventory and no baseline. Upstream
commits are grouped into topics, and each topic carries the owner's
stance: one declined (asyncio workers), one wanted (SIGTERM drain), the
rest undecided with the agent's proposal.

The Contract:

```{literalinclude} ../examples/bq-fork/SCOPE.md
:language: toml
:start-after: "```toml"
:end-before: "```"
```

Its register:

```{literalinclude} ../examples/bq-fork/DIVERGENCES.md
:language: markdown
```
