"""Where the queue is kept between launches."""

from __future__ import annotations

from typing import Protocol


class KeyValueStorage(Protocol):
    """
    The key-value store the queue is kept in between launches. On a till this is the device's own
    store; the shape is the one every such store has, so the sync layer does not care which it is
    given.
    """

    async def get_item(self, key: str) -> str | None: ...

    async def set_item(self, key: str, value: str) -> None: ...

    async def remove_item(self, key: str) -> None: ...


class MemoryStorage:
    """Keeps everything in memory: for tests, and for the first launch before the device store is up."""

    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    async def get_item(self, key: str) -> str | None:
        return self._values.get(key)

    async def set_item(self, key: str, value: str) -> None:
        self._values[key] = value

    async def remove_item(self, key: str) -> None:
        self._values.pop(key, None)
