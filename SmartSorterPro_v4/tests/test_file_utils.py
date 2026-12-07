"""Focused tests for file-lock detection without per-file fixed delays."""

from utils import file_utils


def test_old_stable_file_is_not_delayed(tmp_path, monkeypatch):
    path = tmp_path / "stable.bin"
    path.write_bytes(b"stable")
    file_mtime = path.stat().st_mtime
    monkeypatch.setattr(file_utils.time, "time", lambda: file_mtime + 10)

    def unexpected_sleep(_seconds):
        raise AssertionError("Stable old files must not incur a fixed delay")

    monkeypatch.setattr(file_utils.time, "sleep", unexpected_sleep)

    assert file_utils.is_file_locked(str(path)) is False


def test_recent_stable_file_uses_only_short_stability_window(tmp_path, monkeypatch):
    path = tmp_path / "recent.bin"
    path.write_bytes(b"recent")
    file_mtime = path.stat().st_mtime
    calls = []
    monkeypatch.setattr(file_utils.time, "time", lambda: file_mtime + 0.1)
    monkeypatch.setattr(file_utils.time, "sleep", calls.append)

    assert file_utils.is_file_locked(str(path)) is False
    assert calls == [file_utils.STABILITY_CHECK_DELAY_SECONDS]


def test_file_modified_during_recent_stability_window_is_locked(tmp_path, monkeypatch):
    path = tmp_path / "download.bin"
    path.write_bytes(b"part")
    file_mtime = path.stat().st_mtime
    monkeypatch.setattr(file_utils.time, "time", lambda: file_mtime + 0.1)

    def append_during_wait(_seconds):
        with path.open("ab") as stream:
            stream.write(b"-complete")

    monkeypatch.setattr(file_utils.time, "sleep", append_during_wait)

    assert file_utils.is_file_locked(str(path)) is True

def test_full_hash_stops_after_cancellation_between_chunks(tmp_path, monkeypatch):
    import threading
    from core import hasher

    path = tmp_path / "large.bin"
    path.write_bytes(b"x" * (hasher.FULL_HASH_CHUNK_SIZE * 3))
    cancel_event = threading.Event()

    class CancelOnFirstUpdate:
        def update(self, _chunk):
            cancel_event.set()

        def hexdigest(self):
            raise AssertionError("A cancelled hash must not be finalized")

    monkeypatch.setattr(
        hasher.hashlib,
        "blake2b",
        lambda **_kwargs: CancelOnFirstUpdate(),
    )

    assert hasher.compute_full_hash(str(path), cancel_event) is None
