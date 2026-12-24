# Forks (`kind = "fork"`)

A fork is a repository that started as the upstream's tree at one commit
and kept receiving its owner's changes. `.knork/<name>/` lives in the
fork's own repository. Run every command from the fork's root.

What differs from the other kinds:

| | `replace`, `synthetic` | `fork` |
|---|---|---|
| Stage | moves from `baseline` to `detached` | always `detached` |
| What is in scope | call sites in `inventory.json` | every mapped path; there is no inventory |
| The fork's own changes | n/a | computed by `knork drift`, never registered by hand |
| Unit of judgment | one upstream commit, cited to a call site | a topic: one entry in `DIVERGENCES.md` that commits point at |
| Default policy | `balanced` | `watch`: nothing is ported unasked |
| Baseline | the upstream, measured | none: `knork verify` judges the fork's own check and its records |
| Evidence tools | `[tools].inventory` (replace), `[[measure]]` with `upstream` and `derived` | no `[tools].inventory` or `.coupling`, and no `[[co_dependent]]`; a `[[measure]]` has `derived` only; `[tools].tests` as for any kind |

`lock.toml` holds two commits for the anchor upstream. `base` is the
upstream commit the fork's tree started from (drift and test triage
compare against it). `pin` is how far upstream history has been read
(`knork changes` lists what came after it). The first
`knork lock bump` sets both; later bumps move only the pin. `--base REF`
moves the base, after a real merge or rebase onto a newer upstream.

A topic is a named piece of upstream functionality ("asyncio workers",
"SIGTERM drain"). It is a `DIVERGENCES.md` entry of kind `omit`, and each
upstream commit that belongs to it gets a ledger line whose `divergence`
is the entry's id. The stance sits on the entry, so it is decided once
and every later commit on the topic inherits it.

| Stance | Meaning | Who writes it |
|---|---|---|
| `undecided` | found by a sync; carries the agent's `Proposed:` | the agent |
| `keep` | the difference stays (for an `omit`: declined) | the owner, with `Decided:` |
| `take` | wanted; `adopt` ports it | the owner, with `Decided:` |
| `retired` | no longer a difference; never deleted | whoever closed it, with `Retired:` |

An agent proposes a stance. Only the owner decides one. Under
`KNORK_CI=1` nothing is decided.

## Scope

Say the tradeoff first, in these terms: a fork you keep changing cannot
be merged. knork replaces merging with a recorded stance on each upstream
topic. The cost is keeping those stances: every upstream change in scope
gets read and filed, on every sync, for as long as the fork lives.

1. Find the fork point. `<default branch>` is the upstream's (`master`,
   `main`):

   ```sh
   git fetch --no-tags <upstream url> <default branch>
   git merge-base HEAD FETCH_HEAD
   ```

2. Ask, in one round, under the question protocol of
   [interview.md](interview.md): the motive and the two exits (what the
   upstream would have to do for the fork to rejoin; what would make the
   owner stop reading the upstream); the subscription (`watch`, the
   default, or `conservative` to have fixes proposed as pull requests);
   the cadence.
