import json
import os
import errno

from core import sorter, undo


def _force_cross_device_link(monkeypatch, source, destination):
    real_link = os.link

    def link(src, dest, **kwargs):
        if os.fspath(src) == str(source) and os.fspath(dest) == str(destination):
            raise OSError(errno.EXDEV, "cross-device link")
        return real_link(src, dest, **kwargs)

    monkeypatch.setattr(sorter.os, "link", link)


def test_duplicate_is_moved_to_quarantine_and_journaled(tmp_path, monkeypatch):
    root = tmp_path
    source = root / "photo.jpg"
    destination = root / "Images_Web" / "photo.jpg"
    destination.parent.mkdir()
    source.write_bytes(b"same")
    destination.write_bytes(b"same")

    monkeypatch.setattr(sorter, "get_config", lambda: {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
    })
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _: False)
    monkeypatch.setattr(sorter, "are_files_duplicates", lambda *_: True)

    result = sorter.sort_directory(str(root), silent=True)

    quarantined = root / ".SmartSorterPro_Quarantine" / "photo.jpg"
    assert result == (1, 0, 0, 1)
    assert quarantined.read_bytes() == b"same"
    assert not source.exists()
    log = json.loads((root / "sort_log.json").read_text(encoding="utf-8"))
    assert log["moves"] == [[
        "photo.jpg",
        os.path.join(".SmartSorterPro_Quarantine", "photo.jpg"),
    ]]


def test_undo_does_not_overwrite_and_keeps_failure_in_log(tmp_path):
    source = tmp_path / "file.txt"
    destination = tmp_path / "Sorted" / "file.txt"
    destination.parent.mkdir()
    source.write_text("new", encoding="utf-8")
    destination.write_text("sorted", encoding="utf-8")
    log_path = tmp_path / "sort_log.json"
    undo.write_sort_log(str(log_path), {"moves": [["file.txt", "Sorted/file.txt"]]})

    assert undo.undo_sorting(str(tmp_path)) == (0, 1)

    assert source.read_text(encoding="utf-8") == "new"
    assert destination.read_text(encoding="utf-8") == "sorted"
    log = json.loads(log_path.read_text(encoding="utf-8"))
    assert log["moves"] == [["file.txt", "Sorted/file.txt"]]
    assert log["failed"][0]["src"] == "file.txt"


def test_undo_recovers_move_completed_before_crash(tmp_path):
    source = tmp_path / "file.txt"
    destination = tmp_path / "Sorted" / "file.txt"
    destination.parent.mkdir()
    destination.write_text("original data", encoding="utf-8")
    log_path = tmp_path / "sort_log.json"
    undo.write_sort_log(str(log_path), {
        "moves": [["file.txt", os.path.join("Sorted", "file.txt")]],
        "failed": [],
    })

    assert undo.undo_sorting(str(tmp_path)) == (1, 0)

    assert source.read_text(encoding="utf-8") == "original data"
    assert not destination.exists()
    assert not log_path.exists()


def test_write_sort_log_does_not_replace_existing_journal(tmp_path):
    log_path = tmp_path / "sort_log.json"
    pending = {"moves": [["file.txt", "Sorted/file.txt"]]}
    undo.write_sort_log(str(log_path), pending)

    try:
        undo.write_sort_log(str(log_path), {"moves": []})
    except FileExistsError:
        pass
    else:
        raise AssertionError("Ожидался отказ при наличии журнала")

    assert json.loads(log_path.read_text(encoding="utf-8")) == pending


