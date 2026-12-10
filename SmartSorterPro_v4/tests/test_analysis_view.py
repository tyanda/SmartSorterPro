from core.sort_plan import PlanSummary, PreviewItem, SortPlan
from gui.views.analysis import analysis_status_text, analysis_summary_values


def _plan(status="complete"):
    rows = (
        PreviewItem("C:/w/a.jpg", "a.jpg", "Images_Web", "C:/w/Images_Web/a.jpg", "File extension", "planned"),
        PreviewItem("C:/w/b.jpg", "b.jpg", "Images_Web", "C:/w/.SmartSorterPro_Quarantine/b.jpg", "File extension", "quarantine", True),
        PreviewItem("C:/w/c.tmp", "c.tmp", None, None, "File is locked", "skipped"),
        PreviewItem("C:/w/d.jpg", "d.jpg", None, None, "Planning failed", "error", error="denied"),
    )
    return SortPlan(
        root_path="C:/w",
        rows=rows,
        summary=PlanSummary.from_rows(rows),
        status=status,
        errors=("denied",) if status in {"partial", "failed"} else (),
    )


def test_analysis_metrics_are_derived_from_plan_summary():
    assert analysis_summary_values(_plan()) == {
        "planned": 1,
        "duplicates": 1,
        "skipped": 1,
        "errors": 1,
    }


def test_analysis_status_distinguishes_all_terminal_states():
    assert "завершён" in analysis_status_text(_plan("complete")).lower()
    assert "частично" in analysis_status_text(_plan("partial")).lower()
    assert "отменён" in analysis_status_text(_plan("cancelled")).lower()
    assert "ошиб" in analysis_status_text(_plan("failed")).lower()


def test_cancelled_and_failed_plans_are_not_reported_as_successful():
    assert "неполный" in analysis_status_text(_plan("cancelled")).lower()
    assert "не удалось" in analysis_status_text(_plan("failed")).lower()
