# D10: task id expiry fix

## What it is

In the upstream, a processor that rolls back a nested transaction leaves
every attribute of its task expired, the primary key included. The
auto-complete step then reads `task.id` on the event loop, the lazy load
needs a greenlet, and SQLAlchemy raises `MissingGreenlet`. The fix
refreshes the task first when it is expired.

## Evidence

One commit, `bq@4c5a7acf9ed8` (Fang-Pen Lin, 2026-09-29, shipped in
`2.0.0rc2`): 11 lines in `bq/processors/processor.py` and one new test,
`test_auto_complete_after_nested_rollback`. From `knork changes`:
`applies: conflict` on both files, `overlaps: []`. The fork has not
touched `bq/processors/processor.py` since the base; the patch conflicts
because it is written against the AsyncSession processor of D7
(`async_object_session`, `await db.refresh(task)`).

The fork's `Processor.process` has the same step on a sync session:
`logger.info("Task %s auto complete", task.id)` after the nested block.

## Assessment

1. Decline (proposed). `MissingGreenlet` is raised when an AsyncSession
   has to load an attribute outside a greenlet. A sync Session loads an
   expired attribute on access, so the same line in the fork issues a
   SELECT and goes on.
2. Take the test only. Port `test_auto_complete_after_nested_rollback` to
   the sync processor as a regression test of the claim in option 1. It is
   cheap, and it turns this entry's reason from an argument into a result.

Option 2 would be the stronger record; the proposal is `keep` either way.

## What would change this

The ported test failing on the fork, or a report from an application of
a task that failed after a processor rolled back its savepoint.

## Not established

- The sync behavior was not run. The claim rests on how SQLAlchemy's sync
  Session treats expired attributes, not on a test in the fork.
- Whether any application processor rolls back the savepoint it is
  given was not checked.