def test_sort_stops_when_previous_journal_exists(tmp_path, monkeypatch):
    source = tmp_path / "file.txt"
    source.write_text("keep", encoding="utf-8")
    log_path = tmp_path / "sort_log.json"
    pending = {"moves": [["older.txt", "Docs/older.txt"]]}
    log_path.write_text(json.dumps(pending), encoding="utf-8")
    monkeypatch.setattr(sorter, "get_config", lambda: {
        "extensions": {"Docs": [".txt"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
    })
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _: False)

    result = sorter.sort_directory(str(tmp_path), silent=True)

    assert result[1] == 1
    assert source.read_text(encoding="utf-8") == "keep"
    assert json.loads(log_path.read_text(encoding="utf-8")) == pending


def test_move_file_uses_exclusive_copy_when_link_is_unavailable(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"file data")

    _force_cross_device_link(monkeypatch, source, destination)
    sorter.move_file(str(source), str(destination))

    assert destination.read_bytes() == b"file data"
    assert not source.exists()


def test_move_file_does_not_overwrite_concurrent_destination(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"source")

    real_link = os.link
    first_link = True

    def concurrent_destination(src, dest, **kwargs):
        nonlocal first_link
        if first_link:
            first_link = False
            destination.write_bytes(b"other file")
            raise OSError(errno.EXDEV, "cross-device link")
        return real_link(src, dest, **kwargs)

    monkeypatch.setattr(sorter.os, "link", concurrent_destination)
    try:
        sorter.move_file(str(source), str(destination))
    except FileExistsError:
        pass
    else:
        raise AssertionError("Конкурентно созданный файл должен защититься")

    assert source.read_bytes() == b"source"
    assert destination.read_bytes() == b"other file"


def test_move_file_cleans_partial_copy_after_copy_error(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    original = b"complete source data"
    source.write_bytes(original)
    _force_cross_device_link(monkeypatch, source, destination)

    def partial_copy(_source, target):
        target.write(b"partial")
        raise OSError("copy interrupted")

    monkeypatch.setattr(sorter.shutil, "copyfileobj", partial_copy)

    try:
        sorter.move_file(str(source), str(destination))
    except OSError as e:
        assert str(source) in str(e) and str(destination) in str(e)
    else:
        raise AssertionError("Ожидалась ошибка копирования")

    assert source.read_bytes() == original
    assert not destination.exists()


def test_move_file_cleans_copy_when_metadata_fails(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    original = b"complete source data"
    source.write_bytes(original)
    _force_cross_device_link(monkeypatch, source, destination)
    monkeypatch.setattr(
        sorter.shutil,
        "copystat",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("metadata failed")),
    )

    try:
        sorter.move_file(str(source), str(destination))
    except OSError as e:
        assert str(source) in str(e) and str(destination) in str(e)
    else:
        raise AssertionError("Ожидалась ошибка переноса метаданных")

    assert source.read_bytes() == original
    assert not destination.exists()


def test_move_file_reports_failed_partial_cleanup(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    original = b"complete source data"
    source.write_bytes(original)
    _force_cross_device_link(monkeypatch, source, destination)

    def partial_copy(_source, target):
        target.write(b"partial")
        raise OSError("copy interrupted")

    monkeypatch.setattr(sorter.shutil, "copyfileobj", partial_copy)
    real_unlink = os.unlink

    def fail_destination_cleanup(path, *args, **kwargs):
        if os.path.basename(os.fspath(path)).startswith(".destination.bin."):
            raise PermissionError("cleanup denied")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(sorter.os, "unlink", fail_destination_cleanup)

    try:
        sorter.move_file(str(source), str(destination))
    except OSError as e:
        assert str(source) in str(e) and str(destination) in str(e)
        assert "очист" in str(e).lower()
    else:
        raise AssertionError("Ожидалась ошибка очистки")

    assert source.read_bytes() == original
    assert not destination.exists()
    temporary_files = list(tmp_path.glob(".destination.bin.*.tmp"))
    assert len(temporary_files) == 1
    assert temporary_files[0].read_bytes() == b"partial"


def test_move_file_reports_link_created_but_source_unlink_failed(tmp_path, monkeypatch):
    source = tmp_path / "source.bin"
    destination = tmp_path / "destination.bin"
    source.write_bytes(b"same disk data")
    real_unlink = os.unlink

    def fail_source_unlink(path, *args, **kwargs):
        if os.fspath(path) == str(source):
            raise PermissionError("source locked")
        return real_unlink(path, *args, **kwargs)

    monkeypatch.setattr(sorter.os, "unlink", fail_source_unlink)

    try:
        sorter.move_file(str(source), str(destination))
    except OSError as e:
        assert str(source) in str(e) and str(destination) in str(e)
        assert "оба файла сохранены" in str(e).lower()
    else:
        raise AssertionError("Ожидалась ошибка удаления исходного имени")

    assert source.read_bytes() == b"same disk data"
    assert destination.read_bytes() == b"same disk data"

def test_cancel_during_scan_does_not_publish_partial_journal(tmp_path, monkeypatch):
    import threading

    source = tmp_path / "photo.jpg"
    source.write_bytes(b"photo")
    cancel_event = threading.Event()
    config = {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": True},
        "protect_projects": False,
    }
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)

    def classify_then_cancel(*_args, **_kwargs):
        cancel_event.set()
        return {"category": "Images_Web", "subfolder": None}

    monkeypatch.setattr(sorter, "ai_classify", classify_then_cancel)

    result = sorter.sort_directory(
        str(tmp_path), silent=True, cancel_flag=cancel_event
    )

    assert result == (0, 0, 0, 0)
    assert source.read_bytes() == b"photo"
    assert not (tmp_path / "sort_log.json").exists()
    assert not (tmp_path / "Images_Web").exists()


def test_cancel_during_duplicate_check_does_not_publish_partial_journal(
    tmp_path, monkeypatch
):
    import threading

    source = tmp_path / "photo.jpg"
    destination = tmp_path / "Images_Web" / "photo.jpg"
    destination.parent.mkdir()
    source.write_bytes(b"same")
    destination.write_bytes(b"same")
    cancel_event = threading.Event()
    config = {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
        "protect_projects": False,
    }
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)

    def compare_then_cancel(*_args, **_kwargs):
        cancel_event.set()
        return True

    monkeypatch.setattr(sorter, "are_files_duplicates", compare_then_cancel)

    result = sorter.sort_directory(
        str(tmp_path), silent=True, cancel_flag=cancel_event
    )

    assert result == (0, 0, 0, 0)
    assert source.read_bytes() == b"same"
    assert destination.read_bytes() == b"same"
    assert not (tmp_path / "sort_log.json").exists()
    assert not (tmp_path / ".SmartSorterPro_Quarantine").exists()

def test_cancel_during_file_moves_keeps_recoverable_journal(tmp_path, monkeypatch):
    import threading

    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_text("first", encoding="utf-8")
    second.write_text("second", encoding="utf-8")
    cancel_event = threading.Event()
    config = {
        "extensions": {"Docs": [".txt"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
        "protect_projects": False,
    }
    monkeypatch.setattr(sorter, "get_config", lambda: config)
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _path: False)

    real_move = sorter.move_file
    moved_once = False

    def move_then_cancel(src, dest):
        nonlocal moved_once
        real_move(src, dest)
        if not moved_once:
            moved_once = True
            cancel_event.set()

    monkeypatch.setattr(sorter, "move_file", move_then_cancel)

    result = sorter.sort_directory(
        str(tmp_path), silent=True, cancel_flag=cancel_event
    )

    assert result[0] == 1
    assert result[1] == 0
    log_path = tmp_path / "sort_log.json"
    assert log_path.exists()
    journal = json.loads(log_path.read_text(encoding="utf-8"))
    assert len(journal["moves"]) == 2

    undo_result = undo.undo_sorting(str(tmp_path))

    assert undo_result == (1, 0)
    assert first.read_text(encoding="utf-8") == "first"
    assert second.read_text(encoding="utf-8") == "second"
    assert not log_path.exists()


def test_failed_quarantine_move_is_not_counted_as_quarantined(tmp_path, monkeypatch):
    root = tmp_path
    source = root / "photo.jpg"
    destination = root / "Images_Web" / "photo.jpg"
    destination.parent.mkdir()
    source.write_bytes(b"same")
    destination.write_bytes(b"same")
    monkeypatch.setattr(sorter, "get_config", lambda: {
        "extensions": {"Images_Web": [".jpg"]},
        "folder_aliases": {},
        "date_sort_categories": [],
        "name_patterns": {},
        "dedup": {},
        "ai_classification": {"enabled": False},
        "protect_projects": False,
    })
    monkeypatch.setattr(sorter, "get_self_filenames", lambda: ["sort_log.json"])
    monkeypatch.setattr(sorter, "is_file_locked", lambda _: False)
    monkeypatch.setattr(sorter, "are_files_duplicates", lambda *_: True)
    monkeypatch.setattr(
        sorter, "move_file",
        lambda *_: (_ for _ in ()).throw(PermissionError("quarantine denied")),
    )

    moved, errors, _skipped, duplicates = sorter.sort_directory(str(root), silent=True)

    assert moved == 0
    assert errors == 1
    assert duplicates == 0
    assert source.read_bytes() == b"same"
    assert destination.read_bytes() == b"same"
    assert (root / "sort_log.json").exists()
