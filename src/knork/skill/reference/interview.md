# Interview (modes `scope` and `amend`)

Produces `.knork/<name>/` for one dependency. Twelve steps, in order.
Steps 1 to 5 are evidence and run before the first question. The user
never inventories anything by hand: you measure, show the result, propose
an answer, and the user confirms or corrects.

Question protocol, for every question below: first state the evidence and
your proposed answer in prose; then ask, using the harness's question tool
where one exists. One round at a time. Do not ask what a command can
answer.

The user has not read these files. The first time one of knork's own
terms appears in a question, say what it means there, in these words:

| Term | What to say |
|---|---|
| `used` | you call this today; it is built and held to the upstream's behavior |
| `reserved` | you don't use it yet but expect to; knork watches upstream changes to it and builds nothing |
| `keep` | this difference from the upstream stays |
| `take` | you want the upstream's version; it gets ported |
| `retired` | no longer a difference; the entry stays on file, closed |
| `anchor` | the upstream whose behavior and history this library follows |
| `oracle` | what the new code is compared against to say it is right, here the upstream itself |
| `brief` | a short decision document for you; no code changes until you answer it |
| `soak` | how long an upstream change has to be out before knork takes it |
| `pin` | the upstream commit this library has been read up to |
| `floor` | the same measure for the dependencies the new library needs anyway; it cannot get below this |

With canned answers (`KNORK_ANSWERS`, or an answers file named in the
request) nothing is asked: read [answers.md](answers.md) first. Every
"ask" and "the user confirms" below then means "take it from the file".

Evidence comes from tools you write for the language being knorked. Read
[evidence.md](evidence.md) before step 1: it has the four formats, what
knork rejects, and starting points per language.

Steps 1 to 5 write nothing in the repository. They work in one scratch
directory outside it, `<scratch>`: a new directory under the system temp
directory (`mktemp -d`), or `[interview].scratch` from an answers file.
The names in it are fixed:

| Path | Holds |
|---|---|
| `<scratch>/tools/` | the tools you write (or the Python recipes, copied) |
| `<scratch>/coupling.json` | step 1 |
| `<scratch>/inventory.json` | step 2 |
| `<scratch>/churn.json` | step 3 |
| `<scratch>/measures.toml`, `<scratch>/measure.json` | step 4 |

Run every `knork` command from the repository root (for an application
in a subdirectory of a larger repository: the directory with its manifest
and lockfile). Other placeholders: `<eco:name>` is the OSV ecosystem and
package (`PyPI:litellm`, `npm:uqr`); `<id>` is the upstream's id, the
package's name unless the user gives another.

Before step 1, settle what is being built and which kind it is. The
kinds: an existing dependency being cut down (`kind = "replace"`, the
default and the rest of this file), a new library or program built from
references, including a port to another language
(`kind = "synthetic"`, see the variant near the end), or a fork of the
upstream that the user keeps changing (`kind = "fork"`: follow
[fork.md](fork.md), section Scope). Evidence first, per the question
protocol:

- **(a) Application or standalone.** If the request leaves it open, ask
  whether the knork serves a named application (its repository is where
  coupling, inventory and measures run) or stands alone. Standalone
  means `kind = "synthetic"`: step 2 is skipped, the user names the
  capabilities, and measures run in clean venvs
  ([evidence.md](evidence.md), the venv recipe). Step 1 is not skipped:
  a library built on its own is still built for some application, and
  what else that application installs decides whether it gains anything.
  See "Standalone: find the applications" below.
- **(b) Where the upstream's cost sits.** For an existing package,
  before settling the kind, measure and show: the package's own
  installed size, split by its five largest top-level subdirectories;
  its exclusive dependency closure (count and size); native or bundled
  artifacts (files over 1 MB); and whether the capabilities in scope
  import the large parts. The rule: when the cost is mostly the
  in-scope code itself and its dependencies are few, fork-and-strip
  (`kind = "fork"`) is cheaper. When the cost is mostly in
  dependencies, in out-of-scope parts the in-scope code still loads, or
  in native or bundled parts, rewrite (`replace` or `synthetic`,
  transform `adapt`). For litellm 1.113.3, deleting every other provider
  would save about 3.5% of installed size: the cost sat in a 59 MB Rust
  bridge, a 51 MB proxy and 55 dependencies.
