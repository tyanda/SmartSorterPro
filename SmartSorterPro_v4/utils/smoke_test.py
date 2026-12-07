"""Non-interactive import and bundled-configuration check for packaged builds."""

import customtkinter  # noqa: F401
from PIL import Image  # noqa: F401


def run_smoke_test() -> int:
    """Import the production modules and validate the resolved app configuration."""
    from ai import classifier  # noqa: F401
    from core import sorter, undo  # noqa: F401
    from core.config_loader import get_config
    from gui.app import SmartSorterApp  # noqa: F401
    from monitoring.poll_monitor import PollMonitor  # noqa: F401
    from monitoring.watchdog_monitor import WatchdogMonitor  # noqa: F401

    config = get_config()
    extensions = config.get("extensions")
    if not isinstance(extensions, dict) or not extensions:
        raise RuntimeError("The packaged configuration has no usable file categories")

    print("SMARTSORTERPRO_SMOKE_TEST_OK")
    return 0
