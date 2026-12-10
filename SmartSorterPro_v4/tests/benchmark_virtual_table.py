"""Synthetic Analysis preview benchmark; never reads or writes user files."""

import time
import tkinter as tk
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.sort_plan import PreviewItem
from gui.components.virtual_table import (
    VirtualTable,
    compute_visible_range,
    filter_preview_rows,
    pool_size_for_viewport,
    sort_preview_rows,
)


def make_rows(count: int) -> tuple[PreviewItem, ...]:
    return tuple(
        PreviewItem(
            source_path=f"C:/synthetic/source/file-{index:05}.dat",
            source_name=f"file-{index:05}.dat",
            category="Data",
            destination_path=f"C:/synthetic/target/Data/file-{index:05}.dat",
            reason="Synthetic extension rule",
            outcome="planned",
        )
        for index in range(count)
    )


def measure_model(count: int) -> dict[str, float | int]:
    rows = make_rows(count)
    started = time.perf_counter()
    filtered = filter_preview_rows(rows, f"file-{count - 1:05}")
    filter_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    ordered = sort_preview_rows(rows, "name")
    sort_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    for step in range(1000):
        offset = ((step * 7919) % max(1, count)) * 36
        compute_visible_range(count, offset, 600, 36, 2)
    viewport_ms = (time.perf_counter() - started) * 1000

    assert len(filtered) == 1
    assert len(ordered) == count
    pool = pool_size_for_viewport(600, 36, 2, total_rows=count)
    return {
        "rows": count,
        "filter_ms": filter_ms,
        "sort_ms": sort_ms,
        "viewport_1000_ms": viewport_ms,
        "viewport_pool": pool,
        "row_widgets": pool * 6,
    }


def count_widgets(widget) -> int:
    return 1 + sum(count_widgets(child) for child in widget.winfo_children())


def measure_tk_table(counts: tuple[int, ...]) -> None:
    import customtkinter as ctk

    try:
        root = ctk.CTk()
    except tk.TclError as exc:
        print(f"Tk rendering benchmark unavailable; model benchmark only: {exc}")
        return

    try:
        root.geometry("1280x720+0+0")
        try:
            root.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        table = VirtualTable(root, height=520)
        table.pack(fill="both", expand=True)
        root.update()

        previous_widget_count = None
        for count in counts:
            rows = make_rows(count)
            started = time.perf_counter()
            table.set_rows(rows, root_path="C:/synthetic/source")
            root.update_idletasks()
            render_ms = (time.perf_counter() - started) * 1000

            pool_size = table.row_pool_size
            row_widget_count = sum(
                1 + len(slot["labels"]) for slot in table._row_pool
            )
            total_widget_count = count_widgets(table)
            expected_pool = pool_size_for_viewport(
                max(1, table.canvas.winfo_height()),
                table._row_height_px,
                table.buffer,
                total_rows=count,
            )
            assert pool_size == expected_pool
            assert table.rendered_row_count <= pool_size
            assert row_widget_count == pool_size * 6
            if previous_widget_count is not None:
                assert total_widget_count == previous_widget_count
            previous_widget_count = total_widget_count

            started = time.perf_counter()
            for step in range(100):
                fraction = step / 99 if step else 0.0
                table.canvas.yview_moveto(fraction)
                root.update_idletasks()
            scroll_ms = (time.perf_counter() - started) * 1000

            started = time.perf_counter()
            table.set_query(f"file-{count - 1:05}")
            root.update_idletasks()
            filter_ms = (time.perf_counter() - started) * 1000
            assert len(table.rows) == 1

            table.set_query("")
            root.update_idletasks()
            print(
                "TK "
                f"rows={count} render_ms={render_ms:.2f} "
                f"scroll_100_ms={scroll_ms:.2f} filter_ms={filter_ms:.2f} "
                f"pool_rows={pool_size} row_widgets={row_widget_count} "
                f"table_widgets={total_widget_count}"
            )
    finally:
        root.destroy()


def main() -> None:
    counts = (1_000, 5_000, 20_000)
    print("Synthetic preview model benchmark (no filesystem access):")
    for count in counts:
        result = measure_model(count)
        print(
            "MODEL "
            f"rows={result['rows']} filter_ms={result['filter_ms']:.2f} "
            f"sort_ms={result['sort_ms']:.2f} "
            f"viewport_1000_ms={result['viewport_1000_ms']:.2f} "
            f"viewport_pool={result['viewport_pool']} "
            f"row_widgets={result['row_widgets']}"
        )
    if "--ui" in sys.argv:
        measure_tk_table(counts)
    else:
        print("TK render/scroll benchmark deferred; pass --ui on an interactive Windows desktop.")


if __name__ == "__main__":
    main()
