---
name: knork
description: >-
  Create and maintain a derived library: code you own, cut to what your
  application uses, that keeps trailing named upstreams, in any language
  (Python, TypeScript, Svelte, Go, Rust; libraries and applications).
  Runs the evidence and interview that produce a scope doc, syncs
  upstream changes (ports incremental ones, writes a brief for major
  ones), finds new functionality in tracked or new upstreams, and moves
  applications onto the result. Use
  when asked to "knork a dependency", "knork X into another language",
  "cut down a dependency", make a "derived library", a
  "slopfork" or an "autovendor", "trail an upstream", "sync upstreams",
  "check upstreams for changes", "adopt from upstream", "knork my fork",
  "track my fork", "what is new upstream of my fork", "merge in X from
  upstream", "switch <app> to <library>", "port <app> onto" a derived
  library, "use literllm in" an application, or to write or change a
  "scope doc".
version: "2026.12.0"
---

# knork

A knork is a fork driven by recorded knowledge and decisions, and
executed by agents. People decide what is in scope, what to take from the
upstream and what to decline. `.knork/<name>/` holds those decisions, and
agents port, check and keep the books from them. The code it governs (the
derived library) is yours: cut to what your application uses, built from
references, or a fork you keep changing. It is not a merge target (each
upstream change gets a recorded verdict instead of a merge), not a
vendored copy, and not a one-time rewrite (it keeps taking the upstream's
fixes and tests).