- **(c) State the choice.** Say in one paragraph which kind and why not
  the other two, even when the request already implies the kind.

### Standalone: find the applications

1. Ask before looking, in these terms: "I can look for your own
   applications that have `<package>` installed. I would read lockfiles
   under your home directory and nothing else, and nothing leaves this
   machine. May I?"
2. On yes, run the finder (Python 3.11 or later, whatever language is
   being knorked):

   ```sh
   python3 <this skill>/recipes/python/find_apps.py --package <eco:name> > <scratch>/apps.json
   ```

   It reads poetry.lock, uv.lock and package-lock.json. For another
   lockfile format, or on no, ask the user to name the applications.
3. Show the result as a table: application, version of the upstream,
   also required by (`co_dependents`). Leave out checkouts that are not
   the user's own work. Ask which applications this library is for.
4. Run step 1 once per chosen lockfile, from that application's
   directory, with the results in `<scratch>/coupling-<app>.json`. A
   `stop` in any of them is handled as step 1 says, per application.
5. No application at all: go on, and write under `## Risk record` that
   coupling is unchecked and what that leaves open (whether any
   application that adopts this library gets rid of the upstream).

A public library's scope doc names no private application. Record the
applications there as "the first application" and so on, and leave
`[tools].coupling` out unless its path and output can be public.

## 1. Coupling

Write `<scratch>/tools/coupling.<ext>`: a command that prints the
coupling facts for the package ([evidence.md](evidence.md), section 2).
Then:

```sh
knork coupling --cmd "<command>" > <scratch>/coupling.json
```

Exit code 0 is `go`, 10 is `caution`, 20 is `stop`; all three print the
result, and 10 and 20 are verdicts, not failures. Exit 1 means the facts
were refused: fix the tool. Two lockfiles in one directory are refused
until `--lock` names the one that is installed. Show the user the
verdict, `fired`, `co_dependents`, the `importers` count, `inversion`
and `type_leak`.
`dependents_global` is informational.

| Verdict | Rule (first match wins) |
|---|---|
| `stop` | a co-dependent has no recorded way out (`undecided`; before a Contract exists, that is all of them), or `inversion >= 10` |
| `caution` | co-dependents, all with a way out; or `importers > 10`, or `inversion` is 1 to 9, or `type_leak` is non-empty |
| `go` | otherwise |

On `stop`, name the signal that fired and what it means, and run nothing
else until it is settled.

**Co-dependents.** Another installed package requires the upstream, so
the upstream stays installed whatever you derive, and size, speed and
security motives are not met. Knorking does not change that; only the
other package can. One co-dependent at a time, show:

- its version, its constraint on the upstream (`requires`), which of the
  application's own dependencies bring it in (`via`), and how many
  first-party files import it (`importers`; `null` means not found under
  that name, so look). When `via` is only the upstream itself, the
  package leaves with it: say so and treat it as `drop`;
- what upgrading takes. `upgrade` is `available`: name `free_since`, the
  first release that no longer requires the upstream, read the release
  notes between the locked version and that one, and list what breaks in
  the files that import it. `none`: the newest release still requires
  it. `unknown`: it was not looked up; look before you ask.

Then ask for a way out, in this order:

1. **Upgrade it.** Done and verified before the knork, as its own piece
   of work: rerun the guard after it, and ask whether the knork is still
   needed, since the reason for it may be gone. When the user wants to
   go on before the upgrade lands, the decision is recorded, and
   `detached` waits for it.
2. **Knork it too.** Its own scope, its own tests to triage, its own
   upkeep. Say the size of what the application uses of it.
3. **Drop it.** The application stops using it: say which files change.
4. **Accept it.** The upstream stays installed in this application. Say
   in one sentence what is then not met (size, speed, security) and what
   is left as a reason (control, api-fit), and take the reason in the
   user's words.

**No step after this one runs until every co-dependent has an answer.**
The answers go in the Contract at the write step, one table each, and
under `## Risk record` in prose:

```toml
[[co_dependent]]
name = "dspy"
way_out = "upgrade"             # upgrade | knork | drop | accept
decided = "2026-12-22 @mahmoud"
note = "3.5 drops litellm"      # optional
```

From then on `knork coupling` is `caution` while the package is there,
`stop` again when a new one appears. No answer ends the interview with
nothing written.

