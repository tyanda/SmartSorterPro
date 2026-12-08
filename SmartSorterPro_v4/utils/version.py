"""Single-source application version reader."""

from pathlib import Path
import sys

_DEFAULT_VERSION = "4.2.0"


def get_app_version() -> str:
    """Read the repository VERSION file or its PyInstaller-bundled copy."""
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        root = Path(__file__).resolve().parents[2]
    try:
        value = (root / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return _DEFAULT_VERSION
    return value if value else _DEFAULT_VERSION
