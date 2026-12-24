# CLI

The `knork` command does the measuring and the bookkeeping; the
[skill](skill.md) does the reading, porting and writing. Every command
prints one JSON document on stdout unless noted; problems go to stderr,
one per line.

Global flags, written after the command (`knork status --dir .knork/x`):

| Flag | Meaning |
|---|---|
| `--dir PATH` | the derived library's directory; default: the single directory under `./.knork/` |
| `--offline` | never touch the network; git commands use the cache as it is |

Run commands from the repository root: paths in the Contract and in
`inventory.json` are relative to it, and recorded commands are run from
there. A recorded command (`[tools].*`, a `[[measure]]`) gets
`KNORK_DIR` and `KNORK_CACHE` in its environment; see "Evidence tools" in
the [spec](spec.md).

Exit codes: 0 on success and 1 on any error, except where a command says
otherwise.

## Setup

### `knork setup [--repo]`

Installs the skill. Links it into `~/.omp/agent/skills/knork` and, when
`~/.claude/skills` exists, there too. `--repo` copies it into
`./.agents/skills/knork` instead, which CI needs. Plain text output.

### `knork answers [--file PATH]`

Checks a canned-answers file, the answers a run of the skill takes when
it must ask nothing (a development and test path). `--file` defaults to
the `KNORK_ANSWERS` environment variable. Prints
`{"ok": <bool>, "problems": [...]}`; exits 1 on problems. The format is
under "Answers file" in the [spec](spec.md).

## Evidence

### `knork coupling [--cmd CMD | --facts FILE]`

The coupling guard: is the upstream a library the application calls, and
does anything else the application installs require it? Judges coupling facts: from a JSON file (`--facts`),
from a command that prints them (`--cmd`), or, with neither, from the
Contract's `[tools].coupling`. Prints the facts with defaults filled in,
plus `upgrade` on each co-dependent (`available`, `none`, `unknown`),
`undecided` (co-dependents without a `[[co_dependent]]` decision in the
Contract), `freed` (those with a release that no longer requires the
upstream), `verdict` and `fired`. With `--facts` or `--cmd` the
decisions are read only when `--dir` names the directory.

Exit: 0 `go`, 10 `caution`, 20 `stop`; 1 when the facts are refused or
the command fails.

### `knork inventory [--cmd CMD]`

Runs the Contract's `[tools].inventory` (or `--cmd`), checks every path
and line it prints against the files in the current directory, and
writes `inventory.json`: the checked facts, the command, and the
application's commit. A run in which the tool reports no runtime pass
keeps the last `executed`. Prints the document it wrote.

With `--cmd` and no `--dir`: the form used before a Contract exists. It
checks and prints the same document and writes nothing.

Exit 1 when the tool fails or its output is refused; `inventory.json` is
then left as it was.

### `knork churn [--url URL --pin REF [--inventory FILE]]`

How much the upstream changes in the parts in scope. With a directory:
per `[[upstream.map]]`, commits in the last 6 and 12 months, commits
since the pin, test files, authors in the last 90 days, plus releases a
month. With `--url` and `--pin` (before a Contract exists): the same per
upstream directory that holds the files a saved inventory saw executed,
or for the whole repository.

### `knork measure [--check] [--measures FILE]`

Runs every `[[measure]]` command of the Contract and appends the run to
`scorecard.json`: `date`, `commit` (HEAD, 12 characters, or null outside
git), `upstream`, `derived`, `errors`, `ratios`, `targets`. The number
is the last non-blank line a command prints. A command that fails gives
a null and a line under `errors`; the run still exits 0.

`--check` exits 1 when a `[[target]]` is missed. `--measures FILE` runs
the `[[measure]]` tables of a TOML file instead, prints the run and
writes nothing.

### `knork tradeoff [--write] [--inventory FILE] [--scorecard FILE] [--churn FILE]`

The tradeoff sheet, as Markdown (not JSON): what the derived library
buys, measured against the upstream, and what it costs to keep; then the
inventory. `--write` replaces the two generated blocks in `SCOPE.md`.
With saved files and no directory it works before a scope doc exists.
`--churn FILE` uses a saved `knork churn` output instead of reading the
upstream.

## State

### `knork validate`

Checks the directory against the [spec](spec.md): the Contract, the
headings, the generated files, the lock, the three logs, the divergence
register. Prints `{"ok", "problems", "warnings"}`; warnings go to stderr
starting `warning:`. Exit 1 on problems.

### `knork index [--write]`

Prints the directory's `README.md`, rendered from the Contract (plain
text). `--write` saves it, with the directory's `.gitignore` and
`.gitattributes`.

### `knork status`