**`inversion >= 10`** means the upstream is a framework that calls the
user's code. End the interview with nothing written, unless the user
explicitly overrides. An override and its reason go under
`## Risk record` in the scope doc, in the user's words.

For either signal, also name what can be done without a knork:

1. Pin exactly and add a release cooldown.
2. Send the fix upstream.
3. Isolate the cost (lazy import, separate process).
4. Vendor a subset with a patch series.
5. Derive one leaf piece and keep the framework.

On `caution`: show which signal fired, state it as a cost, and continue.
`importers` is a cost signal only: nothing restricts which files may
import the derived library.

Precedent for this guard: Fedora, "Staying close to upstream projects",
https://docs.fedoraproject.org/en-US/package-maintainers/Staying_Close_to_Upstream_Projects/

## 2. Inventory

Write `<scratch>/tools/inventory.<ext>`: a command that prints what the
application uses of the upstream ([evidence.md](evidence.md), section 1).
Static pass first:

```sh
knork inventory --cmd "<command>" > <scratch>/inventory.json
```

knork checks every path and line the tool prints against the files here;
a refusal names the first thing wrong. Fix the tool and rerun.

Then the runtime pass, whenever the application has a test command.
Static results miss runtime dispatch (litellm picks provider code from a
model string; a bundler resolves a plugin by name), so this pass is part
of the interview and is not optional when tests exist and the language
has a coverage tool. Run the application's tests under coverage in the
environment the application runs in, have the tool read the report and
print `executed`, and run the same `knork inventory --cmd` again with the
flag that names the report. If the pass cannot be made (no tests, no
coverage for upstream files in this toolchain), say so and record it
under `## Risk record`.

Read the output:

- `files`: first-party files using the upstream.
- `symbols.<name>.calls[]`: `path`, `line`, `args`, `spread`. When
  `spread` is true the call passes arguments the tool could not list;
  read the code that builds them and list the keys they can hold.
- `symbols.<name>.refs[]`: non-call references (re-exports, type
  annotations, names passed as arguments).
- `executed`: upstream files and line counts run under the app's tests;
  `null` without the runtime pass.

Group the results into proposed capabilities. Each capability gets a
dotted name (`chat.json_schema`, `stt`, `pricing`, `encode`), its call
sites as `path:line`, and the upstream paths behind it (from
`executed.files`, else from reading the upstream's source layout for the
called symbols). Show the user the grouping as a table: capability, call
sites, upstream paths. Do not ask yet.

## 3. Churn

No contract exists yet, so use the form that takes a URL and a pin. The
URL is the upstream's source repository (from the package's metadata).
The pin is the tag of the installed version (`version` in the coupling
output; most projects tag it `v<version>`).

```sh
knork churn --url <upstream git url> --pin <tag> \
  --inventory <scratch>/inventory.json > <scratch>/churn.json
```

