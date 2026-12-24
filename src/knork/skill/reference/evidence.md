# Evidence (every mode)

knork owns the formats and the checks. You build the analyzers, with the
tools of the language being knorked. The CLI contains no parser for any
language: it runs the commands the Contract records, checks what they
print, and stores it. Python is one language among others; the scripts
under [../recipes/python/](../recipes/python/) are what a good analyzer
does for a Python application, shown as examples and never required.

Rules:

- Use a parser or the language's own tooling (its compiler API, its
  package manager, its coverage tool). A text search is the floor: use it
  only when nothing better exists, and then say so under `## Risk record`.
- Write a tool in the language being knorked, or in what its toolchain
  already runs: a Node script for a JavaScript, TypeScript or Svelte
  application, a Go program for a Go one. Do not add a second toolchain to
  a repository for the sake of a tool. The Python recipes are for Python
  applications.
- Never hand-write `inventory.json`, a measurement or coupling facts.
  Each one is the stored output of a command that can be run again.
- knork checks only what a tool prints. A tool that fails, or that is
  missing on this machine, is rewritten; say so in the summary.

## Where tools live and how they run

Before `.knork/<name>/` exists (interview steps 1 to 5) tools live in one
scratch directory outside the repository, under `<scratch>/tools/`. At
the write step they move to `.knork/<name>/tools/`, where they are
committed: CI and other machines must get the same evidence.

knork runs a recorded command with the shell, from the directory knork was
run in. Run knork from the repository root (for an application in a
subdirectory of a larger repository: the directory that holds its
manifest and lockfile, where `.knork/` will live). A tool therefore:

- takes that directory as its working directory and prints paths relative
  to it, with `/` separators;
- prints only its result on stdout; progress and warnings go to stderr;
  its stdin is empty (only the test lister is given a file on it);
- exits non-zero, with the reason on stderr, when it cannot do its job
  (knork then shows the last of stderr and stores nothing);
- writes nothing outside `$KNORK_CACHE`, a directory knork creates and
  exports to every recorded command (`.knork/<name>/.cache`, which git
  ignores; the system temp directory when there is no `.knork/<name>/`
  yet). `$KNORK_DIR` is the derived library's directory, when there is
  one;
- finds the application's own packages from the working directory, not
  from where the tool file sits, since it starts life in the scratch
  directory. In Node:
  `createRequire(path.join(process.cwd(), 'package.json'))('typescript')`;
- gives the same output for the same tree.

The command is recorded as it will be typed from the repository root, for
example `node .knork/uqr/tools/inventory.mjs --upstream uqr=uqr`.

## 1. Inventory: `[tools].inventory`

What the application uses of each upstream. Required for
`kind = "replace"`; the other kinds have none.

```sh
knork inventory --cmd "<command>" > <scratch>/inventory.json   # before a Contract: prints, writes nothing
knork inventory                                                # runs [tools].inventory, writes inventory.json
```

The command prints one JSON object:

```json
{"upstreams": {"<upstream id>": {
   "files": ["src/app/client.py"],
   "test_files": [],
   "symbols": {"dumps": {"calls": [{"path": "src/app/client.py", "line": 5, "args": ["indent"], "spread": false}],
                         "refs": [{"path": "src/app/client.py", "line": 1}]}},
   "executed": {"files": {"fatlib/__init__.py": 3}}}}}
```

