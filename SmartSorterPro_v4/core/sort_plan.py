"""Immutable, non-mutating plan for SmartSorterPro sorting operations."""

from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import os

logger = logging.getLogger("SmartSorterPro")


@dataclass(frozen=True, slots=True)
class PreviewItem:
    """One file or protected directory decision in a sort-plan snapshot."""

    source_path: str
    source_name: str
    category: str | None
    destination_path: str | None
    reason: str
    outcome: str
    is_duplicate: bool = False
    error: str | None = None
    destination_parts: tuple[str, ...] = ()
    source_identity: tuple[int, int, int, int] | None = None


@dataclass(frozen=True, slots=True)
class PlanSummary:
    """Counts derived exclusively from the plan's immutable rows."""

    planned: int = 0
    quarantined: int = 0
    skipped: int = 0
    errors: int = 0

    @property
    def moved(self) -> int:
        # Legacy dry-run semantics count quarantine candidates as processed.
        return self.planned + self.quarantined

    @classmethod
    def from_rows(cls, rows):
        return cls(
            planned=sum(row.outcome == "planned" for row in rows),
            quarantined=sum(row.outcome == "quarantine" for row in rows),
            skipped=sum(row.outcome == "skipped" for row in rows),
            errors=sum(row.outcome == "error" for row in rows),
        )


@dataclass(frozen=True, slots=True)
class SortPlan:
    """Immutable snapshot consumed by both Analysis and real sorting."""

    root_path: str
    rows: tuple[PreviewItem, ...]
    summary: PlanSummary
    status: str
    errors: tuple[str, ...] = ()


