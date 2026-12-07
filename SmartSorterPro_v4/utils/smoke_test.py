"""Non-interactive import, configuration, and file-operation check for packaged builds."""

from pathlib import Path
from tempfile import TemporaryDirectory

import customtkinter  # noqa: F401
from PIL import Image  # noqa: F401


def run_smoke_test() -> int:
    """Import production modules and run a reversible sort/Undo in a temp folder."""
    from ai import classifier  # noqa: F401
    from core import sorter, undo
    from core.config_loader import get_config
    from gui.app import SmartSorterApp  # noqa: F401
    from monitoring.poll_monitor import PollMonitor  # noqa: F401
    from monitoring.watchdog_monitor import WatchdogMonitor  # noqa: F401

    config = get_config()
    extensions = config.get("extensions")
    if not isinstance(extensions, dict) or not extensions:
        raise RuntimeError("The packaged configuration has no usable file categories")
    # The smoke folder is disposable and intentionally outside project protection.
    had_project_protection = "protect_projects" in config
    previous_project_protection = config.get("protect_projects")
    config["protect_projects"] = False
    try:
        # Exercise the actual filesystem workflow using only a disposable directory.
        with TemporaryDirectory(prefix="SmartSorterPro-Smoke-") as temp_dir:
            root = Path(temp_dir)
            source = root / "smoke-test-document.txt"
            source.write_text("SmartSorterPro packaged smoke test", encoding="utf-8")

            sort_result = sorter.sort_directory(str(root), silent=True)
            sorted_file = root / "Docs" / source.name
            if sort_result[0] != 1 or sort_result[1] != 0 or not sorted_file.is_file():
                raise RuntimeError(f"Packaged sort smoke test failed: {sort_result}")

            undo_result = undo.undo_sorting(str(root))
            if undo_result != (1, 0) or not source.is_file() or sorted_file.exists():
                raise RuntimeError(f"Packaged Undo smoke test failed: {undo_result}")
    finally:
        if had_project_protection:
            config["protect_projects"] = previous_project_protection
        else:
            config.pop("protect_projects", None)

    print("SMARTSORTERPRO_SMOKE_TEST_OK")
    return 0
