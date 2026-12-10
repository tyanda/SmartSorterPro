"""Append-only, metadata-only archive of completed SmartSorterPro operations."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import os
import stat
import threading

from core.path_utils import is_reparse_point
from typing import Any

logger = logging.getLogger("SmartSorterPro.History")

SCHEMA_VERSION = 1
OPERATION_TYPES = frozenset({"analysis", "sort", "undo"})
OPERATION_TRIGGERS = frozenset({"manual", "monitoring"})
OPERATION_STATUSES = frozenset({
    "completed", "cancelled", "partially_completed", "failed",
})
COUNT_FIELDS = (
    "planned", "moved", "restored", "duplicates", "skipped", "errors",
)
OPTIONAL_FIELDS = COUNT_FIELDS + ("duration_ms",)
_REQUIRED_FIELDS = (
    "schema_version", "operation_id", "completed_at", "operation_type",
    "trigger", "selected_folder", "status",
)
_APPEND_LOCK = threading.Lock()


class HistoryArchiveReadError(OSError):
    """The archive could not be read; callers may show a non-fatal UI diagnostic."""


def default_history_path() -> str:
    """Return the per-user archive path without creating it."""
    root = os.environ.get("APPDATA")
    if not root:
        root = os.environ.get("XDG_STATE_HOME") or os.path.join(
            os.path.expanduser("~"), ".local", "state"
        )
    return os.path.join(root, "SmartSorterPro", "operation_history.jsonl")


def _parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("completed_at must be a non-empty ISO 8601 timestamp")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except (ValueError, OverflowError) as exc:
        raise ValueError("completed_at must be a valid ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("completed_at must include a timezone")
    return parsed


@dataclass(frozen=True, slots=True)
class HistoryRecord:
    """Allowlisted aggregate metadata for one terminal operation."""

    schema_version: int
    operation_id: str
    completed_at: str
    operation_type: str
    trigger: str
    selected_folder: str
    status: str
    planned: int | None = None
    moved: int | None = None
    restored: int | None = None
    duplicates: int | None = None
    skipped: int | None = None
    errors: int | None = None
    duration_ms: int | None = None

    def __post_init__(self):
        if (
            isinstance(self.schema_version, bool)
            or not isinstance(self.schema_version, int)
            or self.schema_version != SCHEMA_VERSION
        ):
            raise ValueError(f"Unsupported history schema version: {self.schema_version!r}")
        if not isinstance(self.operation_id, str) or not self.operation_id.strip():
            raise ValueError("operation_id must be a non-empty string")
        _parse_timestamp(self.completed_at)
        if not isinstance(self.operation_type, str) or self.operation_type not in OPERATION_TYPES:
            raise ValueError(f"Unsupported operation_type: {self.operation_type!r}")
        if not isinstance(self.trigger, str) or self.trigger not in OPERATION_TRIGGERS:
            raise ValueError(f"Unsupported operation trigger: {self.trigger!r}")
        if not isinstance(self.selected_folder, str) or not self.selected_folder.strip():
            raise ValueError("selected_folder must be a non-empty string")
        if not isinstance(self.status, str) or self.status not in OPERATION_STATUSES:
            raise ValueError(f"Unsupported operation status: {self.status!r}")
        for field_name in OPTIONAL_FIELDS:
            value = getattr(self, field_name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{field_name} must be a non-negative integer or None")

    def to_dict(self) -> dict[str, Any]:
        """Serialize only the documented aggregate fields."""
        payload = {
            "schema_version": self.schema_version,
            "operation_id": self.operation_id,
            "completed_at": self.completed_at,
            "operation_type": self.operation_type,
            "trigger": self.trigger,
            "selected_folder": self.selected_folder,
            "status": self.status,
        }
        for field_name in OPTIONAL_FIELDS:
            value = getattr(self, field_name)
            if value is not None:
                payload[field_name] = value
        return payload

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "HistoryRecord":
        if not isinstance(payload, dict):
            raise ValueError("History record must be a JSON object")
        missing = [field for field in _REQUIRED_FIELDS if field not in payload]
        if missing:
            raise ValueError(f"History record is missing required fields: {', '.join(missing)}")
        values = {field: payload[field] for field in _REQUIRED_FIELDS}
        values.update({
            field: payload[field]
            for field in OPTIONAL_FIELDS
            if field in payload
        })
        return cls(**values)


def create_history_record(
    *,
    operation_id: str,
    operation_type: str,
    trigger: str,
    selected_folder: str,
    status: str,
    completed_at: str | None = None,
    planned: int | None = None,
    moved: int | None = None,
    restored: int | None = None,
    duplicates: int | None = None,
    skipped: int | None = None,
    errors: int | None = None,
    duration_ms: int | None = None,
) -> HistoryRecord:
    """Create a validated version-1 record with a UTC completion timestamp."""
    timestamp = completed_at or datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return HistoryRecord(
        schema_version=SCHEMA_VERSION,
        operation_id=operation_id,
        completed_at=timestamp,
        operation_type=operation_type,
        trigger=trigger,
        selected_folder=selected_folder,
        status=status,
        planned=planned,
        moved=moved,
        restored=restored,
        duplicates=duplicates,
        skipped=skipped,
        errors=errors,
        duration_ms=duration_ms,
    )


def _validate_archive_target(target: str) -> None:
    directory = os.path.dirname(os.path.abspath(target))
    if os.path.lexists(directory) and is_reparse_point(directory):
        raise OSError("Operation history directory must not be a symlink or reparse point")
    if os.path.lexists(target):
        info = os.lstat(target)
        if is_reparse_point(target, info) or not stat.S_ISREG(info.st_mode):
            raise OSError("Operation history archive must be a regular non-reparse file")


def append_operation_record(record: HistoryRecord, path=None) -> None:
    """Append one complete JSONL record; archive failures never escape to the caller."""
    if not isinstance(record, HistoryRecord):
        raise TypeError("record must be a HistoryRecord")
    target = os.fspath(path) if path is not None else default_history_path()
    encoded = (
        json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    descriptor = None
    try:
        directory = os.path.dirname(os.path.abspath(target))
        os.makedirs(directory, exist_ok=True)
        _validate_archive_target(target)
        flags = (
            os.O_WRONLY | os.O_CREAT | os.O_APPEND
            | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        )
        with _APPEND_LOCK:
            descriptor = os.open(target, flags, 0o600)
            remaining = memoryview(encoded)
            while remaining:
                written = os.write(descriptor, remaining)
                if written <= 0:
                    raise OSError("History archive append returned no bytes")
                remaining = remaining[written:]
            os.fsync(descriptor)
    except Exception:
        logger.exception(
            "Could not append operation history record (operation_id=%s)",
            record.operation_id,
        )
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                logger.exception(
                    "Could not close operation history archive descriptor"
                )


def read_operation_history(path=None) -> list[HistoryRecord]:
    """Read valid records newest-first; skip malformed lines without losing prior entries."""
    target = os.fspath(path) if path is not None else default_history_path()
    records = []
    try:
        directory = os.path.dirname(os.path.abspath(target))
        if os.path.lexists(directory) and is_reparse_point(directory):
            raise OSError("Operation history directory is a reparse point")
        if not os.path.lexists(target):
            return []
        _validate_archive_target(target)
        stream = open(target, "r", encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError) as exc:
        raise HistoryArchiveReadError(
            f"Operation history archive could not be opened: {os.path.basename(target)}"
        ) from exc

    try:
        with stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                try:
                    payload = json.loads(line)
                    records.append(HistoryRecord.from_dict(payload))
                except (json.JSONDecodeError, TypeError, ValueError, UnicodeError, OverflowError) as exc:
                    logger.warning(
                        "Skipping malformed operation history record at line %d: %s",
                        line_number,
                        exc,
                    )
    except (OSError, UnicodeError) as exc:
        raise HistoryArchiveReadError(
            f"Operation history archive could not be read: {os.path.basename(target)}"
        ) from exc

    return sorted(
        records,
        key=lambda item: _parse_timestamp(item.completed_at),
        reverse=True,
    )
