"""The unit the queue carries: one change a waiter made to an order."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

ActionKind = Literal["create", "update", "void"]


@dataclass(frozen=True)
class QueuedAction:
    """One change a waiter made, waiting for the back office to hear about it."""

    kind: ActionKind
    #: Unique per action; the queue and the back office both use it to recognise a repeat.
    id: str
    order_id: str
    #: The order's version this change produces (see `Order.version`).
    version: int
    #: When the waiter made the change, by the till's clock, in milliseconds.
    queued_at: int
    #: The summary and the fired flag a create sets or an update changes; empty for a void.
    fields: Mapping[str, Any] = field(default_factory=dict)
