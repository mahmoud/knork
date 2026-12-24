# knork: concept

Date: 2026-12-17. Applies to knork 2026.12.

## Definition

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
that can go stale, and decisions kept so they are not argued twice.

knork maintains derived libraries semi-automatically. It takes the
upstream's incremental fixes on its own and turns the bigger changes into
decision material. `knork` is the project, the PyPI package, the CLI, the
skill, and the verb: you knork a dependency.

## The tradeoff, stated first

Knorking is more work than depending. It is worth it when it buys
something concrete. Every scope doc opens with the same statement, with
the measurements for that library beside it.

Two cases motivate the project:

- litellm, in a web application. Measured on litellm 1.113.3: 245 MB of
  memory and 1.4 to 1.8 s per process on import, 2908 modules loaded, for
  14 symbols and three providers. The package also shipped a credential
  stealer in one compromised release. The gain is size, speed, security
  and control, as long as nothing else the application installs requires
  litellm.
- bq, a fork of LaunchPlatform/bq. The gain is freedom to rework the
  threading and performance paths. It is a fork that keeps diverging
  (see "Forks").

The standard a derived library is held to: at least as good as the
upstream on everything in scope, and better on the declared motives.
That is checked, including with the upstream's own tests, and
verification is never economized. A fork has no separate upstream to be
measured against; its standard is stated under "Forks".

## Terms

These terms are used exactly, everywhere.

| Term | Meaning |
|---|---|
| knork | One derived library together with its `.knork/<name>/` directory |
| derived library | The code knork maintains |
| upstream | A named project or document the derived library is tied to |
| scope doc | `SCOPE.md`: the contract for one derived library |
| inventory | What the application uses of the upstream, as measured |
| tool | A script under `.knork/<name>/tools/`, written by the agent for the language being knorked, that prints evidence in a format knork checks |
| sync | A run that checks the upstreams and acts on what changed |
| brief | A decision doc for a change that needs a person |
| base | For a fork: the upstream commit its tree started from |
| co-dependent | Another package the application installs that requires the upstream, and so keeps it installed |
| way out | What the owner decided to do about a co-dependent: `upgrade`, `knork`, `drop` or `accept` |
| pin | The upstream commit up to which every change has been triaged |
| drift | For a fork: what its tree has changed against the base, as computed |
| topic | A named piece of upstream functionality: an entry in `DIVERGENCES.md` that upstream commits are filed under |
| stance | The decision on a `DIVERGENCES.md` entry: `undecided`, `keep`, `take` or `retired` |
| split note | A short record of why a split happened (spec only) |
| registry | Where split notes would be collected (spec only) |

## Dimensions of a scope

A scope doc pins down nineteen dimensions. "Source" says how each is
filled: `evidence` (the skill measures it and shows it), `confirm` (the
skill proposes from evidence, the user corrects), `ask` (only the user
knows). The user never has to inventory anything by hand.

