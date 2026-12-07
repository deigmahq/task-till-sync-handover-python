import pytest

from app.sync.queue import ActionQueue, FlushReport, QueueFullError
from app.sync.storage import MemoryStorage
from config.settings import QUEUE_LIMIT
from tests.support import action, make_app, run


def test_reports_actions_in_the_order_they_were_queued():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        first = action("create", "a", 1, 100, {"summary": "One"})
        second = action("create", "b", 1, 200, {"summary": "Two"})
        third = action("update", "a", 2, 300, {"fired": True})
        for queued in (first, second, third):
            await queue.enqueue(queued)
        return queue, (first, second, third)

    queue, (first, second, third) = run(scenario())

    assert [queued.id for queued in queue.pending()] == [first.id, second.id, third.id]


def test_queues_an_action_once_however_often_it_is_handed_over():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        queued = action("create", "a", 1, 100)
        await queue.enqueue(queued)
        await queue.enqueue(queued)
        return queue

    assert len(run(scenario()).pending()) == 1


def test_refuses_new_actions_once_it_is_full():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        for n in range(QUEUE_LIMIT):
            await queue.enqueue(action("create", f"order-{n}", 1, n))
        with pytest.raises(QueueFullError):
            await queue.enqueue(action("create", "one-more", 1, 0))

    run(scenario())


def test_is_still_there_after_the_till_restarts():
    async def scenario():
        storage = MemoryStorage()
        before = ActionQueue(storage)
        first = action("create", "a", 1, 100)
        second = action("update", "a", 2, 200, {"fired": True})
        await before.enqueue(first)
        await before.enqueue(second)

        after = ActionQueue(storage)
        await after.load()
        return after, [first, second]

    after, expected = run(scenario())

    assert after.pending() == expected


def test_sends_everything_in_order_and_is_empty_afterwards():
    async def scenario():
        app = make_app()
        await app.queue.enqueue(action("create", "a", 1, 100, {"summary": "One"}))
        await app.queue.enqueue(action("update", "a", 2, 200, {"fired": True}))
        await app.queue.enqueue(action("create", "b", 1, 300, {"summary": "Two"}))
        report = await app.queue.flush(app.transport)
        return app, report

    app, report = run(scenario())

    assert report.stopped_at is None
    assert len(report.sent) == 3
    assert app.server.applied == ["create", "update", "create"]
    assert app.queue.pending() == []


def test_stops_at_the_first_action_the_back_office_does_not_take_and_keeps_the_rest():
    async def scenario():
        app = make_app()
        first = action("create", "a", 1, 100, {"summary": "One"})
        second = action("create", "b", 1, 200, {"summary": "Two"})
        third = action("create", "c", 1, 300, {"summary": "Three"})
        for queued in (first, second, third):
            await app.queue.enqueue(queued)
        app.server.fail_next(lambda queued: queued.order_id == "b")

        report = await app.queue.flush(app.transport)
        kept = [queued.id for queued in app.queue.pending()]

        await app.queue.flush(app.transport)
        return app, (first, second, third), report, kept

    app, (first, second, third), report, kept = run(scenario())

    assert report == FlushReport(sent=[first.id], stopped_at=second.id)
    assert kept == [second.id, third.id]
    assert [order.id for order in app.server.snapshot()] == ["a", "b", "c"]
