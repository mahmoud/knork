# Running with canned answers

A development and test path: one run, no questions. It applies when the
environment variable `KNORK_ANSWERS` names a file, or when the request
names an answers file (`answers: <path>`). Under `KNORK_CI=1` the file is
ignored: CI follows its own rules and decides nothing.

The file holds what a person would have said. It does not replace
evidence: every evidence command still runs and its result is still
shown.

## The file

```toml
who = "@mahmoud"            # required: the person these answers are from
unanswered = "propose"      # propose | stop; default propose

[interview]                 # optional
go = true                   # the answer after the tradeoff sheet; default true
override_stop = ""          # non-empty: continue past a coupling `stop`; the text is the reason
confirm_divergences = true  # entries shown in the read-back become `keep`, decided by `who`; default false
scratch = "/abs/dir"        # where tools and outputs go before `.knork/<name>/` exists

[interview.ways_out]        # optional: package that requires the upstream -> upgrade | knork | drop | accept
dspy = "accept"

[contract]                  # optional: any top-level Contract keys, with the values the person would give
kind = "synthetic"

[stance]                    # optional: entry id -> keep | take | later
D9 = "take"
```

## Rules

1. First command, before anything else:

   ```sh
   knork answers --file <path>
   ```

   (`knork answers` alone reads `$KNORK_ANSWERS`.) Exit 1 ends the run:
   report the problems it printed and do nothing else.
2. Ask nothing. Not through a question tool, and not in prose: no message
   of the run ends by asking the user to choose, confirm or supply
   something. Where a reference file says "ask", "show and confirm" or
   "the user approves", take the answer from the file under the rules
   below and go on.
3. `[contract]`: a key that is present is the answer to the question
   that sets it. Use it as written.
   - Tables merge key by key: `[contract.policy]` with only `preset`
     answers the preset and leaves `[policy.limits]` unanswered.
   - In an array of tables (`exit`, `capability`, `exclude`, `target`,
     `upstream`, `measure`, `co_dependent`) the entries listed are the whole answer for
     what that list holds: do not add, drop or rename entries. Fill the
     keys an entry leaves out that only evidence can supply (an
     upstream's `[[upstream.map]]` globs, a probe, a measure's commands).
   - An answer the evidence contradicts is still used. Say so under
     `## Risk record`.
   - Keys that no person is asked for (`schema`, `code`, `tests`,
     `check`, `[tools]`, path maps, the license you read from the
     upstream's license file) are yours to fill from the repository and
     the evidence, as in any run.
4. An absent answer, for a question a reference file would have asked:
   - `unanswered = "propose"` (the default): take the proposal the
     reference file tells you to make, and add one line per question
     under `## Risk record`, naming the Contract key:

     ```markdown
     - answered by default: max_run_usd = 5
     - answered by default: lag_days = { security = 2, bugfix = 30 }
     ```

   - `unanswered = "stop"`: end the run at the first unanswered
     question, naming it, with nothing written to the repository.

   The questions and the keys they set:

   | Round | Question | Contract key |
   |---|---|---|
   | before step 1 | replace, synthetic or fork | `kind` |
   | at the write | the directory's name | `name` |
   | step 1 | a way out per co-dependent (never defaulted) | `[[co_dependent]]`, from `[interview.ways_out]` |
   | 1 | reasons; the motive sentence | `[motive].reasons`, `[motive].note` |
   | 1 | rejoin and detach conditions | `[[exit]]` |
   | 1 | targets (optional: no default, none unless given) | `[[target]]` |
   | 2 | used and reserved capabilities | `[[capability]]` |
   | 2 | exclusions; data files | `[[exclude]]`, `[[upstream.data]]` |
   | 3 | upstreams and their roles; precedence | `[[upstream]]` |
   | 3 | transform per capability | `[[upstream.map]].transform` |
   | 3 | level; oracles; isolation | `[verify].level`, `.oracle`, `.oracle_isolated` |
   | 4 | preset; per-class overrides | `[policy].preset`, `[policy.<class>]` |
   | 4 | schedule; reviewers | `[cadence].schedule`, `[cadence].review` |
   | 4 | spend cap; largest automatic diff; lag targets | `max_run_usd`, `max_auto_lines`, `lag_days` (each its own line) |
   | 5 | does the code leave your servers | `distribution` |

   The motive sentence has no proposal a person did not write: when
   `[motive].note` is absent, write one plain sentence from the request
   itself and record it as answered by default.
5. `who` is the name written wherever a person's name goes: the
   Amendments line (`Asked by: <who>`), `Decided:` on entries, and
   `[cadence].review` when it is unanswered.
6. `[interview]`:
   - `go = false`: the answer to "go, or not now" is "not now". The run
     ends after the tradeoff sheet with nothing written to the
     repository; the tools and every evidence output stay in the scratch
     directory.
   - `ways_out`: the answers for co-dependents. The run continues past
     them when every name under `undecided` has one, and each becomes a
     `[[co_dependent]]` table with `decided = "<today> <who>"`. A
     co-dependent without an entry ends the run at step 1, as the
     interview says: a way out is never defaulted, whatever `unanswered`
     says. `upgrade`, `knork` and `drop` are recorded and left to do; the
     run does not do them. An entry for a package that is not a
     co-dependent changes nothing.
   - `override_stop`: when the coupling verdict is `stop` and this is
     empty or absent, the run ends there as the interview says. When it
     is non-empty the run continues, and the text goes under
     `## Risk record` as the person's reason. It answers for
     `inversion`; a co-dependent needs its own entry in `ways_out`.
   - `confirm_divergences = true`: the entries shown in the read-back are
     written `Stance: keep` with `Decided: <today> <who>`. Otherwise
     every entry is `Stance: undecided` with your `Proposed:`.
   - `scratch`: the scratch directory for interview steps 1 to 5. Create
     it if it is missing. Absent: a new directory under the system temp
     directory.
7. `[stance]` (mode `sync`, and a fork's scope and sync): an undecided
   entry listed as `keep` or `take` gets that stance and
   `Decided: <today> <who>`. `later`, and entries not listed, stay
   undecided. A stance is never defaulted, whatever `unanswered` says. An
   id that matches no entry is reported in the summary and changes
   nothing.
8. Questions that have no key and wait on a person are not answered: a
   brief's `## Decision` stays empty, and a port whose policy action is
   `pr` is left uncommitted in the working tree. The summary lists each.
9. Offers (`knork setup --repo`, the CI workflow) are not taken. The scan
   for applications (a standalone library) is not run: it needs a
   person's yes. The applications are the ones the request names.

## What the run reports

The last message of the run stands in for the conversation. It holds, in
this order:

1. The coupling verdict and what fired. For each co-dependent: its
   version, `via`, `upgrade` with `free_since`, and its way out or that it
   has none.
2. The tradeoff sheet, whole, as `knork tradeoff` printed it, followed by
   the sentence
   "This is more work than a dependency; you will own every line in scope."
3. Every answer taken by default, and every answer the evidence
   contradicted.
4. What was written (paths), or that nothing was and where the scratch
   directory is.
5. What waits on a person.

It asks nothing.
