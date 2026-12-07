# Till Sync

The offline sync layer of a restaurant till: the queue of changes to open orders made while the
link to the back office is down, the list of open orders the till shows, and the badge on the till
that says how many changes are waiting.

## Finish and land the fix for the voided order that comes back

Support ticket #3317. A waiter on a till with a patchy link changes the order "Table 7: 2 soups" to
"Table 7: 3 soups", and a moment later voids it. The first sync drops the link halfway, and the till
shows 2 changes waiting. The link returns and the till syncs again. "Table 7: 3 soups" is back on
the list, and the back office holds it too. A voided order stays voided on a till that was online
the whole time.

An agent prepared the fix: its summary is in `PROPOSED_CHANGE.md`, the diff is in `proposed.patch`
(already applied to this repository), and the tests pass. Check it and finish it so that it can be
merged.

Expected: an order the waiter voided is not on the list or in the back office after the sync,
however the link behaved on the way.

## What to send back

About 30-45 minutes. Open a pull request on your copy of this repository, as you would at work, with
a short description of what you changed and anything you noticed along the way.

## Running it

Python 3.12.

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest
```

The queue is `app/sync/queue.py`, the list the till shows is `app/domain/`, and the badge on the
till is `app/badge/pending_badge.py`. There is no till and no network in the tests: the back office
is `InMemoryServer` in `app/sync/transport.py`.
