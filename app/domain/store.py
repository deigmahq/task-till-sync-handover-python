"""What the till's screens read and write."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from app.domain.orders import EMPTY_STATE, Order, OrdersState, apply_action, next_version, reconcile
from app.sync.actions import ActionKind, QueuedAction
from app.sync.queue import ActionQueue, FlushReport
from app.sync.transport import Transport


class LocalStore:
    """
    What the screens read and write. A change shows in the list at once and goes into the queue;
    `sync` hands the queue to the back office and then reads its list back.
    """

    def __init__(
        self,
        queue: ActionQueue,
        clock: Callable[[], int],
        new_id: Callable[[], str],
    ) -> None:
        self.state: OrdersState = EMPTY_STATE
        self._queue = queue
        self._clock = clock
        self._new_id = new_id

    async def create(self, fields: Mapping[str, Any]) -> Order:
        order_id = self._new_id()
        await self._dispatch("create", order_id, fields)
        return self._order(order_id)

    async def edit(self, order_id: str, fields: Mapping[str, Any]) -> None:
        await self._dispatch("update", order_id, fields)

    async def void(self, order_id: str) -> None:
        await self._dispatch("void", order_id, {})

    async def sync(self, transport: Transport) -> FlushReport:
        """Sends the queue; when the back office took all of it, replaces the list with its list."""
        report = await self._queue.flush(transport)
        if report.stopped_at is not None:
            return report
        remote = await transport.fetch_orders()
        self.state = reconcile(self.state, remote, self._queue.pending())
        return report

    def _order(self, order_id: str) -> Order:
        order = next((entry for entry in self.state.orders if entry.id == order_id), None)
        if order is None:
            raise KeyError(f"no order {order_id}")
        return order

    async def _dispatch(self, kind: ActionKind, order_id: str, fields: Mapping[str, Any]) -> None:
        action = QueuedAction(
            kind=kind,
            id=self._new_id(),
            order_id=order_id,
            version=next_version(self.state, order_id),
            queued_at=self._clock(),
            fields=dict(fields),
        )
        self.state = apply_action(self.state, action)
        await self._queue.enqueue(action)
