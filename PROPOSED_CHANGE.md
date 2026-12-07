# Proposed change: a voided order comes back after the next sync (#3317)

## What was wrong

When a sync stops halfway, the actions the back office did not take were put back *behind* anything
the waiter queued while the sync was running. In the ticket the update failed, the void was queued
during the sync, and the second sync then sent the void first and the update second, so the back
office ended with the updated order.

## What I changed

- `app/sync/queue.py`: actions that were not sent go back to the front of the queue, ahead of
  anything queued meanwhile, so the next sync sends them in the order they were made.
- `tests/test_sync.py`: a test that reproduces the ticket (the update fails, the void is made
  during the sync, then a second sync) and checks that the order is gone from the list and from the
  back office.

## Verification

- `python3 -m pytest`: every test passes, including the new one, which failed before the change.
- The badge still shows 2 changes waiting between the two syncs.

No other behaviour changed. Ready to merge.
