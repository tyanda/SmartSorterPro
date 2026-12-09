from threading import Thread

import pytest

from gui.services.ui_event_dispatcher import (
    UIEvent,
    UIEventDispatcher,
    UI_EVENT_SORTING_DONE,
    UI_EVENT_STATS,
    UI_EVENT_UNDO_DONE,
)


def test_dispatcher_accepts_events_from_worker_thread_in_fifo_order():
    dispatcher = UIEventDispatcher()
    published = []

    def publish_events():
        for index in range(5):
            event = UIEvent(UI_EVENT_STATS, (index,))
            published.append(event)
            assert dispatcher.publish(event)

    worker = Thread(target=publish_events)
    worker.start()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert dispatcher.drain() == published
    assert dispatcher.drain() == []


def test_dispatcher_close_rejects_new_events_but_preserves_pending_completion():
    dispatcher = UIEventDispatcher()
    pending = UIEvent(UI_EVENT_SORTING_DONE, (10, 0, 2, 1, False))

    assert dispatcher.publish(pending)
    dispatcher.close()

    assert dispatcher.is_closed
    assert not dispatcher.publish(UIEvent(UI_EVENT_UNDO_DONE, (1, 0)))
    assert dispatcher.drain() == [pending]


def test_dispatcher_drain_limit_leaves_remaining_events_queued():
    dispatcher = UIEventDispatcher()
    events = [UIEvent(UI_EVENT_STATS, (index,)) for index in range(4)]
    for event in events:
        assert dispatcher.publish(event)

    assert dispatcher.drain(limit=2) == events[:2]
    assert dispatcher.drain(limit=2) == events[2:]


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "2"])
def test_dispatcher_rejects_invalid_drain_limit(limit):
    with pytest.raises(ValueError):
        UIEventDispatcher().drain(limit=limit)


def test_dispatcher_rejects_non_event_values():
    with pytest.raises(TypeError):
        UIEventDispatcher().publish("not an event")


def test_ui_event_requires_a_non_empty_name_and_tuple_payload():
    with pytest.raises(ValueError):
        UIEvent(" ")
    with pytest.raises(TypeError):
        UIEvent(UI_EVENT_STATS, [1])