def _build_sort_plan_unlocked(
    directory_path: str, *, cancel_flag=None, progress_callback=None, log_prefix="[АНАЛИЗ] ", silent=False
) -> SortPlan:
    # Import lazily to keep sorter.move_file and this planning service free of
    # an import cycle. Both public entry points use the same implementation.
    from . import sorter
    from .path_utils import UnsafePathError, safe_join_under_root, is_reparse_point

    root = os.path.abspath(os.fspath(directory_path)) if directory_path else ""
    rows = []
    errors = []

    def result(status=None):
        frozen_rows = tuple(rows)
        if status is None:
            status = "partial" if any(row.outcome == "error" for row in frozen_rows) else "complete"
        return SortPlan(
            root_path=root,
            rows=frozen_rows,
            summary=PlanSummary.from_rows(frozen_rows),
            status=status,
            errors=tuple(errors),
        )

    def add_error(path, name, message):
        errors.append(str(message))
        rows.append(PreviewItem(
            source_path=path, source_name=name, category=None,
            destination_path=None, reason="Planning failed",
            outcome="error", error=str(message),
        ))

    if not directory_path or not os.path.isdir(directory_path):
        add_error(root, os.path.basename(root) or str(directory_path), "Selected folder does not exist or is inaccessible")
        return result("failed")
    if is_reparse_point(directory_path):
        rows.append(PreviewItem(
            source_path=root, source_name=os.path.basename(root),
            category=None, destination_path=None,
            reason="Selected root is a symlink or reparse point",
            outcome="skipped",
        ))
        return result()

    config = sorter.get_config()
    extensions = config.get("extensions", {})
    folder_aliases = config.get("folder_aliases", {})
    date_sort_categories = set(config.get("date_sort_categories", []))
    name_patterns = config.get("name_patterns", {})
    sample_size = config.get("dedup", {}).get("sample_size_mb", 1) * 1024 * 1024
    ai_settings = config.get("ai_classification", {})
    ai_enabled = ai_settings.get("enabled", True)
    protect_projects = config.get("protect_projects", True)

    try:
        selected_marker, items, child_directories = sorter._scan_project_directory(directory_path)
    except (PermissionError, OSError) as exc:
        message = f"Cannot scan selected folder: {exc}"
        add_error(root, os.path.basename(root), message)
        return result("failed")

    if protect_projects:
        resolved = os.path.realpath(directory_path)
        candidate = resolved
        while candidate:
            marker = selected_marker if candidate == resolved else None
            if marker is None and candidate != resolved:
                try:
                    marker, _, _ = sorter._scan_project_directory(candidate)
                except OSError:
                    marker = None
            if marker:
                sorter.logger.info(
                    "%sПроект пропущен целиком: %s (признак: %s)",
                    log_prefix, candidate, marker,
                )
                rows.append(PreviewItem(
                    source_path=candidate,
                    source_name=os.path.basename(candidate) or candidate,
                    category=None, destination_path=None,
                    reason=f"Project Protection: {marker}",
                    outcome="skipped",
                ))
                return result()
            parent = os.path.dirname(candidate)
            if parent == candidate:
                break
            candidate = parent

        for child_path in child_directories:
            try:
                child_marker, _, _ = sorter._scan_project_directory(child_path)
            except OSError:
                continue
            if child_marker:
                sorter.logger.info(
                    "%sПроектная папка пропущена: %s (признак: %s)",
                    log_prefix, child_path, child_marker,
                )
                rows.append(PreviewItem(
                    source_path=child_path,
                    source_name=os.path.basename(child_path),
                    category=None, destination_path=None,
                    reason=f"Protected project directory: {child_marker}",
                    outcome="skipped",
                ))

    self_names = set(sorter.get_self_filenames())
    candidates = []
    total = len(items)

    for index, item in enumerate(items):
        if cancel_flag is not None and cancel_flag.is_set():
            errors.append("Planning cancelled before completion")
            return result("cancelled")
        if item in sorter.IGNORE_FILES or item in self_names:
            continue

        source = os.path.join(directory_path, item)
        try:
            info = os.stat(source, follow_symlinks=False)
            if is_reparse_point(source, info) or not os.path.isfile(source):
                rows.append(PreviewItem(
                    source_path=source, source_name=item, category=None,
                    destination_path=None, reason="Source is not a regular file",
                    outcome="skipped",
                ))
                continue
            if sorter.is_file_locked(source):
                rows.append(PreviewItem(
                    source_path=source, source_name=item, category=None,
                    destination_path=None, reason="File is locked or changing",
                    outcome="skipped",
                ))
                continue
            identity = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        except OSError as exc:
            add_error(source, item, exc)
            continue

        category = None
        subfolder = None
        reason = "Fallback: _Unsorted"
        try:
            if ai_enabled:
                classified = sorter.ai_classify(item, source, name_patterns, ai_settings)
                if classified:
                    category = classified.get("category")
                    subfolder = classified.get("subfolder")
                    reason = "AI classifier"
                    if not silent:
                        sorter.logger.info(
                            "ИИ-классификация: '%s' → %s%s",
                            item,
                            category or "?",
                            f"/{subfolder}" if subfolder else "",
                        )
            if not category:
                lower_name = item.lower()
                for candidate_category, patterns in name_patterns.items():
                    if any(pattern.lower() in lower_name for pattern in patterns):
                        category = candidate_category
                        reason = "Configured filename pattern"
                        break
            if not category:
                _, extension = os.path.splitext(item)
                for candidate_category, extensions_list in extensions.items():
                    if extension.lower() in extensions_list:
                        category = candidate_category
                        reason = "File extension"
                        break

            if category:
                folder = sorter.get_target_folder(directory_path, category, folder_aliases)
                parts = [folder]
                if subfolder:
                    parts.append(subfolder)
                elif category in date_sort_categories:
                    parts.append(sorter.get_file_date(source))
            else:
                folder = "_Unsorted"
                parts = [folder]
            destination = safe_join_under_root(directory_path, *parts, item)
            candidates.append({
                "source": source, "name": item, "category": category or "_Unsorted",
                "parts": tuple(parts), "destination": destination,
                "reason": reason, "identity": identity,
            })
        except Exception as exc:
            add_error(source, item, exc)

        if progress_callback and total:
            progress_callback((index + 1) / total * 0.3)

    if cancel_flag is not None and cancel_flag.is_set():
        errors.append("Planning cancelled before conflict analysis")
        return result("cancelled")

    conflicts = {}
    ready = []
    for task in candidates:
        if cancel_flag is not None and cancel_flag.is_set():
            errors.append("Planning cancelled during conflict analysis")
            return result("cancelled")
        try:
            # Re-resolve every destination after classification, including
            # aliases that may have become symlinks during the scan.
            destination = safe_join_under_root(directory_path, *task["parts"], task["name"])
            task["destination"] = destination
            if os.path.lexists(destination):
                conflicts.setdefault(destination, []).append(task)
            else:
                ready.append(task)
        except (UnsafePathError, OSError, ValueError) as exc:
            add_error(task["source"], task["name"], exc)

    def compare(task):
        try:
            if os.path.getsize(task["source"]) != os.path.getsize(task["destination"]):
                return task, "rename"
            same = sorter.are_files_duplicates(
                task["source"], task["destination"], sample_size, cancel_flag
            )
            if cancel_flag is not None and cancel_flag.is_set():
                return task, "cancelled"
            return task, "quarantine" if same else "rename"
        except Exception as exc:
            return task, "error", str(exc)

    if conflicts:
        futures = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            for group in conflicts.values():
                for task in group:
                    futures.append(executor.submit(compare, task))
            completed = 0
            for future in as_completed(futures):
                if cancel_flag is not None and cancel_flag.is_set():
                    for pending in futures:
                        pending.cancel()
                    errors.append("Planning cancelled during duplicate checks")
                    return result("cancelled")
                outcome = future.result()
                task, action = outcome[0], outcome[1]
                completed += 1
                if progress_callback:
                    progress_callback(0.3 + completed / len(futures) * 0.4)
                if action == "quarantine":
                    base, ext = os.path.splitext(task["name"])
                    quarantine_name = task["name"]
                    quarantine_parts = (".SmartSorterPro_Quarantine",)
                    try:
                        quarantine_path = safe_join_under_root(
                            directory_path, *quarantine_parts, quarantine_name
                        )
                        counter = 1
                        while os.path.lexists(quarantine_path):
                            quarantine_name = f"{base}_{counter}{ext}"
                            quarantine_path = safe_join_under_root(
                                directory_path, *quarantine_parts, quarantine_name
                            )
                            counter += 1
                        task["destination"] = quarantine_path
                        task["parts"] = quarantine_parts
                        task["duplicate"] = True
                        ready.append(task)
                    except (UnsafePathError, OSError, ValueError) as exc:
                        add_error(task["source"], task["name"], exc)
                elif action == "rename":
                    try:
                        base, ext = os.path.splitext(task["name"])
                        counter = 1
                        destination = task["destination"]
                        while os.path.exists(destination):
                            destination = safe_join_under_root(
                                directory_path, *task["parts"], f"{base}_{counter}{ext}"
                            )
                            counter += 1
                        task["destination"] = destination
                        ready.append(task)
                    except (UnsafePathError, OSError, ValueError) as exc:
                        add_error(task["source"], task["name"], exc)
                elif action == "error":
                    message = outcome[2] if len(outcome) > 2 else "Duplicate check failed"
                    add_error(task["source"], task["name"], message)

    if cancel_flag is not None and cancel_flag.is_set():
        errors.append("Planning cancelled before completion")
        return result("cancelled")

    # Preserve the old task order: ordinary non-conflicts first, then resolved
    # conflicts in the order they were processed by the duplicate workers.
    for task in ready:
        rows.append(PreviewItem(
            source_path=task["source"],
            source_name=task["name"],
            category=task["category"],
            destination_path=task["destination"],
            reason=("Identical file; quarantine" if task.get("duplicate") else task["reason"]),
            outcome="quarantine" if task.get("duplicate") else "planned",
            is_duplicate=bool(task.get("duplicate")),
            destination_parts=tuple(task["parts"]),
            source_identity=task["identity"],
        ))

    if progress_callback:
        progress_callback(1.0)
    return result()


def build_sort_plan(
    directory_path: str, *, cancel_flag=None, progress_callback=None
) -> SortPlan:
    """Build a serialized, non-mutating plan for the selected directory."""
    from .operation_lock import filesystem_operation

    with filesystem_operation():
        return _build_sort_plan_unlocked(
            directory_path, cancel_flag=cancel_flag,
            progress_callback=progress_callback,
        )
