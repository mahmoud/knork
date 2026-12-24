# bq divergences

## D1 (fix): a dedicated LISTEN connection that reconnects
- Stance: keep
- Decided: 2026-07-03 @mahmoud
- Why: The upstream issues LISTEN on the session's pooled connection, so
  with QueuePool the connection returns to the pool and notifications are
  lost. The fork opens one AUTOCOMMIT connection for LISTEN and NOTIFY,
  passes it to `listen` and `poll`, and reopens it when the driver reports
  it dead.
- Paths: bq/app.py, bq/services/dispatch.py
- Test: `tests/acceptance/test_crash_recovery.py::test_listen_connection_killed_reconnects_when_idle`
- Checked: 8316d9248ffb

## D2 (add): a shutdown API and a heartbeat loop that survives errors
- Stance: keep
- Decided: 2026-07-03 @mahmoud
- Why: `BeanQueue.request_shutdown()` sets the shutdown event and sends a
  NOTIFY to wake a blocked poll. The heartbeat thread closes its session,
  retries on errors, and asks for shutdown after three failures or a
  worker state other than running, where the upstream called `sys.exit`
  from that thread.
- Paths: bq/app.py
- Test: `tests/acceptance/test_worker_lifecycle.py::test_graceful_shutdown_drains_inflight`
- Checked: 8316d9248ffb

## D3 (design): a notification-driven threaded loop on QueuePool
- Stance: keep
- Decided: 2026-07-03 @mahmoud
- Why: The fork dispatches only when a thread frees, a NOTIFY arrives, the
  pool is idle or POLL_TIMEOUT passes. `MAX_WORKER_THREADS = 0` resolves
  in one place to `min(32, cpu_count + 4)`, every thread count uses
  QueuePool, and the config refuses `BATCH_SIZE < 1` and negative thread
  counts.
- Paths: bq/app.py, bq/config.py
- Test: `tests/acceptance/test_worker_threaded.py::test_notify_wakeup_threaded`
- Checked: 8316d9248ffb

## D4 (fix): a task whose session dies mid-flight goes back to PENDING
- Stance: keep
- Decided: 2026-07-03 @mahmoud
- Why: When processing raises outside the processor's own handling (the
  task's connection is killed), the fork resets the task from PROCESSING
  to PENDING on a fresh session so it runs again, and skips a task that
  was deleted before its thread loaded it. The upstream leaves it
  PROCESSING until the worker is declared dead.
- Paths: bq/app.py
- Test: `tests/acceptance/test_crash_recovery.py::test_task_session_killed_resets_task_and_reexecutes`
- Checked: 8316d9248ffb

## D5 (add): a concurrency and crash-recovery test suite
- Stance: keep
- Decided: 2026-07-03 @mahmoud
- Why: Deterministic claim-interleaving tests, an invariant harness with a
  seeded torture test, crash and connection-chaos tests, a CLI end-to-end
  test, and a dockerized runner with coverage across threads and
  subprocesses. It replaced the upstream's thread-executor tests;
  `tests.jsonl` has the reason for each one.
- Paths: tests/acceptance/**, tests/conftest.py, tests/unit/test_engine_config.py,
  tests/unit/test_thread_executor.py, tests/unit/test_thread_executor_advanced.py,
  tests/unit/services/test_dispatch_interleaving.py,
  tests/unit/services/test_dispatch_service.py
- Test: `tests/acceptance/test_torture.py::test_mixed_load_invariants`
- Checked: 8316d9248ffb

## D6 (add): a threaded healthcheck server with the database off the request path
- Stance: retired
- Decided: 2026-07-09 @mahmoud
- Why: Render timed out the upstream's single-threaded wsgiref healthcheck
  after five seconds. The fork served it from its own thread and answered
  without a query.
- Offered: https://github.com/LaunchPlatform/bq/pull/8
- Test: none (`tests/unit/test_healthcheck.py` went with the server)
- Checked: none
- Retired: 2026-07-09 replaced by the upstream's Starlette MetricsServer
  (LaunchPlatform/bq#14) when 2.0.0rc0 was merged in 8316d9248ffb; the
  fork's version was never merged upstream.

## D7 (omit): asyncio workers on async SQLAlchemy and psycopg3
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: The upstream replaced the threaded worker with an asyncio loop on
  AsyncEngine, AsyncSession and psycopg3, and now hands processors an
  AsyncSession. The fork's worker is threaded on sync SQLAlchemy and
  psycopg2, and D1 to D4 are changes to the loop the migration rewrites.
- Revisit: a consumer needs async processors, or a measured throughput gain
  on the same Postgres that the threaded worker cannot match.
- Paths: bq/app.py, bq/processors/**
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D7-asyncio-workers.md

## D8 (omit): SIGTERM drain: finish in-flight work and reschedule on shutdown
- Stance: take
- Decided: 2026-12-17 @mahmoud
- Why: The upstream handles SIGTERM by stopping its loop, waiting for
  in-flight tasks and running the graceful shutdown path. The fork takes
  that path on SIGINT only; on SIGTERM the process dies and its tasks stay
  PROCESSING until a peer declares the worker dead.
- Paths: bq/app.py
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D8-sigterm-drain.md

## D9 (omit): Docker Compose end-to-end tests under load
- Stance: undecided
- Proposed: take (after D8: the tests drive three worker containers from
  outside, the fork has no multi-worker or docker stop test, and only
  tests/e2e/processors.py and compose.yaml assume the asyncio worker)
- Why: The upstream added a Compose stack (Postgres, three workers) with
  tests for health, burst and stress load, SIGKILL recovery and graceful
  `docker stop`. The fork's suite (D5) runs workers as subprocesses of
  pytest.
- Paths: tests/e2e/**
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D9-compose-e2e-tests.md

## D10 (omit): task id expiry fix
- Stance: undecided
- Proposed: keep (the failure is MissingGreenlet when auto-complete reads
  an expired task.id, which only an AsyncSession raises; the fork's sync
  session reloads the attribute on access)
- Why: The upstream reloads a task whose attributes a nested rollback
  expired before auto-complete reads `task.id`. The fork's processor has
  the same auto-complete step on a sync session.
- Paths: bq/processors/processor.py
- Test: none
- Checked: 8316d9248ffb
- Detail: divergences/D10-task-id-expiry.md
