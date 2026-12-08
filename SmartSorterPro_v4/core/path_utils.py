"""Cross-platform validation for paths created by SmartSorterPro."""

import ntpath
import os
import re
import stat


_WINDOWS_RESERVED_STEMS = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
_WINDOWS_RESERVED_NUMBERED = re.compile(r"(?:COM|LPT)(?:[1-9]|[¹²³])\Z", re.IGNORECASE)
_WINDOWS_INVALID_CHARS = frozenset('<>:"/\\\\|?*')


class UnsafePathError(ValueError):
    """Raised when a configured path component could escape the sort root."""


def validate_path_component(component: str) -> str:
    """Validate one portable directory or file-name component."""
    if not isinstance(component, str):
        raise UnsafePathError("Компонент пути должен быть строкой")
    if not component or component in {".", ".."}:
        raise UnsafePathError("Пустые компоненты и переходы '.'/'..' запрещены")
    if os.path.isabs(component) or ntpath.isabs(component) or ntpath.splitdrive(component)[0]:
        raise UnsafePathError("Абсолютные пути, UNC и обозначения дисков запрещены")
    if any(char in _WINDOWS_INVALID_CHARS for char in component):
        raise UnsafePathError("Компонент содержит разделитель или недопустимый символ")
    if component.endswith((" ", ".")):
        raise UnsafePathError("Имя не должно заканчиваться пробелом или точкой")
    if any(ord(char) < 32 for char in component):
        raise UnsafePathError("Управляющие символы в имени запрещены")

    # Windows treats device names as reserved even when an extension is added.
    stem = component.split(".", 1)[0].rstrip(" .").upper()
    if stem in _WINDOWS_RESERVED_STEMS or _WINDOWS_RESERVED_NUMBERED.fullmatch(stem):
        raise UnsafePathError("Зарезервированное системное имя Windows")
    return component


def safe_join_under_root(root, *components: str) -> str:
    """Join validated components and reject destinations resolving outside root.

    The returned path keeps the selected root's lexical spelling while the
    containment check uses real paths. This detects existing symlinks and
    Windows reparse points that resolve outside the selected sorting root.
    """
    if not components:
        raise UnsafePathError("Не задан компонент целевого пути")

    root_value = os.fsdecode(os.fspath(root))
    if not root_value:
        raise UnsafePathError("Не задан корневой каталог")

    root_path = os.path.abspath(root_value)
    resolved_root = os.path.realpath(root_path)
    current = root_path

    for component in components:
        safe_component = validate_path_component(component)
        current = os.path.abspath(os.path.join(current, safe_component))
        resolved_candidate = os.path.realpath(current)
        try:
            common_path = os.path.commonpath((resolved_root, resolved_candidate))
        except ValueError as exc:
            raise UnsafePathError("Целевой путь находится на другом томе") from exc
        if os.path.normcase(common_path) != os.path.normcase(resolved_root):
            raise UnsafePathError("Целевой путь выходит за пределы выбранной папки")

    return current


def is_reparse_point(path, stat_result=None) -> bool:
    """Return True for symlinks and Windows reparse points without following them."""
    try:
        info = stat_result if stat_result is not None else os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attributes & reparse_flag)
