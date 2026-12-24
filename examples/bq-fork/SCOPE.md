# bq scope

## Summary

This bq is Mahmoud's fork of LaunchPlatform/bq (BeanQueue, a Postgres task
queue on SQLAlchemy), taken at upstream `2.0.0rc0` and kept for a threaded
worker he can rework: a dedicated LISTEN connection, a shutdown API, a
health server off the database path, and a concurrency test suite. Two
applications install it from git, both
locked to the branch `threading-hardening-metrics` at `8316d9248ffb`.

It is a knork with `kind = "fork"`: the fork keeps changing, the upstream
keeps changing, and nothing is merged. Each piece of upstream functionality
gets a recorded stance in `DIVERGENCES.md` instead. This directory is the
worked fork example that ships with knork; in use it would live in the
fork's own repository as `.knork/bq/`.

## Tradeoff

A fork you keep changing cannot be merged. What this buys is control of the
worker's threading and performance paths without waiting on the upstream;
what it costs is reading every upstream change in scope and keeping a
stance on it. The fork rejoins if the upstream takes the threaded worker
hardening or ships a sync worker it tests, and stops reading the upstream
if its changes stop applying to any file the fork keeps.

<!-- knork:tradeoff -->
**What it buys**

A fork has no baseline to beat: it is judged by its own check and by its recorded stances.

**What it costs**

- Upstream commits in scope (bq): 1 a month in the used capabilities, 0 a month in the reserved ones (12-month average). Each one is triaged.
- Upstream test files in scope (bq): 33. Each is ported or recorded with a reason, and kept passing.
- Upstream releases (bq): 0.1 a month; the latest is 1.2.0 (2026-03-25).
- Sync: monthly, capped at $5 a run; ports over 0 changed lines wait for review.
- This is more work than a dependency; you will own every line in scope.
<!-- /knork:tradeoff -->

## Inventory

A fork has no inventory: it carries the upstream's whole tree, so every
mapped path is in scope. `knork drift` computes what the fork changed since
the fork point.

<!-- knork:inventory -->
No inventory: a fork carries the upstream's whole tree; `knork drift` reports what has changed since the fork point.
Upstream change in those parts (bq, pin `b96e69c5db72`):

| Capability | Tier | Commits, 6 months | Commits, 12 months | Commits since pin | Test files | Authors, 90 days |
|---|---|---|---|---|---|---|
| `worker` | used | 8 | 10 | 0 | 25 | 0 |
| `dispatch` | used | 1 | 1 | 0 | 1 | 0 |
| `processors` | used | 5 | 5 | 0 | 7 | 1 |
<!-- /knork:inventory -->

## Surface and exclusions

Three capabilities, all used, mapped by directory:

- `worker`: the application object and its loop (`bq/app.py`), config,
  the metrics and health server, the worker service, the engine and
  session setup, the CLI; with the acceptance and end-to-end tests.
- `dispatch`: claiming tasks (`bq/services/dispatch.py`) and the models.
- `processors`: the processor registry, retry policies, events and the
  package's public names.

Nothing is excluded. Files outside the three maps (the README, CI, the
lockfile) are not read by sync.

## References

One upstream, LaunchPlatform/bq, as anchor and oracle: its code is the
tree the fork started from and its tests are the ones the fork keeps or
gives a reason for dropping. Its release tags carry no `v` prefix
(`release_tags = "*"`). Every map is `mirror`: the fork keeps the
upstream's layout, so an upstream path is the fork's path.

## Verification and divergences

The standard for a fork: its own check passes (`scripts/run-tests.sh`,
which needs the Postgres from `docker-compose.yaml`), every upstream test
it changed or dropped has a recorded reason in `tests.jsonl`, and every
upstream change since the pin has a recorded stance. There is no baseline
to beat, so `knork verify` reports no ratios.

`DIVERGENCES.md` holds both directions: what the fork has that the
upstream lacks (`add`, `fix`, `design`), and what the upstream has added
since the fork point that the fork lacks (`omit`), each with a stance.

## Adoption policy

`watch`: a sync ports nothing. It files each upstream commit under a topic
and proposes a stance; Mahmoud decides. A security fix still stops for
review. Monthly, capped at $5 a run, no lag targets.

## Risk record

- 15 of the 18 non-merge commits the upstream made between the fork point
  and `2.0.0rc2` are authored by "Cursor Agent", including the whole
  asyncio migration and the SIGTERM drain. They are read as carefully as
  any other change and trusted less: `applies` says whether a patch fits
  the fork's tree, not whether it works.
- The upstream's worker is now asyncio on async SQLAlchemy and psycopg3;
  the fork's is threaded on sync SQLAlchemy and psycopg2. Upstream changes
  to `bq/app.py` and `bq/processors/` no longer apply as patches, and that
  will get worse with each release.
- The fork's healthcheck work is offered upstream as
  https://github.com/LaunchPlatform/bq/pull/8 and has not been merged.
- Two applications lock the fork by branch and sha. A port changes what
  both run at their next lock update.

## Publication

`published`: the fork is a public repository on GitHub under the
upstream's MIT license.

## Amendments

- 2026-12-17: first version, written as knork's worked fork example.
  Asked by: Mahmoud.

## Contract

```toml
schema = 1
name = "bq"
kind = "fork"
stage = "detached"
distribution = "published"
code = ["bq/**"]
tests = ["tests/**"]
check = "scripts/run-tests.sh"

[motive]
reasons = ["control", "speed"]
note = "Freedom to rework the worker's threading and performance paths without waiting on the upstream."

[[exit]]
kind = "rejoin"
when = "the upstream takes the threaded worker hardening, or ships a sync worker it tests"
probe = ""

[[exit]]
kind = "detach"
when = "the upstream drops the sync SQLAlchemy path and its changes stop applying to any file the fork keeps"
probe = ""

[[capability]]
name = "worker"
tier = "used"

[[capability]]
name = "dispatch"
tier = "used"

[[capability]]
name = "processors"
tier = "used"

[[upstream]]
id = "bq"
roles = ["anchor", "oracle"]
kind = "git"
url = "https://github.com/LaunchPlatform/bq"
package = "PyPI:beanqueue"
license = "MIT"
precedence = 1
release_tags = "*"

[[upstream.map]]
capability = "worker"
code = ["bq/app.py", "bq/config.py", "bq/metrics.py", "bq/services/worker.py", "bq/db/**", "bq/cmds/**"]
tests = ["tests/acceptance/**", "tests/e2e/**", "tests/unit/services/test_worker_service.py", "tests/unit/test_*.py", "tests/conftest.py", "tests/factories.py", "tests/session.py"]
local = []
transform = "mirror"

[[upstream.map]]
capability = "dispatch"
code = ["bq/services/dispatch.py", "bq/models/**"]
tests = ["tests/unit/services/test_dispatch*.py"]
local = []
transform = "mirror"

[[upstream.map]]
capability = "processors"
code = ["bq/processors/**", "bq/events.py", "bq/utils.py", "bq/constants.py", "bq/__init__.py"]
tests = ["tests/unit/processors/**", "tests/unit/fixtures/**"]
local = []
transform = "mirror"

[verify]
level = "behavior"
oracle = ["ported-tests"]
oracle_isolated = true

[policy]
preset = "watch"

[policy.limits]
max_auto_lines = 0
max_run_usd = 5
lag_days = {}

[cadence]
schedule = "monthly"
review = ["@mahmoud"]
```
