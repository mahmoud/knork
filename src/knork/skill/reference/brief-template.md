# Brief template

A brief is a decision doc. It changes no code. Save it as
`.knork/<name>/briefs/YYYY-MM-DD_<slug>.md` and reference it from the
ledger line (`verdict: "briefed"`, `brief: "briefs/<file>"`).

The format follows ADRs, https://adr.github.io/. The recommendation is
one of the four ThoughtWorks Radar rings,
https://www.thoughtworks.com/radar/faq:

| Ring | Use it when |
|---|---|
| `adopt` | take the change now |
| `trial` | take it behind a limited use and watch |
| `assess` | worth a closer look before any code |
| `hold` | do not take it now |

Keep the sections in this order. Leave `## Decision` empty: a brief
counts as undecided while the text under it is empty, and only a person
fills it. Copy everything below the line.

---

# <title>

## Recommendation

<!-- One of adopt, trial, assess, hold, with one sentence of reason. -->

## What changed upstream

<!-- Links to the commits, pull request or advisory; the release it shipped in; its age in days; settled or not (follow-up fixes, reverts). -->

## Where it touches us

<!-- The capability; call sites from inventory.json as path#symbol (the form ledger cites use); the ported tests affected. -->

## Cost to adopt

<!-- Files and tests to port; effect on the scorecard; new dependencies; the exact Contract diff, or "none". -->

## Cost to skip

<!-- Cases that become divergences; later upstream fixes that stop mapping. -->

## Not established

<!-- What the evidence above does not show: what was not run, not read, or only inferred. "Applies cleanly" is not "works". -->

## Options

<!-- Numbered. Each option in one or two sentences, with what it costs. -->

## Decision

<!-- Left blank by the agent. A person writes: accepted or rejected, date, by whom. -->