Areas are the upstream directories three levels deep that hold the files
the inventory saw executed. There is one area, the whole repository
(`**`), when there was no runtime pass, when it ran no upstream line, or
when the executed files are built files the repository does not hold (an
npm package's `dist/`). Then narrow it yourself: find the source files
behind the symbols in use and count their commits in the cached clone
(`git log` on those paths). Map each area to the proposed capability it
backs and show, per capability: `commits_6mo`, `commits_12mo`,
`commits_since_pin`, `authors_90d`; overall: `releases_per_month` and
`last_release`. `test_files` is 0 in this form, since no test globs exist
before a Contract: count the upstream's test files for the areas in use
yourself.

Add a trajectory note yourself: read the upstream's last three release
notes and say whether they announce a rewrite, a relicense, or a
deprecation of the areas in use.

## 4. Baseline measures

Choose measures from what the user said they want to buy
([evidence.md](evidence.md), section 3): installed or bundle size for
`size`, import, startup or build time for `speed`, the dependencies
nothing else needs for `security`. Write the tools that print each one,
then declare them, with `upstream` commands only (nothing derived exists
yet):

```toml
# <scratch>/measures.toml
[[measure]]
name = "installed_kb"
unit = "installed size with exclusive dependencies, kB"
motives = ["size"]
upstream = "<command whose last stdout line is the number>"
```

```sh
knork measure --measures <scratch>/measures.toml > <scratch>/measure.json
```

Show each measure's upstream value. A null with a line under `errors`
means the command failed: fix it and rerun, since the baseline is taken
once. Take at least one measure for each declared reason that can be
measured. No line-count measure: do not add one.

Then measure the floor: the same measures for an environment holding
only the runtime dependencies the derived library will need (Python:
`venv.py <deps>` from the recipes, measuring an import of those
modules). Declare these as `upstream` commands in `<scratch>/floor.toml`
and run `knork measure --measures <scratch>/floor.toml >
<scratch>/floor.json`, which writes nothing. Show each floor ratio
(floor / upstream): no derived library can go below it.

## 5. Tradeoff sheet

```sh
knork tradeoff --inventory <scratch>/inventory.json \
  --scorecard <scratch>/measure.json --churn <scratch>/churn.json
```

This prints Markdown: a Buys table (measure, upstream, derived or target,
ratio) and a Costs list (in-scope upstream commits a month, upstream test
files in scope, releases a month). Show it whole, then say this sentence
verbatim:

> This is more work than a dependency; you will own every line in scope.

That is the upkeep. Beside it give what building it takes, before
asking:

- upstream tests in scope (from step 3) times about $0.035 each to
  triage and port, plus the code and its integration;
- the reference, stated as one build and not a rate: literllm, an API
  client cut from litellm, took $177 at the harness's token prices and
  about 2.5 hours. Of that, 3,146 tests triaged were $111, four
  providers $36, and the main session $30. Its scope doc took $12 more.

When a co-dependent was accepted, repeat here what the application will
not gain.

Ask: go, or not now. "Not now" ends the interview with nothing written in
the repository; the scratch directory stays.

## 6. Round 1: why and exit (D1, D3)

- **Reasons.** Enum: `size`, `speed`, `security`, `control`, `license`,
  `language`, `api-fit`, `abandoned`. Preselect from the measures: `size`
  when installed size, bundle size, memory or exclusive dependencies are
  the cost the user named or the largest figures on the sheet; `speed`
  when import, startup or build time is. Preselect nothing else; the user
  adds the rest. At least one.
- **Motive sentence.** Ask for one sentence in the user's words on what
  this buys. Store it verbatim as `[motive].note`.
- **Rejoin.** "What would the upstream have to ship for you to come
  back?" Propose a condition in terms of the measured figures (for
  example, a core distribution that imports under a stated time and
  memory). Where a shell command can test it, propose a `probe` (exit 0
  means met).
- **Detach.** "What would make you stop following it?" Propose from the
  trajectory note (relicense, rewrite of the mapped areas, abandonment).

The contract needs at least one `rejoin` and one `detach` entry.
Optionally propose `[[target]]` entries: a `max_ratio` (derived over
upstream) for a declared measure tied to a chosen reason. Propose one
only beside its floor ratio from step 4: never below the floor, and say
the headroom (target / floor) in the same sentence. Record the floor
figures in the prose of `## Tradeoff`. Skip when the user has no figure
in mind.

## 7. Round 2: surface (D6, D7, D8)

- **Used capabilities.** Show the step 2 grouping; the user confirms,
  renames, merges or splits. These are held to verification.
- **Reserved capabilities.** Propose from upstream areas next to the
  used paths (sibling directories, parameters of the called functions the
  app does not pass yet). Ask: "anything here you expect to want soon?"
  Each one needs a `why`: the expected use. Reserved capabilities are
  tracked, not built. Default: none. With checkboxes, say what each state
  does: checked, its upstream changes are listed in every sync and
  nothing is built; unchecked, it is neither watched nor built. Neither
  one builds it: that is what `used` means.
- **Exclusions.** Propose from upstream areas that no import and no
  executed line reaches, each with a reason. A subdirectory under a
  different license from the rest of the upstream goes here. For each
  proposed exclusion area, name its five largest or most-used items (for
  a plugin or integration directory, the integrations themselves) and ask
  whether any should be carved out as a used or reserved capability.
- **Data files.** Show upstream data files the app's code path reads
  (price maps, lists), detected from `executed` and from the non-code
  files the inventoried code opens. These are synced verbatim, not ported.
  Propose a local path and a `validate` command for each.

## 8. Round 3: references and verification (D9, D10, D11)

