"""The badge on the till."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence

from app.sync.actions import QueuedAction
from config.settings import BADGE_CAP


class _HasPending(Protocol):
    def pending(self) -> Sequence[QueuedAction]: ...


@dataclass(frozen=True)
class PendingBadge:
    #: Changes the waiters made that the back office has not heard about yet.
    count: int
    #: What the till shows: empty when nothing waits, "99+" past the cap.
    label: str
    #: How many of those changes are voids.
    voids: int
    #: When the oldest waiting change was made, or None when nothing waits.
    oldest_queued_at: int | None


def pending_badge(queue: _HasPending) -> PendingBadge:
    """
    The badge on the till and the "waiting to sync" chip. It counts what the waiter did, not what
    will be sent: three edits and a void of one order are four changes waiting, and the waiter sees
    four.
    """
    pending = queue.pending()
    count = len(pending)
    if count == 0:
        label = ""
    elif count > BADGE_CAP:
        label = f"{BADGE_CAP}+"
    else:
        label = str(count)
    return PendingBadge(
        count=count,
        label=label,
        voids=sum(1 for action in pending if action.kind == "void"),
        oldest_queued_at=None if count == 0 else min(action.queued_at for action in pending),
    )
