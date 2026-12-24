# knork: scope doc spec

Date: 2026-12-17. Applies to knork 2026.12, Contract `schema = 1`.

This is the reference for everything under `.knork/<name>/` in a
consuming repo. The reasons behind each dimension are in
[the concept doc](concept.md).

## Files

One directory per derived library: `.knork/<name>/`. For
`kind = "fork"` the directory lives in the fork's own repository.

| File | Written by | Purpose |
|---|---|---|
| `README.md` | `knork index --write` only | The generated map of the directory. Never edited by hand |
| `.gitignore`, `.gitattributes` | `knork index --write` only | Generated: git ignores `.cache/` here, and merges the three append-only logs by keeping both sides' lines |
| `SCOPE.md` | the interview; afterwards only `amend` | The contract: prose sections plus one fenced `toml` block |
| `tools/` | the agent, during scope and whenever a tool fails | The scripts behind the commands the Contract records under `[tools]` and `[[measure]]`. Tracked in git; replaceable: knork checks what they print, never their code |
| `.cache/` | the tools | Scratch space, exported to every recorded command as `KNORK_CACHE`. Ignored by git; safe to delete |
| `inventory.json` | `knork inventory` | What `[tools].inventory` found the application uses of each upstream: symbols, call sites, named arguments, and upstream files executed under the app's tests |
| `scorecard.json` | `knork measure` | One entry per run of the `[[measure]]` commands: the upstream (the first is the baseline, taken before any code) and the derived library |
| `lock.toml` | `knork lock bump`, sync | Per upstream: `pin` sha, `pin_tag`, `pin_date`, `synced_at`, and for a fork `base`; per data file: `sha256`, `commit` |
| `ledger.jsonl` | `knork ledger add` only | One line per triaged upstream change or advisory. Append-only; makes sync idempotent |
| `tests.jsonl` | `knork tests add` only | One line per upstream test in scope: ported, not applicable, or skipped, with a reason |
| `log.jsonl` | `knork log add` only | One line per significant knork action: what was done, the time, tokens and cost it took, and a snapshot of the latest scorecard run |
| `DIVERGENCES.md` | agent (sync, adopt), the owner; `knork divergences check` writes only `Checked` | The register of differences from the upstream, in both directions: `D<n>`, kind (`fix`, `add`, `design`, `omit`), a stance, why, the pinning test, the commit it was last checked at |
| `divergences/<id>-<slug>.md` | agent, the owner | Detail for the entries that need it |
| `briefs/YYYY-MM-DD_<slug>.md` | agent | Decision docs |

`inventory.json` exists only for `kind = "replace"`. A fork has no
inventory and no baseline in `scorecard.json`.

knork is language-neutral: the CLI holds no analyzer for any language.
What the application uses, how coupled it is to the upstream and what the
upstream costs are found by commands the agent writes with the toolchain
of the language being knorked. The Contract records those commands; knork
runs them, checks what they print against the formats below, and stores
the result. See "Evidence tools".

## README.md

The map of the directory. `knork index` prints it (plain text, not JSON);
`knork index --write` also writes `<dir>/README.md`. It is a function of
the Contract alone, so it is never edited by hand: after any Contract
change, run `knork index --write`. Live values (pin age, lag, stale
entries) are not in it; `knork status` gives those.

Its parts, after a generated-file comment, the title `# <name>`, the
definition of a knork and one line naming the kind, the stage and each
upstream (`` `<id>` (<roles>) <url> ``):

