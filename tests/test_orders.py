from app.domain.orders import EMPTY_STATE, Order, apply_action, next_version, reconcile
from tests.support import action


def test_shows_a_created_order_and_applies_edits_to_it():
    state = apply_action(EMPTY_STATE, action("create", "a", 1, 100, {"summary": "One"}))
    state = apply_action(state, action("update", "a", 2, 200, {"fired": True}))

    assert state.orders == (Order("a", "One", True, 2),)


def test_ignores_an_edit_that_is_older_than_the_order():
    state = apply_action(EMPTY_STATE, action("create", "a", 1, 100, {"summary": "One"}))
    state = apply_action(state, action("update", "a", 3, 300, {"summary": "Three"}))
    state = apply_action(state, action("update", "a", 2, 200, {"summary": "Two"}))

    assert [order.summary for order in state.orders] == ["Three"]


def test_removes_a_voided_order_and_remembers_the_version_of_the_void():
    state = apply_action(EMPTY_STATE, action("create", "a", 1, 100))
    state = apply_action(state, action("void", "a", 2, 200))

    assert state.orders == ()
    assert next_version(state, "a") == 3


def test_does_not_bring_back_an_order_that_was_voided():
    state = apply_action(EMPTY_STATE, action("create", "a", 1, 100))
    state = apply_action(state, action("void", "a", 2, 200))
    state = apply_action(state, action("create", "a", 1, 100))

    assert state.orders == ()


def test_numbers_the_next_change_of_an_order_after_the_last_one():
    state = apply_action(EMPTY_STATE, action("create", "a", 1, 100))

    assert next_version(state, "a") == 2
    assert next_version(state, "never-seen") == 1


def test_lays_changes_the_back_office_has_not_heard_on_top_of_its_list():
    remote = [Order("a", "One", False, 1)]
    pending = [action("update", "a", 2, 200, {"summary": "One, edited"})]

    state = reconcile(EMPTY_STATE, remote, pending)

    assert [order.summary for order in state.orders] == ["One, edited"]
