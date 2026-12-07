"""What the queue and the store need of the network, and the back office in memory."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Callable, Literal, Protocol

from app.domain.orders import Order
from app.sync.actions import ActionKind, QueuedAction
from config.settings import SYNC_API_KEY, SYNC_API_URL


class Transport(Protocol):
    """What the queue and the store need of the network."""

    async def send(self, action: QueuedAction) -> None:
        """Tells the back office about one change. Raises when the back office did not take it."""

    async def fetch_orders(self) -> list[Order]:
        """Every open order the back office holds for this till."""


class TransportError(Exception):
    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class RecordedRequest:
    method: Literal["GET", "POST"]
    url: str
    authorization: str
    action: QueuedAction | None


class InMemoryServer:
    """
    The back office, in memory. It applies changes in the order they reach it and treats an update
    of an order it does not hold as a create, the way the real API does, so tests need neither a
    till nor a network.
    """

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._orders: dict[str, Order] = {}
        self._drops: list[Callable[[QueuedAction], bool]] = []
        #: Every request that reached the back office, in order.
        self.requests: list[RecordedRequest] = []
        #: The kind of every change the back office applied, in the order it applied them.
        self.applied: list[ActionKind] = []

    def fail_next(self, match: Callable[[QueuedAction], bool] = lambda action: True) -> None:
        """The next request that matches is lost on the way: the back office never sees it."""
        self._drops.append(match)

    def snapshot(self) -> list[Order]:
        """The orders the back office holds, oldest first."""
        return list(self._orders.values())

    def receive(self, authorization: str, action: QueuedAction) -> None:
        self._record("POST", authorization, action)
        self._authorize(authorization)
        lost = next((i for i, match in enumerate(self._drops) if match(action)), None)
        if lost is not None:
            del self._drops[lost]
            raise TransportError("connection dropped", 0)
        self._apply(action)

    def list(self, authorization: str) -> list[Order]:
        self._record("GET", authorization, None)
        self._authorize(authorization)
        return self.snapshot()

    def _record(self, method: Literal["GET", "POST"], authorization: str, action: QueuedAction | None) -> None:
        self.requests.append(RecordedRequest(method, f"{SYNC_API_URL}/orders", authorization, action))

    def _authorize(self, authorization: str) -> None:
        if authorization != f"Bearer {self._api_key}":
            raise TransportError("unauthorized", 401)

    def _apply(self, action: QueuedAction) -> None:
        if action.kind == "create":
            if action.order_id not in self._orders:
                self._orders[action.order_id] = Order(
                    id=action.order_id,
                    summary=action.fields.get("summary", ""),
                    fired=action.fields.get("fired", False),
                    version=action.version,
                )
        elif action.kind == "update":
            held = self._orders.get(action.order_id) or Order(action.order_id, "", False, 0)
            self._orders[action.order_id] = Order(
                id=held.id,
                summary=action.fields.get("summary", held.summary),
                fired=action.fields.get("fired", held.fired),
                version=action.version,
            )
        else:
            self._orders.pop(action.order_id, None)
        self.applied.append(action.kind)


def create_transport(server: InMemoryServer, api_key: str = SYNC_API_KEY) -> Transport:
    """A transport that talks to `server` with the till's key."""
    authorization = f"Bearer {api_key}"

    class _Transport:
        async def send(self, action: QueuedAction) -> None:
            # A request leaves the till and the answer comes back later, as it does on a real link.
            await asyncio.sleep(0)
            server.receive(authorization, action)

        async def fetch_orders(self) -> list[Order]:
            await asyncio.sleep(0)
            return server.list(authorization)

    return _Transport()