The documents follow harness engineering
(https://github.com/lopopolo/harness-engineering): a short map that
routes to detail, one owner for each fact, a recorded commit for anything
that can go stale, and decisions kept so they are not argued twice. In a
knork those are `README.md` (generated; start there), the Contract in
`SCOPE.md` (the README and the tradeoff blocks are rendered from it), the
`Checked` commit on every `DIVERGENCES.md` entry beside `cited_at` and
the pins, and the stance with its `Decided:` line on each entry.

The tradeoff, said to the user before anything else: knorking is more work
than depending. It is worth it when it buys something concrete, and the
scope doc records what that is, measured against the upstream.

Prerequisite: the `knork` CLI must be on PATH. Install with
`uv tool install knork`; confirm with `knork --help`. Every command
prints one JSON document to stdout unless noted below; problems go to
stderr.

knork is language-neutral. The CLI owns the formats and the checks and
contains no analyzer for any language: what the application uses, how
coupled it is and what the upstream costs are found by tools you write
with the toolchain of the language being knorked, recorded in the
Contract and run by knork. [reference/evidence.md](reference/evidence.md)
has the formats and starting points per language; the Python analyzers
ship as examples under [recipes/python/](recipes/python/).

## Modes

| Mode | When | Reference file |
|---|---|---|
| `scope` | First time for a dependency: evidence, interview, scope doc | [reference/interview.md](reference/interview.md); for `kind = "fork"`: [reference/fork.md](reference/fork.md) |
| `amend` | Change the contract of an existing derived library | [reference/interview.md](reference/interview.md), section Amend |
| `sync` | Check upstreams, port what the policy allows, brief the rest | [reference/sync.md](reference/sync.md); for `kind = "fork"`: [reference/fork.md](reference/fork.md) |
| `adopt` | The user needs functionality the derived library lacks | [reference/adopt.md](reference/adopt.md); for `kind = "fork"`: [reference/fork.md](reference/fork.md) |
| `cutover` | Move an application onto a derived library that exists | [reference/cutover.md](reference/cutover.md) |
| `status` | Report where a derived library stands | none: run `knork status` and `knork validate`, report in prose |

Briefs follow [reference/brief-template.md](reference/brief-template.md).
A new `SCOPE.md` starts from
[reference/scope-template.md](reference/scope-template.md). A
`divergences/` detail file starts from
[reference/divergence-template.md](reference/divergence-template.md). The
banner at the top of the derived library's README, and its LICENSE
attribution, follow
[reference/readme-banner.md](reference/readme-banner.md). The CI workflow
to offer is [ci/github-workflow.yml](ci/github-workflow.yml).

## Picking the mode

0. `KNORK_ANSWERS` is set, or the request names an answers file (and
   `KNORK_CI` is not set): read
   [reference/answers.md](reference/answers.md) first. The run asks
   nothing; the mode is picked by the rules below.
1. `KNORK_CI=1` is set: `sync`, under the CI rules in
   [reference/sync.md](reference/sync.md).
2. The request is to move an application onto a library that already
   exists ("switch <app> to <library>", "port <app> onto", "use literllm
   in <app>", "cut over"): `cutover`, whether the library's `.knork/` is
   here or in its own repository.
3. No `.knork/<name>/` exists for the dependency named in the request:
   `scope`. This covers "knork X", "cut down X", "slopfork X",
   "autovendor X" and "trail X". "Knork X into <language>", and a
   request to rebuild a program the user runs, are `scope` with the kind
   `synthetic`. When the repository you are in is itself a fork of the
   thing named ("knork my fork", "track my fork"), the kind is `fork`:
   follow [reference/fork.md](reference/fork.md).
4. `.knork/<name>/` exists (read its `README.md` first: kind, stage
   and where everything is):
   - "sync", "check upstreams", "anything new upstream", "what is new
     upstream of my fork": `sync`.
   - "we need X", "does the upstream have X", "adopt X", "merge in X
     from upstream": `adopt`.
   - "change the policy", "add a capability", "promote X", "exclude X",
     any edit to the scope doc: `amend`.
   - "where are we", "how far behind": `status`.
5. Several directories under `.knork/` and the request names none: ask
   which one, then pass `--dir .knork/<name>` to every command.

Read the reference file for the mode in full before the first command.

## Hard rules

1. The Contract block in `SCOPE.md` changes only through `amend`.
2. `ledger.jsonl`, `tests.jsonl` and `log.jsonl` are written only through
   the CLI (`knork ledger add`, `knork tests add`, `knork log add`).
3. Relevance needs a citation (a capability plus a call site from
   `inventory.json`, written `path#symbol`); no citation means the
   verdict is `out_of_scope`. A fork has no inventory: a change is a
   candidate when it touches a mapped path, and the judgment is a stance
   on a topic in `DIVERGENCES.md`.
4. Every upstream test in scope is ported or recorded with a reason.
5. A port that fails `knork verify` is not committed.
6. Nothing is ever sent or drafted for an upstream or a registry.
7. CI mode (`KNORK_CI=1`) never asks.
8. Say the tradeoff before the first question. No porting or building
   while a co-dependent has no way out: another installed package that
   requires the upstream keeps it installed, so the owner chooses
   (upgrade it, knork it too, drop it, accept it) before any other work.
9. An agent proposes a stance (`Proposed:`); only the owner decides it
   (`Stance:` with `Decided:`). CI never writes `Decided:`.
10. Never delete a `DIVERGENCES.md` entry; retire it.
11. After any Contract change run `knork index --write`. `README.md`,
    `.gitignore` and `.gitattributes` are generated: never edit them by
    hand.
12. Evidence comes from tools you write for the language being knorked
    and record in the Contract (`[tools]`, `[[measure]]`). Never
    hand-write `inventory.json`, a measurement or coupling facts; when a
    tool fails, fix or rewrite the tool.
13. The last step of every mode except `status` is one `knork log add`
    line: the action, a one-sentence summary, and the time, tokens and
    cost the run took, as the harness reports them (main agent plus
    subagents; omit a figure the harness does not show; never estimate
    one). After a change to the derived code (`port`, `stage`, `release`,
    `cutover`, a `scope` that built code), run `knork measure` first so the line
    snapshots fresh metrics; set `version` when the derived library has
    one.

Two principles sit behind these. Relevance is computed, not judged: a
change is a candidate only when it touches an upstream path mapped to a
capability, and you classify only those survivors. Thoroughness over
economy: do not trim verification to save tokens or to keep the derived
library small.

## Files in `.knork/<name>/`

| File | Written by | Purpose |
|---|---|---|
| `README.md` | `knork index --write` | The generated map: what a knork is, the loop (what stays true, the signal, the proof, the authority, the state, the exits) and what every file here holds. `knork validate` refuses a stale one |
| `SCOPE.md` | the interview; afterwards only `amend` | The contract: prose sections plus one fenced `toml` block |
| `tools/` | you, during scope; rewritten whenever one fails | The commands the Contract's `[tools]` and `[[measure]]` run. Tracked in git so CI gets the same evidence; replaceable, since knork checks what they print and never their code |
| `inventory.json` | `knork inventory` | What `[tools].inventory` found the application uses of each upstream: symbols, call sites, named arguments, and upstream files executed under the app's tests; the command and the application commit it was taken at. `kind = "replace"` only |
| `scorecard.json` | `knork measure` | One entry per run of the `[[measure]]` commands: the upstream (the first is the baseline, taken before any code) and the derived library |
| `.cache/` | the tools | Scratch space (`$KNORK_CACHE`); ignored by git, safe to delete |
| `.gitignore`, `.gitattributes` | `knork index --write` | Generated: ignore `.cache/`; merge the three logs by keeping both sides' lines. `knork validate` refuses a missing or edited one |
| `lock.toml` | `knork lock bump`, sync | Per upstream: `pin` sha, `pin_tag`, `pin_date`, `synced_at`, and for a fork `base` (the upstream commit its tree started from); per data file: `sha256`, `commit` |
| `ledger.jsonl` | `knork ledger add` only | One line per triaged upstream change or advisory. Append-only; makes sync idempotent |
| `tests.jsonl` | `knork tests add` only | One line per upstream test in scope: ported, not applicable, or skipped, with a reason. A later line with `"revises": true` corrects an earlier one |
| `log.jsonl` | `knork log add` only | One line per significant knork action: what was done, the time, tokens and cost it took, and a snapshot of the latest scorecard run, so measures can be compared across versions |
| `DIVERGENCES.md` | agent; stances by the owner | The register of every difference from the upstream, in both directions, with the stance on each. An index: fixed fields only |
| `divergences/<id>-<slug>.md` | agent | Detail for the entries that need it, linked by the entry's `Detail:` |
| `briefs/YYYY-MM-DD_<slug>.md` | agent | Decision docs |

`DIVERGENCES.md` entries use this parsed shape. Inside an entry only
field lines and blank lines are allowed; a value may continue on lines
indented by two spaces; anything longer goes in a Detail file.

```markdown
# <name> divergences

## D7 (omit): asyncio workers
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: The fork's worker is threaded on sync SQLAlchemy.
- Revisit: a consumer needs async processors.
- Paths: bq/app.py, bq/processors/**
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D7-asyncio-workers.md
```

| Field | Required | Rule |
|---|---|---|
| heading | yes | `## D<n> (<kind>): <what>`. Kinds: `fix` (we correct the upstream), `add` (we have something it lacks), `design` (the same thing, built differently), `omit` (it has something we lack). Ids are never reused |
| `Stance` | yes | `undecided`, `keep`, `take`, `retired` |
| `Proposed` | no | the agent's recommendation: `keep`, `take` or `retired`, then the reason in parentheses |
| `Decided` | with `keep`, `take`, `retired`; never with `undecided` | `YYYY-MM-DD <who>`. Written for the owner, on the owner's word |
| `Why` | yes | prose |
| `Revisit` | no | what would change the stance |
| `Paths` | no | comma-separated repo-relative globs (the Contract's glob rules): the code this entry is about |
| `Offered` | no | URL of the upstream pull request or issue the owner opened. knork never opens one |
| `Test` | yes | a test id (`path::name`), or text starting with `none` |
| `Checked` | yes | `none`, or the commit the entry was last read against. Written by `knork divergences check --id <id>` (or `--stale`), never by hand |
| `Detail` | no | `divergences/<id>-<slug>.md`; the file's first line is `# <id>: …` |
| `Retired` | with `retired` only | `YYYY-MM-DD <reason>` |

`knork validate` warns when a file under an entry's `Paths` changed since
its `Checked` commit: reread the entry against the code, correct it, then
run `knork divergences check --id <id>`. A ledger line with verdict
`diverged` needs an entry whose stance is `keep`; until the owner decides,
the line is `held`. No ledger line may name a retired entry.

Where the formats have no key for something worth keeping (the model that
ran a step, a reviewer, a run URL), use `meta`: an optional `[meta]`
table in the Contract and an optional `"meta": {…}` object on ledger,
`tests.jsonl` and `log.jsonl` lines. knork carries it and never reads
it. Every other unknown key is refused, and the twelve headings of
`SCOPE.md` stay exact.

## Command quick reference

Global flags, accepted by every command and written after it
(`knork status --dir .knork/x`): `--dir PATH` (default: the single
directory under `./.knork/`) and `--offline` (no network; git commands
use the cache as it is). Run commands from the repo root: paths in the
Contract are relative to it.

| Command | What it does | Exit |
|---|---|---|
| `knork setup [--repo]` | Installs this skill for the user; `--repo` copies it to `./.agents/skills/knork` (needed for CI). Plain text | 0 |
| `knork answers [--file PATH]` | Checks a canned-answers file (default `$KNORK_ANSWERS`) | 0, 1 |
| `knork coupling [--cmd CMD \| --facts FILE]` | The ecosystem guard, judged from coupling facts: a command that prints them, a JSON file, or `[tools].coupling`. Prints the facts with `verdict`, `fired`, `undecided` (co-dependents without a `[[co_dependent]]` decision in the Contract) and `freed` (those with a release that no longer requires the upstream). With `--cmd` or `--facts`, decisions apply only when `--dir` names the directory | 0 `go`, 10 `caution`, 20 `stop`; 1 when the facts are refused |
| `knork inventory [--cmd CMD]` | Runs `[tools].inventory` (or `--cmd`), checks every path and line it prints against the files here, and writes `inventory.json` with the command and the app commit (a run without a runtime pass keeps the last one). `--cmd` without `--dir`: prints, writes nothing | 0; 1 when the tool fails or its output is refused |
| `knork churn [--url URL --pin REF [--inventory FILE]]` | Upstream commit and test counts per capability map, or per directory without a contract | 0 |
| `knork measure [--check] [--measures FILE]` | Runs every `[[measure]]` command (the last stdout line is the number) and appends the run to `scorecard.json`; a command that fails is a null with a line under `errors`. `--measures FILE`: runs the `[[measure]]` tables of a TOML file, prints, writes nothing | 0; 1 when `--check` fails |
| `knork tradeoff [--write] [--inventory FILE] [--scorecard FILE] [--churn FILE]` | The Buys and Costs sheet, as Markdown; `--write` refreshes the generated blocks in `SCOPE.md`. With saved files and no directory it works before a scope doc exists | 0 |
| `knork validate` | Checks every file in the directory against the spec; warnings start with `warning:` | 0, 1 |
| `knork index [--write]` | The directory's `README.md`, rendered from the Contract. Plain text; `--write` saves it with `.gitignore` and `.gitattributes` | 0 |
| `knork divergences list` | Every entry with its stance, whether it is stale, and the ledger lines filed under it; counts per stance | 0 |
| `knork divergences check --id D1,D2` | Records HEAD as the commit those entries were read against (their `Checked:` values); refuses while a file under their `Paths` is uncommitted | 0, 1 |
| `knork divergences check --stale` | The same, for every entry not retired that was never checked or is stale since its `Checked` commit | 0, 1 |
| `knork drift [--against REF]` | Fork only: files in scope that differ from the upstream at the base (`modified`, `removed`, `added`), per capability, with the entries whose `Paths` cover each | 0, 1 |
| `knork changes [--target REF]` | Commits since the pin that touch mapped paths, changed data files, the unmapped count. For a fork each candidate also has `applies`, `conflicts`, `overlaps`, `divergences`, `topic` | 0 |
| `knork changes --topic D<n>` | Fork only: the upstream commits whose ledger lines are filed under that entry, with fresh evidence, wherever the pin is | 0, 1 |
| `knork advisories` | OSV advisories for each upstream `package` that the ledger does not have | 0 |
| `knork tests status` | Per `used` capability: upstream test files counted as ported, not applicable, skipped, untriaged (for a fork, read at the base, plus `kept`: still byte for byte the upstream's). Files recorded test by test are listed with `[tools].tests` | 0 |
| `knork tests add --json '{…}'` | Validates and appends one `tests.jsonl` line; a single test (`file::name`) needs `[tools].tests`. `"revises": true` corrects the earlier line for the same test | 0, 1 |
| `knork tests add --file PATH` | The same for a JSONL file of lines (`-` for stdin), validated together and written all or nothing; prints `{"added": n}` | 0, 1 |
| `knork ledger add --json '{…}'` | Validates and appends one ledger line, stamping `cited_at`; refuses cites while `inventory.json` is missing or stale | 0, 1 |
| `knork log add --json '{…}'` | Validates and appends one `log.jsonl` line: `action` and `summary`, optionally `duration_s`, `tokens`, `cost_usd`, `model`, `session`, `version`, `stage` (default: the Contract's); stamps the time, stage and HEAD and snapshots the last scorecard run (or `scorecard_run`) | 0, 1 |
| `knork log list` | Every log line, totals of time, tokens and cost, and each measure's series across the snapshots | 0 |
| `knork lock bump --upstream ID [--to REF] [--base REF]` | Moves the pin; refuses while a candidate up to `REF` lacks a ledger line. `--base` (fork only) moves the fork point | 0, 1 |
| `knork verify` | Runs `check`, `tests status` and `measure --check`; prints `as_good`, `better`, `worse` | 0, 1 |
| `knork status` | Stage, pin age, lag, co-dependents with their way out, held lines, undecided briefs, undecided, wanted and stale divergences, exit probes, last ratios, and `log`: the last log line and the totals | 0 |

Every recorded command runs through the shell from the directory knork
was run in, with `KNORK_DIR` (the derived library's directory) and
`KNORK_CACHE` (its `.cache/`, created) in its environment.