| Key | Required | Meaning |
|---|---|---|
| `upstreams.<id>` | yes | one entry per upstream inventoried. The id is the Contract's `[[upstream]].id`; before a Contract exists, use the package's name |
| `files` | yes | first-party files that import or otherwise use the upstream |
| `test_files` | no (`[]`) | those of `files` that are tests |
| `symbols.<name>` | yes (may be `{}`) | one entry per upstream symbol used, named as the upstream exports it (`encode`, `Client.send`, `errors.Timeout`) |
| `calls[]` | no | `path`, `line`; `args`: the named arguments or option keys passed at that call (default `[]`); `spread`: true when the call passes arguments that cannot be listed, such as `**kwargs` or `...options` (default false) |
| `refs[]` | no | `path`, `line` of every use that is not a call: an import that is re-exported, a type annotation, a value passed along |
| `executed.files` | no | upstream file to the number of its lines that ran under the application's tests. Name the file as the upstream's repository does where it can be mapped (a source map, the package's layout); else as installed. Leave `executed` out when this run made no runtime pass: knork keeps the last one |

knork rejects the output, storing nothing, for: an unknown key at any
level; an upstream id that is not in the Contract; a path in `files` that
is not a file under the working directory; a call, ref or test file whose
path is not in `files`; a `line` below 1 or past the end of its file; an
`executed` count that is not a positive integer. Fix the tool, not the
output.

knork then adds `schema`, `cmd` (the command, as run), `commit` and
`dirty` (the application repository's HEAD, and whether a listed file has
uncommitted changes), and the `executed` totals.

A good inventory:

- resolves import bindings and aliases (`import { encode as qr }`,
  `import * as u`, `const u = require(...)`, `from x import y as z`), so
  a use is found under whatever local name it has;
- counts re-exports: a file that only re-exports an upstream symbol is in
  `files`, with a ref, and the files importing it from there are followed
  to their uses;
- separates calls from other references;
- lists the named arguments or option keys at each call, and sets
  `spread` when it cannot;
- flags test files;
- adds a runtime pass when the application has tests: run them under the
  language's coverage tool and report the upstream files that executed.
  Static results miss dynamic dispatch (a provider chosen from a string,
  a plugin loaded by name).

## 2. Coupling: `[tools].coupling`

Is the upstream a library the application calls, or an ecosystem it lives
in? And does anything else the application installs require it?

```sh
knork coupling --cmd "<command>" > <scratch>/coupling.json
knork coupling --facts <file>
```

The command (or the file) gives one JSON object, the facts:

```json
{"package": "npm:uqr", "version": "0.1.3",
 "lock": "package-lock.json",
 "co_dependents": [{"name": "qr-svelte", "plugin_like": false, "version": "2.1.0", "requires": "^0.1.0",
                    "via": ["qr-svelte ^2.0.0"], "importers": ["src/lib/Badge.svelte"],
                    "latest": "3.0.1", "free_since": "3.0.0"}],
 "importers": ["src/lib/qr/render.ts"], "test_importers": [],
 "inversion": 0, "inversion_sites": [], "type_leak": [], "dependents_global": null}
```

| Key | Required | Meaning, and where it comes from |
|---|---|---|
| `package` | yes | `<ecosystem>:<name>`, the OSV ecosystem (`PyPI`, `npm`, `Go`, `crates.io`) |
| `co_dependents` | yes | the other locked packages that depend on the upstream: read the lockfile or ask the package manager (`npm ls <name> --all --json`, `go mod why -m`, `cargo tree -i`, poetry.lock or uv.lock). The application itself and its workspace members are first-party, not co-dependents. An optional dependency counts only when something asks for its extra (`dspy[litellm]`). Each needs `name`; the other keys are below |
| `importers` | yes | first-party files that import the upstream; the inventory's `files` |
| `version` | no | the locked version |
| `lock` | no | the lockfile these facts are from. An application can have several: judge each |
| `test_importers` | no | those of `importers` that are tests |
| `inversion` | no | how many times first-party code is called by the upstream instead of calling it: subclasses of its classes, functions it decorates or registers, components it mounts. `null`: not measured |
| `inversion_sites` | no | one object per such site (`path`, `line`, `kind`, `name`, `of`) |
| `type_leak` | no | first-party files that do not import the upstream but carry its types in their signatures (they got them through another first-party file). `null`: not measured |
| `dependents_global` | no | how many published packages depend on this version (deps.dev); informational |

One co-dependent. Everything but `name` is optional, and is what choosing
a way out for it takes:

| Key | Meaning |
|---|---|
| `plugin_like` | its name extends the upstream's (`django-extensions`) |
| `version`, `requires` | its locked version; its constraint on the upstream |
| `via` | the application's own declared dependencies that bring it in, as declared (`["dspy-ai ^3.0.0"]`): walk the lock's graph up to them |
| `importers` | first-party files that import it. `null`: not measured |
| `latest` | its newest final release that was looked at. `null`: not looked up |
| `free_since` | the first release of the unbroken run up to `latest` that no longer requires the upstream. `null` with `latest` set: the newest still does. Look from the newest back to the locked version and stop at the first that requires it |

knork adds `upgrade` to each (`available`: `free_since` is set; `none`:
the newest release still requires the upstream; `unknown`: not looked
up), then `undecided` (co-dependents without a `[[co_dependent]]` table in
the Contract), `freed` (those with `upgrade` `available`), `verdict` and
`fired`. It prints the result and exits 0 (`go`), 10 (`caution`) or 20
(`stop`): an exit of 10 or 20 is a verdict, not a failure. An unknown key
or a wrong type exits 1. The decisions come from the Contract of the
directory knork is run for; with `--cmd` or `--facts` that is `--dir`, and
without it there are none.

| Verdict | Rule (first match wins) |
|---|---|
| `stop` | `undecided` is non-empty, or `inversion >= 10` |
| `caution` | co-dependents, all decided; or more than 10 `importers`, or `inversion` is 1 to 9, or `type_leak` is non-empty |
| `go` | otherwise |

## 3. Measures: `[[measure]]`

A measure is a name and one or two commands whose last stdout line is a
number. Lower is better; a quantity where higher is better is inverted by
its command.

```toml
[[measure]]
name = "bundle_kb"                 # ^[a-z][a-z0-9_]*$; unique
unit = "client bundle, kB"         # optional; shown on the tradeoff sheet
motives = ["size"]                 # optional; the declared reasons this measure is judged under
upstream = "node .knork/uqr/tools/bundle.mjs uqr"         # the same quantity for the upstream
derived = "node .knork/uqr/tools/bundle.mjs src/lib/qr"   # and for the derived library
```

```sh
knork measure --measures <scratch>/measures.toml > <scratch>/measure.json   # before a Contract: writes nothing
knork measure                                                               # appends a run to scorecard.json
```

At least one of `upstream` and `derived`; a fork has no `upstream`. Before
the derived library exists the `derived` command fails: that is recorded
as a null with a line under `errors`, and it does not fail the run. The
first upstream value stored is the baseline; every later ratio is against
it. A `[[target]]` names a measure. `knork verify` counts a measure as
better or worse only when its `motives` include one of the Contract's
reasons.

Choose measures from the motive:

| Motive | Measure |
|---|---|
| `size` | installed bytes of the package and the dependencies nothing else needs; bundle bytes after a production build with and without it; binary size; memory after import |
| `speed` | import, startup or build time (best of several runs, in fresh processes) |
| `security` | the number of dependencies nothing else needs; install scripts run |
| `control`, `api-fit`, `language`, `license`, `abandoned` | often nothing to measure: declare no measure and say so in the scope doc |

Measure in the environment the application runs in (its container, its
build), not in a scratch environment. A standalone library, and the
floor, are measured each in its own clean venv (the venv recipe).

## 4. Listing a file's tests: `[tools].tests`

`knork tests status` counts upstream test files. To record a file test by
test (`"test": "tests/test_x.py::test_y"`), the Contract needs the command
that lists a file's tests. knork runs `<command> <upstream path>` with
the file's bytes on stdin (the file is read from the upstream at the pin;
it need not exist on disk); the command prints one test id per line. A
file recorded test by test counts as triaged only when every id the
command prints has a line. Without the command, record whole files.

