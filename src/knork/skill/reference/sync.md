# Sync (mode `sync`)

Input: one `.knork/<name>/` directory. Run by hand, or by CI when
`KNORK_CI=1`. Twelve steps, in order. The ledger makes the run
idempotent: a candidate with a terminal ledger line is never looked at
again.

Pass `--dir .knork/<name>` to every command when the repo has more than
one derived library.

## What sync does at each stage

Read `stage` from `knork status` first.

| Stage | Sync does |
|---|---|
| `baseline` | Steps 1 to 7 and 11 to 12. Ports nothing; only reports. No ledger line |
| `oracle` | The same, plus triage of upstream tests in scope with `knork tests add` |
| `shadow`, `cutover`, `detached` | All twelve steps |
| any, with `kind = "fork"` | Not this file: follow [fork.md](fork.md), section Sync. A fork has no inventory, judges topics instead of single commits, and ports nothing unasked |

Before `shadow` there is no derived library to change and the upstream
still serves the application, so the pin follows the installed version:
when the application has upgraded the upstream, run
`knork lock bump --upstream <id> --to <installed tag>` (at these two
stages it asks for no ledger lines). The summary says what each
candidate's class, gate result and policy action would be.

## 1. Inventory

```sh
knork inventory --dir .knork/<name>
```

Always first. It runs the Contract's `[tools].inventory` again, checks
what the tool prints against the files here, keeps the executed files of
the last runtime pass when this run made none, and records the
application repo's HEAD (`commit`) and whether a file it lists has
uncommitted changes (`dirty`). Cites are judged against this file, so it
has to describe the code as it is now.

When the tool fails (`[tools].inventory failed`, or a refusal starting
`inventory:`), the tool is what is wrong: a toolchain that is not
installed here, a path that moved, a syntax it does not parse. Read
[evidence.md](evidence.md), fix or rewrite the script under
`.knork/<name>/tools/`, rerun, and say in the summary that you did. Never
edit `inventory.json` by hand. If the command itself has to change, that
is an amendment; in CI, report it and stop before step 4.

`knork ledger add` refuses a line with cites when the inventory is stale:

```text
inventory is stale; run `knork inventory --dir .knork/<name>`
```

That happens when HEAD has moved since the inventory was taken (every
port commit moves it), or when a file the inventory lists has uncommitted
changes. For the first, run the command again. For the second, commit
the change first: a cite is recorded against a commit.

## 2. Validate

```sh
knork validate
```

Exit 1 stops the run. Report the stderr lines. Warnings (lines starting
`warning:`) do not stop it. One warning asks for work in this run:
`DIVERGENCES.md: D<n> (…): N file(s) under its Paths changed since it was
checked at <sha>`. Reread that entry against the code, correct it if it
no longer holds (retire it if the difference is gone), then run
`knork divergences check --id D<n>`.

Then, when the Contract has `[tools].coupling`, look at what else keeps
the upstream installed:

```sh
knork coupling
```

Two keys matter here; both go in the first lines of the summary, and in
CI each becomes a brief:

- `undecided`: a package that requires the upstream and has no
  `[[co_dependent]]` entry, so one that appeared since the last run. By
  hand, ask for its way out ([interview.md](interview.md), step 1) and
  record it by amendment.
- `freed`: a package with a release that no longer requires the upstream
  (`free_since`). Compare with its recorded way out: an `accept` made
  because nothing else was possible is worth reopening, and an `upgrade`
  can now be done.

An exit of 10 or 20 does not stop the sync. Without `[tools].coupling`
the summary says "co-dependents not checked".

## 3. Changes

```sh
knork changes
```

Per git upstream: `git_dir`, `pin`, `head`, `unmapped_count`,
`candidates[]` (oldest first) and `data[]`. A candidate is a commit since
the pin that touches a mapped `code` or `tests` path. Commits touching
nothing mapped are only counted; they get no ledger line, and the pin
covers them. Skip candidates and data entries with `in_ledger: true`,
except `held` lines whose `recheck_after` has passed (`knork status`
lists them with `due: true`).

