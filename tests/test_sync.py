from tests.support import begin, make_app, run


def test_sends_a_new_order_to_the_back_office():
    async def scenario():
        app = make_app()
        await app.store.create({"summary": "Table 7: 2 soups", "fired": False})

        await app.store.sync(app.transport)
        return app

    app = run(scenario())

    assert [order.summary for order in app.server.snapshot()] == ["Table 7: 2 soups"]
    assert [order.summary for order in app.store.state.orders] == ["Table 7: 2 soups"]


def test_sends_an_edit_to_the_back_office():
    async def scenario():
        app = make_app()
        order = await app.store.create({"summary": "Table 7: 2 soups", "fired": False})
        await app.store.sync(app.transport)

        await app.store.edit(order.id, {"summary": "Table 7: 3 soups"})
        await app.store.sync(app.transport)
        return app

    app = run(scenario())

    assert [order.summary for order in app.server.snapshot()] == ["Table 7: 3 soups"]
    assert [order.summary for order in app.store.state.orders] == ["Table 7: 3 soups"]


def test_sends_a_void_to_the_back_office():
    async def scenario():
        app = make_app()
        order = await app.store.create({"summary": "Table 7: 2 soups", "fired": False})
        await app.store.sync(app.transport)

        await app.store.void(order.id)
        await app.store.sync(app.transport)
        return app

    app = run(scenario())

    assert app.server.snapshot() == []
    assert app.store.state.orders == ()


def test_leaves_the_list_as_it_was_when_the_back_office_cannot_be_reached():
    async def scenario():
        app = make_app()
        await app.store.create({"summary": "Table 7: 2 soups", "fired": False})
        app.server.fail_next()

        report = await app.store.sync(app.transport)
        return app, report

    app, report = run(scenario())

    assert report.stopped_at is not None
    assert app.server.snapshot() == []
    assert [order.summary for order in app.store.state.orders] == ["Table 7: 2 soups"]


def test_keeps_an_order_voided_when_the_edit_before_it_had_to_be_sent_again():
    async def scenario():
        app = make_app()
        order = await app.store.create({"summary": "Table 7: 2 soups", "fired": False})
        await app.store.sync(app.transport)

        await app.store.edit(order.id, {"summary": "Table 7: 3 soups"})
        app.server.fail_next(lambda queued: queued.kind == "update")
        first_sync = await begin(app.store.sync(app.transport))
        await app.store.void(order.id)
        await first_sync
        await app.store.sync(app.transport)
        return app

    app = run(scenario())

    assert app.server.snapshot() == []
    assert app.store.state.orders == ()