## Starting points

| Language | Inventory | Runtime pass | Coupling facts | Measures |
|---|---|---|---|---|
| Python | `ast`: the recipes | coverage.py (`coverage run --source=<module>`, `coverage json`) | poetry.lock, uv.lock: the recipe | the recipe: import time, memory, modules loaded, installed size, exclusive dependencies |
| TypeScript, JavaScript | the TypeScript compiler API (`ts.createSourceFile`, or a `ts.Program` when types are needed) | `c8` or the test runner's own coverage, filtered to `node_modules/<name>/` (bare `NODE_V8_COVERAGE` misses test workers that are ended by a signal) | `package-lock.json` `packages`, or `npm ls <name> --all --json` | `du` of `node_modules/<name>` plus exclusive dependencies; bundle bytes after the production build |
| Svelte | `svelte/compiler`'s `parse` for each `.svelte` file: the `<script>` blocks go through the TypeScript pass, and the markup is walked for components and actions imported from the upstream | as TypeScript | as TypeScript | as TypeScript; the client bundle is what users pay for |
| Go | `go list -deps -json`, `go/packages` and `go/types` for uses | `go test -coverpkg=<module>/... -coverprofile` | `go mod graph`, `go mod why -m` | binary size with and without; build time |
| Rust | `cargo metadata`; `syn`, or rust-analyzer's references | `cargo llvm-cov` | `cargo tree -i <crate>` | binary size (`cargo bloat`); build time |
| anything else | the language server's "find references" on each import | the language's coverage tool | the lockfile | whatever the motive names |

