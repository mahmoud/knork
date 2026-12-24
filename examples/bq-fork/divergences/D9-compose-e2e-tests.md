# D9: Docker Compose end-to-end tests under load

## What it is

`tests/e2e/` in the upstream: a Compose stack of Postgres and three worker
containers, and six pytest tests that drive it from outside (`test_health`,
`test_burst`, `test_stress`, `test_dead_worker`, `test_graceful_shutdown`,
`test_cleanup`). The fork's suite (D5) starts workers as subprocesses of
pytest against one Postgres and has no container-level test.

## Evidence

Seven commits, all authored by "Cursor Agent", all tests only:

| Ledger id | Subject | `applies` | `conflicts` |
|---|---|---|---|
| `bq@ff7516a57aaa` | Add Docker Compose end-to-end tests for workers under load | conflict | `tests/acceptance/helpers.py` |
| `bq@433b862ff4d9` | Wait for Compose workers to be healthy before running e2e harness | conflict | `tests/e2e/run.sh` |
| `bq@921567834308` | Reach Compose Postgres and healthz through published host ports | conflict | 2 files under `tests/e2e/` |
| `bq@e89ee006132c` | Expire SQLAlchemy worker rows when asserting shutdown state | conflict | 2 files under `tests/e2e/` |
| `bq@1516662d3e41` | Install image deps before copying e2e harness files | conflict | `tests/e2e/Dockerfile` |
| `bq@1d612109f6f3` | Run Compose e2e tests with pytest instead of a bash harness | conflict | 2 files under `tests/e2e/` |
| `bq@f9cab7356c0f` | Keep docker kill/stop from printing container ids into pytest output | conflict | `tests/e2e/helpers.py` |

`overlaps` is empty for all seven: none touches a file the fork changed
since the base. The first conflicts because it deletes the upstream's
`tests/acceptance/helpers.py` (added by a D7 commit), and the fork has its
own file of that name. The other six conflict because they edit files the
first one adds.

Read at the upstream's head: the test functions are sync and talk to the
stack through Postgres and HTTP. `tests/e2e/processors.py` defines
`async def` processors that take an AsyncSession, and `compose.yaml` sets
a `postgresql+psycopg://` URL and `BQ_MAX_CONCURRENT_TASKS`.
`test_graceful_shutdown` relies on the SIGTERM drain (D8).

## Assessment

1. Take the end state, not the seven commits (proposed). Copy `tests/e2e/`
   as it stands at the upstream's head, rewrite `processors.py` with sync
   processors, point `compose.yaml` at psycopg2 and `MAX_WORKER_THREADS`,
   and leave the fork's `tests/acceptance/helpers.py` alone. Do it after
   D8, since one of the six tests is D8's proof.
2. Decline. The fork's crash-recovery tests already kill workers and
   check rescheduling. What it would go without: three workers competing
   under load in separate containers, and `docker stop`.
3. Take it now, with `test_graceful_shutdown` marked as expected to fail
   until D8 lands.

## What would change this

Declining becomes right if the Compose run is too slow or too flaky for
the fork's CI (its length was not measured), or if D8 is dropped and with
it the test that most needs containers.

## Not established

- Nothing was run: not against the upstream, not against the fork.
- How long the stack takes to build and run, and whether it passes on the
  upstream's own CI, was not checked.
- That only `processors.py` and `compose.yaml` assume the asyncio worker
  comes from reading two files and the test names, not from a port.
