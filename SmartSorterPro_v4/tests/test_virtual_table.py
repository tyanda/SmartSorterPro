import pytest

from core.sort_plan import PreviewItem
from gui.components.virtual_table import (
    compute_visible_range,
    filter_preview_rows,
    pool_size_for_viewport,
    sort_preview_rows,
    preview_cell_values,
    selected_preview_row,
)


def _row(name, category, destination, outcome, reason="File extension"):
    return PreviewItem(
        source_path=f"C:/workspace/{name}",
        source_name=name,
        category=category,
        destination_path=destination,
        reason=reason,
        outcome=outcome,
    )


def test_visible_range_is_limited_to_viewport_and_buffer_for_twenty_thousand_rows():
    start, end = compute_visible_range(
        total_rows=20_000,
        scroll_offset=3_600,
        viewport_height=360,
        row_height=36,
        buffer=2,
    )

    assert (start, end) == (98, 112)
    assert end - start == 14


def test_pool_size_depends_on_viewport_not_total_row_count():
    small = pool_size_for_viewport(360, row_height=36, buffer=2, total_rows=5)
    large = pool_size_for_viewport(360, row_height=36, buffer=2, total_rows=20_000)

    assert small == 5
    assert large == 14


@pytest.mark.parametrize(
    "values",
    [
        (-1, 0, 360, 36, 2),
        (10, -1, 360, 36, 2),
        (10, float("nan"), 360, 36, 2),
        (10, 0, 0, 36, 2),
        (10, 0, 360, 0, 2),
        (10, 0, 360, 36, -1),
    ],
)
def test_visible_range_rejects_invalid_geometry(values):
    with pytest.raises(ValueError):
        compute_visible_range(*values)


def test_filter_matches_name_category_destination_outcome_and_reason():
    rows = (
        _row("photo.jpg", "Images_Web", "C:/workspace/Images_Web/photo.jpg", "planned"),
        _row("invoice.pdf", "Docs", "C:/workspace/Docs/invoice.pdf", "planned", "AI classifier"),
        _row("duplicate.jpg", "Images_Web", "C:/workspace/.SmartSorterPro_Quarantine/duplicate.jpg", "quarantine"),
    )

    assert [row.source_name for row in filter_preview_rows(rows, "invoice")] == ["invoice.pdf"]
    assert [row.source_name for row in filter_preview_rows(rows, "images_web")] == ["photo.jpg", "duplicate.jpg"]
    assert [row.source_name for row in filter_preview_rows(rows, "quarantine")] == ["duplicate.jpg"]
    assert [row.source_name for row in filter_preview_rows(rows, "карантин")] == ["duplicate.jpg"]
    assert [row.source_name for row in filter_preview_rows(rows, "classifier")] == ["invoice.pdf"]
    assert filter_preview_rows(rows, "not-found") == ()


def test_sort_is_stable_and_uses_only_loaded_preview_rows():
    rows = (
        _row("zeta.jpg", "Images_Web", "C:/workspace/Images_Web/zeta.jpg", "planned"),
        _row("alpha.txt", "Docs", "C:/workspace/Docs/alpha.txt", "planned"),
        _row("beta.jpg", "Images_Web", "C:/workspace/Images_Web/beta.jpg", "quarantine"),
    )

    assert [row.source_name for row in sort_preview_rows(rows, "name")] == [
        "alpha.txt", "beta.jpg", "zeta.jpg"
    ]
    assert [row.source_name for row in sort_preview_rows(rows, "category", reverse=True)] == [
        "zeta.jpg", "beta.jpg", "alpha.txt"
    ]
    assert [row.source_name for row in sort_preview_rows(rows, "name", reverse=True)] == [
        "zeta.jpg", "beta.jpg", "alpha.txt"
    ]


def test_filter_and_sort_do_not_change_source_rows_or_filesystem(tmp_path):
    source = tmp_path / "source.jpg"
    source.write_bytes(b"keep")
    rows = (
        _row("source.jpg", "Images_Web", str(tmp_path / "Images_Web" / "source.jpg"), "planned"),
    )
    before = source.read_bytes()

    filtered = filter_preview_rows(rows, "source")
    sorted_rows = sort_preview_rows(filtered, "name")

    assert sorted_rows == rows
    assert source.read_bytes() == before
    assert not (tmp_path / "Images_Web").exists()



def test_twenty_thousand_preview_rows_filter_sort_and_keep_widget_pool_bounded():
    rows = tuple(
        _row(
            f"file-{index:05}.jpg",
            "Images_Web",
            f"C:/workspace/Images_Web/file-{index:05}.jpg",
            "planned",
        )
        for index in range(20_000)
    )

    filtered = filter_preview_rows(rows, "file-19999")
    ordered = sort_preview_rows(rows, "name")

    assert len(rows) == 20_000
    assert [row.source_name for row in filtered] == ["file-19999.jpg"]
    assert ordered[0].source_name == "file-00000.jpg"
    assert ordered[-1].source_name == "file-19999.jpg"
    assert pool_size_for_viewport(
        360, row_height=36, buffer=2, total_rows=len(rows)
    ) == 14



def test_preview_cells_and_selection_are_resolved_from_the_loaded_model(tmp_path):
    destination = tmp_path / "Images_Web" / "photo.jpg"
    row = _row(
        "photo.jpg",
        "Images_Web",
        str(destination),
        "quarantine",
        "Identical file",
    )

    assert preview_cell_values(row, str(tmp_path)) == (
        "photo.jpg",
        "Images_Web",
        str(destination.relative_to(tmp_path)),
        "Карантин",
        "Identical file",
    )
    assert selected_preview_row((row,), 0) is row
    assert selected_preview_row((row,), None) is None
    assert selected_preview_row((row,), -1) is None
    assert selected_preview_row((row,), 1) is None
