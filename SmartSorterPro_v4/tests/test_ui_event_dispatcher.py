from threading import Thread

import pytest

from gui.services.ui_event_dispatcher import (
    UIEvent,
    UIEventDispatcher,
    UI_EVENT_SORTING_DONE,
    UI_EVENT_STATS,
    UI_EVENT_UNDO_DONE,
    UI_EVENT_OPERATION_PROGRESS,
    OperationProgress,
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



def test_progress_events_are_coalesced_by_operation_without_unbounded_queue_growth():
    dispatcher = UIEventDispatcher()
    first = UIEvent(
        UI_EVENT_OPERATION_PROGRESS,
        (OperationProgress("op-1", "Scanning", 0.1, None, None, "Сканирование", True),),
    )
    latest = UIEvent(
        UI_EVENT_OPERATION_PROGRESS,
        (OperationProgress("op-1", "Scanning", 0.8, None, None, "Сканирование", True),),
    )

    assert dispatcher.publish_coalesced("operation:op-1", first)
    assert dispatcher.publish_coalesced("operation:op-1", latest)

    assert dispatcher.drain() == [latest]
    assert dispatcher.drain() == []


def test_progress_coalescing_keeps_other_events_fifo_and_separates_operations():
    dispatcher = UIEventDispatcher()
    progress_a = UIEvent(
        UI_EVENT_OPERATION_PROGRESS,
        (OperationProgress("op-a", "Sorting", 0.5, None, None, "Сортировка", True),),
    )
    progress_b = UIEvent(
        UI_EVENT_OPERATION_PROGRESS,
        (OperationProgress("op-b", "Scanning", 0.2, None, None, "Анализ", True),),
    )
    stats = UIEvent(UI_EVENT_STATS, (10, 0, 0, 1.0))

    assert dispatcher.publish_coalesced("operation:op-a", progress_a)
    assert dispatcher.publish(stats)
    assert dispatcher.publish_coalesced("operation:op-b", progress_b)

    assert dispatcher.drain() == [progress_a, stats, progress_b]


def test_coalesced_progress_remains_drainable_after_dispatcher_close():
    dispatcher = UIEventDispatcher()
    latest = UIEvent(
        UI_EVENT_OPERATION_PROGRESS,
        (OperationProgress("op-1", "Sorting", 0.9, None, None, "Перемещение", True),),
    )
    dispatcher.publish_coalesced("operation:op-1", latest)
    dispatcher.close()

    assert dispatcher.drain() == [latest]
    assert not dispatcher.publish_coalesced("operation:op-1", latest)


def test_operation_progress_validates_identity_fraction_and_counters():
    with pytest.raises(ValueError):
        OperationProgress("", "Scanning", 0.5, None, None, "Анализ", True)
    with pytest.raises(ValueError):
        OperationProgress("op-1", "Scanning", 1.5, None, None, "Анализ", True)
    with pytest.raises(ValueError):
        OperationProgress("op-1", "Scanning", 0.5, 5, 4, "Анализ", True)
