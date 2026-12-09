from gui.views import VIEW_IDS, VIEW_METADATA


def test_navigation_exposes_exactly_seven_unique_screens():
    assert VIEW_IDS == (
        "dashboard",
        "analysis",
        "sorting",
        "protection",
        "history",
        "monitoring",
        "settings",
    )
    assert len(set(VIEW_IDS)) == 7


def test_each_screen_has_label_title_and_description():
    assert len(VIEW_METADATA) == 7
    for view_id, label, title, description in VIEW_METADATA:
        assert view_id
        assert label
        assert title
        assert description



def test_recovery_journal_availability_rejects_symlinks(tmp_path):
    from gui.views.history import journal_is_available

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