Read a candidate in full before classifying it:

```sh
git --git-dir <git_dir> show <sha>
```

Read a file at a commit:

```sh
git --git-dir <git_dir> show <sha>:<path>
```

## 4. Advisories

```sh
knork advisories
```

Advisories for each upstream `package` whose id and aliases are all
absent from the ledger. This keeps running after the package is gone from
the application. `affects_pin` says whether the pinned version is in the
affected range (`null` when the pin has no release tag).

## 5. Exit probes

```sh
knork status
```

`exits[]` gives each condition's `met`: true, false, or null without a
probe. For a null one, judge it from the upstream's release notes and say
so. A met `rejoin` condition is the first line of the summary and gets a
brief. The run continues.

## 6. Classify

For each candidate decide the class, the capability and a citation.

| Class | Recognized by | Keep a Changelog category (https://keepachangelog.com/en/1.1.0/) |
|---|---|---|
| `security` | an OSV advisory for the upstream `package`, or a commit naming a CVE or GHSA id | Security |
| `bugfix` | fixes wrong behavior in a mapped path | Fixed |
| `data` | an `[[upstream.data]]` file changed | none |
| `perf` | same behavior, faster or smaller | Changed |
| `deprecation` | the upstream deprecates or removes something mapped | Deprecated, Removed |
| `feature` | new capability | Added |
| `breaking` | redesign or contract change of a mapped area | Changed |
| `internal` | refactor, rename, docs, CI; no behavior change | none |

The citation is the capability plus at least one call or reference site
from `inventory.json` that the change can reach. Write it
`path#symbol` (`app/src/app/llm.py#completion`: the file and
the upstream symbol it uses there). That form still holds after the line
moves. `path:line` is accepted too, for pointing at one call among
several; it stops matching as soon as the file is edited above it. Either
form must match a site in the inventory. The candidate's `capabilities`
and `tiers` fields say which maps its files fall under; you still have to
find the call site.

- No citation: verdict `out_of_scope`. Do not argue relevance from the
  commit message.
- Mapped only to a `reserved` capability: verdict `noted`.

Relevance is computed, not judged. The path map picked the candidates;
you classify only those, and the citation is the proof. Precedent:
Renovate's Merge Confidence scores updates from age, adoption and test
data, https://docs.renovatebot.com/merge-confidence/

### Fixed rules, above every preset

1. A change in a `reimagine` capability is never ported automatically.
   It becomes `brief`.
2. A change mapped only to a `reserved` capability is never ported.
   Verdict `noted`.
3. Upstream tests in scope are always ported, under every preset, even
   when the code change beside them is held or briefed. A test adds
   verification and cannot change behavior.
4. An `internal` change that moves or renames mapped upstream files
   produces a brief proposing the path-map amendment.

## 7. Maturity gate

Look up the class in the resolved policy (the preset plus any
`[policy.<class>]` overrides): `action`, `soak_days`, `min_releases`.
Presets, as `action/soak_days[/min_releases]`:

| Class | conservative | balanced | eager | watch |
|---|---|---|---|---|
| security | pr/0 | pr/0 | auto/0 | pr/0 |
| bugfix | pr/14 | auto/7 | auto/3 | digest/0 |
| data | pr/7 | auto/3 | auto/1 | digest/0 |
| perf | brief/30 | pr/14 | auto/7 | digest/0 |
| deprecation | brief/0 | brief/0 | pr/0 | digest/0 |
| feature | brief/90/3 | brief/30/2 | pr/14/1 | digest/0 |
| breaking | brief/0 | brief/0 | brief/0 | digest/0 |
| internal | ignore | ignore | ignore | ignore |

Compare against the candidate's `maturity` object:

- `age_days` (days since the first release tag containing the commit; 0
  when none) must be at least `soak_days`.
- `releases` must be at least `min_releases`, where the class has one.
- `reverted: true` fails the gate.
- `followups > 0` inside the soak window fails the gate.

A failed gate is verdict `held` with `recheck_after` set to the date the
soak would be satisfied. Later runs re-evaluate held lines whose date has
passed; a new line for the same id replaces the `held` one.

## 8. Act

Actions: `auto` ports, verifies and commits without a question. `pr`
ports and verifies, then stops for review (by hand: ask before
committing; in CI: a commit in the run's pull request). `brief` writes a
decision doc and changes no code. `digest` assigns the candidate to a
topic (an entry in `DIVERGENCES.md`, named by the ledger line's
`divergence`), changes no code and writes no brief; the topic's stance
says what happens to it, and [fork.md](fork.md) has the verdict for each
case. `ignore` ports nothing and writes no brief; the ledger line is its
only trace.

### Upstream tests in the candidate: always

When `touches_tests` is true, port each test, or record why not:

```sh
knork tests add --json '{"upstream": "litellm", "test": "tests/unit/llms/gemini/test_x.py::test_y", "status": "ported", "local": "app/.../test_providers_gemini.py::test_y", "reason": "", "sha": "abc123"}'
```

`status` is one of `ported`, `not_applicable`, `skipped`; `reason` is
required for the last two. A `test` without `::` records the whole file.
A second line for the same `upstream` and `test` is refused. Check the
remaining work with:

```sh
knork tests status
```

### Port (`auto`, `pr`)

1. Read the whole upstream diff and its tests.
2. Port the tests first and see the ported test fail against the derived
   library.
3. Change the derived library as the capability's `transform` says:
   `mirror` keeps the upstream's structure (with shared history, try
   `git cherry-pick` first); `adapt` keeps the behavior in our shape.
4. Run:

   ```sh
   knork verify
   ```

   Exit 0 needs `as_good: true` and `worse: []`. A failed verify reverts
   the port and turns it into a brief. A port that fails verify is never
   committed.
5. More than `max_auto_lines` changed: `auto` becomes `pr`.
6. One commit per change, with the trailer `Upstream: <ledger id>`.
7. Run `knork inventory --dir .knork/<name>` again: the commit moved
   HEAD, and the port may have moved the call sites.
8. Add the ledger line with `verdict: "ported"` and `local_commit`.

When the derived library already behaves as the upstream does after the
change, there is nothing to port: verdict `not_applicable`, with the
reason in `note`. When the derived library differs on purpose and
`DIVERGENCES.md` has an entry for that difference whose stance is `keep`,
use verdict `diverged` with the `divergence` id.

A difference with no entry yet is not yours to settle. Write the entry
(the format is in SKILL.md) with `Stance: undecided`,
`Proposed: keep (<reason>)` or `Proposed: take (<reason>)`, its pinning
test, and `Checked: none`; give the candidate a `held` line that names
the entry in `divergence`, with `recheck_after` one cadence period out.
In a run by hand, put it to the user: on "keep" write `Stance: keep` and
`Decided: <date> <who>` and replace the `held` line with `diverged`; on
"take" port the change. Under `KNORK_CI=1` it stays `undecided` and the
summary lists it. Never write `Decided:` yourself, never delete an entry
(set `Stance: retired` with `Retired: <date> <reason>`), and finish the
run with `knork divergences check --id <entries written or reread>`.

### Security

Decide applicability first and record it in the ledger line's `vex`
object, following OpenVEX (https://github.com/openvex/spec):

```json
{"status": "not_affected", "justification": "vulnerable_code_not_present"}
```

| Field | Values |
|---|---|
| `status` | `not_affected`, `affected`, `fixed`, `under_investigation` |
| `justification` (required with `not_affected`) | `component_not_present`, `vulnerable_code_not_present`, `vulnerable_code_not_in_execute_path`, `vulnerable_code_cannot_be_controlled_by_adversary`, `inline_mitigations_already_exist` |

Base the decision on the advisory text, the fixing commit when one is
linked, the path map and `inventory.json`. `affected` is ported as the
policy says and listed first in the summary. Every `security` line needs
`vex`. The ledger `id` for an advisory is the advisory id.

### Data

For each `data[]` entry with `changed: true`:

```sh
git --git-dir <git_dir> show <sha>:<path> > <local>
```

Then run that file's `validate` command from `[[upstream.data]]`. A
failed validate restores the old file and becomes a brief. On success add
the ledger line (class `data`, the entry's `id`). `knork lock bump` in
step 10 records the `sha256`.

### Brief

Write `briefs/YYYY-MM-DD_<slug>.md` from
[brief-template.md](brief-template.md), then add the ledger line with
`verdict: "briefed"` and `brief` set to the file path. Leave
`## Decision` empty; a brief counts as undecided until a person fills it.

### The ledger line

Every candidate and advisory handled in this run gets exactly one line,
including `out_of_scope`, `noted` and `internal` ones. `knork lock bump`
refuses otherwise. An `internal` change with a citation and nothing to
port is `not_applicable`; without a citation it is `out_of_scope`.

```sh
knork ledger add --json '{"id": "litellm#12345", "upstream": "litellm", "seen": "2026-12-17", "class": "bugfix", "capability": "chat.json_schema", "cites": ["app/src/app/llm.py#completion"], "maturity": {"age_days": 9, "releases": 1, "followups": 0, "reverted": false}, "verdict": "ported", "action": "auto", "local_commit": "abc123", "divergence": null, "brief": null, "vex": null, "recheck_after": null, "note": ""}'
```

Exit 1 means the line is invalid or the inventory is stale (step 1);
read stderr, correct the line or rerun the inventory, and try again.
Never edit `ledger.jsonl` by hand.

knork adds `cited_at` to a line that has cites: the application commit
the inventory was taken at. Never supply it. Anything else you want on a
line that the format has no key for (the model that classified it, a run
URL) goes in an optional `"meta": {…}` object, on ledger and `tests.jsonl`
lines alike. knork carries `meta` and never reads it; any other unknown
key is refused.

## 9. Upstream defects: record, never file

A place where the upstream looks wrong against a `spec` upstream becomes
a `fix` divergence in `DIVERGENCES.md` with its pinning test, written
`Stance: undecided` with `Proposed: keep (…)` like any new entry. The run
files nothing and drafts nothing for the upstream: no issue, no pull
request, no report text. The summary lists new `fix` entries, and a
person decides whether one is worth reporting, the way a user of the
upstream would; if they do report it, the URL goes in the entry's
`Offered:`.

## 10. Lock bump

```sh
knork lock bump --upstream <id> --to <head sha>
```

Use the `head` from step 3 (the scanned head, not a later fetch). It
refuses, with the missing ids on stderr, while any candidate or data
change at or before that commit lacks a ledger line. Add the missing
lines; do not work around the refusal. A `docs` upstream takes no `--to`
and only gets `synced_at`.

## 11. Measure and tradeoff

```sh
knork measure
knork tradeoff --write
```

The first runs the Contract's `[[measure]]` commands and appends a run to
`scorecard.json`; a measure that came back null has a line under
`errors`, which goes in the summary. The second refreshes the two
generated blocks in `SCOPE.md`; it does not touch the Contract block.
Commit the state files (`inventory.json`, `ledger.jsonl`, `tests.jsonl`,
`lock.toml`, `scorecard.json`, `SCOPE.md`, briefs, `DIVERGENCES.md`,
`divergences/`, and `tools/` when a tool was fixed) in one closing
commit, separate from the per-change port commits.

## 12. Summary

Print to stdout, and append to `$GITHUB_STEP_SUMMARY` when it is set:

1. A met `rejoin` condition, if any. First line.
2. Co-dependents that are `undecided` or `freed` (step 2), with their
   way out and `free_since`; or "co-dependents not checked".
3. `affected` security items.
4. Counts per verdict.
5. Briefs written, with paths.
6. New `fix` divergences, and every entry still `undecided` with its
   `Proposed:` line (from `knork status`, `divergences.undecided`).
7. The `reserved` digest: per reserved capability, the count and subjects
   of `noted` changes.
8. Lag against `lag_days` (from `knork status`).
9. The scorecard ratios.
10. Exit probe results.
11. The upstream's funding link, when its repo has `.github/FUNDING.yml`
    (check with `git --git-dir <git_dir> show <head>:.github/FUNDING.yml`).

The last step is `knork log add` with `action` `sync` (SKILL.md, hard
rule 13). In CI, record `duration_s` from the job and leave out what the runner does
not report.

## CI rules (`KNORK_CI=1`)

1. Never ask.
2. Never edit the Contract block.
3. Anything that would need a question becomes a brief.
4. Stop at `max_run_usd`.
5. One pull request per run. The shipped workflow opens it after the
   agent exits, so leave the commits on the checked-out branch and do not
   push.
6. Auto-merge may be enabled on that pull request only when every commit
   came from an `auto` action or a test-only port. State in the last line
   of the summary whether the run qualifies.

## Formats

### Ledger line

```json
{"id": "litellm#12345", "upstream": "litellm", "seen": "2026-12-17",
 "class": "bugfix", "capability": "chat.json_schema",
 "cites": ["app/src/app/llm.py#completion"],
 "maturity": {"age_days": 9, "releases": 1, "followups": 0, "reverted": false},
 "verdict": "ported", "action": "auto", "local_commit": "abc123",
 "divergence": null, "brief": null, "vex": null, "recheck_after": null, "note": ""}
```

As written to the file the line also has `"cited_at": "<app commit>"`
(when it has cites) and your `"meta"` object (when you gave one). An
optional `"sha"` (the upstream commit's full 40-character sha) is kept
too; a fork's lines always carry it, so `knork changes --topic` can find
the commit after the pin has passed it.

`id` is `<upstream>#<pr>` when the commit subject ends in `(#N)`, else
`<upstream>@<sha12>`, else the advisory id. `knork changes` computes it;
copy it.

| Verdict | Meaning | Needs |
|---|---|---|
| `ported` | the change is in the derived library and verified | `cites`, `local_commit` |
| `diverged` | the derived library differs on purpose | `cites`, a `divergence` id whose entry in `DIVERGENCES.md` has stance `keep` |
| `out_of_scope` | no citation, or an `internal` change | nothing |
| `noted` | mapped only to a `reserved` capability | nothing |
| `held` | failed the maturity gate, or waits on an undecided or wanted divergence | `cites`, `recheck_after` |
| `briefed` | a decision doc was written | `cites`, a `brief` file that exists under `briefs/` |
| `not_applicable` | in scope, but nothing to change (includes `not_affected` advisories) | a reason in `note` |
| `rejected` | a person decided against it in a brief's `## Decision` | a reason in `note` |

Every verdict but `held` is terminal. An id may appear again only to
replace a `held` line. `class` is one of the eight classes above;
`capability` must be declared in the contract (or be null, for
`out_of_scope` lines and advisories that touch no capability); every
`cites` entry (`path#symbol` or `path:line`) must match a call or
reference site in `inventory.json` when the library has an inventory.
Lines of class `data` need no cite. Lines already in the ledger are never
rewritten and their cites are never rechecked: `cited_at` says which
commit each one held at.

### `tests.jsonl` line

```json
{"upstream": "litellm", "test": "tests/unit/llms/gemini/test_x.py::test_y", "status": "ported", "local": "app/.../test_providers_gemini.py::test_y", "reason": "", "sha": "abc123"}
```

`status`: `ported`, `not_applicable`, `skipped`. `reason` is required for
the last two. An optional `"meta"` object is carried as on ledger lines.
Lines with `::` record single tests. They need `[tools].tests` in the
Contract, the command that lists the test ids of one upstream file
([evidence.md](evidence.md), section 4); the file then counts as triaged
only when every id that command prints for it at the pin has a line, and
`knork tests status` lists the gaps under `partial`. Without the command,
record whole files.
