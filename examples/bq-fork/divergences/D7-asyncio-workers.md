# D7: asyncio workers on async SQLAlchemy and psycopg3

## What it is

Between `2.0.0rc0` and `2.0.0rc1` the upstream moved the worker from a
thread pool on sync SQLAlchemy and psycopg2 to an asyncio loop on
AsyncEngine, AsyncSession and psycopg3. Dispatch, the heartbeat and
LISTEN/NOTIFY run on the event loop, processors may be `async def`, a
processor that takes `db` receives an AsyncSession, and
`MAX_WORKER_THREADS` becomes an alias of `MAX_CONCURRENT_TASKS`.

## Evidence

Four commits, all authored by "Cursor Agent" and merged as
LaunchPlatform/bq#16. From `knork changes` with the pin at the base
(`tests/fixtures/changes_bq.json` in the knork repository):

| Ledger id | Subject | Files | `applies` | `conflicts` | `overlaps` |
|---|---|---|---|---|---|
| `bq@20007e6a00d7` | Migrate BeanQueue workers to asyncio SQLAlchemy and psycopg3 | 28 | conflict | 9 | 12 |
| `bq@b4fe41625c67` | Format code and relax sync-processor thread-name assertion | 14 | conflict | 13 | 9 |
| `bq@1e6656546487` | Require AsyncSession for processor and registry process | 4 | conflict | 4 | 0 |
| `bq@2b06fdb22aba` | Add end-to-end soak tests for asyncio workers | 3 | conflict | 1 | 0 |

The first commit changes 386 lines of `bq/app.py`. The fork's own changes
to that file are 260 lines added and 154 removed since the base
(`knork drift`), and they are what D1, D2, D3 and D4 describe: the
dedicated LISTEN connection, the shutdown API, the notification-driven
loop and the reset of a task whose session died. The migration's files
fall under the `Paths` of D1 to D5.

## Assessment

1. Decline (the stance). The fork keeps its threaded worker. Cost: every
   later upstream change to `bq/app.py`, `bq/processors/` and
   `bq/services/` is written against code the fork does not have, so it is
   restated by hand or declined. D8 and D10 are the first two.
2. Take it. The fork's worker loop is discarded and D1 to D4 are redone on
   asyncio or dropped; the applications' processors change wherever they
   take `db`; both applications move to psycopg3. The fork then differs
   from the upstream by little and the rejoin exit is near.
3. Take it behind a second entry point. Two worker implementations to
   test; nobody asked for it.

Declined because the fork exists for a threaded worker its owner can
rework, and that worker has the test suite (D5) the asyncio one was
written without.

## What would change this

Either of these, shown to the owner with its numbers:

- A consumer needs `async def` processors: an application job that
  holds a thread only to wait on the network, at a concurrency the thread
  pool cannot give it.
- A measurement on the same machine and the same Postgres: the fork's
  `scripts/soak.py` (throughput and NOTIFY wakeup latency percentiles)
  against the fork at `MAX_WORKER_THREADS = N` and against the upstream at
  `MAX_CONCURRENT_TASKS = N`, same task mix. The asyncio worker would have
  to win by a margin the threaded one cannot close by raising `N`, with
  the queue invariants of `tests/acceptance/invariants.py` holding on
  both.

A report that the upstream is "faster" without that comparison does not
count.

## Not established

- Nothing was run. No throughput or latency figure exists for either
  worker.
- Whether the asyncio worker passes the fork's crash-recovery and
  interleaving tests was not tried.
- The applications' processors were not read for this entry: how many
  take `db`, and how many would gain from `async def`, is unknown.
- `applies: conflict` on the last two commits may only mean that they
  build on the first: each commit is checked against the fork's tree as it
  is, not against the fork plus the commits before it.
