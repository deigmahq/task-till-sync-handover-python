"""The list of open orders the till shows, and how a change is applied to it."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import reduce
from typing import Iterable, Mapping, Sequence

from app.sync.actions import QueuedAction


@dataclass(frozen=True)
class Order:
    id: str
    summary: str
    fired: bool
    #: Counts the changes made to this order on the till that owns it; the first is 1.
    version: int


@dataclass(frozen=True)
class OrdersState:
    #: What the list shows, in the order the orders were created.
    orders: tuple[Order, ...] = ()
    #: Orders the waiter voided, with the version of the void, so a version is never used twice.
    voided: Mapping[str, int] = field(default_factory=dict)


EMPTY_STATE = OrdersState()


def apply_action(state: OrdersState, action: QueuedAction) -> OrdersState:
    """Applies one action to the local state. Unknown orders and stale versions leave it as it was."""
    if action.kind == "create":
        known = any(order.id == action.order_id for order in state.orders)
        if known or action.order_id in state.voided:
            return state
        order = Order(
            id=action.order_id,
            summary=action.fields.get("summary", ""),
            fired=action.fields.get("fired", False),
            version=action.version,
        )
        return replace(state, orders=(*state.orders, order))
    if action.kind == "update":
        return replace(
            state,
            orders=tuple(
                replace(order, **action.fields, version=action.version)
                if order.id == action.order_id and action.version > order.version
                else order
                for order in state.orders
            ),
        )
    return OrdersState(
        orders=tuple(order for order in state.orders if order.id != action.order_id),
        voided={**state.voided, action.order_id: action.version},
    )


def next_version(state: OrdersState, order_id: str) -> int:
    """The version the next change to an order carries."""
    order = next((entry for entry in state.orders if entry.id == order_id), None)
    return max(order.version if order else 0, state.voided.get(order_id, 0)) + 1


def reconcile(
    state: OrdersState,
    remote: Iterable[Order],
    pending: Sequence[QueuedAction],
) -> OrdersState:
    """
    The state after a sync: what the back office holds, with the changes it has not heard yet laid
    back on top, so the list does not jump while those are still waiting.
    """
    base = OrdersState(orders=tuple(remote), voided=dict(state.voided))
    return reduce(apply_action, pending, base)
