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
