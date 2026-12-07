"""How the queue is written to and read from the till's store."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Sequence

from app.sync.actions import QueuedAction


def encode_queue(actions: Sequence[QueuedAction]) -> str:
    return json.dumps([asdict(action) for action in actions])


def decode_queue(stored: str | None) -> list[QueuedAction]:
    """The actions in a stored queue; anything that is not a list of actions reads as an empty queue."""
    if stored is None:
        return []
    try:
        parsed = json.loads(stored)
        if not isinstance(parsed, list):
            return []
        return [QueuedAction(**entry) for entry in parsed]
    except (ValueError, TypeError):
        return []