Where the derived library stands: `name`, `stage`, per upstream the pin
and its age, `co_dependents` with the way out decided for each, `lag` per change class against its limit, `held` ledger
lines, `briefs_undecided`, the result of each exit probe, undecided,
wanted and stale divergences, the last `ratios`, and `log`: the last
`log.jsonl` line (`at`, `action`, `summary`) and the totals, or null
with no log.

### `knork lock bump --upstream ID [--to REF] [--base REF]`

Moves an upstream's pin in `lock.toml` and stamps `synced_at`. A git
upstream needs `--to` (a tag or a sha); a docs upstream takes none. From
the `shadow` stage on it is refused, with the missing ids on stderr,
while a change between the old pin and the new one has no ledger line.
`--base` (forks only) moves the fork point.

### `knork ledger add --json '{…}'`

Validates one ledger line and appends it to `ledger.jsonl`. A line with
cites is judged against `inventory.json` and stamped with its commit as
`cited_at`; it is refused while the inventory is missing or stale.
Prints the line as written.

### `knork log add --json '{…}'`

Validates one maintenance log line and appends it to `log.jsonl`.
`action` (`scope`, `amend`, `sync`, `adopt`, `port`, `stage`, `cutover`,
`release`, `other`) and `summary` are required; `at`, `stage`, `commit`, `scorecard_run`,
`version`, `duration_s`, `tokens`, `cost_usd`, `model`, `session` and
`meta` are optional. The time, tokens and cost are the harness's figures,
entered by hand. knork stamps the time (`at`, default now), the stage
(`stage`, default the Contract's) and HEAD (`commit`), and snapshots a scorecard run (the last, or
`scorecard_run`) under `metrics`. Prints the line as written. The format
is under "log.jsonl" in the [spec](spec.md).

### `knork log list`

Every log line under `entries`; `totals`: the entry count and the sums
of `duration_s`, `cost_usd` and each `tokens` key; and `series`: per
measure, one point per scorecard run the log snapshotted (`at`,
`commit`, `version`, `run`, `derived`, `ratio`), to compare measures
across versions.

### `knork tests status`

Per `used` capability: upstream test files counted as `ported`,
`not_applicable`, `skipped`, `untriaged` (and `kept`, for a fork), with
the untriaged files and, for files recorded test by test, the tests
without a line (`partial`, listed by `[tools].tests`).

### `knork tests add --json '{…}' | --file PATH`

Validates one upstream-test line and appends it to `tests.jsonl`. A
single test (`file::name`) needs `[tools].tests` in the Contract. A
second line for the same test is refused unless it carries
`"revises": true`, which corrects the earlier line (the last line wins).

`--file PATH` reads a JSONL file of lines instead (`-` for stdin; blank
lines skipped), validates them together and writes all or none; prints
`{"added": <n>}`. Pass one of `--json` and `--file`.

### `knork divergences list`

Every `DIVERGENCES.md` entry: its stance, whether it is stale, and the
upstream changes the ledger files under it; counts per stance.

### `knork divergences check --id D1,D2 | --stale`

Records HEAD as the commit the named entries were last read against
(their `Checked:` values). Refused while a file under their `Paths` has
uncommitted changes. `--stale` names every entry not retired that was
never checked or is stale since its `Checked` commit; with none it
prints `"ids": []` and changes nothing.

## Sync

### `knork changes [--target REF] [--topic D<n>]`

Upstream commits since the pin that touch mapped paths, each with its id,
files, capabilities and maturity (age, releases, follow-ups, reverts),
plus changed data files. `--target` scans up to a tag or sha instead of
the upstream's head. For a fork each candidate also says whether its
patch applies (`clean`, `present`, `conflict`), which files it overlaps
with the fork's own changes, and the topic it is filed under; `--topic`
lists the commits filed under one `DIVERGENCES.md` entry.

### `knork drift [--against REF]`

Forks only. Every file in scope that differs from the upstream at the
base (or at `--against`): `modified`, `removed`, `added`, with line
counts, capabilities and the `DIVERGENCES.md` entries whose `Paths`
cover it; counts per state and per capability.

### `knork advisories`

OSV advisories for each upstream `package` that the ledger has no line
for, with whether each affects the pinned version. Needs the network.

### `knork verify`

Runs the Contract's `check`, the test triage and the measures, and
appends the run to `scorecard.json`. Prints `check` (command, exit code,
and the tail of its output when it failed), `untriaged`, `derived`,
`ratios`, `targets`, and the judgment: `as_good` (the check passed and
no upstream test in scope is untriaged), `better` and `worse` (each
measure tied to a declared motive, registered fixes, missed targets).

Exit 0 when `as_good` is true and `worse` is empty; otherwise 1.