| # | Dimension | What it fixes | Source | Precedent |
|---|---|---|---|---|
| D1 | Motive | Why: any of `size`, `speed`, `security`, `control`, `license`, `language`, `api-fit`, `abandoned`, plus a sentence in the user's words | confirm | Debian DEP-3 patch headers https://dep-team.pages.debian.net/deps/dep3/ |
| D2 | Tradeoff | What it buys, measured against the upstream by the measures the Contract declares (import or startup time, memory, installed or bundle size, dependencies removed), and what it costs (in-scope upstream commits a month, upstream tests to port and keep, sync spend) | evidence | size-limit https://github.com/ai/size-limit |
| D3 | Exit | What the upstream would have to ship for you to return, and what would make you stop following it. Probed on every sync | ask | none found |
| D4 | Kind | `replace` (an existing dependency being cut down; has an inventory), `synthetic` (built from references; no inventory) or `fork` (a fork of the anchor upstream that keeps changing; no inventory, no baseline). A port to another language, and a program that is run and not imported, are `synthetic` | ask | none needed |
| D5 | Inventory | What the application uses today, and how much the upstream has changed in exactly those parts | evidence | usage fingerprint: Drift https://github.com/trydrift/drift , upgrade-impact https://pypi.org/project/upgrade-impact |
| D6 | Surface | Named capabilities in two tiers: `used` (inventoried; held to verification) and `reserved` (near-future use; tracked, not built) | confirm | Turso COMPAT.md https://github.com/tursodatabase/turso/blob/main/COMPAT.md |
| D7 | Exclusions | Upstream areas that will never be added, each with a reason | confirm | uv's pip compatibility list https://docs.astral.sh/uv/pip/compatibility/ |
| D8 | Assets | Upstream data files synced verbatim (price maps, lists) versus code that is ported | evidence | OpenTitan vendor mapping https://opentitan.org/book/util/doc/vendor.html |
| D9 | References | Each upstream's roles (`anchor`, `inspiration`, `spec`, `data`, `oracle`) and who wins a conflict | confirm | Google third_party METADATA https://opensource.google/documentation/reference/thirdparty/metadata |
| D10 | Transform | Per capability: `mirror` (1:1 structural port, for example another language, or a fork with shared history), `adapt` (same behavior, our shape), `reimagine` (same goal, own design) | confirm | Biome vs Prettier https://biomejs.dev/formatter/differences-with-prettier/ |
| D11 | Verification | The standard: at least as good as the upstream on everything in scope, and better on the declared motives. Checked by ported upstream tests, a differential run against the upstream, and the scorecard | confirm | uutils running GNU's tests https://github.com/uutils/coreutils/blob/main/util/run-gnu-test.sh ; oxc coverage snapshots https://github.com/oxc-project/oxc/tree/main/tasks/coverage |
| D12 | Divergences | Register of differences in both directions (ours that the upstream lacks, the upstream's that we lack), kinds `fix`, `add`, `design`, `omit`. Each entry has a stance (`undecided`, `keep`, `take`, `retired`), a pinning test or a reason for none, and the commit it was last checked at; `fix` entries are where the derived library is better | agent proposes, owner decides | Biome's list, above; Debian DEP-3 https://dep-team.pages.debian.net/deps/dep3/ |
| D13 | Maturity | Per change class: days since release, releases shipped in, no follow-up fix or revert | confirm (preset) | Renovate Merge Confidence https://docs.renovatebot.com/merge-confidence/ ; Baseline https://web.dev/baseline |
| D14 | Adoption | Per change class: `auto`, `pr`, `brief`, `digest` (file the change under a topic; no code, no brief), `ignore`. Presets `conservative`, `balanced`, `eager`, and `watch` (security `pr`, internal `ignore`, everything else `digest`) | confirm (preset) | Renovate automerge https://docs.renovatebot.com/key-concepts/automerge/ |
| D15 | Cadence | Schedule, spend cap per run, largest automatic diff, acceptable lag, reviewers | ask | Dependabot cooldown https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference |
| D16 | Coupling | The ecosystem guard: `go`, `caution`, `stop`; and a way out for each co-dependent (`upgrade`, `knork`, `drop`, `accept`) | evidence; the way out: ask | Fedora "staying close to upstream" https://docs.fedoraproject.org/en-US/package-maintainers/Staying_Close_to_Upstream_Projects/ |
| D17 | Security intake | The upstream's advisories keep being watched after the package is gone; each gets an applicability record | evidence | OSV https://google.github.io/osv.dev/api/ ; OpenVEX https://github.com/openvex/spec |
| D18 | Publication | `internal`, `shipped` or `published`; the upstream's license only constrains the last two | ask | chardet 7 dispute https://lwn.net/Articles/1061534 |
| D19 | Commons | The split note and registry (spec only in v0) | none in v0 | Debian popcon https://popcon.debian.org/ ; Go transparent telemetry https://research.swtch.com/telemetry-intro |

Three dimensions come up first in any discussion of this pattern. They
map as follows: maturity is D13; anchor versus transform is D9 plus D10;
adoption aggressiveness is D14 plus D15.

The values for every dimension live in the Contract block of the scope
doc. See [the scope doc spec](spec.md).

## Two principles

### Relevance is computed, not judged

Models are poor at telling which upstream changes matter. So a change is
a candidate only when it touches an upstream path mapped to a capability
in the scope doc. The model classifies only those survivors and must cite
the capability and a call site from `inventory.json`. No citation, verdict
`out_of_scope`.

Precedent: Renovate's Merge Confidence
(https://docs.renovatebot.com/merge-confidence/) scores updates from age,
adoption and test data, not from reading them. Renovate's own bot
comparison (https://docs.renovatebot.com/bot-comparison/) lists what
Renovate and Dependabot put in an update pull request: release notes,
links to releases, issues and commits, and compatibility badges (Age,
Adoption, Passing and Confidence for Renovate; one compatibility score
for Dependabot). Nothing in that list ties a release note to the
consumer's own usage.

The tools that do match upstream changes to usage are few and young:
Drift (https://github.com/trydrift/drift), upgrade-impact
(https://pypi.org/project/upgrade-impact), dep-radius
(https://depradius.com/) and upgrade-forecast
(https://github.com/carlasama/upgrade-forecast). They diff API signatures
or match release notes to names. None reads a scope contract or ties
upstream history to an application's inventory.

### Thoroughness over economy

The skill is not tuned for token use or for the smallest library. Every
upstream test in scope is ported or recorded with a reason. Every port is
verified in full before it is committed.

## Gates and evidence

All of this runs before the first interview question. The skill does the
work and shows it; the user confirms or corrects.

Evidence is produced by recorded commands the agent writes. The CLI owns
the formats and the checks and contains no analyzer for any language:
what an application uses of an upstream is a question for that
language's parser, package manager and coverage tool, and the agent
running the skill is the one who can pick them up. So the agent writes a
small tool per kind of evidence, with the toolchain of the language
being knorked, keeps it under `.knork/<name>/tools/`, and records the
command in the Contract (`[tools]`, `[[measure]]`). knork runs the
command, checks what it prints (every path is a file here, every site a
line of that file, every measurement a number) and stamps and stores it.
The tools are tracked in git, so CI and other machines get the same
evidence, and they are replaceable: one that fails is rewritten, since
nothing but its output is checked. The Python analyzers ship with the
skill as recipes, examples of what a good tool does. The formats are in
[the scope doc spec](spec.md), "Evidence tools".

### Coupling guard (D16)

Some dependencies cannot be derived from: frameworks that call your code,
and packages that other installed packages depend on (the Django case).
The second is about the application, not the upstream: a derived library
can be right for one application and free nothing in the next, because
something else there installs the upstream anyway. So the guard runs once
per application, for a library built on its own too.
`knork coupling` judges facts that a tool gathers (`--cmd`, or the
Contract's `[tools].coupling`):

| Fact | What it is | How a tool finds it |
|---|---|---|
| `co_dependents` | other packages in the lockfile that depend on the upstream; `plugin_like` when the name extends the upstream's | the lockfile or the package manager (`poetry.lock`, `uv.lock`, `package-lock.json`, `go mod graph`, `cargo tree -i`) |
| `importers` | first-party files importing the upstream | the language's parser |
| `inversion` | places first-party code is called by the upstream: subclasses of its classes, its decorators applied, components it mounts | the parser; `null` when not measured |
| `type_leak` | first-party files that name upstream types in their signatures without importing the upstream themselves | the parser or the type checker; `null` when not measured |
| `dependents_global` | `dependentCount` from `https://api.deps.dev/v3alpha/systems/<sys>/packages/<name>/versions/<v>:dependents`; informational | deps.dev |

Verdict, first match wins:

1. `stop` when a co-dependent has no recorded way out (the upstream stays
   installed whatever you derive, so size, speed and security motives are
   not met) or `inversion >= 10` (it is a framework that calls your code).
2. `caution` when co-dependents remain and each has a way out, or
   `importers > 10`, or `inversion` is 1 to 9, or `type_leak` is
   non-empty.
3. `go` otherwise.

Exit codes: 0 for `go`, 10 for `caution`, 20 for `stop`. The output's
`fired` field names the signals that decided the verdict.

For each co-dependent the tool also reports what choosing takes: its
version, which of the application's own dependencies bring it in, which
files import it, and the first release that no longer requires the
upstream, if there is one. The owner then picks a way out before any
other work is done:

| Way out | Meaning |
|---|---|
| `upgrade` | move to a release that no longer requires the upstream. Done first, as its own piece of work; the knork may turn out not to be needed |
| `knork` | derive that package too, with its own scope and upkeep |
| `drop` | stop using it |
| `accept` | the upstream stays installed in this application; size, speed and security are not gained there |

The choice is recorded in the Contract (`[[co_dependent]]`), so the
question is asked once. Sync asks again when a new co-dependent appears,
and says when one of them has a release without the upstream.

For `inversion` the skill lists the alternatives in the order given under
"When not to" below, and ends unless the user explicitly overrides. The
override and its reason go under `## Risk record` in the scope doc.

`importers` is a cost signal only. Nothing restricts which files may
import the derived library.

The thresholds (`inversion >= 10`, `importers > 10`) are starting values.

Measured for the worked example: no other package in the application's
`poetry.lock` requires litellm. In the first application moved onto
[literllm](examples.md), dspy did.

### Inventory (D5)

`knork inventory` runs the Contract's `[tools].inventory` and stores what
it prints, once every path and line in it has been checked against the
files in the repository. Per upstream the tool reports:

- the first-party files that use it, and which of them are tests;
- every upstream symbol used, under the name the upstream exports it by
  (`Timeout`, `encode`), whatever local alias the file gives it;
- each call with its `path` and `line`, the named arguments passed
  (`args`), and `"spread": true` when the call passes arguments that
  cannot be listed (`**kwargs`, `...options`). The skill then reads the
  code that builds them. The example's main call is
  `litellm.completion(**kwargs)`;
- every other reference (a re-export, an annotation, a name passed along);
- optionally, the upstream files and line counts executed under the
  app's own tests, from the language's coverage tool.

Static results miss runtime dispatch (litellm picks provider code from a
model string). That is why the runtime pass is part of the interview
whenever the app has tests.

knork stamps the result with the command and the application's commit, so
a cite in the ledger can be judged against an inventory of exactly the
code it names.

### Churn (D5, D2)

`knork churn` reports how much the upstream changes in exactly the parts
the application uses.

Per capability map (before a map exists: per upstream directory three
levels deep among the executed files; the whole repository when no
runtime pass names files the repository holds):

- commits in the last 6 and 12 months;
- commits since the installed version;
- upstream test files under the map's `tests` globs;
- authors in the last 90 days.

Overall: releases per month and the last release date.

The agent adds a trajectory note from the last three release notes
(rewrite, relicense, deprecation of mapped areas).

### Measures (D2)

Measures are declared, not built in. A `[[measure]]` in the Contract is
a name and up to two commands, one for the upstream and one for the
derived library, whose last stdout line is a number; lower is better.
`knork measure` runs them and keeps the numbers. What is worth measuring
follows from the motive: installed or bundle size and memory for `size`,
import, startup or build time for `speed`, the dependencies nothing else
needs for `security`.

The Python recipe that ships with the skill takes five, and shows the
care a measure needs:

| Metric | How it is taken |
|---|---|
| `import_ms` | minimum of five fresh interpreters |
| `import_rss_mb` | peak RSS after import minus a bare interpreter (`ru_maxrss` is bytes on macOS and kilobytes on Linux) |
| `modules_loaded` | modules loaded by the import |
| `installed_mb` | the package plus its exclusive dependencies, as installed |
| `exclusive_deps` | installed distributions reachable only through the upstream |

`exclusive_deps` is read from the measured environment's own package
metadata, so it needs no lockfile and counts what is really installed. A
derived module that lives inside the application's own distribution is
charged its own files and no dependencies.

The first upstream value stored, before any code, is the baseline.
Reports show derived over upstream as a ratio. `knork measure --check`
fails only on declared `[[target]]` entries. `knork verify` counts a
measure as better or worse only when it is tied to a declared motive.

There is no hard size budget and no line-count measure anywhere. Line
counts are a bad measure. Measure before, then compare relatively.

### Publication note (D18)

`distribution` takes one of three values:

| Value | Meaning |
|---|---|
| `internal` | runs only on your servers |
| `shipped` | inside something users receive: an app bundle, client-side code, an image handed to customers |
| `published` | the derived library itself is released |

The upstream license is recorded, never a gate. Most derived libraries
stay private, and a license only bears on distribution.

`knork validate` warns in two cases:

- a GPL, LGPL or MPL upstream with `distribution` other than `internal`;
- an AGPL or SSPL upstream at any setting, since those count serving over
  a network as distribution.

A subdirectory under a different license goes into `[[exclude]]`. Record
the license as read from the upstream's own license files. For litellm
that means reading its `LICENSE` and any `enterprise/` license before
recording one.

Precedent for why this is recorded at all: the chardet 7 dispute,
https://lwn.net/Articles/1061534.

## Stages

Stages are how the move is derisked. Every stage before `detached` is
reversible by deleting the derived library. Sync runs at every stage;
before `shadow` it ports nothing and only reports.

| Stage | State | Exit test |
|---|---|---|
| `baseline` | scope doc, inventory, upstream measures; no code | `knork validate` passes and `scorecard.json` has a baseline |
| `oracle` | upstream tests in scope are triaged; the differential corpus (one case per inventoried call shape) is recorded from the upstream | `knork tests status` shows no untriaged test for a `used` capability |
| `shadow` | the derived library exists and is verified beside the upstream, which still serves | `knork verify` reports `as_good: true` |
| `cutover` | the application uses the derived library; the upstream is still installed | `check` passes; `knork verify` reports `worse: []` |
| `detached` | the upstream is out of the runtime dependencies (kept as a test-only oracle when `oracle` lists `differential`) | `knork coupling` finds no co-dependent, and no first-party importer of the upstream outside test files |

While a co-dependent whose way out is `accept` is installed, the stage
stays `cutover`: the upstream is still there.

`kind = "synthetic"` starts at `oracle` when an anchor has tests to triage,
otherwise at `shadow`, and has no baseline. `kind = "fork"` is always
`detached`: the fork already is the code in use.

`knork verify` runs `check`, `knork tests status` and
`knork measure --check`, and prints three things:

| Field | Contents |
|---|---|
| `as_good` | true when every ported test and the differential corpus pass, apart from registered divergences |
| `better` | `fix` divergences with stance `keep` whose pinning test passes, plus every measure tied to a declared motive where the ratio is under 1 |
| `worse` | failed targets, and motive measures with a ratio of 1 or more |

It exits 0 when `as_good` is true and `worse` is empty.

The measures tied to each motive: `size` is judged by `import_rss_mb`,
`installed_mb` and `exclusive_deps`; `speed` by `import_ms` and
`modules_loaded`; `security` by `exclusive_deps`. The other motives have
no measure and are argued in the scope doc's prose.

## Forks

A fork you keep changing cannot be merged with its upstream, and should
not pretend to be. knork replaces the merge with a recorded stance on
each piece of upstream functionality. The cost is keeping those stances.

The reference case is bq, a fork of LaunchPlatform/bq used by two
applications. At the time of writing it is 18 commits ahead of the
upstream and 21 behind. The owner has declined the upstream's asyncio
migration and wants its SIGTERM drain. The worked example is
examples/bq-fork/.

### Base and pin

A fork has two recorded upstream commits. The base is the commit its
tree started from; it moves only when the owner says the fork point has
moved. The pin is how far the upstream has been read: every change up to
it has a ledger line. The base is what the fork's tree is compared with;
the pin is where the next sync starts.

### Drift is computed

`knork drift` compares the fork's files in scope with the upstream's at
the base and reports each as identical, modified, removed or added.
Nobody registers the fork's own changes by hand, so the report cannot
fall behind the code. The owner's changes get `DIVERGENCES.md` entries
by theme (one entry for a hardening pass, not one per file), and drift
shows which changed files no entry covers.

### The unit is a topic

Upstream commits are not assessed one by one. A topic is a named piece
of upstream functionality, such as "asyncio workers" or "SIGTERM drain".
It is an entry in `DIVERGENCES.md`, and upstream commits point at it
through the ledger's `divergence` key. A later commit that continues a
decided topic is filed under it and not argued again.

`knork changes` attaches evidence to each commit: whether its patch
applies to the fork's tree (`clean`, `present`, `conflict`), which of
its files the fork has changed, and which entries cover them. The
evidence is about patches. It does not say the change works; nothing is
run.

### Stances

| Stance | Meaning |
|---|---|
| `undecided` | Nobody has decided yet |
| `keep` | The difference stays |
| `take` | The owner wants the upstream's side; skill mode `adopt` ports it |
| `retired` | The difference is gone |

The agent proposes a stance (`Proposed:`). Only the owner decides it
(`Stance:` with `Decided:`). CI never decides. Under the `watch` preset
a sync files every change under a topic and ports nothing unasked;
security changes still stop for review.

### What verification means

A fork and its upstream import under one name, so there is no baseline
and no ratio. A fork is held to three things:

- its own check passes (`knork verify`);
- every upstream test it changed or dropped has a recorded reason; a
  test file it still holds unchanged is `kept` and needs none
  (`knork tests status`, which `knork verify` runs);
- every upstream change since the pin has a recorded stance
  (`knork lock bump` refuses to move the pin past a change with no
  ledger line).

## How the documents are built

A knork is run by agents that start each session knowing nothing. The
documents under `.knork/<name>/` are therefore built by the rules of
harness engineering (https://github.com/lopopolo/harness-engineering).
Its dependency-ownership record
(https://github.com/lopopolo/harness-engineering/blob/trunk/docs/durable-systems/dependency-ownership.md)
states what a decision to own or fork a dependency has to write down:
the capability required, the trust basis, the update policy, the cost of
forking, and the evidence that will detect a bad update or a local
regression. The scope doc is that record.

| Rule | Where it shows up in a knork |
|---|---|
| A short map that routes to detail | `README.md` in the directory: the loop, the files, the routes. `DIVERGENCES.md` is an index of short entries; nuance goes to `divergences/` |
| One owner for each fact | Values live only in the Contract. `README.md` is generated from it by `knork index --write`, and `knork validate` rejects a copy that differs |
| A recorded commit for anything that can go stale | `Checked` on each `DIVERGENCES.md` entry (`knork validate` warns when files under its `Paths` changed since), `cited_at` on ledger lines, `commit` in `inventory.json`, the pin and the base in `lock.toml` |
| Decisions kept so they are not argued twice | A stance with a `Decided` line on every entry, `Revisit` for what would reopen it, the `## Amendments` log, and entries that are retired, never deleted |

Two more of its rules apply to what agents write:

- Evidence says what it did not establish. A brief and a divergence
  detail file each have a "Not established" section: what was not run,
  not read, or only inferred.
- Agent output is a candidate until a person approves it. An agent
  writes `Proposed`; only the owner writes `Decided`.

Precedents for carrying changes on top of an upstream with a record per
change: Debian DEP-3 patch headers
(https://dep-team.pages.debian.net/deps/dep3/), which give each patch a
description, an origin and whether it was forwarded upstream; and
Electron's patch workflow
(https://github.com/electron/electron/blob/main/docs/development/patches.md),
which keeps its changes to Chromium and Node as a patch series, each
patch carrying its reason.

## Lifecycle

One skill, run by hand or by CI, with six modes: `scope`, `amend`,
`sync`, `adopt`, `cutover`, `status`. The CLI does the measuring and the
bookkeeping; the skill does the reading, porting and writing.

1. **Evidence.** Skill mode `scope` writes the tools for the language at
   hand in a scratch directory, then runs `knork coupling`,
   `knork inventory` (the static pass, then the runtime pass),
   `knork churn` and `knork measure` before the interview's questions. A
   `stop` verdict from coupling holds everything: each co-dependent needs
   a way out first, and a framework ends it here.
2. **Tradeoff.** `knork tradeoff` prints the sheet: what it buys, what it
   costs, and the sentence "this is more work than a dependency; you will
   own every line in scope". The skill adds what building it takes. The
   user answers go, or not now. "Not now"
   ends with nothing written.
3. **Interview.** Skill mode `scope` continues with five short rounds:
   why and exit; surface; references and verification; pace;
   publication. Before each question it states the evidence and its
   proposed answer. It ends with a read-back of `SCOPE.md`, writes
   `.knork/<name>/` and runs `knork validate`. Later changes to the
   contract go through skill mode `amend`, which appends a dated line to
   `## Amendments`. That log is the brake on scope creep.
4. **Stages.** The derived library moves through `baseline`, `oracle`,
   `shadow`, `cutover` and `detached`. Each has an exit test run by
   `knork validate`, `knork tests status`, `knork verify` or
   `knork coupling`.
5. **Sync.** Skill mode `sync`, by hand or in CI with `KNORK_CI=1`.
   `knork changes` and `knork advisories` produce the candidates; the
   agent classifies each with a citation; the maturity gate and the
   policy decide between porting, holding and writing a brief; each
   result is recorded with `knork ledger add` and `knork tests add`;
   `knork lock bump` moves the pin; `knork measure` and
   `knork tradeoff --write` refresh the scope doc.
6. **Adopt.** Skill mode `adopt`, when the user needs new functionality.
   It checks the scope doc, then the tracked upstreams, then looks wider,
   asks the plain-dependency question, and writes an adoption brief. On
   approval the change goes in through `amend`.
7. **Cutover.** Skill mode `cutover` moves an application onto a derived
   library that exists: the guard first, per lockfile, then the figures
   before, the gaps between what the application uses and what the
   library has, how the application gets the library, the port, and the
   same figures after.
8. **Exit.** `knork status` runs the exit probes on every sync. A met
   `rejoin` condition is the first line of the sync summary and gets a
   brief. Skill mode `status` reports the same on request.

A sync never files or drafts anything for an upstream. Where the upstream
looks wrong against a `spec` upstream, the derived library records a
`fix` divergence with its test, the summary lists it, and a person
decides whether it is worth reporting.

## When not to

Do not knork a dependency when the coupling guard says `stop`:

- `co_dependents` is non-empty. Other installed packages depend on the
  upstream, so it stays installed whatever you derive, and size, speed
  and security motives are not met. Settle that first: upgrade the other
  package to a release that no longer needs the upstream (often enough on
  its own), knork it too, or drop it. Accept it only when control or the
  API is the reason, and expect no megabytes back.
- `inversion >= 10`. The upstream is a framework that calls your code.

The alternatives, in this order:

1. Pin exactly and add a release cooldown.
2. Send the fix upstream.
3. Isolate the cost (lazy import, separate process).
4. Vendor a subset with a patch series.
5. Derive one leaf piece and keep the framework.

Precedent for the guard: Fedora's "staying close to upstream",
https://docs.fedoraproject.org/en-US/package-maintainers/Staying_Close_to_Upstream_Projects/.

The same question applies when adding a capability. When a small,
healthy package covers the need and none of the user's motive reasons
(D1) applies to it, the skill recommends depending on it and stops.

And when the tradeoff sheet does not show something concrete bought,
answer "not now". Nothing is written.

## The commons problem

A derived library keeps drawing on an upstream's work (changelog, fixes,
tests) while removing every signal that upstream gets from a user:
downloads, issues, patches, pressure to fund it. Koren et al., "Vibe
Coding Kills Open Source", https://arxiv.org/abs/2601.15494, model that
loss of engagement.

The proposed answer is a split note an author may choose to publish and
a registry that aggregates them, so maintainers can see why users leave,
which subset they use, and what would bring them back. It is
specification only. Nothing in the CLI or skill implements it in v0. See
[the registry spec](registry-spec.md).

Two things do exist in v0. `SCOPE.md` names every upstream and its
license. The sync summary shows the upstream's funding link when its repo
has `.github/FUNDING.yml`.

## Name

On 2026-12-17 `knork` is free on PyPI and crates.io
(`https://pypi.org/pypi/knork/json` and
`https://crates.io/api/v1/crates/knork` return 404). npm has an unrelated
forwarding package last published in 2022. KNORK is a registered flatware
trademark (https://www.knork.net/), a different class of goods; this
project is unrelated to it.
