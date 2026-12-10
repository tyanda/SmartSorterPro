import inspect

from gui.app import SmartSorterApp


def test_analysis_sorting_and_undo_workers_do_not_schedule_tk_callbacks():
    analysis_source = inspect.getsource(SmartSorterApp._run_analysis)
    sorting_source = inspect.getsource(SmartSorterApp._run_sorting)
    undo_source = inspect.getsource(SmartSorterApp._run_undo)

    for source in (analysis_source, sorting_source, undo_source):
        assert "self.after(" not in source
        assert "self._ui_event_dispatcher.publish" in source

    assert "build_sort_plan(" in analysis_source
    assert "self._queue_progress_update(" in analysis_source
    assert "self._queue_progress_update(" in sorting_source
