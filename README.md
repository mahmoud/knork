# knork 🍴

Fork and cut your dependencies.\
*knork (/nɔːrk/ NORK)*

knork lets you fork, vendor, and agentically maintain a derived
dependency.

Some dependencies are pretty huge: big memory footprint, slow on load,
1k+ providers when you just need the ones you use. Many developers are
starting to ad hoc slopfork their dependencies, just the parts they need.

knork lets you do this in a more agentically maintainable way, so you can
cut a fork while still staying subscribed to the upstream of the
dependency for potentially useful updates.

## What a knork is

- It's not a real fork, it's been cut. It's a knork.
- A knowledge- and decision-driven, agent-executed fork.
- Semi-automatically maintained derived libraries, riding the coattails
  of the upstream's changelog.
- A dependency cut down to just the necessary subset, still vaguely
  subscribed to its origin.

Subsetting, like we do for litellm, is just one application. A knork can
be an existing dependency that's getting cut down (`replace`), something
aspirational built from references (`synthetic`), or a fork you keep
changing (`fork`).

You specify the important divergences in a scope doc. A skill, run
manually or by CI, checks the upstreams for notable changes and
integrates any incremental and bugfix changes. For any major change it
writes a doc with decisioning material specific to your codebase. When
you need to add functionality, it looks for it in the upstreams, and
researches other potential upstreams that should be tracked.