- **Roles.** Enum: `anchor`, `inspiration`, `spec`, `data`, `oracle`.
  Proposal: the installed upstream gets `anchor` and `oracle`, plus
  `data` when step 7 found data files; official API or format docs get a
  separate `[[upstream]]` with `kind = "docs"`, role `spec`,
  `precedence = 1`. Lower precedence wins a conflict; the installed
  upstream takes 2.
- **License.** Read the upstream's license file and record the SPDX id.
  Do not rely on a hosting site's summary field.
- **Transform, per capability.** Enum: `mirror` (1:1 structural port),
  `adapt` (same behavior, our shape), `reimagine` (same goal, own
  design). Default `adapt`. Propose `mirror` for a language port or a
  fork with shared history, where a port tries `git cherry-pick` first.
- **Path map, per capability.** Upstream `code` globs and `tests` globs
  from step 2 and from the upstream tree at the pin. Check that each glob
  matches files at the pin. `local` stays empty until the `shadow` stage.
- **Level.** Enum: `wire`, `api`, `behavior`. Default `wire` for network
  clients, else `behavior`.
- **Oracles.** Enum: `ported-tests`, `differential`, `cassettes`.
  Default `ported-tests` and `differential`; add `cassettes` when
  recorded HTTP fixtures exist in the app. `oracle_isolated = true` by
  default: the upstream runs only in a job that holds no secrets.

State the standard once in this round: at least as good as the upstream
on everything in scope, and better on the declared motives, checked by
ported upstream tests, a differential run against the upstream, and the
scorecard.

## 9. Round 4: pace (D13, D14, D15)

Show this table (`action/soak_days[/min_releases]`) and ask for a preset.
Default `balanced`.

| Class | conservative | balanced | eager |
|---|---|---|---|
| security | pr/0 | pr/0 | auto/0 |
| bugfix | pr/14 | auto/7 | auto/3 |
| data | pr/7 | auto/3 | auto/1 |
| perf | brief/30 | pr/14 | auto/7 |
| deprecation | brief/0 | brief/0 | pr/0 |
| feature | brief/90/3 | brief/30/2 | pr/14/1 |
| breaking | brief/0 | brief/0 | brief/0 |
| internal | ignore | ignore | ignore |

Explain the four actions in one line each: `auto` ports, verifies and
commits without a question; `pr` ports and verifies, then stops for
review; `brief` writes a decision doc and changes no code; `ignore`
ports nothing and writes no brief. Per-class overrides are possible
(`[policy.<class>]` with `action`, `soak_days`, `min_releases`); offer
them only if the user objects to a cell.

Then ask, with the churn figures from step 3 beside each proposal:

- **Schedule.** `daily`, `weekly`, `monthly`, `manual`. Default `weekly`.
- **Spend cap per run** (`max_run_usd`). Ask; propose 5.
- **Largest automatic diff** (`max_auto_lines`). Propose 80. A larger
  port is downgraded from `auto` to `pr`.
- **Lag targets** (`lag_days`). Propose `security = 2`, `bugfix = 30`.
- **Reviewers.** Handles for `[cadence].review`.

The three numeric proposals are the values in the spec's sample contract,
offered as starting points.

## 10. Round 5: publication (D18)

Ask: "Will this code ever leave your servers?" Default `internal`.

| Value | Meaning |
|---|---|
| `internal` | runs only on your servers |
| `shipped` | inside something users receive: an app bundle, client-side code, an image handed to customers |
| `published` | the derived library itself is released |

The upstream license is recorded, never a gate. Show a license note in
two cases only, the same two `knork validate` warns about: a GPL, LGPL or
MPL upstream with `distribution` other than `internal`; an AGPL or SSPL
upstream at any setting, since those count serving over a network as
distribution.

`shipped` or `published`: the README banner and LICENSE attribution in
[readme-banner.md](readme-banner.md) are part of the write step.

## 11. Read-back and write

Render the full `SCOPE.md` from
[scope-template.md](scope-template.md): the twelve headings in order, the
reasons in prose, the values only in the Contract block, `stage =
"baseline"`. Show it. The user approves or edits. The template ends with
an optional `[meta]` table: put there what is worth recording and has no
key of its own (the model that ran the interview, who reviewed the scope
doc), or leave it empty. knork never reads it. Then write, in this
order:

1. `.knork/<name>/tools/`: move the tools from `<scratch>/tools/`. From
   here on they are part of the repository: committed, run from the
   repository root, and replaceable.
