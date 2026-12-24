# Cutover (mode `cutover`)

Move an application onto a derived library that already exists: the stage
from `shadow` to `cutover` for a library in this repository, or a second
application onto a library with its own repository. Run it from the
application's repository. Seven steps, in order. Interactive: in CI
(`KNORK_CI=1`) a cutover is a brief, never a change.

`<library>` is the derived library's directory of records
(`.knork/<name>/` here, or in the library's own checkout). The question
protocol of [interview.md](interview.md) applies, its table of terms
included.

## 1. Guard

Before reading any code, for every lockfile the application installs
from (an application may have more than one):

```sh
knork coupling --cmd "python3 <this skill>/recipes/python/coupling.py --package <eco:name> --lock <lockfile>" --dir <library>
```

`--dir` applies the ways out that library's Contract already records.
For a lockfile the recipe does not read, write the tool
([evidence.md](evidence.md), section 2).

On `stop` with `co_dependents` in `fired`: another package keeps the
upstream installed, so the port would free nothing. Go through the ways
out as the interview's step 1 does (upgrade, knork, drop, accept), and
stop there until each co-dependent has one. Do not start the port in the
meantime, and do not leave this for the report at the end.

- `upgrade`: done and verified first, as its own piece of work with its
  own commit. Then rerun the guard, and ask whether the application
  still needs this library.
- `knork` or `drop`: the same, before the port.
- `accept`: go on. The first sentence of every later report says that
  the upstream stays installed and 0 MB is freed.

Record the answers as `[[co_dependent]]` tables, by amendment, when the
library's Contract covers this application. A public library's Contract
names no private application: there the answers go in the application's
own records (its pull request, its notes) and in the log line of step 7.

## 2. What the application gains

Figures in the application's own environment, before anything changes:
import time and memory of its entrypoint (the web app, the worker), and
the installed size that the upstream alone holds, counting only packages
nothing else needs. The measure recipe takes the upstream's name for the
last one (`measure.py installed_mb <import name> --python "<command>"`).

Show them beside what the library measures alone. The library's own
figures are from a clean environment; an application that imports the
upstream's dependencies for other reasons gains less. When a co-dependent
stays, say "0 MB freed" in the first sentence.

## 3. Inventory against the surface

Run the inventory tool on the application ([evidence.md](evidence.md),
section 1) and compare every symbol, keyword and result attribute it
finds with the library's surface. Include what a co-dependent reads when
its calls will be routed through the library: it uses parts of the API
the application never touches. For literllm all three gaps came from
dspy, none from the application's own calls.

List the gaps. Each one goes through mode `adopt` in the library first
([adopt.md](adopt.md)); a gap patched in the application is a second copy
of the library.

## 4. How the application gets the library

Ask, with a proposal. A library that lives in this repository is already
the first row.

| Way | Good | Cost | When |
|---|---|---|---|
| Vendored copy | no install step; readable in the diff | drifts: a fix in the library reaches the application only when someone copies it again; record the commit it was copied from | one application, or the library is still changing with it |
| Git dependency, pinned to a commit | one line in the manifest and one in the lockfile; an upgrade is a new commit id; nothing to publish | installs need read access to the repository; the package is built at install time | the default for a library with its own repository |
| Git submodule | the source is there to read and edit; pinned to a commit | every clone and CI checkout needs the submodule step | the library is worked on from inside the application |
| Wheel on a GitHub release | a built artifact with a hash; no build at install | a release step for each version; a private repository needs a token to download | installs must not build from source |
| Private package index | ordinary versions and constraints | an index to run, and credentials everywhere it is read | several applications, and an index already exists |

How to write the pinned git dependency, per tool:
Poetry, https://python-poetry.org/docs/dependency-specification/ ;
uv, https://docs.astral.sh/uv/concepts/projects/dependencies/ ;
pip, https://pip.pypa.io/en/stable/topics/vcs-support/ .
Pin the full commit id, not a branch: a branch moves under the lockfile.

## 5. Port

1. Change the imports and the call sites. Keep the upstream installed
   until step 6 has passed.
2. Remove the settings, patches and lazy-import workarounds that were
   there only for the upstream.
3. Recorded HTTP cassettes prove less than they seem to: most setups
   match on method and URL only, so a replay passes with a different
   request body. Compare the bodies: send the same call through the
   upstream and through the library, record both, and diff them.

## 6. Verify and measure

1. The application's own tests, whole.
2. Take the upstream out of the application's dependencies, unless
   something else still needs it. Reinstall from the lockfile in a clean
   environment and run the tests again.
3. The figures of step 2 again, taken the same way.
4. The guard again: no importer of the upstream outside its tests, and
   the co-dependents that were accepted.

Report what was gained beside what was expected. When something still
holds the upstream, that is the first line, with its name, what it costs
and the way out that was chosen.

## 7. Record

1. `knork log add` in the library's records, one line:

   ```sh
   knork log add --dir <library> --json '{"action": "cutover", "summary": "the first application now runs on it; dspy still installs litellm (accepted)", "stage": "cutover", "duration_s": 5328, "cost_usd": 15.99}'
   ```

   `stage` is the stage the line describes; without it the line gets the
   Contract's.
2. Move `stage` to `cutover` by amendment ([interview.md](interview.md),
   section Amend). It becomes `detached` once the upstream is out of the
   application's runtime dependencies, which needs every co-dependent
   gone. With one accepted, it stays `cutover`.
