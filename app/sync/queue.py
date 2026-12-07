"""The queue of changes the back office has not heard about yet."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Sequence

from app.lib.persist import decode_queue, encode_queue
from app.sync.actions import QueuedAction
from app.sync.storage import KeyValueStorage
from app.sync.transport import Transport
from config.settings import QUEUE_LIMIT, QUEUE_STORAGE_KEY


class QueueFullError(Exception):
    def __init__(self) -> None:
        super().__init__(f"the queue holds {QUEUE_LIMIT} actions already")


@dataclass(frozen=True)
class FlushReport:
    #: Ids of the actions the back office took, in the order it took them.
    sent: list[str] = field(default_factory=list)
    #: The id of the action that stopped the flush, or None when everything was sent.
    stopped_at: str | None = None


def merge_actions(queued: Sequence[QueuedAction], incoming: Sequence[QueuedAction]) -> list[QueuedAction]:
    """
    Joins `incoming` to `queued`. Actions keep the order they arrive in, and an action that is
    queued already (same id) is not queued a second time.
    """
    merged = list(queued)
    known = {action.id for action in merged}
    for action in incoming:
        if action.id in known:
            continue
        known.add(action.id)
        merged.append(action)
    return merged


class ActionQueue:
    """
    The changes the waiters made that the back office has not heard about yet. Whatever is handed to
    the transport stays "pending" until the back office takes it. Changes come from the till's own
    screen and from its lock-screen quick keys, which hand their changes over when the till is next
    unlocked.
    """

    def __init__(self, storage: KeyValueStorage) -> None:
        self._storage = storage
        self._queued: list[QueuedAction] = []
        self._in_flight: list[QueuedAction] = []
        self._running: asyncio.Future[FlushReport] | None = None

    async def load(self) -> None:
        """Reads what an earlier launch left behind. Call once, before the first flush."""
        stored = decode_queue(await self._storage.get_item(QUEUE_STORAGE_KEY))
        self._queued = merge_actions(stored, self._queued)

    def pending(self) -> list[QueuedAction]:
        """Every pending action, oldest first."""
        return [*self._in_flight, *self._queued]

    async def enqueue(self, action: QueuedAction) -> None:
        if len(self.pending()) >= QUEUE_LIMIT:
            raise QueueFullError()
        self._queued = merge_actions(self._queued, [action])
        await self._save()

    async def flush(self, transport: Transport) -> FlushReport:
        """Sends what is pending, oldest first, and stops at the first action the back office does not take."""
        if self._running is not None:
            return await self._running
        running: asyncio.Future[FlushReport] = asyncio.get_running_loop().create_future()
        self._running = running
        try:
            report = await self._run(transport)
        except asyncio.CancelledError:
            running.cancel()
            raise
        except Exception as error:
            running.set_exception(error)
            running.exception()
            raise
        else:
            running.set_result(report)
            return report
        finally:
            self._running = None

    async def _run(self, transport: Transport) -> FlushReport:
        sending = self._queued
        self._queued = []
        self._in_flight = list(sending)
        sent: list[str] = []
        stopped_at: str | None = None
        try:
            for action in sending:
                try:
                    await transport.send(action)
                except Exception:
                    stopped_at = action.id
                    break
                sent.append(action.id)
                self._in_flight = [entry for entry in self._in_flight if entry.id != action.id]
        finally:
            # Also when the sync is cancelled (a timeout on a hung link): what the back office has not
            # confirmed stays pending, so the next sync sends it instead of losing it.
            # What the back office did not take goes back to the front of the queue: it is older than anything
            # queued while the flush was running, so it has to be sent first.
            self._queued = merge_actions(self._in_flight, self._queued)
            self._in_flight = []
        await self._save()
        return FlushReport(sent=sent, stopped_at=stopped_at)

    async def _save(self) -> None:
        await self._storage.set_item(QUEUE_STORAGE_KEY, encode_queue(self.pending()))