3. Write `.knork/<name>/SCOPE.md` from
   [scope-template.md](scope-template.md) with `kind = "fork"`,
   `stage = "detached"`, the fork's own `code` and `tests` globs, one
   `[[upstream]]` with the roles `anchor` and `oracle`, one
   `[[upstream.map]]` per capability with `transform = "mirror"` and maps
   by directory, and `lag_days = {}` under `watch`. Leave `[tools]` out,
   or give it only `tests` (the command that lists one upstream test
   file's tests, when files will be recorded test by test); a
   `[[measure]]`, if the owner wants one tracked, has a `derived` command
   and no `upstream`. Write
   `DIVERGENCES.md` with the header only, empty `ledger.jsonl` and
   `tests.jsonl`, and `briefs/`.
4. Pin and base:

   ```sh
   knork lock bump --upstream <id> --to <fork point>
   ```

5. The fork's own changes:

   ```sh
   knork drift
   ```

   Read it beside `git log <fork point>..HEAD`. Write one
   `DIVERGENCES.md` entry per theme of the owner's changes, not per file:
   kind `add` (the fork has something the upstream lacks), `fix` (the
   fork corrects the upstream) or `design` (the same thing, built
   differently). Give each `Paths:` covering its files and `Test:` naming
   a test in the fork that pins it. Anything already sent upstream gets
   `Offered: <the pull request or issue URL>`. Write them
   `Stance: undecided` with `Proposed: keep (…)`, show the list, and on
   the owner's confirmation set `Stance: keep` and
   `Decided: <date> <who>`. Every non-identical code file in the drift
   output should fall under some entry's `Paths`.
6. Upstream tests the fork changed or dropped:

   ```sh
   knork tests status
   ```

   A test file the fork still holds byte for byte counts as `kept` and
   needs nothing. For each file under `untriaged_files`, read the fork
   commit that changed or removed it and record why:

   ```sh
   knork tests add --json '{"upstream": "<id>", "test": "tests/unit/test_x.py", "status": "ported", "local": "tests/unit/test_x.py", "reason": "rewritten for the threaded worker in <commit>", "sha": "<base sha>"}'
   ```

   `ported` with `local` for a test the fork changed; `not_applicable`
   or `skipped` with a `reason` for one it dropped.
7. Finish:

   ```sh
   knork index --write
   knork tradeoff --write
   knork divergences check --id D1,D2,…
   knork validate
   ```

   `divergences check` needs the listed `Paths` committed: it records
   HEAD as the commit each entry was read against.
8. Run the first sync (below).

## Sync

1. `knork validate`. Exit 1 stops the run. A warning that an entry's
   `Paths` changed since it was checked means: reread that entry against
   the code before leaning on it, then
   `knork divergences check --id <id>`.
2. `knork drift`. A non-identical file under no entry's `Paths` is a
   change of the owner's that the register does not explain yet: add it
   to an entry or write one (step 5 of Scope).
3. `knork changes`, `knork advisories`, and the exit probes from
   `knork status`. Each candidate of the anchor upstream carries
   evidence against the fork's tree:

   | Key | Meaning |
   |---|---|
   | `applies` | `clean`: the commit's patch applies to the fork as it is. `present`: the fork already holds the change. `conflict`: it does not apply. `null`: the patch could not be produced |
   | `conflicts` | the files where it does not apply |
   | `overlaps` | the commit's files that the fork changed or removed since the base |
   | `divergences` | entries whose `Paths` cover a file of the commit |
   | `topic` | the entry its ledger line is filed under, if it has one |

   "Applies cleanly" is not "works": nothing here ran a test.
4. Group the candidates into topics. Read each one
   (`git --git-dir <git_dir> show <sha>`). When a commit continues an
   existing non-retired entry, it belongs to that entry. Otherwise write
   a new entry: kind `omit`, `Stance: undecided`,
   `Proposed: keep|take (<the reason, from the evidence>)`, `Why:` what
   the upstream added and what the fork has instead, `Paths:` the
   fork's files it would touch, `Test: none`, `Checked: none`. Write a
   Detail file from [divergence-template.md](divergence-template.md)
   when the topic has more than one workable option, overlaps a `keep`
   entry, is entangled with another topic, or the evidence is
   incomplete.
5. One ledger line per candidate, always with `sha` (the candidate's
   full sha) and `cites: []`. `capability` is the one of the candidate's
   `capabilities` most of its files fall under. `action` is `"digest"`
   when the line names a topic, else null:

   | Candidate | Verdict | `divergence` |
   |---|---|---|
   | belongs to a topic whose stance is `keep` | `diverged` | the topic |
   | belongs to a topic whose stance is `take` or `undecided` | `held`, `recheck_after` = today plus the cadence (daily 1, weekly 7, monthly or manual 30 days) | the topic |
   | `applies` is `present` | `not_applicable`, note "already in the fork" | null |
   | no behavior and no topic (docs, CI, a version bump, cleanup of code the fork does not have) | `not_applicable`, the reason in `note` | null |
   | class `security` | the security rules in [sync.md](sync.md) | as they say |

   ```sh
   knork ledger add --json '{"id": "bq@c039e71db0dd", "sha": "<full sha>", "upstream": "bq", "seen": "2026-12-17", "class": "feature", "capability": "worker", "cites": [], "maturity": {"age_days": 0, "releases": 0, "followups": 0, "reverted": false}, "verdict": "held", "action": "digest", "local_commit": null, "divergence": "D8", "brief": null, "vex": null, "recheck_after": "2027-01-16", "note": ""}'
   ```

   Copy `id` and `maturity` from the candidate. A `diverged` line is
   refused while its entry is not `keep`, and no line may name a retired
   entry. `applies: conflict` is judged against the fork's tree as it is:
   a later commit of a series conflicts whenever an earlier one is
   absent, so read `conflicts` and `overlaps` before calling a topic
   hard to take.
6. A new commit on a `keep` topic is not re-argued: it gets its
   `diverged` line and nothing else. When it meets the entry's
   `Revisit` condition, list it first in the summary under "Revisit".
7. In an interactive run, put each undecided topic to the owner: take,
   decline, or later. Record the answer on the entry (`Stance: take` or
   `keep`, `Decided: <date> <who>`; "later" leaves it `undecided`).
   Under `KNORK_CI=1` never ask and never write `Decided:`.
8. Finish:

   ```sh
   knork divergences check --id <the entries touched in this run>
   knork lock bump --upstream <id> --to <the head knork changes scanned>
   knork validate
   ```

9. Summary: entries to revisit, `affected` security items, then topics
   by stance (`take`, `undecided` with each proposal, `keep` with the
   count of new commits), entries the drift step added, and the exit
   probe results. Nothing is ported in a sync under `watch`.

## Adopt

Input: an entry whose stance is `take`. Nothing else is ported.

1. Its commits, with fresh evidence, wherever the pin is now:

   ```sh
   knork changes --topic D<n>
   ```

   `unresolved` lists ledger lines without a `sha`, or whose commit no
   longer touches a mapped path: find those commits by hand.
2. Make the upstream's objects reachable from the fork's repository:

   ```sh
   git fetch --no-tags <upstream url> <default branch>
   ```

3. Oldest first, one local commit per upstream commit, each with the
   trailer `Upstream: <ledger id>`:
   - `applies` is `clean`: `git cherry-pick -x --no-commit <sha>`.
   - `applies` is `conflict`, and the overlap is with code under a
     `keep` entry: do not force the patch. Restate what the change does,
     implement it in the fork's shape, bring its tests, and say in the
     commit message what differs from the upstream's version.
   - `applies` is `present`: nothing to port.
4. Run `knork verify` before each commit. A failure is not committed.
5. One `ported` ledger line per commit. It supersedes the `held` line:
   same `id`, keep `divergence` and `sha`, add `local_commit`. A commit
   that was `present` gets `not_applicable` with the note "already in
   the fork" instead.
6. Close the entry. When the fork now holds the upstream's behavior:
   `Stance: retired` and `Retired: <date> ported in <commits>` (keep
   `Decided:`). When the port deliberately differs: change the kind to
   `design`, rewrite `Why:` to say how, and set `Stance: keep` once the
   owner confirms.
7. `knork divergences check --id <the entries whose Paths the port touched>`,
   then `knork validate`.
