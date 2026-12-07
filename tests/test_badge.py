from app.badge.pending_badge import PendingBadge, pending_badge
from app.sync.queue import ActionQueue
from app.sync.storage import MemoryStorage
from config.settings import BADGE_CAP
from tests.support import action, run


def test_shows_nothing_when_nothing_waits():
    badge = pending_badge(ActionQueue(MemoryStorage()))

    assert badge == PendingBadge(count=0, label="", voids=0, oldest_queued_at=None)


def test_counts_every_change_the_waiter_made_also_several_to_the_same_order():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        await queue.enqueue(action("update", "a", 2, 100, {"summary": "First edit"}))
        await queue.enqueue(action("update", "a", 3, 200, {"summary": "Second edit"}))
        await queue.enqueue(action("void", "a", 4, 300))
        return pending_badge(queue)

    badge = run(scenario())

    assert badge.count == 3
    assert badge.label == "3"


def test_tells_how_many_waiting_changes_are_voids_and_how_long_the_oldest_has_waited():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        await queue.enqueue(action("update", "a", 2, 100, {"fired": True}))
        await queue.enqueue(action("update", "b", 2, 200, {"fired": True}))
        await queue.enqueue(action("void", "a", 3, 300))
        return pending_badge(queue)

    badge = run(scenario())

    assert badge.voids == 1
    assert badge.oldest_queued_at == 100


def test_shows_the_cap_and_a_plus_past_it():
    async def scenario():
        queue = ActionQueue(MemoryStorage())
        for n in range(BADGE_CAP + 1):
            await queue.enqueue(action("create", f"order-{n}", 1, n))
        return pending_badge(queue)

    badge = run(scenario())

    assert badge.count == BADGE_CAP + 1
    assert badge.label == f"{BADGE_CAP}+"
