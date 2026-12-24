# The skill

knork is adopted through its skill: a set of instructions your coding
agent loads when you ask it to knork something. The skill reads, ports
and writes; it calls the [CLI](cli.md) for everything that is measured
or recorded.

## Installing it

```sh
knork setup          # for you: links the skill into ~/.omp/agent/skills/knork (and ~/.claude/skills/knork when that directory exists)
knork setup --repo   # for CI: copies it into ./.agents/skills/knork, to be committed
```

The skill ships inside the `knork` package, so upgrading the package
upgrades the linked skill. A copy made with `--repo` is refreshed by
running the command again.

## Modes

| Mode | When | What happens |
|---|---|---|
| `scope` | the first time, for one dependency, reference or fork | tools, evidence, the tradeoff sheet, the interview, the scope doc |
| `amend` | you want to change the contract: the policy, a capability, an exclusion, a stage | the interview restricted to what changes; the only path that edits the Contract |
| `sync` | by hand, or in CI on a schedule | upstream changes since the pin are triaged; what the policy allows is ported and verified; the rest is briefed |
| `adopt` | you need functionality the derived library lacks | search the tracked upstream and others, compare, write an adoption brief, port on approval |
| `cutover` | an application moves onto a derived library that exists: "switch the api to literllm" | the coupling guard first, the figures before, the gaps, how the application gets the library, the port, the figures after |
| `status` | "where are we" | `knork status` and `knork validate`, reported in prose |

The agent picks the mode from the request and from whether
`.knork/<name>/` exists. Under `KNORK_CI=1` the mode is `sync` and
nothing is asked.

## The rules it works under

1. The Contract in `SCOPE.md` changes only through `amend`.
2. `ledger.jsonl`, `tests.jsonl` and `log.jsonl` are written only
   through the CLI.
3. Relevance needs a citation: a capability plus a call site from
   `inventory.json`. No citation, verdict `out_of_scope`.
4. Every upstream test in scope is ported or recorded with a reason.
5. A port that fails `knork verify` is not committed.
6. Nothing is ever sent or drafted for an upstream or a registry.
7. CI never asks, and never decides for you.
8. The tradeoff is said before the first question. Nothing is ported or
   built while another installed package requires the upstream and you
   have not picked a way out for it.
9. The agent proposes a stance; only you decide it.
10. A `DIVERGENCES.md` entry is never deleted; it is retired.
11. `README.md`, `.gitignore` and `.gitattributes` in the directory are
    generated, never edited by hand.
12. Evidence comes from tools the agent writes for the language being
    knorked and records in the Contract. It never hand-writes an
    inventory, a measurement or coupling facts; a tool that fails is
    fixed or rewritten.
13. Every mode but `status` ends with one `knork log add` line: what was
    done, and the time, tokens and cost the run took as the harness
    reports them (never estimated), with fresh measures snapshotted after
    a change to the derived code.

Two principles sit behind them. Relevance is computed, not judged: a
change is a candidate only when it touches an upstream path mapped to a
capability. Thoroughness over economy: verification is not trimmed to
save tokens or to keep the derived library small.

## Running without questions

For development and for tests of the skill itself, a run can take its
answers from a file instead of from you. Set `KNORK_ANSWERS` to the
file's path, or name it in the request.

```toml
who = "@mahmoud"            # required: the person these answers are from
unanswered = "propose"      # propose | stop

[interview]
go = true                   # the answer after the tradeoff sheet
confirm_divergences = true  # entries shown in the read-back become `keep`
scratch = "/abs/dir"        # where tools and outputs go before `.knork/<name>/` exists

[interview.ways_out]        # package that requires the upstream -> upgrade | knork | drop | accept
dspy = "accept"

[contract]                  # any top-level Contract keys, with the values you would give
kind = "replace"

[stance]                    # entry id -> keep | take | later
D9 = "take"
```

`knork answers --file <path>` checks the file. A key present under
`[contract]` is your answer to the interview question that sets it. A
question the file leaves out takes the skill's proposal, and the scope
doc's Risk record lists it as `answered by default: <key> = <value>`
(or the run stops there, with `unanswered = "stop"`). `go = false` is
the evidence-only run: it ends after the tradeoff sheet with nothing
written to the repository. Stances and ways out are never defaulted, and decisions
that have no key (a brief's decision, approval of a `pr` port) still
wait for a person. Evidence always runs and is always shown. Under
`KNORK_CI=1` the file is ignored.

This is not how a scope doc should usually be made: the interview exists
so that the decisions in it are yours.
