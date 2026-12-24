# Languages

knork is language-neutral. The CLI owns the formats and the checks and
contains no analyzer for any language. What your application uses of an
upstream is a question for your language's parser, package manager and
coverage tool, so the agent writes the analyzers with those, and knork
checks and stores what they print.

## What the agent builds

| Tool | Recorded as | Prints | Kinds |
|---|---|---|---|
| inventory | `[tools].inventory` | per upstream: the files that use it, each symbol's call sites with their named arguments, other references, and optionally the upstream files your tests executed | `replace` |
| coupling | `[tools].coupling`, or run once with `knork coupling --cmd` | the locked version, the other locked packages that depend on the upstream (with what brings each in, and the first release that no longer does), the importing files, and how much of your code the upstream calls | `replace`, `synthetic` |
| one per measure | `[[measure]]` `upstream` and `derived` | anything, ending in one number; lower is better | any |
| test lister | `[tools].tests` | the test ids in one upstream test file, one per line | any, when single tests are recorded |

The formats are in the [spec](spec.md), under "Evidence tools".

## Where it lives

`.knork/<name>/tools/`, committed with the rest of the directory, so CI
and your colleagues' machines produce the same evidence. The Contract
holds each command as it is typed from the repository root, for example
`node .knork/uqr/tools/inventory.mjs --upstream uqr=uqr`. knork runs it
from there with two environment variables: `KNORK_DIR` (the directory)
and `KNORK_CACHE` (`.knork/<name>/.cache/`, which git ignores).

Tools are replaceable. knork never reads their code and trusts only
their output, which it checks: every path a tool prints must be a file
in your repository, and every call site a line that exists in that file.
A tool that breaks (a toolchain upgrade, a syntax it does not parse) is
rewritten by the agent at the next sync, and the summary says so.

## How to review a tool

You do not have to read it line by line. Check what it found:

1. Run `knork inventory` and read the Inventory block in `SCOPE.md`: the
   importing files, the symbols, the call counts. Compare with a search
   for the import in your editor. A file you know imports the upstream
   and is not listed is a bug in the tool.
2. Look for the cases a careless tool misses: an aliased import, a
   re-export through one of your own modules, a dynamic import, a call
   that spreads an options object (it should be marked `spread`).
3. Check that the scope doc says how the inventory was taken and what it
   misses. A tool that falls back to a text search has to say so under
   Risk record.
4. For a measure, run its command by hand twice. It should print the
   same number, or close, and it should measure where your application
   runs (its container, its production build), not a scratch setup.

## Python

The skill ships Python analyzers as recipes (`recipes/python/` in the
skill): `inventory.py` (an `ast` scan with alias resolution, plus the
upstream files executed under your tests from a coverage.py report),
`coupling.py` (poetry.lock, uv.lock or package-lock.json; subclass and
decorator counts; type leaks; the releases of each package that also
requires the upstream, from PyPI or npm), `find_apps.py` (which lockfiles
under your home directory hold a package; run once, with your yes, for a
library built on its own), `measure.py` (import time, memory after
import, modules loaded, installed size, exclusive dependencies, in the
interpreter your application runs in) and `tests.py` (the test ids in a
pytest file). The agent copies them into `tools/` for a Python
application. They are examples of the level of care expected, not a
requirement: an application with unusual imports gets its own tool.

## TypeScript and JavaScript

Expect a Node script using the TypeScript compiler API that the
application already has in `node_modules`: it parses each source file,
resolves import bindings (named, default, namespace, `require`), and
records calls with the keys of object-literal arguments. Coverage comes
from `c8` or the test runner, filtered to the package's files under
`node_modules`. Coupling facts come from `package-lock.json` or `npm ls`.
Measures that matter here: the installed size of the package with the
dependencies nothing else needs, and the bytes it adds to the production
bundle.

## Svelte

The same, with one more pass: `svelte/compiler` parses each `.svelte`
file, its `<script>` blocks go through the TypeScript pass, and the
markup is walked for components and actions imported from the upstream.
The client bundle is usually the measure users pay for.

## Go and Rust

Go: `go list -deps -json` and `go/packages` find the uses, `go test
-coverpkg` the executed files, `go mod graph` the co-dependents; the
measures are binary size and build time. Rust: `cargo metadata` and
`cargo tree -i` for the graph, `syn` or rust-analyzer for uses,
`cargo llvm-cov` for the runtime pass, `cargo bloat` for size.

## Applications

When the upstream is a program you run (a CLI, a server, a build tool)
and not a library you import, there is nothing to inventory. The kind is
`synthetic`, or `fork` when you keep the upstream's tree. Capabilities
are the behaviors a user sees: commands and flags, endpoints, file
formats. The oracle is a differential run: the same inputs through the
upstream and through your program, compared on stdout, exit codes and
files written. Porting a tool to another language is this case; its
upstream tests are ported into the target language's test runner and
recorded one by one.
