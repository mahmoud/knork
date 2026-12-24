# D8: SIGTERM drain: finish in-flight work and reschedule on shutdown

## What it is

`docker stop` and Kubernetes send SIGTERM. The upstream now handles it:
the process loop stops, in-flight tasks get up to 10 seconds to finish
(the rest are cancelled), and the existing graceful path marks the worker
SHUTDOWN and reschedules what it still held. The fork runs that graceful
path on SIGINT (`KeyboardInterrupt`) and on `request_shutdown()`, and has
no SIGTERM handler: the process dies, and its tasks stay PROCESSING until
a peer's heartbeat check declares the worker dead.

## Evidence

One commit, `bq@c039e71db0dd` (authored by "Cursor Agent"), touching
`bq/app.py` only: 74 lines added, 2 removed. From `knork changes`:
`applies: conflict`, `conflicts: ["bq/app.py"]`,
`overlaps: ["bq/app.py"]`, `divergences: ["D1", "D2", "D3", "D4"]`.

The patch is written against the asyncio worker (D7, declined): it uses
`asyncio.Event`, `loop.add_signal_handler`, `asyncio.wait` and
`dispatch.aclose()`. None of that exists in the fork. What the fork has
instead is D2: `BeanQueue.request_shutdown()` sets the shutdown event and
sends a NOTIFY to wake a blocked poll; both processing loops check the
event and raise `SystemExit`; the handler for it calls
`executor.shutdown(wait=True)` and then reschedules.

## Assessment

1. Restate it in the fork's shape (recommended). Install a SIGTERM
   handler for the length of `process_tasks()` that calls
   `request_shutdown()`, and restore the previous handler on the way out.
   The drain and the reschedule are the code D2 already has. Bring the
   behavior of the upstream's test (a worker sent SIGTERM finishes its
   in-flight task and ends SHUTDOWN) into
   `tests/acceptance/test_worker_lifecycle.py`.
2. Cherry-pick. Not available: the patch does not apply and its
   primitives are asyncio's.
3. Handle SIGTERM in `bq/cmds/process.py` only. Smaller, but an
   application that calls `process_tasks()` itself would not get it.

One difference to decide while porting: the upstream gives in-flight
tasks 10 seconds and then cancels them. A thread cannot be cancelled, so
the fork's `executor.shutdown(wait=True)` waits for as long as the tasks
run. Either keep that (and rely on the platform's kill after its grace
period, after which a peer reschedules) or stop waiting after a
configured time and reschedule the worker's tasks while they still run.
If the port differs from the upstream here, the entry becomes a `design`
divergence with stance `keep` instead of being retired.

## What would change this

The owner asked for this on 2026-12-17. It would go back to `keep` if the
two applications turn out to stop their workers with SIGINT already, or if
the wait-or-give-up question above has no answer both can live with.

## Not established

- Nothing was run. That the fork loses in-flight work on SIGTERM is read
  from the code (no handler in `bq/` or `bq/cmds/`), not observed.
- `signal.signal` only works on the main thread. Whether either application
  call `process_tasks()` from another thread was not checked; the
  upstream's version skips the handler when it cannot install one.
- The upstream's e2e test of this (`tests/e2e/test_compose.py`,
  `test_graceful_shutdown`) belongs to D9 and was not run against the
  fork.
