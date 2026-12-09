import inspect

from gui.app import SmartSorterApp


def test_sorting_and_undo_workers_do_not_schedule_tk_callbacks():
    sorting_source = inspect.getsource(SmartSorterApp._run_sorting)
    undo_source = inspect.getsource(SmartSorterApp._run_undo)

    assert "self.after(" not in sorting_source
    assert "self.after(" not in undo_source
    assert "self._ui_event_dispatcher.publish" in sorting_source
    assert "self._ui_event_dispatcher.publish" in undo_source
