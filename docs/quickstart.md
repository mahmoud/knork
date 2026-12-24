# Quickstart

From an empty machine to the first sync. knork is used through an agent:
you ask, the agent runs the skill, and the skill runs the CLI.

## Prerequisites

- A coding agent that loads skills (Oh My Pi, Claude Code, or any harness
  that reads `.agents/skills/`).
- `git`, and the toolchain of the language you are knorking: its package
  manager, test runner and, where there is one, coverage tool. The agent
  writes its analyzers with them.
- The `knork` CLI on PATH (Python 3.11 or later):

  ```sh
  uv tool install knork
  knork setup
  ```

  `knork setup` links the packaged skill into `~/.omp/agent/skills/knork`
  and, when `~/.claude/skills` exists, there too. For CI, `knork setup
  --repo` copies it into `./.agents/skills/knork`.

## The three requests

Run the agent in the repository that will hold the result.

| You want to | Say | Kind |
|---|---|---|
| cut a dependency down to what your application uses | "knork litellm", "knork the uqr package out of this app" | `replace` |
| build a library or a program from references, or port one to another language | "knork knork's index command into TypeScript", "build us a small S3 client from boto3 and the API docs" | `synthetic` |
| keep a fork you change, and still follow its upstream | "knork my fork", "track my fork" | `fork` |

[Kinds](kinds.md) compares them.

## What the agent does, in order

1. **Tools.** It reads how your application is built and writes small
   analyzers for it, in a scratch directory outside the repository: one
   that lists what your code uses of the upstream, one that reads the
   lockfile for coupling, one per measure. [Languages](languages.md) has
   what to expect for yours. For a library built on its own it asks
   whether it may look for your applications that have the upstream
   installed; it reads lockfiles only.
2. **Evidence.** It runs them through the CLI, which checks what they
   print: `knork coupling` (a library you call, or an ecosystem you live
   in? does anything else you install need it? if so you pick a way out
   before anything else runs), `knork inventory` (symbols, call sites, arguments, and the
   upstream files your tests execute), `knork churn` (how much the
   upstream changes in those parts) and `knork measure` (the baseline).
3. **The tradeoff sheet.** What it would buy, measured, and what it
   would cost to keep. It ends with one sentence: "This is more work than
   a dependency; you will own every line in scope." You answer go, or
   not now. "Not now" leaves the repository untouched.
4. **The interview.** Five short rounds: why and exit; surface;
   references and verification; pace; publication. The agent proposes
   every answer from the evidence; you confirm or correct.
5. **The scope doc.** It writes `.knork/<name>/`, moves the tools in,
   records their commands in the Contract, and runs `knork validate`.
6. **Stages.** `baseline` (scope doc and measures; no code), `oracle`
   (upstream tests triaged), `shadow` (the derived library exists and is
   verified beside the upstream), `cutover` (the application uses it),
   `detached` (the upstream is out of the runtime dependencies). Each is
   reversible until the last, and each move forward is a recorded
   amendment. A fork is always `detached`.

## What lands in `.knork/<name>/`

| File | Holds |
|---|---|
| `README.md` | the generated map of the directory; start there |
| `SCOPE.md` | the scope doc: prose, the tradeoff and inventory blocks, and the Contract (one `toml` block) |
| `tools/` | the analyzers, committed; the Contract's `[tools]` and `[[measure]]` name their commands |
| `inventory.json`, `scorecard.json` | what the tools found, stamped with a commit and a date |
| `lock.toml` | the upstream pins |
| `ledger.jsonl`, `tests.jsonl` | one line per triaged upstream change, and per upstream test |
| `log.jsonl` | one line per significant knork action: what was done, its time, tokens and cost, and the measures at that point |
| `DIVERGENCES.md`, `divergences/` | every intended difference from the upstream, with your stance |
| `briefs/` | decision documents for changes that need you |
| `.gitignore`, `.gitattributes` | generated: ignore `.cache/`, and merge the three logs line by line |

Commit the directory. The [spec](spec.md) defines every file.

## The first sync

Ask "sync knork", or let CI do it on a schedule (the skill offers a
GitHub workflow). A sync:

1. reruns the inventory, so every judgment is against the code as it is;
2. lists upstream commits since the pin that touch the paths you mapped,
   and advisories for the package;
3. gives each one a verdict in the ledger: ported, diverged, out of
   scope, held until it has soaked, or briefed for your decision;
4. ports what your policy allows, verifies each port with
   `knork verify`, and commits it; a port that fails is never committed;
5. moves the pin, remeasures, and reports.

`knork status` says where a derived library stands at any time.