2. `.knork/<name>/SCOPE.md`, with both generated-block marker pairs in
   place and a placeholder line between each. In its Contract, record
   the commands as they are typed from the repository root, with the
   tools' new paths: `[tools].inventory` (required for
   `kind = "replace"`), `[tools].coupling`, one `[[co_dependent]]` table
   per way out decided in step 1, `[tools].tests` when upstream
   test files will be recorded test by test, and the `[[measure]]`
   tables from `<scratch>/measures.toml`, each now with the `derived`
   command that measures the same quantity for the derived library
   (it fails until that code exists; that is expected).
3. `.knork/<name>/DIVERGENCES.md`: the header `# <name> divergences`,
   then one entry for each intended difference the user approved in the
   read-back (an exclusion is an `omit`), written `Stance: keep` with
   `Decided: <today> <who approved>`, `Test: none yet` and
   `Checked: none`. The entry format is in SKILL.md. Anything you would
   add that the user did not approve is `Stance: undecided` with
   `Proposed:`. `knork validate` warns about `Checked: none` until the
   directory is committed and you run
   `knork divergences check --stale`.
4. `.knork/<name>/ledger.jsonl` and `.knork/<name>/tests.jsonl`, both
   empty. Every later line goes in through the CLI.
5. `.knork/<name>/briefs/`, empty.
6. `lock.toml`, one command per upstream, pinned to the installed
   version's tag (a `docs` upstream takes no `--to`):

   ```sh
   knork lock bump --dir .knork/<name> --upstream <id> --to <tag>
   knork lock bump --dir .knork/<name> --upstream <docs id>
   ```

7. `inventory.json`, from the recorded command (it runs
   `[tools].inventory`; when the runtime pass needs a report, the
   recorded command names it or makes it):

   ```sh
   knork inventory --dir .knork/<name>
   ```

8. The baseline in `scorecard.json`. The first run stored is the
   baseline, so run this before any derived code exists:

   ```sh
   knork measure --dir .knork/<name>
   ```

9. The generated blocks in `SCOPE.md`, and the generated files of the
   directory (`README.md`, rendered from the Contract; `.gitignore`,
   which ignores `.cache/`; `.gitattributes`, which merges the three logs
   line by line). Never write those three by hand:

   ```sh
   knork tradeoff --write --dir .knork/<name>
   knork index --write --dir .knork/<name>
   ```

10. The check. Fix every problem line it prints and rerun until it exits
   0; report warnings to the user.

   ```sh
   knork validate --dir .knork/<name>
   ```

11. When `distribution` is `shipped` or `published`: the banner at the
   top of the derived library's README and the LICENSE attribution, per
   [readme-banner.md](readme-banner.md).
12. `knork log add --json '{"action": "scope", …}'` (SKILL.md, hard
   rule 13).

A tool that worked from the scratch directory and fails from its new
place has a path in it that moved: fix the tool, not the output.

`baseline` is complete when `knork validate` passes and `scorecard.json`
has a baseline. Tell the user the stages ahead and each exit test:

| Stage | State | Exit test |
|---|---|---|
| `baseline` | scope doc, inventory, upstream measures; no code | `knork validate` passes and `scorecard.json` has a baseline |
| `oracle` | upstream tests in scope are triaged; the differential corpus (one case per inventoried call shape) is recorded from the upstream | `knork tests status` shows no untriaged test for a `used` capability |
| `shadow` | the derived library exists and is verified beside the upstream, which still serves | `knork verify` reports `as_good: true` |
| `cutover` | the application uses the derived library; the upstream is still installed | `check` passes; `knork verify` reports `worse: []` |
| `detached` | the upstream is out of the runtime dependencies (kept as a test-only oracle when `oracle` lists `differential`) | `knork coupling` (it runs `[tools].coupling`) lists no co-dependents, and no importer of the upstream outside `test_importers` |

Every stage before `detached` is reversible by deleting the derived
library. Moving `stage` forward is an amendment. With a co-dependent
whose way out is `accept`, the stage stays `cutover`: the upstream is
still installed.

Getting to `cutover` is mode `cutover`: [cutover.md](cutover.md). It also
has the ways an application can get the library (a vendored copy, a
pinned git dependency, a submodule, a wheel on a release, a private
index); a library with its own repository needs one of them chosen.

## 12. Offer, never do unasked