The documents follow harness engineering
(https://github.com/lopopolo/harness-engineering): a short map that
routes to detail, one owner for each fact, a recorded commit for anything
that can go stale, and decisions kept so they are not argued twice.

## Why

Hard forking, forking without intention of a literal merge to upstream,
has existed for a long time. Examples in Python:
[Stackless](https://github.com/stackless-dev/stackless) early on and
[Cinder](https://github.com/facebookincubator/cinder) much later. For all
but the smaller vendored dependency, this implied a great deal of
engineering effort. Even for vendoring, one had to carefully reapply
patches over updates in order to upgrade.

Now with AI agents, it's possible to move mountains of code with the
simplest prompts. But maintaining those mountains, and retaining a
connection to the upstream, still requires special treatment. knork lets
you cut your own fork of your favorite software, with your spin on it,
come back to it later, and ask for the delta from the origin projects.

Slopforking is what people did before knork. knork is meant to be more
thorough and regimented: it strives to incorporate tests, a decision log,
and maximize maintainability.

**The scope doc.** LLMs are pretty bad at telling what's important. Hence
the scope doc. It lets you anchor on your intentions for the library, not
overly influenced by just your current usage, nor the upstream changes.
The trick is to avoid the internal library scope creeping.

**The standard.** A knork should be not just as good but actually better
than the origin, within the scope that was defined. So knork brings in
the upstream's tests.

**Forks.** Often your changes are too idiosyncratic to ever be accepted
into the upstream, but it doesn't mean you don't want to continue to
receive updates from the original repo. Vendoring often involves
reapplying patches to update, but knork takes a more flexible, agentic
approach: capturing intents and decisions instead of patches.

**When not to.** When cutting a fork, knork will do an assessment of how
fundamental a dependency is, and caution against an approach that creates
excess churn. It also checks whether anything else you install requires
the upstream: if so, the upstream stays, and you pick a way out (upgrade
that package, knork it too, drop it, or accept it) before any other work
starts.

**The tradeoff.** Knorking is signing up for more work, but it can be a
useful tradeoff. [literllm](https://github.com/mahmoud/literllm), cut from
litellm: import 1,202.8 to 0.8 ms, memory 236.1 to 0.4 MB, installed
237.1 to 2.7 MB, each measured alone in a clean environment. An
application gets that as long as nothing else you install requires
litellm. With bq, it buys a lot more flexibility and freedom to push the
performance parts.

**The commons.** Cutting forks accelerates a tragedy of the commons. Most
knorks are going to be private, so knork specifies (and does not yet
build) a semi-anonymous registry for the reasons of a split: security,
size, speed. knork does not automatically file defects upstream; that's
antisocial behavior.

## What it does

1. Measures coupling, inventory, churn and a baseline, with tools the
   agent writes for your language; shows the tradeoff. If another package
   you install requires the upstream, that gets settled first.
2. Interviews you for a scope doc; it proposes every answer from evidence.
3. Moves in stages: `baseline`, `oracle`, `shadow`, `cutover`, `detached`.
4. Syncs by hand or in CI: ports settled fixes, writes briefs for the rest.
5. Adopts new functionality from tracked or new upstreams when you need it.
6. Probes your exit conditions on every sync; says when one is met.
7. Moves an application onto a finished library, and reports what it
   gained there.
8. Tracks a fork you keep changing (`kind = "fork"`): computes its
   drift from the fork point, groups upstream commits into topics, and
   records your stance on each (keep, take, undecided) instead of
   merging.

## Install

```sh
uv tool install knork
knork setup
```

`knork setup` links the packaged skill into `~/.omp/agent/skills/knork`
and, when `~/.claude/skills` exists, there too. Then ask your agent to
knork a dependency.

## Commands

`--dir` names the derived library's directory. It defaults to the single
directory under `.knork/`. Flags go after the command
(`knork status --dir .knork/x`). Every command prints JSON unless noted.

| Command | Purpose |
|---|---|
| `knork setup [--repo]` | Install the skill; `--repo` copies it to `./.agents/skills/knork` (needed for CI). Plain text |
| `knork coupling [--cmd CMD \| --facts FILE]` | The ecosystem guard, judged from coupling facts a command or a file gives (default: the Contract's `[tools].coupling`): `go` (exit 0), `caution` (10), `stop` (20). `stop` while another installed package requires the upstream and no way out for it is recorded |
| `knork inventory [--cmd CMD]` | Run the Contract's `[tools].inventory`, check what it prints against the files here, and store it: symbols, call sites, named arguments, executed files. `--cmd` without `--dir` prints and writes nothing |
| `knork churn [--url URL --pin REF [--inventory FILE]]` | How much the upstream changes in the inventoried parts |
| `knork measure [--check] [--measures FILE]` | Run the Contract's `[[measure]]` commands (each prints a number; lower is better) and append the run to `scorecard.json`; `--check` fails on declared targets; `--measures` runs a TOML file of measures before a Contract exists |
| `knork tradeoff [--write] [--inventory FILE] [--scorecard FILE] [--churn FILE]` | The buys and costs sheet, as Markdown; `--write` refreshes the generated blocks in `SCOPE.md` |
| `knork validate` | Check `.knork/<name>/` against the scope doc spec |
| `knork index [--write]` | The map of `.knork/<name>/`, generated from the Contract; `--write` saves it as `README.md`, with the directory's `.gitignore` and `.gitattributes`. Plain text |
| `knork changes [--target REF] [--topic D<n>]` | Upstream commits since the pin that touch mapped paths, with maturity; for a fork, whether each applies and what it overlaps; `--topic` lists the commits filed under one `DIVERGENCES.md` entry |
| `knork drift [--against REF]` | For a fork: its files in scope that differ from the upstream at the fork point |
| `knork divergences list` | Every `DIVERGENCES.md` entry: its stance, whether it is stale, the upstream changes filed under it |
| `knork divergences check --id D1,D2 \| --stale` | Record HEAD as the commit the named entries (or every entry never checked or stale) were last read against |
| `knork advisories` | OSV advisories for each upstream package that the ledger has not triaged |
| `knork tests status` | Upstream tests in scope: ported, not applicable, skipped, untriaged |
| `knork tests add --json '{…}' \| --file PATH` | Record the triage of one upstream test, or a file of them all or nothing; `"revises": true` corrects an earlier line |
| `knork ledger add --json '{…}'` | Record the triage of one upstream change or advisory |
| `knork log add --json '{…}'` | Record one significant knork action with the time, tokens and cost it took; snapshots the latest measures |
| `knork log list` | The maintenance log, its totals, and each measure across the logged runs |
| `knork lock bump --upstream ID [--to REF] [--base REF]` | Move the pin; refuses while a candidate lacks a ledger line; `--base` moves a fork's fork point |
| `knork verify` | Run the check command, test triage and targets; report `as_good`, `better`, `worse` |
| `knork status` | Stage, pin age, co-dependents and their way out, lag, held changes, undecided briefs, exit probes, undecided and stale divergences, ratios, the log's totals |
| `knork answers [--file PATH]` | Check a canned-answers file (default `$KNORK_ANSWERS`), which lets a run of the skill ask nothing; a development and test path |

`--offline` on any command keeps it off the network.

## Languages

knork is language-neutral: the CLI owns the formats and the checks and
contains no analyzer for any language. Evidence comes from tools your
agent writes with the toolchain of the language being knorked (Python,
TypeScript, Svelte, Go, Rust; libraries and applications), kept under
`.knork/<name>/tools/` and recorded in the Contract; the Python analyzers
ship with the skill as recipes.

## Docs

- [Quickstart](docs/quickstart.md): from install to the first sync.
- [Kinds](docs/kinds.md): `replace`, `synthetic`, `fork`, and when to
  choose each.
- [Languages](docs/languages.md): what the agent builds for each
  language, and how to review it.
- [CLI](docs/cli.md) and [the skill](docs/skill.md).
- [Concept](docs/concept.md): the dimensions of a scope, the
  gates, the stages, when not to.
- [Scope doc spec](docs/spec.md): the files under
  `.knork/<name>/`, the Contract schema, and the formats tools print.
- [Registry spec](docs/registry-spec.md): the split note and
  registry. Specification only; nothing in this release implements it.
- [examples/litellm-app/](examples/litellm-app/): a worked example
  for litellm.
- [literllm](https://github.com/mahmoud/literllm): a finished library
  built with knork, with its records.
- [examples/bq-fork/](examples/bq-fork/): a worked example for a fork
  (bq).

## Name

knork cuts forks, it's like a knife 🔪 and a fork 🍴.

## Versioning

[CalVer](https://calver.org), `YYYY.M.MICRO`.

## License

MIT.
