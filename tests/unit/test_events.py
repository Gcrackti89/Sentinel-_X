from backend.app.services.event_service import EventService


def test_event_history_and_subscriber_overflow_are_bounded() -> None:
    events = EventService(history_limit=2, subscriber_queue_size=1)
    subscriber = events.subscribe()

    events.publish("command", "first")
    events.publish("command", "second")

    assert len(events.recent(2)) == 2
    assert subscriber.get_nowait() is None

