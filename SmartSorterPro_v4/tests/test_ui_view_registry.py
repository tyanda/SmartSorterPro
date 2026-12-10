from gui.views import VIEW_IDS, VIEW_METADATA


def test_navigation_exposes_exactly_seven_unique_screens():
    assert VIEW_IDS == (
        "dashboard",
        "analysis",
        "sorting",
        "protection",
        "history",
        "recovery",
        "monitoring",
        "settings",
    )
    assert len(set(VIEW_IDS)) == 8


def test_each_screen_has_label_title_and_description():
    assert len(VIEW_METADATA) == 8
    for view_id, label, title, description in VIEW_METADATA:
        assert view_id
        assert label
        assert title
        assert description



def test_recovery_journal_availability_rejects_symlinks(tmp_path):
    from gui.views.recovery import journal_is_available

    target = tmp_path / "outside.json"
    target.write_text('{"moves": [], "failed": []}', encoding="utf-8")
    journal = tmp_path / "sort_log.json"
    try:
        journal.symlink_to(target)
    except (OSError, NotImplementedError):
        import pytest
        pytest.skip("Symlink creation is not available")

    assert not journal_is_available(str(journal))


def test_recovery_journal_availability_accepts_regular_file(tmp_path):
    from gui.views.history import journal_is_available

    journal = tmp_path / "sort_log.json"
    journal.write_text('{"moves": [], "failed": []}', encoding="utf-8")

    assert journal_is_available(str(journal))



def test_cancel_availability_excludes_undo_and_completed_states():
    from gui.views.sorting import operation_can_be_cancelled

    assert operation_can_be_cancelled("Sorting", False)
    assert operation_can_be_cancelled("Scanning", False)
    assert not operation_can_be_cancelled("UndoRunning", False)
    assert not operation_can_be_cancelled("Completed", False)
    assert not operation_can_be_cancelled("Cancelling", False)
    assert not operation_can_be_cancelled("Sorting", True)


def test_cancel_action_does_not_claim_to_cancel_undo():
    from gui.app import SmartSorterApp

    class CancelEvent:
        was_set = False

        def set(self):
            self.was_set = True

    class FakeApp:
        sorting_in_progress = True
        operation_state = "UndoRunning"
        cancel_event = CancelEvent()

    app = FakeApp()
    SmartSorterApp.cancel_sorting(app)

    assert not app.cancel_event.was_set
    assert app.operation_state == "UndoRunning"
