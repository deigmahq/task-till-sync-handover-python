"""Helpers the tests share."""

from __future__ import annotations

import asyncio
import itertools
from typing import Any, Awaitable, Mapping, TypeVar

from app.domain.store import LocalStore
from app.sync.actions import ActionKind, QueuedAction
from app.sync.queue import ActionQueue
from app.sync.storage import MemoryStorage
from app.sync.transport import InMemoryServer, create_transport
from config.settings import SYNC_API_KEY

T = TypeVar("T")


def run(scenario: Awaitable[T]) -> T:
    """Runs one test scenario on a fresh event loop."""

    async def main() -> T:
        return await scenario

    return asyncio.run(main())


async def begin(scenario: Awaitable[T]) -> "asyncio.Future[T]":
    """Starts a scenario and lets it run until it first has to wait, as a call on a real link does."""
    task = asyncio.ensure_future(scenario)
    await asyncio.sleep(0)
    return task


class App:
    """A till with an empty list, a queue backed by memory, and a back office to sync with."""

    def __init__(self) -> None:
        self.storage = MemoryStorage()
        self.server = InMemoryServer(SYNC_API_KEY)
        self.transport = create_transport(self.server)
        self.queue = ActionQueue(self.storage)
        ids = itertools.count(1)
        clock = itertools.count(1_100, 100)
        self.store = LocalStore(self.queue, lambda: next(clock), lambda: f"id-{next(ids)}")


def make_app() -> App:
    return App()


_counter = itertools.count(1)


def action(
    kind: ActionKind,
    order_id: str,
    version: int,
    queued_at: int,
    fields: Mapping[str, Any] | None = None,
) -> QueuedAction:
    """An action as the store would have queued it."""
    fields = dict(fields or {})
    if kind == "void":
        fields = {}
    elif kind == "create":
        fields = {"summary": "", "fired": False, **fields}
    return QueuedAction(
        kind=kind,
        id=f"action-{next(_counter)}",
        order_id=order_id,
        version=version,
        queued_at=queued_at,
        fields=fields,
    )
