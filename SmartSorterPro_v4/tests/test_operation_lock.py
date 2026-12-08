import threading

from core import sorter, undo


def test_undo_waits_for_sorting_operation_to_release_shared_lock(tmp_path, monkeypatch):
    sort_entered = threading.Event()
    release_sort = threading.Event()
    undo_entered = threading.Event()

    def blocked_sort(*_args, **_kwargs):
        sort_entered.set()
        assert release_sort.wait(3)
        return 0, 0, 0, 0

    def fake_undo(*_args, **_kwargs):
        undo_entered.set()
        return 0, 0

    monkeypatch.setattr(sorter, "_sort_directory_unlocked", blocked_sort)
    monkeypatch.setattr(undo, "_undo_sorting_unlocked", fake_undo)

    sort_thread = threading.Thread(target=sorter.sort_directory, args=(str(tmp_path),))
    undo_thread = threading.Thread(target=undo.undo_sorting, args=(str(tmp_path),))
    sort_thread.start()
    assert sort_entered.wait(2)
    undo_thread.start()

    assert not undo_entered.wait(0.15)
    release_sort.set()
    sort_thread.join(2)
    undo_thread.join(2)

    assert not sort_thread.is_alive()
    assert not undo_thread.is_alive()
    assert undo_entered.is_set()


def test_two_sorting_calls_are_serialized(tmp_path, monkeypatch):
    first_entered = threading.Event()
    release_first = threading.Event()
    second_entered = threading.Event()
    call_count = 0
    count_lock = threading.Lock()

    def controlled_sort(*_args, **_kwargs):
        nonlocal call_count
        with count_lock:
            call_count += 1
            current = call_count
        if current == 1:
            first_entered.set()
            assert release_first.wait(3)
        else:
            second_entered.set()
        return 0, 0, 0, 0

    monkeypatch.setattr(sorter, "_sort_directory_unlocked", controlled_sort)
    first = threading.Thread(target=sorter.sort_directory, args=(str(tmp_path),))
    second = threading.Thread(target=sorter.sort_directory, args=(str(tmp_path),))
    first.start()
    assert first_entered.wait(2)
    second.start()

    assert not second_entered.wait(0.15)
    release_first.set()
    first.join(2)
    second.join(2)

    assert not first.is_alive()
    assert not second.is_alive()
    assert second_entered.is_set()
