import pytest

from app.sync.transport import InMemoryServer, TransportError, create_transport
from config.settings import SYNC_API_KEY, SYNC_API_URL
from tests.support import action, run


def test_sends_the_tills_key_with_every_request():
    async def scenario():
        server = InMemoryServer(SYNC_API_KEY)
        transport = create_transport(server)

        await transport.send(action("create", "a", 1, 100, {"summary": "One"}))
        await transport.fetch_orders()
        return server

    server = run(scenario())

    assert len(server.requests) == 2
    for request in server.requests:
        assert request.authorization == f"Bearer {SYNC_API_KEY}"
        assert request.url.startswith(SYNC_API_URL)


def test_applies_nothing_when_the_key_is_not_accepted():
    async def scenario():
        server = InMemoryServer(SYNC_API_KEY)
        transport = create_transport(server, f"{SYNC_API_KEY}-rotated")
        with pytest.raises(TransportError):
            await transport.send(action("create", "a", 1, 100))
        return server

    assert run(scenario()).snapshot() == []


def test_loses_one_request_on_fail_next_and_takes_the_next():
    async def scenario():
        server = InMemoryServer(SYNC_API_KEY)
        transport = create_transport(server)
        server.fail_next()

        with pytest.raises(TransportError, match="connection dropped"):
            await transport.send(action("create", "a", 1, 100))
        await transport.send(action("create", "a", 1, 100))
        return server

    assert [order.id for order in run(scenario()).snapshot()] == ["a"]