1. `knork setup --repo`: copies the skill into `.agents/skills/knork`,
   needed for CI.
2. The workflow in [../ci/github-workflow.yml](../ci/github-workflow.yml),
   copied to `.github/workflows/knork-sync.yml` with `<name>` and
   `<max_run_usd>` filled in.

Run either only when the user says yes.

## Variant: `kind = "synthetic"`

A library or program built from references has no existing dependency to
inventory: no `[tools].inventory`, no `inventory.json`. Step 1 runs once
per application the library is for ("Standalone: find the applications",
above), when an upstream it would take the place of is installed there.
`[tools].coupling` may record that command, when there is one application
and its path can be in the Contract. Steps 2 to 5 are replaced by:

1. The user names the capabilities.
2. Propose references as in [adopt.md](adopt.md) step 4: search package
   registries, GitHub and specs; shortlist at most three per capability;
   for each run `knork churn --url <url> --pin <tag>`, read the license,
   and note how separable the capability is and whether it has portable
   tests.
3. The tradeoff sheet, from the anchor's churn
   (`knork churn --url <url> --pin <ref> > <scratch>/churn.json`):

   ```sh
   knork tradeoff --churn <scratch>/churn.json
   ```

   It shows costs only: there is no baseline to compare against. When a
   reference can be measured where the derived library will run, declare
   `[[measure]]` tables with an `upstream` command for it, as in step 4,
   and add `--scorecard <scratch>/measure.json`. Measure the floor as in
   step 4.

Rounds 1 to 5 then run as above. The stage starts at `oracle` when an
anchor has tests to triage, otherwise at `shadow`.

Applications and ports to another language are this variant. When the
upstream is a program that is run and not a library that is imported, or
the derived library is the same code in another language (motive
`language`), see [evidence.md](evidence.md), "Applications, and upstreams
that are run":

- The anchor is the upstream's repository; its roles are `anchor` and
  `oracle`. Map each capability to the upstream files that implement it
  and the upstream test files that pin it.
- Upstream tests in scope are ported into the target language's test
  runner, one ported file per upstream file where that reads well, and
  each is recorded with `knork tests add` (`ported` with `local`, or
  `not_applicable` or `skipped` with a reason). Record whole files unless
  `[tools].tests` can list the upstream language's tests.
- `check` runs the target language's test runner (`bun test`,
  `go test ./...`, `cargo test`), and those tests include the
  differential cases when `oracle` lists `differential`: the same input
  through the upstream and through the derived code, compared on what
  can be observed. Where the upstream is installed on the machine that
  runs `check`, the differential test may call it directly.
- The transform is `mirror` when the port keeps the upstream's
  structure, `adapt` otherwise.
- `knork verify` passing is the bar: `check` exits 0, no upstream test in
  scope is untriaged, and no declared measure is worse.

To build a `synthetic` library in the same run that scopes it (the
request says so, or names a finished state): after the write step, triage
and port the tests ([adopt.md](adopt.md), step 7, items 4 to 6), write
the code, run `knork verify`, and move `stage` forward by amendment as
each stage's exit test passes.

## Amend

`amend` is this interview restricted to the sections the user names. It
is the only path that edits the Contract block.

1. Read `SCOPE.md` and run `knork status` and `knork validate`.
2. Rerun the evidence that bears on the change: `knork inventory` and
   `knork churn` for a surface change; `knork measure` for a target or a
   new measure; `knork coupling` for a new upstream or a changed way out
   (`[[co_dependent]]`). A change to what a
   tool must find means changing the tool under `.knork/<name>/tools/`
   and, if its command changed, the `[tools]` or `[[measure]]` entry in
   the same amendment.
3. Ask only the questions of the rounds the change touches, under the
   question protocol above.
4. Show the exact Contract diff. On approval, edit the Contract block and
   the prose sections that give its reasons.
5. Append one dated line to `## Amendments`: what changed, why, who
   asked.
6. Run `knork tradeoff --write` and `knork index --write` (the README is
   rendered from the Contract, and `knork validate` refuses a stale one),
   then `knork validate`, then `knork log add` with `action` `amend`
   (`stage` when the amendment moves the stage).

Promoting a capability from `reserved` to `used`, or adding one, is
always an amendment: that log is the brake on scope creep. In CI
(`KNORK_CI=1`) no amendment happens; the need becomes a brief.