| Part | Contents |
|---|---|
| `## The loop` | A table of six questions, each with its answer and the file that owns it: what stays true (the standard), what shows a departure (`knork changes`, `knork advisories`, and for a fork `knork drift`), what proves a change (`knork verify` and the Contract's `check`), what may happen without a person (the resolved policy, one `<class> <action>` per change class, with ` after <n> days` and ` in <n> releases` where those are above 0), what the next run reads, and when this ends (each `[[exit]]` as `<kind>: <when>`) |
| `## Files` | One row per file in the directory: who writes it, what it holds, and where its freshness is recorded |
| `## Routes` | Where to go for each task: `DIVERGENCES.md` to see the differences, the skill's `adopt`, `sync` and `amend` modes, and two docs an agent can fetch: this spec (`https://raw.githubusercontent.com/mahmoud/knork/master/docs/spec.md`, the format of every file) and `docs/concept.md` (what a knork is and why). A closing line names `knork setup` and links https://github.com/mahmoud/knork |

The standard reads, for a fork, "The fork's own check passes, every
upstream test it changed or dropped has a recorded reason, and every
upstream change since the pin has a recorded stance."; for the other
kinds, "At least as good as the upstream on everything in scope, and
better on: <the motive reasons>." A `|` in any substituted value is
written `\|`.

`knork validate` compares the file with what `knork index` would print
and reports

```text
README.md: missing or out of date; run `knork index --write --dir <dir>`
```

when the file is absent or differs by a byte. The check runs only once
the Contract block itself has no problems, so a broken Contract reports
only its own.

## .gitignore and .gitattributes

`knork index --write` writes two more files beside the README. Their
text is fixed:

```text
# Generated by `knork index --write`. Do not edit.
/.cache/
```

```text
# Generated by `knork index --write`. Do not edit.
ledger.jsonl merge=union
tests.jsonl merge=union
log.jsonl merge=union
```

`.gitignore` keeps the tools' scratch directory out of git; it is the
only ignored path, and `tools/` is tracked. `.gitattributes` names git's
built-in `union` merge driver for the three append-only logs
(https://git-scm.com/docs/gitattributes#_built_in_merge_drivers): when a
CI sync and a hand run each append lines, a merge keeps both sides'
lines instead of conflicting.

`knork validate` treats them as it does the README, with the same
message under the file's own name:

```text
.gitignore: missing or out of date; run `knork index --write --dir <dir>`
.gitattributes: missing or out of date; run `knork index --write --dir <dir>`
```

## SCOPE.md

### Headings

These headings, in this order, exactly:

1. `# <name> scope`
2. `## Summary`
3. `## Tradeoff`
4. `## Inventory`
5. `## Surface and exclusions`
6. `## References`
7. `## Verification and divergences`
8. `## Adoption policy`
9. `## Risk record`
10. `## Publication`
11. `## Amendments`
12. `## Contract`

Prose gives reasons. Values live only in the Contract block.

The scope doc opens with the tradeoff: knorking is more work than
depending, and it is worth it when it buys something concrete.

### Generated blocks

`## Tradeoff` and `## Inventory` each hold one generated block, rewritten
by `knork tradeoff --write`:

```markdown
## Tradeoff

<!-- knork:tradeoff -->
(generated)
<!-- /knork:tradeoff -->

## Inventory

<!-- knork:inventory -->
(generated)
<!-- /knork:inventory -->
```

Text outside the markers is left alone.

### Who may edit what

- The interview writes `SCOPE.md` once.
- Afterwards only `amend` edits the Contract block. Each amendment appends
  a dated line to `## Amendments`: what changed, why, who asked.
- Promoting a capability from `reserved` to `used`, or adding one, is
  always an amendment.
- A coupling `stop` that the user overrides is recorded, with its reason,
  under `## Risk record`. A way out for a co-dependent is recorded in the
  Contract (`[[co_dependent]]`).
- CI never edits the Contract block.

## Contract

`## Contract` holds exactly one fenced block with info string `toml`.
Every key is required unless marked optional. Enums are closed.

### Sample

```toml
schema = 1
name = "yllm"
kind = "replace"          # replace | synthetic | fork
stage = "baseline"          # baseline | oracle | shadow | cutover | detached
distribution = "internal"   # internal | shipped | published
code = ["app/src/app/providers/**"]      # globs: the derived library's files (may match nothing before shadow)
tests = ["app/src/app/test_providers*.py"]
check = "poetry -C app run pytest"   # must exit 0 after every port

[tools]                     # optional table: the commands that produce evidence, typed as from the repo root
inventory = "python3 .knork/yllm/tools/inventory.py --upstream litellm=litellm --root app/src"   # required for kind = "replace"
# coupling = "<command that prints the coupling facts>"       # optional; not for kind = "fork"
# tests = "<command that lists one upstream test file's tests>"   # optional; needed for file::name lines in tests.jsonl

# [[co_dependent]]          # optional, one per other installed package that requires the upstream
# name = "dspy"
# way_out = "upgrade"       # upgrade | knork | drop | accept
# decided = "2026-12-22 @mahmoud"

[motive]
reasons = ["size", "speed", "security", "control"]   # D1 enum; at least one
note = "Buys back about 150 MB per worker and removes a package that shipped a credential stealer."

[[measure]]                 # optional, one per measure; lower is better
name = "import_rss_mb"
unit = "memory after import, MB"   # optional
motives = ["size"]          # optional; the reasons this measure is judged under
upstream = "python3 .knork/yllm/tools/measure.py import_rss_mb litellm --python \"docker compose exec -T api python\""
derived = "python3 .knork/yllm/tools/measure.py import_rss_mb app.providers --python \"docker compose exec -T api python\""

[[target]]                  # optional; a relative goal against the upstream baseline in scorecard.json
metric = "import_rss_mb"    # the name of a declared [[measure]]
max_ratio = 0.35            # derived / upstream

[[exit]]                    # at least one "rejoin" and one "detach"
kind = "rejoin"             # rejoin | detach
when = "a core distribution imports in under 0.3 s and 80 MB"
probe = ""                  # optional shell command; exit 0 means met

[[capability]]              # D6; at least one with tier = "used"
name = "chat.json_schema"
tier = "used"               # used | reserved
why = ""                    # required when tier = "reserved": the expected use

[[exclude]]                 # D7; may be absent
area = "proxy"
upstream = "litellm"
paths = ["litellm/proxy/**"]
why = "we run no gateway"

[[upstream]]                # D9; at least one
id = "litellm"
roles = ["anchor", "oracle", "data"]   # anchor | inspiration | spec | data | oracle
kind = "git"                # git | docs
url = "https://github.com/BerriAI/litellm"
package = "PyPI:litellm"    # optional; OSV ecosystem:name, for advisories
license = "MIT"             # SPDX id as read from the upstream's license file
precedence = 2              # lower wins a conflict; spec upstreams take 1
release_tags = "v*"         # optional; default "v*"

[[upstream.map]]            # D10; one per capability this upstream informs
capability = "chat.json_schema"
code = ["litellm/llms/gemini/**"]       # upstream code globs
tests = ["tests/unit/llms/gemini/**"]   # upstream test globs; may be empty
local = []                  # the derived library's files for it; filled from the shadow stage on
transform = "adapt"         # mirror | adapt | reimagine

[[upstream.data]]           # D8; required when roles has "data"
upstream = "model_prices_and_context_window.json"
local = "app/src/app/model_prices.json"
validate = "python3 -m json.tool app/src/app/model_prices.json"

[verify]                    # D11
level = "wire"              # wire | api | behavior
oracle = ["ported-tests", "differential"]   # ported-tests | differential | cassettes ; at least one
oracle_isolated = true      # the upstream runs only in a job that holds no secrets

[policy]                    # D13, D14
preset = "balanced"         # conservative | balanced | eager | watch
# optional overrides: [policy.<class>] action = "...", soak_days = N, min_releases = N

[policy.limits]             # D15
max_auto_lines = 80         # a larger port is downgraded from auto to pr
max_run_usd = 5
lag_days = { security = 2, bugfix = 30 }

[cadence]
schedule = "weekly"         # daily | weekly | monthly | manual
review = ["@handle"]

[meta]                      # optional; carried, never read
model = "the model that ran the interview"
reviewer = "@handle"
```

In the sample's comments, `D<n>` refers to the dimension table in the
concept doc.

Globs, everywhere in the Contract: `*` stays inside one path segment,
`**` crosses segments, and a pattern that names a directory covers
everything under it (`litellm/router*` matches `litellm/router.py` and
`litellm/router_utils/x.py`). An `[[exclude]]` path wins over a map.

### Key reference

"Req" is `yes` (required), `no` (optional) or a condition. "Default" is a
schema default; where the column says "none", the key has no default and
the interview's proposal is noted under "Meaning".

#### Top level

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `schema` | integer | yes | `1` | none | Contract format version |
| `name` | string | yes | any | none | The derived library's name; the title of `SCOPE.md` must name it. By convention the directory is `.knork/<name>/` |
| `kind` | string | yes | `replace`, `synthetic`, `fork` | none | `replace`: an existing dependency being cut down; has an inventory. `synthetic`: built from references; no inventory. `fork`: a fork of the anchor upstream that keeps changing; carries the upstream's whole tree; no inventory, no baseline. See "The fork kind" below |
| `stage` | string | yes | `baseline`, `oracle`, `shadow`, `cutover`, `detached` | none | Where the move stands. See "Stages" in the concept doc. A fork is always `detached` |
| `distribution` | string | yes | `internal`, `shipped`, `published` | none | Whether the code leaves your servers. The interview proposes `internal` |
| `code` | list of strings | yes | globs | none | The derived library's files. May match nothing before `shadow`. For a fork: its files in the fork's repository, which keep the upstream's layout |
| `tests` | list of strings | yes | globs | none | The derived library's test files |
| `check` | string | yes | a shell command | none | Must exit 0 after every port |

Three keys of earlier drafts are gone, each an `unknown key` now:
`[env]` (with `python`), top-level `module`, and `[[upstream]].module`.
What they named is now inside the commands under `[tools]` and
`[[measure]]`.

#### `[tools]` (optional table)

The commands that produce evidence. Each is a shell command, typed as
from the repository root; the scripts they run live in
`.knork/<name>/tools/`. See "Evidence tools" for what each must print.

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `inventory` | string | for `kind = "replace"`; not allowed otherwise | a shell command | none | Prints what the application uses of each upstream. `knork inventory` runs it |
| `coupling` | string | no; not allowed for a fork | a shell command | none | Prints the coupling facts. `knork coupling` runs it when given neither `--cmd` nor `--facts`. A public library's Contract does not record the path of a private application |
| `tests` | string | no | a shell command | none | Lists the test ids in one upstream test file. Needed to record single tests (`file::name`) in `tests.jsonl` |

`knork validate` reports

```text
Contract: [tools]: kind = "replace" needs 'inventory': the command that prints what the application uses of the upstream
Contract: [tools]: 'inventory' is for kind = "replace"
Contract: [tools]: 'coupling' is for kind = "replace" or "synthetic"
Contract: [tools]: unknown key '<key>'
```

#### `[[co_dependent]]` (optional table; not for a fork)

What the owner decided about another package the application installs
that requires the upstream. While it has no entry, `knork coupling` says
`stop`.

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `name` | string | yes | any, unique | none | The package, named as the coupling facts name it |
| `way_out` | string | yes | `upgrade`, `knork`, `drop`, `accept` | none | `upgrade`: move to a release that no longer requires the upstream. `knork`: derive it too. `drop`: stop using it. `accept`: the upstream stays installed in this application |
| `decided` | string | yes | `YYYY-MM-DD <who>` | none | When, and by whom |
| `note` | string | no | any | none | Why, or what to watch |

An entry for a package that no longer requires the upstream does nothing
and may stay. `knork validate` reports

```text
Contract: [[co_dependent]] <name>: declared twice
Contract: [[co_dependent]] <name>: 'decided' must be "YYYY-MM-DD <who>"
Contract: [[co_dependent]]: is for kind = "replace" or "synthetic": a fork replaces no installed package
```

#### `[[measure]]` (optional table)

One measure: a name and one or two commands whose last stdout line is a
number. Lower is better; a quantity where higher is better is inverted
by its command.

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `name` | string | yes | `^[a-z][a-z0-9_]*$`, unique | none | The measure's key in `scorecard.json` and in `[[target]].metric` |
| `unit` | string | no | any | none | What the number is, shown on the tradeoff sheet |
| `motives` | list of strings | no | the `[motive].reasons` enum | `[]` | `knork verify` counts the measure as better or worse only when one of these is among the Contract's reasons |
| `upstream` | string | one of the two | a shell command | none | Measures the upstream. Not allowed for a fork |
| `derived` | string | one of the two | a shell command | none | Measures the derived library |

`knork validate` reports

```text
Contract: [[measure]] <name>: declared twice
Contract: [[measure]] <name>: needs 'upstream' or 'derived'
Contract: [[measure]] <name>: a fork has no upstream measurement; remove 'upstream'
```

#### `[motive]`

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `reasons` | list of strings | yes, at least one | `size`, `speed`, `security`, `control`, `license`, `language`, `api-fit`, `abandoned` | none | Why the derived library exists |
| `note` | string | yes | any | none | One sentence in the user's words |

#### `[[target]]` (optional table)

A relative goal against the upstream baseline in `scorecard.json`.
`knork measure --check` fails only on these.

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `metric` | string | yes | the `name` of a declared `[[measure]]` | none | The measure the goal applies to. Otherwise: `[[target]] #<n>: metric "<m>" is not a declared [[measure]]` |
| `max_ratio` | number | yes | any | none | Largest acceptable derived over upstream |

#### `[[exit]]` (at least one `rejoin` and one `detach`)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `kind` | string | yes | `rejoin`, `detach` | none | `rejoin`: what the upstream would have to ship for you to return. `detach`: what would make you stop following it |
| `when` | string | yes | any | none | The condition, in words |
| `probe` | string | no | a shell command | none | Exit 0 means the condition is met. Without a probe, `knork status` reports `met: null` |

#### `[[capability]]` (at least one with `tier = "used"`)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `name` | string | yes | any | none | The capability's name, for example `chat.json_schema` |
| `tier` | string | yes | `used`, `reserved` | none | `used`: inventoried; held to verification. `reserved`: near-future use; tracked, not built |
| `why` | string | when `tier = "reserved"` | any | none | The expected use |

#### `[[exclude]]` (may be absent)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `area` | string | yes | any | none | Name of the upstream area that will never be added |
| `upstream` | string | yes | an `[[upstream]].id` | none | Which upstream the area belongs to |
| `paths` | list of strings | yes | globs | none | Upstream paths of the area |
| `why` | string | yes | any | none | The reason |

#### `[[upstream]]` (at least one)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `id` | string | yes | any | none | Short id used in the lock, the ledger and `tests.jsonl` |
| `roles` | list of strings | yes | `anchor`, `inspiration`, `spec`, `data`, `oracle` | none | What the upstream is used for |
| `kind` | string | yes | `git`, `docs` | none | A git repository, or documents |
| `url` | string | yes | a URL | none | Where it lives |
| `package` | string | no | OSV `ecosystem:name` | none | For advisories |
| `license` | string | yes | an SPDX id | none | As read from the upstream's license file. Recorded, never a gate |
| `precedence` | integer | yes | any | none | Lower wins a conflict. `spec` upstreams take 1 |
| `release_tags` | string | no | a tag glob | `"v*"` | Which tags count as releases |

#### `[[upstream.map]]` (one per capability this upstream informs)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `capability` | string | yes | a declared `[[capability]].name` | none | The capability the paths belong to |
| `code` | list of strings | yes | globs | none | Upstream code paths |
| `tests` | list of strings | yes | globs; may be empty | none | Upstream test paths |
| `local` | list of strings | yes | paths; may be empty | none | The derived library's files for the capability. Filled from the `shadow` stage on |
| `transform` | string | yes | `mirror`, `adapt`, `reimagine` | none | `mirror`: 1:1 structural port (another language, or a fork with shared history). `adapt`: same behavior, our shape. `reimagine`: same goal, own design. The interview proposes `adapt` |

#### `[[upstream.data]]` (required when `roles` has `data`)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `upstream` | string | yes | a path in the upstream | none | The data file, synced verbatim |
| `local` | string | yes | a path in the consuming repo | none | Where the copy lives |
| `validate` | string | yes | a shell command | none | Run after each copy |

#### `[verify]`

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `level` | string | yes | `wire`, `api`, `behavior` | none | The level at which the derived library is compared with the upstream. The interview proposes `wire` for network clients, else `behavior` |
| `oracle` | list of strings | yes, at least one | `ported-tests`, `differential`, `cassettes` | none | How "as good" is checked. The interview proposes `ported-tests` and `differential`, and adds `cassettes` when recorded HTTP fixtures exist |
| `oracle_isolated` | boolean | yes | `true`, `false` | none | True when the upstream runs only in a job that holds no secrets |

#### `[policy]`

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `preset` | string | yes | `conservative`, `balanced`, `eager`, `watch` | none | A row set from the preset table below. The interview proposes `balanced`, and `watch` for a fork |

#### `[policy.<class>]` (optional override, one per change class)

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `action` | string | no | `auto`, `pr`, `brief`, `digest`, `ignore` | from the preset | What sync does with the class |
| `soak_days` | integer | no | any | from the preset | Days since release before acting |
| `min_releases` | integer | no | any | from the preset | Releases the change must have shipped in |

#### `[policy.limits]`

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `max_auto_lines` | integer | yes | any | none | A larger port is downgraded from `auto` to `pr` |
| `max_run_usd` | number | yes | any | none | Spend cap per run. A CI run stops at it |
| `lag_days` | inline table | yes | class name to days | none | Acceptable lag per change class; any class may be listed. `knork status` reports, per listed class, the days since the last sync or since the oldest `held` change of that class was seen, whichever is longer |

#### `[cadence]`

| Key | Type | Req | Allowed values | Default | Meaning |
|---|---|---|---|---|---|
| `schedule` | string | yes | `daily`, `weekly`, `monthly`, `manual` | none | How often sync runs. The interview proposes `weekly` |
| `review` | list of strings | yes | handles | none | Reviewers |

#### `[meta]` (optional table)

The escape valve. Any keys and values. knork carries the table and never
reads it; `knork validate` checks only that it is a table. Use it for
what the schema has no key for: the model that ran the interview, who
reviewed the scope doc. Ledger and `tests.jsonl` lines have the same
valve, an optional `meta` object. Every other unknown key, anywhere in
the Contract or on a line, is refused, and the twelve headings stay
exact.

### The fork kind

`kind = "fork"` is for a repository that started as the upstream's
tree at one commit, keeps receiving its owner's changes, and takes
selected upstream changes without merging. Two Contract rules apply, each
reported by `knork validate` with the message shown:

| Rule | Problem |
|---|---|
| `stage` is `detached` | `Contract: top level: a fork is born at the last stage; set stage = "detached"` |
| One upstream has `kind = "git"` and `"anchor"` in its `roles`: the repository it was forked from. When several qualify, the first is the anchor | `Contract: [[upstream]]: a fork needs one git upstream with the role "anchor": the repository it was forked from` |

What differs for a fork, each specified in its own section:

- `lock.toml` carries a `base` beside the pin ("lock.toml").
- `knork drift` reports what the fork has changed; nobody registers it
  by hand ("Forks").
- `knork changes` adds evidence to each candidate of the anchor
  upstream, and `--topic` lists the commits filed under one
  `DIVERGENCES.md` entry ("Forks").
- `knork tests status` reads the upstream's tests at the base ("Forks").
- A `[[measure]]` has no `upstream` command, so `ratios` is null
  ("scorecard.json").
- There is no inventory and no `[tools].inventory`, so ledger cites are
  checked for form only.

## Change classes

Closed. Categories are those of Keep a Changelog,
https://keepachangelog.com/en/1.1.0/.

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

## Presets

Each cell is `action/soak_days[/min_releases]`. The values are starting
values.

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

`watch` is the subscription for a fork: nothing is ported unasked, every
change with behavior is filed under a topic, and security still stops
for review.

Precedents: Renovate Merge Confidence,
https://docs.renovatebot.com/merge-confidence/, and Baseline,
https://web.dev/baseline, for maturity; Renovate automerge,
https://docs.renovatebot.com/key-concepts/automerge/, for actions.

### Actions

| Action | Meaning |
|---|---|
| `auto` | Ports, verifies and commits without a question |
| `pr` | Ports and verifies, then stops for review. By hand: asks before committing. In CI: a commit in the run's pull request |
| `brief` | Writes a decision doc and changes no code |
| `digest` | Files the change under a topic (an entry in `DIVERGENCES.md`). No code change, no brief |
| `ignore` | Nothing is ported and no brief is written. The ledger line that marks the candidate as triaged is the only trace |

### Fixed rules above the presets

1. A change in a `reimagine` capability is never ported automatically. It
   becomes `brief`.
2. A change mapped only to a `reserved` capability is never ported. Its
   verdict is `noted`.
3. Upstream tests in scope are always ported, under every preset, even
   when the code change beside them is held or briefed. A test adds
   verification and cannot change behavior.

An `internal` change that moves or renames mapped upstream files produces
a brief proposing the path-map amendment.

### Maturity gate

A candidate's `maturity` is compared with the class's `soak_days` and
`min_releases`. `reverted`, or `followups > 0` inside the soak window,
fails it. A failed gate gives verdict `held` with `recheck_after`; later
runs re-evaluate held lines whose date has passed.

| Field | How it is computed |
|---|---|
| `releases` | tags matching `release_tags` that contain the commit, skipping names containing `nightly`, `rc`, `dev`, `alpha`, `beta` |
| `age_days` | days since the first such tag (0 when none) |
| `followups` | later commits in range touching a shared file whose subject matches `\b(fix\|revert\|regress\|hotfix)` |
| `reverted` | true when a later commit says `This reverts commit <sha>` |

## ledger.jsonl

One JSON object per line, one line per triaged upstream change or
advisory. Written only by `knork ledger add --json '{…}'`. Append-only.
It is what makes sync idempotent.

```json
{"id": "litellm#12345", "upstream": "litellm", "seen": "2026-12-17",
 "class": "bugfix", "capability": "chat.json_schema",
 "cites": ["app/src/app/llm.py#completion"],
 "maturity": {"age_days": 9, "releases": 1, "followups": 0, "reverted": false},
 "verdict": "ported", "action": "auto", "local_commit": "abc123",
 "divergence": null, "brief": null, "vex": null, "recheck_after": null, "note": "",
 "sha": "<upstream commit, 40 hex>", "cited_at": "<application commit>", "meta": {"model": "..."}}
```

(Wrapped here for reading; in the file it is one line.) `sha`, `cited_at`
and `meta` are optional; every other key is required. In a written line
`sha` comes after the required keys, then `cited_at`, then `meta`.

| Field | Meaning |
|---|---|
| `id` | `<upstream>#<pr>` when the commit subject ends in `(#N)`, else `<upstream>@<sha12>`, else the advisory id |
| `upstream` | The `[[upstream]].id` |
| `seen` | Date the change was triaged |
| `class` | A change class from the table above |
| `capability` | A capability declared in the contract |
| `cites` | Call or reference sites from `inventory.json`, each `path#symbol` or `path:line`. See "Cites" below |
| `maturity` | The four maturity fields at triage time |
| `verdict` | See below |
| `action` | The policy action applied: `auto`, `pr`, `brief`, `digest`, `ignore`, or null |
| `local_commit` | The commit in the consuming repo that ported it, or null |
| `divergence` | A `D<n>` id in `DIVERGENCES.md`, or null. For a fork this is the topic the change belongs to |
| `brief` | A file under `briefs/`, or null |
| `vex` | For `security` lines: the applicability record, below. Otherwise null |
| `recheck_after` | For `held` lines: the date after which a run re-evaluates it. Otherwise null |
| `note` | Free text |
| `sha` | Optional. The upstream commit's full sha: 40 lowercase hex characters. The id of a line may be a PR number, and `knork changes` lists only commits after the pin; with `sha`, `knork changes --topic` still finds the commit once the pin has passed it. Lines written for a fork always carry it |
| `cited_at` | Optional. The application commit the cites were judged at. Filled by `knork ledger add` from `inventory.json` when the line has cites; the caller never supplies it. Null when the application is not in a git repo |
| `meta` | Optional. An object knork carries and never reads |

`verdict` is one of `ported`, `diverged`, `out_of_scope`, `noted`,
`held`, `briefed`, `not_applicable`, `rejected`. Every verdict but `held`
is terminal.

What `knork ledger add` enforces:

- Every key in the sample but `sha`, `cited_at` and `meta` is present,
  and no other. A line that arrives with `cited_at` is refused. `meta`,
  when present, is an object. `sha`, when present, is 40 lowercase hex
  characters.
- A line with cites is judged only against a fresh inventory (see
  "Cites" below).
- `class`, `verdict` and `action` (unless null) are in their closed
  enums.
- `capability` is declared in the contract, or null.
- `ported`, `diverged`, `briefed` and `held` need a capability and at
  least one `cites` entry (when the library has an inventory). Lines of
  class `data` are exempt: a data file has no call site.
- Every cite on any line matches a call or reference site in
  `inventory.json` (when the library has an inventory).
- `noted` is only for a `reserved` capability.
- `ported` needs `local_commit`.
- `held` needs `recheck_after`.
- A `divergence` on any line names an entry present in `DIVERGENCES.md`,
  and not a retired one.
- `diverged` needs a `divergence` whose stance is `keep`. A change on an
  `undecided` or `take` entry is recorded `held` until the owner
  decides.
- `briefed` needs a `brief` file that exists under `briefs/`.
- A `security` line needs `vex`; `not_affected` needs a `justification`.
- An id may appear again only to replace a `held` line.

It exits 1 on an invalid line. The messages for the `sha` rule and the
two stance rules (`<stance>` reads `unset` when the entry has none):

```text
'sha' must be the upstream commit's full sha (40 hex characters)
divergence "<id>" is retired
a diverged line needs a divergence whose stance is keep; <id> is <stance>: use verdict held until it is decided
```

The two stance rules are judged once, when the line is added.
`knork validate` rechecks only that the entry exists, so an entry
retired later does not invalidate the lines already filed under it.

### Cites

A cite names a place where the application uses the upstream. Two forms:

| Form | Example | Matches |
|---|---|---|
| `path#symbol` | `app/src/app/llm.py#completion` | any call or reference to that upstream symbol in that file. Survives the line moving. Preferred |
| `path:line` | `app/src/app/llm.py:549` | a call or reference on exactly that line. For pointing at one call among several |

The symbol is a key of `symbols` in `inventory.json`. The path is the
inventory's, from the repository root; a cite that carries a longer or a
shorter prefix of the same path still matches.

For `kind = "replace"` a line with cites needs an inventory to be judged
against. Without `inventory.json`, `knork ledger add` exits 1 with

```text
no inventory.json; run `knork inventory --dir <dir>`
```

A cite is judged once, when its line is added, and only against an
inventory that describes the application's HEAD. `knork ledger add` exits
1 with

```text
inventory is stale; run `knork inventory --dir <dir>`
```

followed by the reason, instead of judging the cite, when:

- the `commit` in `inventory.json` differs from the application repo's
  current HEAD; or
- a file the inventory lists has uncommitted changes, now or when the
  inventory was taken (`dirty`). A cite is recorded against a commit, so
  the change has to be committed before the inventory is rerun.

An inventory with no `commit` (the application is not in a git repo)
cannot go stale and is used as it is.

The line is then stamped with that commit as `cited_at`. Lines already in
the ledger are never rewritten, and `knork validate` checks only the form
of their cites, not whether they still match: `cited_at` says where each
one held.

### The `vex` record

Applicability of an advisory, after OpenVEX,
https://github.com/openvex/spec.

| Field | Values |
|---|---|
| `status` | `not_affected`, `affected`, `fixed`, `under_investigation` |
| `justification` | required with `not_affected`: `component_not_present`, `vulnerable_code_not_present`, `vulnerable_code_not_in_execute_path`, `vulnerable_code_cannot_be_controlled_by_adversary`, `inline_mitigations_already_exist` |

## tests.jsonl

One JSON object per line, one line per upstream test in scope, plus any
corrections. Written only by `knork tests add`: one line with
`--json '{…}'`, or a JSONL file of lines with `--file PATH` (`-` reads
stdin; blank lines are skipped).

```json
{"upstream": "litellm", "test": "tests/unit/llms/gemini/test_x.py::test_y", "status": "ported", "local": "app/.../test_providers_gemini.py::test_y", "reason": "", "sha": "abc123"}
```

| Field | Meaning |
|---|---|
| `upstream` | The `[[upstream]].id` |
| `test` | The upstream test. Without `::` the line records the whole file; with `::` it records a single test |
| `status` | `ported`, `not_applicable`, `skipped` |
| `local` | The ported test in the consuming repo |
| `reason` | Required for `not_applicable` and `skipped` |
| `sha` | The upstream commit the test was read at: the pin, or the candidate that added or changed it |
| `meta` | Optional. An object knork carries and never reads |
| `revises` | Optional; only `true`. This line corrects the earlier line for the same `upstream` and `test`; the last line wins |

A second line for the same `upstream` and `test` is refused unless it
carries `"revises": true`:

```text
<upstream>: <test> already has a line; add a line with "revises": true to correct it
```

A `revises` line with no earlier line for its test is refused with
`<upstream>: <test> has no line to revise`. `--file` validates every
line together, against the file and against the lines before it in the
batch, and writes all of them or none; each problem is prefixed with
`line <n>: ` (the n-th line of the batch) when there is more than one
line, and success prints `{"added": <n>}`. `--json` prints the line as
written. A line for a single test needs the Contract's `[tools].tests`;
without it
`knork tests add` and `knork validate` report

```text
a single test (file::name) needs [tools].tests, the command that lists a file's tests; record the whole file
```

A file with per-test lines counts as triaged only when every test id
that command prints for it at the pin has a line (see "The test lister"
under "Evidence tools"). For a fork the files are read at the base
instead of the pin, and a test file the fork still holds unchanged needs
no line (see "Forks").

## log.jsonl

One JSON object per line, one line per significant knork action: a
scope, an amendment, a sync, an adoption, a port, a stage move, an
application's cutover, a release. Each line records what was done, the time, tokens and cost it
took as the harness reported them (entered by hand; never estimated),
and a snapshot of a scorecard run, so measures such as import time can
be compared across versions. Written only by `knork log add --json
'{…}'`.

The input:

| Key | Required | Rule |
|---|---|---|
| `action` | yes | `scope`, `amend`, `sync`, `adopt`, `port`, `stage`, `cutover`, `release`, `other` |
| `summary` | yes | a non-empty string: one sentence |
| `at` | no | `YYYY-MM-DDTHH:MM:SSZ`, the UTC time the action finished. Default: now |
| `stage` | no | one of the Contract's stages: the stage the line describes. Default: the Contract's |
| `commit` | no | 7 to 40 hex characters. Default: HEAD of the repository knork runs in, 12 characters, or `null` outside git |
| `scorecard_run` | no | an integer index into `scorecard.json` runs (not a boolean). Default: the last run |
| `version` | no | string: the derived library's version |
| `duration_s` | no | a number, 0 or more |
| `tokens` | no | a non-empty object of string to integer, 0 or more. Convention: `input`, `output`, `cache_read`, `cache_write`; any keys are accepted |
| `cost_usd` | no | a number, 0 or more |
| `model` | no | string |
| `session` | no | string: the harness's session id |
| `meta` | no | an object knork carries and never reads |

Any other key is refused with `unknown keys: …`, and a `scorecard_run`
past the last run with `scorecard_run <n>: scorecard.json has <m> runs`.
Refusals print `log line refused: <problem>` on stderr, exit 1 and
write nothing; success prints the line as written.

The stored line, keys in this order (`?` marks a key written only when
given):

```json
{"at": "2026-12-19T09:19:38Z", "action": "port", "summary": "Built the derived library to stage shadow", "stage": "shadow", "commit": "8955184ac36c", "version": "2026.12.0", "duration_s": 6000, "tokens": {"input": 1000, "output": 2000}, "cost_usd": 12.5, "model": "<model>", "session": "<id>", "metrics": {"run": 2, "date": "2026-12-19", "commit": "8955184ac36c", "upstream": {"import_ms": 1600}, "derived": {"import_ms": 0.8}, "ratios": {"import_ms": 0.001}}, "meta": {}}
```

```text
at, action, summary, stage, commit, version?, duration_s?, tokens?, cost_usd?, model?, session?, metrics, meta?
```

`stage` is the one given, else the Contract's at the time. `metrics` snapshots one
scorecard run, `scorecard_run` or the last: `{"run", "date", "commit",
"upstream", "derived", "ratios"}`, copied from the run (`run` is its
index; `scorecard_run` itself is not stored). With no runs, `metrics` is
`null`.

`knork log list` prints

```text
{"entries": [<line>, ...],
 "totals": {"entries": 2, "duration_s": 11344, "cost_usd": 187.0, "tokens": {"input": 1000, "output": 2000}},
 "series": {"import_ms": [{"at": "…", "commit": "…", "version": null, "run": 0, "derived": null, "ratio": null},
                          {"at": "…", "commit": "…", "version": "2026.12.0", "run": 2, "derived": 0.8, "ratio": 0.001}]}}
```

`totals` sums each figure over the lines that carry it (`duration_s` and
`cost_usd` are 0, and `tokens` `{}`, when none does); `cost_usd` is
rounded to two places. `series` maps each measure name (the union of the
`derived` and `ratios` keys over all snapshots, sorted) to one point per
log line whose `metrics` is not `null`, skipping a line whose run was
already shown. `derived` and `ratio` are that run's values, `null` where
the run had none.

`knork status` carries the log under `log`: `null` with no lines, else
`{"last": {"at", "action", "summary"}, "totals": <as above>}`.

## lock.toml

Written only by `knork lock bump`.

```toml
[upstream.litellm]
pin = "<sha>"
pin_tag = "v1.113.3"
pin_date = "2026-12-01"
synced_at = "2026-12-17"

[[data]]
upstream = "litellm"
path = "model_prices_and_context_window.json"
local = "app/src/app/model_prices.json"
sha256 = ""
commit = ""
```

`knork lock bump --upstream ID [--to REF]` sets `pin`, `pin_tag`,
`pin_date` and `synced_at` for the upstream, creating the file and the
entry when missing. It refreshes each of the upstream's data files'
`sha256`, and `commit` when the local file equals the upstream file at
`REF`. From the `shadow` stage on it refuses (exit 1, the missing ids on
stderr) while a candidate or a data change between the old pin and `REF`
has no ledger line. At `baseline` and `oracle` nothing is ported and the
upstream still serves the application, so the pin follows the installed
version without that check. `--to` is required for `git` upstreams; a
`docs` upstream only gets `synced_at`.

### `base` (forks only)

A fork's upstream entry has one more key, written after `synced_at`:

```toml
[upstream.bq]
pin = "<sha>"
pin_tag = "2.0.0rc2"
pin_date = "2026-11-20"
synced_at = "2026-12-17"
base = "<sha>"
```

| Key | Meaning | Moved by |
|---|---|---|
| `base` | The upstream commit the fork's tree started from (the fork point). `knork drift`, the evidence on `knork changes` and `knork tests status` compare against it | `--base` only |
| `pin` | The upstream commit up to which every change has a ledger line | every `knork lock bump` |

The first `knork lock bump` of a fork's git upstream sets `base` to the
new pin, so the first bump goes to the fork point. Later bumps move the
pin and leave the base. `knork lock bump --upstream ID --to REF --base
REF2` sets the base to `REF2`, for example after the fork has taken
everything up to a later upstream commit. For any other kind `--base`
is refused with `--base is for kind = "fork"`, and the key is never
written. A command that needs the base and finds none exits 1 with

```text
lock.toml has no base for <id>; run `knork lock bump --upstream <id> --to <ref> --base <fork point>`
```

A fork is `detached`, so every bump after the first is refused while a
candidate between the old pin and `REF` has no ledger line. A `held`
line counts.

## scorecard.json

Written by `knork measure`. One entry per run; the first upstream value
stored for a measure is its baseline.

```text
{"schema": 1, "runs": [<run>, ...]}
```

A run:

```json
{"date": "2026-12-17",
 "commit": "5df26a6754d1",
 "upstream": {"import_ms": 1600, "import_rss_mb": 245, "modules_loaded": 2908, "installed_mb": null},
 "derived": {"import_ms": null, "import_rss_mb": null, "modules_loaded": null, "installed_mb": null},
 "errors": {"upstream.installed_mb": "[[measure]] installed_mb: upstream failed (exit 1): `python3 …`",
            "derived.import_ms": "[[measure]] import_ms: derived failed (exit 1): `python3 …`"},
 "ratios": {"import_ms": null, "import_rss_mb": null, "modules_loaded": null, "installed_mb": null},
 "targets": [{"metric": "import_rss_mb", "max_ratio": 0.35, "ratio": null, "ok": null}]}
```

| Key | Meaning |
|---|---|
| `date` | the day of the run |
| `commit` | HEAD of the repository knork ran in, 12 characters; `null` outside git |
| `upstream` | measure name to number, over the measures that have an `upstream` command; `null` when none has one |
| `derived` | the same for the `derived` commands |
| `errors` | `upstream.<name>` or `derived.<name>` to the first line of the error, for each command that failed or whose last stdout line was not a number. That measure's value is `null`; the run itself does not fail |
| `ratios` | measure name to derived over baseline, rounded to three places, or `null` where either side is missing; the whole key is `null` when `derived` is `null` or nothing has a baseline |
| `targets` | each `[[target]]` with its `ratio` and `ok` (`null` when it cannot be evaluated yet) |
| `note` | optional; where a hand-entered baseline came from |

Each number is the last non-blank line the command printed on stdout.
Ratios are always against the baseline (each measure's upstream value as
first stored), so they still mean something once the upstream is no
longer installed. `knork measure --check` exits 1 when a `[[target]]` has
`ok: false`; a target at `ok: null` does not fail. Before the derived
library exists every `derived` command fails: that is the expected
state at `baseline`, recorded under `errors`.

`knork measure --measures <file>` runs the `[[measure]]` tables of a TOML
file (the same keys; nothing else allowed in the file) against an empty
scorecard, prints the run and writes nothing. It is how the baseline is
shown before a Contract exists; `knork tradeoff --scorecard` takes its
saved output.

For `kind = "fork"` no upstream measurement is taken: the fork and its
upstream are one tree, so there is nothing to compare. Every
run has `"upstream": null` and `"ratios": null`, there is no baseline,
and a `[[target]]` stays at `ok: null`. `knork verify` reports
`"ratios": null` and judges the fork by its `check` and its test triage
alone. The tradeoff sheet says so: its "buys" part is the line "A fork
has no baseline to beat: it is judged by its own check and by its
recorded stances.", and its inventory block opens "No inventory: a fork
carries the upstream's whole tree; `knork drift` reports what has
changed since the fork point."

## inventory.json

Written by `knork inventory`, from what the Contract's `[tools].inventory`
prints (see "Inventory tool output").

```json
{"schema": 1,
 "commit": "<sha>", "dirty": false,
 "cmd": "python3 .knork/yllm/tools/inventory.py --upstream litellm=litellm --root app/src",
 "upstreams": {"litellm": {
   "files": ["app/src/app/llm.py", "app/src/app/stt.py"],
   "test_files": [],
   "symbols": {
     "completion": {"calls": [{"path": "app/src/app/llm.py", "line": 549, "args": [], "spread": true},
                              {"path": "app/src/app/stt.py", "line": 200, "args": ["model", "messages", "max_tokens", "timeout"], "spread": false}],
                    "refs": []},
     "Timeout": {"calls": [], "refs": [{"path": "app/src/app/llm.py", "line": 178}]}},
   "executed": {"files": {"litellm/main.py": 412}, "file_count": 310, "line_count": 20114}}}}
```

- `upstreams` is keyed by `[[upstream]].id`.
- Paths are relative to the directory knork was run in, the repository
  root. `test_files` is the subset of `files` that are tests.
- `cmd` is the command that produced the facts, as it was run.
- `commit` is the HEAD of the application repo when the command ran.
  `dirty` is true when a file listed under `files` had uncommitted
  changes then (modified, staged or untracked). Both are `null` outside a
  git repo. Ledger cites are judged against this file only while it
  still describes HEAD (see "Cites").
- A symbol is named as the upstream exports it. `calls` are call sites
  with the named arguments passed there (`args`); `spread` is true when
  the call passes arguments the tool could not list (`**kwargs`,
  `...options`). `refs` are non-call references: re-exports, type
  annotations, attribute reads, names passed as arguments.
- `executed` holds the upstream files that ran under the application's
  tests, as paths from the package's root with executed line counts, and
  their totals. It is `null` until a run of the tool reports a runtime
  pass; a later run that reports none keeps the last one.

`knork inventory --cmd <command>` runs that command instead of the
recorded one. Without `--dir` it is the form used before a Contract
exists: it checks and prints the same document and writes nothing, and
any upstream id is accepted.

## Evidence tools

Every recorded command (`[tools].*`, a `[[measure]]`'s `upstream` and
`derived`) is run the same way:

- by the shell, from the directory knork was run in;
- with two more environment variables: `KNORK_DIR`, the absolute path of
  the derived library's directory, and `KNORK_CACHE`, `<KNORK_DIR>/.cache`,
  which knork creates. Without a directory (`--cmd`, `--measures` before
  a Contract exists) there is no `KNORK_DIR` and `KNORK_CACHE` is
  `knork-cache` under the system temp directory;
- stdin is empty (the test lister alone is given a file on it);
- stdout is the result; a non-zero exit is a failure, reported as
  ``<what> failed (exit <n>): `<command>` `` followed by the last 2000
  characters of stderr.

knork never reads a tool's code. `tools/` is tracked in git so every
machine produces the same evidence, and a tool is replaceable: only its
output is checked.

### Inventory tool output

What `[tools].inventory` (or `knork inventory --cmd`) prints: one JSON
object.

```json
{"upstreams": {"<upstream id>": {
   "files": ["src/app/client.py"],
   "test_files": [],
   "symbols": {"dumps": {"calls": [{"path": "src/app/client.py", "line": 5, "args": ["indent"], "spread": false}],
                         "refs": [{"path": "src/app/client.py", "line": 1}]}},
   "executed": {"files": {"fatlib/__init__.py": 3}}}}}
```

| Key | Req | Default | Meaning |
|---|---|---|---|
| `upstreams.<id>.files` | yes | | list of paths |
| `upstreams.<id>.symbols` | yes | | object, symbol name to `{calls, refs}`; may be empty |
| `upstreams.<id>.test_files` | no | `[]` | list of paths, each also in `files` |
| `upstreams.<id>.executed` | no | not measured this run | `{"files": {<upstream path>: <positive integer>}}`, or `null` |
| `symbols.<name>.calls` | no | `[]` | list of `{path, line, args, spread}` |
| `symbols.<name>.refs` | no | `[]` | list of `{path, line}` |
| `calls[].args` | no | `[]` | list of strings |
| `calls[].spread` | no | `false` | boolean |

`knork inventory` refuses the output, writes nothing and exits 1, with
one line per problem, each starting `inventory: `. `<where>` is a dotted
path such as `upstreams.up.symbols.dumps.calls[0]`.

```text
inventory: 'upstreams' must be an object
inventory: upstream "<id>" is not in the Contract
inventory: <where>: unknown key '<k>'
inventory: <where>: '<key>' must be <type>
inventory: <where>: 'line' must be an integer of 1 or more
inventory: upstreams.<id>.files: <path> is not a file here
inventory: <where>: path <path> is not in 'files'
inventory: <where>: line <n> is past the end of <path> (<m> lines)
inventory: upstreams.<id>.executed.files: <path>: must be a positive integer
```

"A file here" is a relative path to a file under the directory knork was
run in. The path and line checks are what keep an invented site out of
`inventory.json`.

### Coupling facts

What `knork coupling` judges: one JSON object, from `--facts <file>`,
from `--cmd <command>`, or from the Contract's `[tools].coupling`.

```json
{"package": "npm:uqr", "version": "0.1.3", "lock": "package-lock.json",
 "co_dependents": [{"name": "qr-svelte", "plugin_like": false, "version": "2.1.0", "requires": "^0.1.0",
                    "via": ["qr-svelte ^2.0.0"], "importers": ["src/lib/Badge.svelte"],
                    "latest": "3.0.1", "free_since": "3.0.0"}],
 "importers": ["src/lib/qr/render.ts"], "test_importers": [],
 "inversion": 0, "inversion_sites": [], "type_leak": [], "dependents_global": null}
```

| Key | Req | Default | Meaning |
|---|---|---|---|
| `package` | yes | | `<ecosystem>:<name>` |
| `co_dependents` | yes | | the other locked packages that depend on the upstream; keys below. An optional dependency counts only when its extra is asked for |
| `importers` | yes | | first-party files that import the upstream |
| `version` | no | `null` | the locked version |
| `lock` | no | `null` | the lockfile judged |
| `test_importers` | no | `[]` | those of `importers` that are tests |
| `inversion` | no | `null` | how many times first-party code is called by the upstream (subclasses, decorators, registrations); `null`: not measured |
| `inversion_sites` | no | `[]` | one object per such site |
| `type_leak` | no | `null` | first-party files that carry the upstream's types without importing it; `null`: not measured |
| `dependents_global` | no | `null` | published packages depending on this version; informational |

One co-dependent:

| Key | Req | Default | Meaning |
|---|---|---|---|
| `name` | yes | | the package |
| `plugin_like` | no | `false` | its name extends the upstream's |
| `version` | no | `null` | its locked version |
| `requires` | no | `null` | its constraint on the upstream |
| `via` | no | `[]` | the application's own declared dependencies that bring it in, as declared |
| `importers` | no | `null` | first-party files that import it; `null`: not measured |
| `latest` | no | `null` | the newest final release looked at; `null`: not looked up |
| `free_since` | no | `null` | the first release of the unbroken run up to `latest` that no longer requires the upstream. Needs `latest` |

knork prints the facts with defaults filled in, and adds:

| Key | Meaning |
|---|---|
| `co_dependents[].upgrade` | `available`: `free_since` is set. `none`: `latest` is set and `free_since` is `null`. `unknown`: `latest` is `null` |
| `undecided` | names of co-dependents with no `[[co_dependent]]` entry in the Contract. With `--facts` or `--cmd` the Contract is the one `--dir` names; without `--dir` there is none, and every co-dependent is undecided |
| `freed` | names of co-dependents whose `upgrade` is `available` |
| `verdict`, `fired` | the judgment, and the signals that decided it |

It exits 0 (`go`), 10 (`caution`) or 20 (`stop`). First match wins:
`stop` when `undecided` is non-empty or `inversion >= 10`; `caution` when
co-dependents remain, all decided, or there are more than 10 `importers`,
or `inversion` is 1 to 9, or `type_leak` is non-empty; otherwise `go`.
`fired` names a co-dependent signal `co_dependents` in both verdicts. Facts with an unknown key
or a wrong type are refused, exit 1, one line per problem starting
`coupling facts: `. With neither flag and no `[tools].coupling`:
`--facts or --cmd is required: the coupling facts as JSON`.

### The test lister

`[tools].tests` is run as `<command> <upstream path>` with that file's
bytes, read from the upstream at the pin (the base, for a fork), on
stdin. It prints one test id per line; blank lines are ignored.
`knork tests status` runs it for each file that has per-test lines and
lists the ids without a line under `partial`.

### Measures

A `[[measure]]` command prints anything; the last non-blank line of its
stdout must parse as a number. See "scorecard.json".

## Answers file

A development and test path: a TOML file that lets one run of the skill
ask nothing. It applies when `KNORK_ANSWERS` names it or the request
does, and never under `KNORK_CI=1`. `knork answers [--file PATH]`
(default: `$KNORK_ANSWERS`) checks it, prints
`{"ok": <bool>, "problems": [...]}` and exits 1 on problems.

```toml
who = "@mahmoud"            # required: the person these answers are from
unanswered = "propose"      # propose | stop; default propose

[interview]                 # optional
go = true                   # the answer after the tradeoff sheet; default true
override_stop = ""          # non-empty: continue past a coupling `stop`; the text is the reason
confirm_divergences = true  # entries shown in the read-back become `keep`, decided by `who`; default false
scratch = "/abs/dir"        # where tools and outputs go before `.knork/<name>/` exists

[interview.ways_out]        # optional: co-dependent -> upgrade | knork | drop | accept
dspy = "accept"

[contract]                  # optional: any top-level Contract keys, with the values the person would give
kind = "synthetic"

[stance]                    # optional: entry id -> keep | take | later
D9 = "take"
```

A key present under `[contract]` is the answer to the interview question
that sets it. An absent answer takes the skill's proposal and is listed
under `## Risk record` as `answered by default: <key> = <value>`
(`unanswered = "propose"`), or stops the run (`"stop"`). A stance is
never defaulted: `later` and unlisted entries stay undecided. Neither is
a way out: a co-dependent without an entry in `[interview.ways_out]` ends
the run at the coupling guard. Values
inside `[contract]` are not checked by `knork answers`; `knork validate`
checks them once the scope doc is written. How a run uses the file is
the skill's `reference/answers.md`.

Problems, each starting `answers: `:

```text
answers: <path>: no such file
answers: not valid TOML: <error>
answers: unknown key '<k>'
answers: 'who' is required: the person these answers are from
answers: 'unanswered' is "<v>"; allowed: propose, stop
answers: [interview]: unknown key '<k>'
answers: [interview]: '<key>' must be true or false
answers: [interview]: '<key>' must be a string
answers: [interview]: 'ways_out' must be a table ([interview.ways_out])
answers: [interview.ways_out]: <package> is "<v>"; allowed: upgrade, knork, drop, accept
answers: [contract]: unknown key '<k>'
answers: [stance]: '<id>' is not an entry id (D<n>)
answers: [stance]: <id> is "<v>"; allowed: keep, take, later
```

## DIVERGENCES.md

The register of every difference from the upstream, in both directions:
what the derived library has or does that the upstream does not, and
what the upstream has that the derived library does not. It is an index
of short fixed-field entries; nuance goes to a detail file. Written by
the agent and the owner. `knork divergences check` writes only the
`Checked` values.

```markdown
# <name> divergences

## D1 (omit): no proxy, router or callbacks
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: we run no gateway and have our own retry chain.
- Test: none yet
- Checked: f405c2c6772c

## D7 (omit): asyncio workers
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: The fork's worker is threaded on sync SQLAlchemy, and both
  consumers run sync processors.
- Revisit: a consumer needs async processors.
- Paths: bq/app.py, bq/processors/**
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D7-asyncio-workers.md
```

### Entry format

An entry starts at a heading `## D<n> (<kind>): <what>` and runs to the
next such heading or the end of the file. Text before the first entry
(the title, an introduction) is free.

| Kind | Meaning |
|---|---|
| `fix` | The derived library is better than the upstream here |
| `add` | We have something the upstream lacks |
| `design` | Same goal, different design |
| `omit` | The upstream has something we lack. Left out on purpose, or (stance `take` or `undecided`) not taken yet |

Inside an entry only three kinds of line are allowed:

- a field line, `- <Name>: <value>`, starting in the first column;
- a continuation of the field above it: a line indented by at least two
  spaces. Continuations are joined to the value with single spaces;
- a blank line.

Anything else (a paragraph, a sub-heading, a list item that is not a
field) is a problem, and so are an unknown field name and a field
written twice. Prose belongs in the detail file.

| Field | Required | Rule |
|---|---|---|
| `Stance` | yes | `undecided`, `keep`, `take` or `retired`. See "Stances" |
| `Proposed` | no | The agent's proposal: first word `keep`, `take` or `retired`, then by convention its reason in parentheses |
| `Decided` | when the stance is `keep`, `take` or `retired`; forbidden when `undecided` | `YYYY-MM-DD <who>` |
| `Why` | yes | Prose |
| `Revisit` | no | What would change the stance |
| `Paths` | no | Comma-separated repo-relative globs, under the Contract's glob rules. Backticks around an item are stripped |
| `Offered` | no | An `http://` or `https://` URL with no spaces: the upstream pull request or issue where the change was offered |
| `Test` | yes | A test id (`path::name`), or text starting with `none` (any case), which reads as no test. Surrounding backticks are stripped |
| `Checked` | yes | `none`, or 7 to 40 lowercase hex characters: the commit the entry was last read against. Written by `knork divergences check` |
| `Detail` | no | `divergences/<this id>-<slug>.md`, slug matching `[a-z0-9][a-z0-9-]*`. The file exists and its first line starts `# <id>: ` |
| `Retired` | when the stance is `retired`; forbidden otherwise | `YYYY-MM-DD <reason>` |

A required field written with an empty value counts as missing.

Two rules hold over the life of the file:

- Ids are never reused. An id that heads two entries is a problem.
- An entry is never deleted. One that no longer holds is retired:
  `Stance: retired` with a `Retired:` line. Ledger lines keep pointing at
  it, and the decision stays on record so it is not argued again.

### Stances

| Stance | Meaning |
|---|---|
| `undecided` | Nobody has decided. The agent may have filled `Proposed` |
| `keep` | The difference stays. Upstream changes on it are recorded `diverged` |
| `take` | The owner wants the upstream's side. Its changes stay `held` until skill mode `adopt` ports them |
| `retired` | The difference is gone (ported, dropped upstream, or superseded) |

An agent writes `Proposed`. Only the owner sets `Stance` to anything but
`undecided`, with `Decided`. A CI run never writes `Decided`.

### Detail files

`divergences/<id>-<slug>.md`, for an entry that needs more than fields:
several workable options, an overlap with another entry, incomplete
evidence. The first line starts `# <id>: `. The entry's `Detail` field
links to it; a `*.md` file under `divergences/` that no entry links to
is a problem.

### What `knork validate` reports

Problems (exit 1). Each is prefixed `DIVERGENCES.md: <id>: ` unless the
prefix is shown:

```text
kind "<kind>"; allowed: fix, add, design, omit
DIVERGENCES.md: <id> appears twice; ids are never reused
missing '- Stance:'
missing '- Why:'
missing '- Test:'
missing '- Checked:'
stance "<stance>"; allowed: undecided, keep, take, retired
stance "<stance>" needs '- Decided: YYYY-MM-DD <who>'
'- Decided:' is set but the stance is undecided
'- Proposed:' must start with keep, take or retired
a retired entry needs '- Retired: YYYY-MM-DD <reason>'
'- Retired:' is set but the stance is <stance>
'- Checked:' must be none or a commit sha
'- Offered:' must be a URL
'- Detail:' must be divergences/<id>-<slug>.md
'- Detail:' <path> does not exist
<path> must start with '# <id>: '
unknown or repeated field '<name>'
text outside a field ("<first 60 characters>"); move it to a Detail file
divergences/<file>: no entry in DIVERGENCES.md links to it
```

Warnings (exit 0, each printed after `warning: `):

```text
DIVERGENCES.md: <id> has never been checked; run `knork divergences check --id <id>`
DIVERGENCES.md: <id> (<what>): <n> file(s) under its Paths changed since it was checked at <sha>; re-read it, then run `knork divergences check --id <id>`
DIVERGENCES.md: <id>: Checked commit <sha> is not in this repository
```

The first is for a non-retired entry with `Checked: none`. The other two
come from the freshness check.

### Freshness

An entry says something about code, and the code moves. `Checked`
records the commit of the repository that holds the code (the
application's, or the fork's) at which someone last read the entry
against it. An entry is judged only when it is not retired, has `Paths`,
has a `Checked` commit, and the current directory is inside a git work
tree. Then, in that repository:

1. `git cat-file -e <checked>^{commit}` fails: stale, with the "not in
   this repository" warning.
2. `git diff --name-only <checked> HEAD -- <paths>` lists one or more
   files: stale, with the "changed since it was checked" warning.
3. Otherwise fresh.

Only commits count; uncommitted edits do not make an entry stale. An
entry without `Paths` cannot go stale. Stale is a warning and never a
failure: the remedy is to re-read the entry, correct it if needed, and
run `knork divergences check`.

### `knork divergences list`

```json
{"entries": [
   {"id": "D7", "kind": "omit", "what": "asyncio workers",
    "stance": "keep", "proposed": "", "decided": "2026-12-17 @mahmoud",
    "why": "...", "revisit": "...", "paths": ["bq/app.py", "bq/processors/**"],
    "offered": "", "test": "", "checked": "8316d9248ffb",
    "detail": "divergences/D7-asyncio-workers.md", "retired": "",
    "stale": false,
    "upstream": [{"id": "bq@20007e6a00d7", "verdict": "diverged", "sha": "<40 hex>"}]}],
 "counts": {"undecided": 0, "keep": 1, "take": 0, "retired": 0}}
```

- Entries are in file order. An absent field is `""` (`paths` is `[]`).
  `test` is `""` when the text starts with `none`; `checked` is `""`
  when it is `none`.
- `stale` is `true`, `false`, or `null` when the entry cannot be judged
  (see "Freshness").
- `upstream` lists the current ledger lines whose `divergence` is the
  entry, in ledger order. `sha` is null on a line that has none.
- `counts` has one key per stance.

### `knork divergences check --id D1,D2 | --stale`

Records HEAD of the current directory's repository as the commit the
named entries were read against: it replaces the value of each entry's
`- Checked:` line with the first 12 characters of HEAD and leaves every
other byte of the file as it was. It prints
`{"checked": "<sha12>", "ids": ["D1", "D2"]}`. Run it after reading the
entry against the code, not before.

One of `--id` (comma-separated ids) and `--stale` is required, not both.
`--stale` names every entry that is not retired and either was never
checked (`Checked: none`) or is stale since its `Checked` commit (see
"Freshness"), in register order; when there are none it prints
`{"checked": "<sha12>", "ids": []}` and leaves the file as it was. It
refuses, exit 1, writing nothing:

```text
divergences check needs a git repository with a commit at the current directory
<id>: no such entry in DIVERGENCES.md
<id> is retired
<id>: <path> has uncommitted changes; commit first (an entry is checked against a commit)
<id>: missing '- Checked:'; add `- Checked: none` first
```

The uncommitted-changes refusal applies to an entry with `Paths`, when a
file under them is modified, staged or untracked.

### In the ledger, `knork verify` and `knork status`

- A ledger line may not name a retired entry, and verdict `diverged`
  needs an entry whose stance is `keep`; otherwise the verdict is `held`
  (see "ledger.jsonl").
- `knork verify` lists under `better` the `fix` entries that have a
  `Test`, stance `keep`, when `check` passes.
- `knork status` carries the Contract's ways out under `co_dependents`
  (`name`, `way_out`, `decided`, `note`), and

  ```json
  "divergences": {"undecided": ["D9", "D10"], "take": ["D8"], "stale": ["D3"]}
  ```

  `undecided` and `take` are the ids at those stances; `stale` the ids
  the freshness check finds stale from the current directory.

Precedent for listing differences item by item: Biome's differences with
Prettier, https://biomejs.dev/formatter/differences-with-prettier/.
Precedent for a fixed-field record on each change carried on top of an
upstream, including whether it was forwarded: Debian DEP-3,
https://dep-team.pages.debian.net/deps/dep3/.

## Forks

What the CLI computes for `kind = "fork"`. Every command here runs
from the root of the fork's work tree and compares against the anchor
upstream (see "The fork kind").

### `knork drift [--against REF]`

What the fork has changed, computed from the two trees. Nobody registers
it by hand. For any other kind it exits 1 with
`drift compares a tree that started as the upstream's; it needs kind = "fork"`.

What is compared:

- The files in scope: paths matching any `code` or `tests` glob of the
  anchor's `[[upstream.map]]` tables or the Contract's top-level `code`
  and `tests`, minus the anchor's `[[exclude]]` paths.
- The upstream side: the upstream's tree at the `base` in `lock.toml`,
  or at `--against` (a tag or sha).
- The local side: the work tree in the current directory, which is
  tracked files plus untracked files git does not ignore. A file in the
  index but deleted from the work tree is absent. Outside a git
  repository, every file under the directory apart from the directories
  the inventory scan also skips (`.git`, virtual environments, caches).

A file is compared by git blob id, so no upstream content is fetched for
an identical file.

| State | Meaning |
|---|---|
| `identical` | Same content on both sides |
| `modified` | On both sides, content differs |
| `removed` | In the upstream only |
| `added` | In the fork only |

A file the fork renamed shows as `removed` plus `added`.

```json
{"upstream": "bq", "against": "<upstream sha>", "head": "<fork HEAD sha>", "dirty": false,
 "counts": {"identical": 31, "modified": 9, "removed": 1, "added": 4},
 "files": [{"path": "bq/app.py", "state": "modified", "capabilities": ["worker"],
            "lines": {"added": 212, "removed": 40}, "divergences": ["D1", "D7"]}],
 "capabilities": [{"capability": "worker", "identical": 12, "modified": 5, "removed": 0, "added": 2}]}
```

| Key | Meaning |
|---|---|
| `upstream` | The anchor upstream's id |
| `against` | The full sha of the upstream commit compared with |
| `head` | HEAD of the fork's repository; null outside a git repository or before a first commit |
| `dirty` | True when a path listed under `files` has uncommitted changes (modified, staged or untracked). Null when `head` is null |
| `counts` | Files in scope per state |
| `files` | The non-identical files only, sorted by path |
| `files[].capabilities` | The capabilities whose map `code` or `tests` match the path, sorted. Empty for a file matched only by the Contract's top-level globs |
| `files[].lines` | Always present. `{"added", "removed"}` line counts for a `modified` file whose two sides were both readable text. Null for `removed` and `added` files, for a file with a NUL byte on either side, and when the upstream blob could not be read (under `--offline`, when it is not in the cache) |
| `files[].divergences` | Ids of the non-retired entries whose `Paths` match the path |
| `capabilities` | Per capability the anchor maps: the count of its files in each state. A file under no map is counted in `counts` only |

### Evidence on `knork changes`

For a fork, each candidate of the anchor upstream carries five more
keys. They say how the upstream commit meets the fork's tree. Candidates
of other kinds, and of a fork's other upstreams, do not have them.

| Key | Meaning |
|---|---|
| `applies` | `clean`, `present`, `conflict` or null. See below |
| `conflicts` | The candidate's files whose patch does not apply |
| `overlaps` | The candidate's files the fork has `modified` or `removed` against the base |
| `divergences` | Ids of the non-retired entries whose `Paths` match any of the candidate's files |
| `topic` | The `divergence` of the candidate's current ledger line; null when it has no line or the line names none |

`applies` is decided per file, then for the candidate. For each of the
candidate's `files` knork takes that file's patch from the upstream
commit (`git diff --binary --full-index --no-renames <sha>^ <sha> --
<path>` in the upstream cache) and tests it in the fork's work tree,
reverse first:

| Step | Command | Success means |
|---|---|---|
| 1 | `git apply --check --reverse -` | `present`: the fork already holds the change |
| 2 | `git apply --check -` | `clean`: the patch applies as it is |
| neither | | `conflict` |

A patch that could not be produced, or is empty, is unknown. For the
candidate: `conflict` when any file conflicts; else null when any file
is unknown or the candidate has no files; else `present` when every file
is present; else `clean`.

Nothing is applied and no test is run. "Applies cleanly" is not "works",
and `present` says only that the patch reverses, not how the change got
there.

Precedents: `git apply --check` (https://git-scm.com/docs/git-apply) is
how patch-carrying forks test applicability, as in Electron's patch
workflow
(https://github.com/electron/electron/blob/main/docs/development/patches.md).
The reverse check stands in for `git cherry`
(https://git-scm.com/docs/git-cherry), which finds commits already
applied but needs both histories in one repository.

### `knork changes --topic D<n>`

The upstream commits filed under one `DIVERGENCES.md` entry, wherever
the pin is. `knork changes` lists only commits after the pin; once a
sync has filed a commit under a topic and moved the pin past it, this is
how `adopt` gets the commit back, with fresh evidence.

It takes the current ledger lines whose `divergence` is the topic and
whose `upstream` is the anchor, and looks each one up by its `sha`.

```text
{"upstreams": [{"id": "bq", "git_dir": "<cache path>", "pin": "<sha>", "head": "<sha>",
                "topic": "D8", "candidates": [...], "unresolved": ["bq#31"]}]}
```

| Key | Meaning |
|---|---|
| `id`, `git_dir`, `pin`, `head` | As in `knork changes`. `head` is the upstream's current head |
| `topic` | The entry id asked for |
| `candidates` | One per resolved line, oldest first, in the shape `knork changes` gives, with the five evidence keys. `id` is the ledger id the commit was filed under and `in_ledger` is true. `maturity` is computed over base to head |
| `unresolved` | Ledger ids whose line has no `sha`, or whose commit no longer touches a mapped path |

There is no `unmapped_count` and no `data`. It exits 1 with
`--topic needs kind = "fork"` for other kinds, and with
`<id>: no such entry in DIVERGENCES.md` for an unknown id.

### `knork tests status`

For a fork the upstream's test files are listed and read at the `base`,
not the pin: they are the tests the fork started with.

- A file with no `tests.jsonl` line whose blob id in the fork's work
  tree equals the upstream's at the base is `kept`. It needs no line.
- A file the fork changed or deleted is `untriaged` until it has a
  `knork tests add` line with a reason.
- A file with a line counts under that line's status, as for every
  kind.
- Tests the upstream added after the base are not listed. They arrive as
  candidates in `knork changes`.

Each per-capability object gains a `kept` count beside `ported`,
`skipped`, `not_applicable` and `untriaged`, for a fork only.

### `--offline`

`--offline` keeps every command off the network. For a partial clone
that includes git's lazy blob fetch: a read of a blob that is not in the
cache fails instead of fetching. The visible effects are `lines: null`
in `knork drift` and `applies: null` in `knork changes`.

## Briefs

`briefs/YYYY-MM-DD_<slug>.md`. A brief counts as undecided while the text
under `## Decision` is empty. Sections, in order:

1. `# <title>`
2. `## Recommendation`: one of `adopt`, `trial`, `assess`, `hold` (the
   ThoughtWorks Radar rings, https://www.thoughtworks.com/radar/faq),
   with one sentence of reason
3. `## What changed upstream`: links, release, age, settled or not
4. `## Where it touches us`: capability, call sites from
   `inventory.json` as `path#symbol`, tests affected
5. `## Cost to adopt`: files and tests to port, effect on the scorecard,
   new dependencies, the Contract diff
6. `## Cost to skip`: cases that become divergences, later upstream fixes
   that stop mapping
7. `## Not established`: what the evidence above does not show (what was
   not run, not read, or only inferred)
8. `## Options`
9. `## Decision`: left blank (accepted or rejected, date, by whom)

The format follows ADRs, https://adr.github.io/.

## What `knork validate` checks

- The Contract block against the schema above, unknown keys included.
- The twelve headings, in order, and that the title names the Contract's
  `name`.
- Both generated-block marker pairs are present, each under its heading.
- `README.md` equals what `knork index` prints for the Contract, and
  `.gitignore` and `.gitattributes` hold their fixed text (see
  "README.md" and ".gitignore and .gitattributes"). Checked only when the
  Contract block has no problems.
- `[tools]`, `[[co_dependent]]` and `[[measure]]`: the keys, the kind rules, and that every
  `[[target]]` names a declared measure. The commands themselves are not
  run.
- Every `[[upstream]]` and every `[[upstream.data]]` file is in
  `lock.toml`.
- `ledger.jsonl` and `tests.jsonl` parse, every line is well formed, and
  ids are unique (a `held` ledger line may be followed by one more for
  the same id; a `tests.jsonl` line with `"revises": true` follows an
  earlier line for its test, and is a problem without one:
  `tests.jsonl: line <n>: revises <upstream>: <test> but no earlier line
  records it`). Cites are checked for form only; old lines are never
  rechecked against the current inventory.
- `log.jsonl` parses and every line is a well-formed stored line (see
  "log.jsonl"): the required keys, no unknown key, the action and stage
  enums, the time format, a hex `commit` or `null`, and `metrics` `null`
  or an object with exactly its six keys. Problems read
  `log.jsonl: line <n>: <problem>`.
- `[meta]` in the Contract is a table, and `meta` on a ledger,
  `tests.jsonl` or `log.jsonl` line is an object. Nothing inside them is
  checked.
- Every `divergence` in the ledger exists in `DIVERGENCES.md`.
- Every `DIVERGENCES.md` entry and every file under `divergences/` (see
  "What `knork validate` reports" under "DIVERGENCES.md"). An entry that
  was never checked, or whose `Paths` changed since its `Checked`
  commit, is a warning.
- Every `[[upstream.map]].capability` is declared.

It prints `{"ok": true, "problems": [], "warnings": []}`, with one
problem per stderr line, and exits 0, or 1 on problems. Warnings start
with `warning:` and do not fail.

### License warnings

The upstream license is recorded, never a gate. Two cases produce a
warning on stderr:

- a GPL, LGPL or MPL upstream with `distribution` other than `internal`;
- an AGPL or SSPL upstream at any setting, since those count serving over
  a network as distribution.

A subdirectory under a different license goes into `[[exclude]]`.