## The Python recipes

Copy the whole directory; the scripts are standard library only,
`inventory.py` and `coupling.py` import `_pyscan.py` from beside them, and
`find_apps.py` imports `coupling.py`.

```sh
mkdir -p <scratch>/tools && cp <this skill>/recipes/python/*.py <scratch>/tools/
python3 <scratch>/tools/coupling.py --package PyPI:<name> [--module <import name>] [--root <src>] [--lock <path>] [--offline]
python3 <scratch>/tools/find_apps.py --package PyPI:<name> [--home <dir>]
python3 <scratch>/tools/inventory.py --upstream <id>=<import name> [--root <src>] [--coverage-json <file>]
python3 <scratch>/tools/measure.py <metric> <import name> [--python "<command that runs the app's Python>"]
python3 <scratch>/tools/tests.py <upstream path> < <file>
python3 <scratch>/tools/venv.py [--env K=V] <requirement>...
python3 <scratch>/tools/venv.py --project . [--watch src]
```

`coupling.py` asks PyPI or npm for the releases of each co-dependent
(`latest`, `free_since`) unless `--offline`. `find_apps.py` lists the
applications on this machine whose lockfile holds a package; it is for a
standalone library, before there is a Contract, and only after the user
said yes to the scan ([interview.md](interview.md)). It is not one of
the Contract's tools: leave it out of `.knork/<name>/tools/`.

`venv.py` prints the command that runs Python in a clean venv holding
only the requirements (or the project, installed non-editable and
reinstalled when a watched file changes). Use it as
`--python "$(python3 .knork/<name>/tools/venv.py litellm==1.113.3)"`. It
needs `KNORK_CACHE`, which knork sets.

`measure.py` metrics: `import_ms`, `import_rss_mb`, `modules_loaded`,
`installed_mb`, `exclusive_deps`. `--python` is the command that runs
Python where the application's dependencies are installed, for example
`docker compose exec -T api python`. The coverage report for
`inventory.py` comes from the application's own tests:
`<python> -m coverage run --source=<import name> -m pytest`, then
`<python> -m coverage json -o <file>`.

Read them before writing a tool for another language: they show the
level of care expected (alias resolution, re-exports, calls against
references, keyword names, the runtime pass).

## Applications, and upstreams that are run

When the upstream is a program the user runs (a CLI, a server, a build
tool) and not a library the application imports, there is nothing to
inventory:

- The kind is `synthetic` (a new implementation from references, in the
  same or another language), or `fork` when the upstream's tree is kept.
- Capabilities are behaviors a user sees: commands and their flags,
  endpoints, file formats read and written.
- The oracle is a differential run: the same inputs through the upstream
  and through the derived program, compared on what can be observed
  (stdout, exit code, files written, responses). Record the corpus under
  the derived library's tests so `check` runs it.
- Upstream tests in scope are ported into the target language's test
  runner, or recorded with a reason, as for any other kind.
- Measures, if the motive has any, are of the program: startup time,
  binary or install size.
