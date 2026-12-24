# Adopt (mode `adopt`)

The user needs functionality the derived library does not have. Seven
steps, in order. Nothing changes in the tree before step 7, and step 7
runs only on approval. In CI (`KNORK_CI=1`) stop after step 6.

For `kind = "fork"` this file does not apply: the input is a
`DIVERGENCES.md` entry whose stance is `take`, and the steps are in
[fork.md](fork.md), section Adopt.

## 1. Restate the need

One capability name (dotted, in the style of the existing ones) and one
acceptance example: a concrete call and the result it must give. Confirm
both with the user before going on.

## 2. Check the scope doc

Read the Contract block in `.knork/<name>/SCOPE.md`. The capability is
one of:

| Finding | What to do |
|---|---|
| already `used` | Say so and point at its tests. Treat the need as a bug or a gap in verification. Stop |
| `reserved` (the common case) | Read the `noted` lines for it in `ledger.jsonl`: they are the upstream changes seen since it was reserved. Go to step 3 |
| excluded | Say so and quote the `why` from its `[[exclude]]` entry. Continue only if the user wants to reverse that decision |
| new | Go to step 3 |

## 3. Look in the tracked upstreams

For each git upstream, at the pin and at head, including tests. Get
`git_dir`, `pin` and `head` from:

```sh
knork changes
```

Then read the tree and the files:

```sh
git --git-dir <git_dir> show <sha>:<path>
```

Record the upstream code paths and test paths that implement the
capability, and whether head differs from the pin there.

## 4. Look wider

Search package registries, GitHub and specs for other sources of the
capability. Shortlist at most three. For each:

- run `knork churn --url <url> --pin <tag>`;
- read the license file and record the SPDX id;
- note how separable the capability is (how much of the source it pulls
  in with it);
- note whether it has portable tests.

Show the shortlist as a table beside the tracked upstream's result from
step 3.

## 5. Ask the plain-dependency question

When a small, healthy package covers the need and none of the user's
`[motive].reasons` applies to it, recommend depending on it and stop.
Check its coupling when it is already in the lockfile: write the tool
that prints its coupling facts ([evidence.md](evidence.md), section 2)
and run `knork coupling --cmd "<command>"`. When the package itself
requires an upstream this library was made to remove, depending on it
puts the upstream back: say so. Knorking is more work than depending; a
new capability does not have to be derived because its neighbors were.

## 6. Write an adoption brief

`briefs/YYYY-MM-DD_<slug>.md`, from
[brief-template.md](brief-template.md). Beyond the template's sections it
must state:

- the capability and the acceptance example;
- the source and its roles (`anchor`, `inspiration`, `spec`, `data`,
  `oracle`);
- the path map (`code` and `tests` globs) and the transform (`mirror`,
  `adapt`, `reimagine`);
- the measured effect on the scorecard (run `knork measure` for the
  current figures; estimate the change from what the source imports and
  say that it is an estimate);
- the exact Contract diff.

Show the brief and ask for a decision. The user records it under
`## Decision`.

## 7. On approval

1. `amend` (see [interview.md](interview.md), section Amend): apply the
   Contract diff and append the line to `## Amendments`. Promoting
   `reserved` to `used`, or adding a capability, is always an amendment.
   Then `knork index --write`.
2. A new upstream: add it to `lock.toml`.

   ```sh
   knork lock bump --upstream <id> --to <tag>
   ```

3. `knork validate`.
4. Triage and port the capability's upstream tests: `knork tests status`
   lists them; record each with `knork tests add --json '{…}'`.
5. Port the code as the transform says, seeing the ported tests fail
   first.
6. `knork verify`. A failure is not committed.
7. `knork inventory --dir .knork/<name>` once the application calls the
   new capability and that call is committed: cites are judged against an
   inventory of the application's HEAD.
8. Ledger lines for the upstream changes consumed (the `noted` lines of a
   promoted capability stay as they are; changes ported now get their own
   lines through `knork ledger add --json '{…}'`, cited as
   `path#symbol`).
9. Where the port differs from the source on purpose, write the
   `DIVERGENCES.md` entry: `Stance: undecided` with `Proposed:`, and
   `keep` with `Decided:` once the user confirms it.
10. `knork tradeoff --write`, then `knork validate`.
11. `knork log add` with `action` `adopt`.
