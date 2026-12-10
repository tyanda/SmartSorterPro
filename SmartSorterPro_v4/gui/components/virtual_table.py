"""Viewport-rendered preview table with a bounded reusable row-widget pool."""

import math
import os
import tkinter as tk

import customtkinter as ctk

from gui.theme.tokens import COLORS, RADIUS, make_font


TABLE_COLUMNS = (
    ("name", "Файл", 3.0),
    ("category", "Категория", 1.4),
    ("destination", "Назначение", 2.8),
    ("outcome", "Решение", 1.25),
    ("reason", "Причина", 2.0),
)

OUTCOME_LABELS = {
    "planned": "Переместить",
    "quarantine": "Карантин",
    "skipped": "Пропущено",
    "error": "Ошибка",
}


def compute_visible_range(
    total_rows: int,
    scroll_offset: float,
    viewport_height: int,
    row_height: int = 36,
    buffer: int = 2,
) -> tuple[int, int]:
    """Return the visible row interval plus a bounded buffer."""
    if isinstance(total_rows, bool) or not isinstance(total_rows, int) or total_rows < 0:
        raise ValueError("total_rows must be a non-negative integer")
    if (
        isinstance(scroll_offset, bool)
        or not isinstance(scroll_offset, (int, float))
        or not math.isfinite(float(scroll_offset))
        or scroll_offset < 0
    ):
        raise ValueError("scroll_offset must be a finite non-negative number")
    if isinstance(viewport_height, bool) or not isinstance(viewport_height, int) or viewport_height < 1:
        raise ValueError("viewport_height must be a positive integer")
    if isinstance(row_height, bool) or not isinstance(row_height, int) or row_height < 1:
        raise ValueError("row_height must be a positive integer")
    if isinstance(buffer, bool) or not isinstance(buffer, int) or buffer < 0:
        raise ValueError("buffer must be a non-negative integer")
    if total_rows == 0:
        return 0, 0

    first_visible = int(float(scroll_offset) // row_height)
    last_visible = math.ceil((float(scroll_offset) + viewport_height) / row_height)
    start = max(0, first_visible - buffer)
    end = min(total_rows, max(first_visible + 1, last_visible) + buffer)
    return start, end


def pool_size_for_viewport(
    viewport_height: int, row_height: int = 36, buffer: int = 2,
    total_rows: int | None = None,
) -> int:
    """Calculate the maximum row-widget pool from viewport geometry only."""
    if isinstance(viewport_height, bool) or not isinstance(viewport_height, int) or viewport_height < 1:
        raise ValueError("viewport_height must be a positive integer")
    if isinstance(row_height, bool) or not isinstance(row_height, int) or row_height < 1:
        raise ValueError("row_height must be a positive integer")
    if isinstance(buffer, bool) or not isinstance(buffer, int) or buffer < 0:
        raise ValueError("buffer must be a non-negative integer")
    required = max(1, math.ceil(viewport_height / row_height) + buffer * 2)
    if total_rows is not None:
        if isinstance(total_rows, bool) or not isinstance(total_rows, int) or total_rows < 0:
            raise ValueError("total_rows must be a non-negative integer or None")
        return min(required, total_rows) if total_rows else 0
    return required


def _row_value(row, column: str) -> str:
    if column == "name":
        return row.source_name or ""
    if column == "category":
        return row.category or ""
    if column == "destination":
        return row.destination_path or ""
    if column == "outcome":
        return OUTCOME_LABELS.get(row.outcome, row.outcome)
    if column == "reason":
        return row.error or row.reason or ""
    raise KeyError(f"Unknown preview column: {column}")


def filter_preview_rows(rows, query: str = "") -> tuple:
    """Filter an in-memory preview snapshot; never touches the filesystem."""
    snapshot = tuple(rows)
    needle = str(query or "").strip().casefold()
    if not needle:
        return snapshot
    result = []
    for row in snapshot:
        searchable = " ".join((
            row.source_name or "",
            row.category or "",
            row.destination_path or "",
            row.outcome or "",
            OUTCOME_LABELS.get(row.outcome, row.outcome),
            row.reason or "",
            row.error or "",
        )).casefold()
        if needle in searchable:
            result.append(row)
    return tuple(result)


def sort_preview_rows(rows, column: str, reverse: bool = False) -> tuple:
    """Sort a loaded preview snapshot using stable, case-insensitive keys."""
    if column not in {item[0] for item in TABLE_COLUMNS}:
        raise KeyError(f"Unknown preview column: {column}")
    return tuple(sorted(
        tuple(rows),
        key=lambda row: _row_value(row, column).casefold(),
        reverse=bool(reverse),
    ))


def preview_cell_values(row, root_path: str = "") -> tuple[str, ...]:
    """Return the five authored table cell values without creating widgets."""
    destination = row.destination_path or ""
    if destination and root_path:
        try:
            destination = os.path.relpath(destination, root_path)
        except (OSError, ValueError):
            pass
    return (
        _truncate(row.source_name, 34),
        _truncate(row.category or "—", 18),
        _truncate(destination or "—", 44),
        OUTCOME_LABELS.get(row.outcome, row.outcome),
        _truncate(row.error or row.reason, 30),
    )


def selected_preview_row(rows, index: int | None):
    """Resolve a row selection safely against the current filtered snapshot."""
    if index is None or isinstance(index, bool) or not isinstance(index, int):
        return None
    snapshot = tuple(rows)
    if index < 0 or index >= len(snapshot):
        return None
    return snapshot[index]


def _appearance_color(token: str) -> str:
    pair = COLORS[token]
    return pair[0] if ctk.get_appearance_mode().lower() == "light" else pair[1]


def _truncate(value: str, limit: int) -> str:
    value = str(value or "")
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


class VirtualTable(ctk.CTkFrame):
    """A fixed pool of row widgets positioned in a virtual scroll region."""

    def __init__(
        self,
        master,
        *,
        on_select=None,
        row_height: int = 36,
        buffer: int = 2,
        height: int = 360,
    ):
        super().__init__(master, fg_color="transparent", corner_radius=0)
        if row_height < 24:
            raise ValueError("row_height must be at least 24 pixels")
        if buffer < 0:
            raise ValueError("buffer must be non-negative")

        self.row_height = row_height
        self._row_height_px = int(round(self._apply_widget_scaling(row_height)))
        canvas_height_px = int(round(self._apply_widget_scaling(height)))
        self.buffer = buffer
        self.on_select = on_select
        self.root_path = ""
        self._all_rows = ()
        self._rows = ()
        self._query = ""
        self._sort_key = None
        self._sort_reverse = False
        self._selected_index = None
        self._row_pool = []
        self._rendering = False
        self._has_focus = False
        self._empty_message = "Нет строк для отображения."

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(
            self, fg_color=COLORS["surface_alt"], corner_radius=RADIUS["control"]
        )
        self.header.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        self._header_buttons = {}
        for index, (key, label, weight) in enumerate(TABLE_COLUMNS):
            self.header.grid_columnconfigure(index, weight=max(1, int(weight * 10)), uniform="preview-columns")
            button = ctk.CTkButton(
                self.header,
                text=label,
                height=32,
                anchor="w",
                corner_radius=RADIUS["control"],
                fg_color="transparent",
                hover_color=COLORS["surface_hover"],
                text_color=COLORS["text_secondary"],
                font=make_font("caption", "bold"),
                command=lambda selected_key=key: self.sort_by(selected_key),
            )
            button.grid(row=0, column=index, sticky="ew", padx=(6, 2), pady=2)
            self._header_buttons[key] = button

        self.canvas = tk.Canvas(
            self,
            height=canvas_height_px,
            highlightthickness=2,
            highlightbackground=_appearance_color("border"),
            highlightcolor=_appearance_color("focus"),
            borderwidth=0,
            background=_appearance_color("surface"),
            takefocus=1,
            yscrollincrement=self._row_height_px,
        )
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.scrollbar = ctk.CTkScrollbar(
            self, orientation="vertical", command=self._on_scrollbar
        )
        self.scrollbar.grid(row=1, column=1, sticky="ns", padx=(6, 0))
        self.empty_label = ctk.CTkLabel(
            self,
            text=self._empty_message,
            anchor="center",
            justify="center",
            text_color=COLORS["text_secondary"],
            font=make_font("body"),
            height=height,
        )

        self.canvas.configure(yscrollcommand=self._on_yscroll)
        self.canvas.bind("<Configure>", self._on_canvas_configure, add="+")
        self.canvas.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self.canvas.bind("<Button-4>", self._on_mousewheel_linux, add="+")
        self.canvas.bind("<Button-5>", self._on_mousewheel_linux, add="+")
        self.canvas.bind("<FocusIn>", self._on_focus_in, add="+")
        self.canvas.bind("<FocusOut>", self._on_focus_out, add="+")
        self.canvas.bind("<KeyPress-Up>", self._on_key_up, add="+")
        self.canvas.bind("<KeyPress-Down>", self._on_key_down, add="+")
        self.canvas.bind("<KeyPress-Home>", self._on_key_home, add="+")
        self.canvas.bind("<KeyPress-End>", self._on_key_end, add="+")
        self.canvas.bind("<KeyPress-Return>", self._on_key_return, add="+")
        self._apply_model()

    @property
    def rows(self) -> tuple:
        return self._rows

    @property
    def selected_row(self):
        if self._selected_index is None:
            return None
        if not 0 <= self._selected_index < len(self._rows):
            return None
        return selected_preview_row(self._rows, self._selected_index)

    @property
    def row_pool_size(self) -> int:
        return len(self._row_pool)

    @property
    def rendered_row_count(self) -> int:
        return sum(slot["index"] is not None for slot in self._row_pool)

    def set_rows(self, rows, *, root_path: str = "") -> None:
        self._all_rows = tuple(rows)
        self.root_path = root_path or ""
        self._selected_index = None
        self._apply_model()
        if self.on_select:
            self.on_select(None)

    def set_query(self, query: str) -> None:
        self._query = str(query or "")
        self._selected_index = None
        self._apply_model()
        if self.on_select:
            self.on_select(None)

    def sort_by(self, column: str) -> None:
        if self._sort_key == column:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_key = column
            self._sort_reverse = False
        self._selected_index = None
        self._apply_model()
        if self.on_select:
            self.on_select(None)

    def set_empty_message(self, message: str) -> None:
        self._empty_message = str(message or "Нет строк для отображения.")
        self.empty_label.configure(text=self._empty_message)

    def refresh_theme(self) -> None:
        self.canvas.configure(
            background=_appearance_color("surface"),
            highlightbackground=_appearance_color("border"),
            highlightcolor=_appearance_color("focus"),
        )
        self._render_visible()

    def _apply_model(self) -> None:
        filtered = filter_preview_rows(self._all_rows, self._query)
        if self._sort_key:
            filtered = sort_preview_rows(filtered, self._sort_key, self._sort_reverse)
        self._rows = filtered
        if self._rows:
            self.empty_label.grid_remove()
            self.canvas.grid()
            self.scrollbar.grid()
            self.canvas.configure(
                scrollregion=(0, 0, max(1, self.canvas.winfo_width()), len(self._rows) * self._row_height_px)
            )
            self.canvas.yview_moveto(0)
            self.after_idle(self._render_visible)
        else:
            self.canvas.grid_remove()
            self.scrollbar.grid_remove()
            self.empty_label.grid(row=1, column=0, sticky="nsew")
            self.empty_label.configure(text=self._empty_message)
        self._update_header_labels()

    def _update_header_labels(self) -> None:
        for key, label, _weight in TABLE_COLUMNS:
            suffix = ""
            if key == self._sort_key:
                suffix = "  ↓" if self._sort_reverse else "  ↑"
            self._header_buttons[key].configure(text=label + suffix)

    def _create_row_slot(self):
        frame = ctk.CTkFrame(
            self.canvas,
            fg_color=COLORS["surface"],
            corner_radius=0,
            border_width=0,
            border_color=COLORS["focus"],
            height=self.row_height,
        )
        frame.grid_propagate(False)
        frame.grid_rowconfigure(0, weight=1)
        labels = []
        for index, (key, _title, weight) in enumerate(TABLE_COLUMNS):
            frame.grid_columnconfigure(index, weight=max(1, int(weight * 10)), uniform="preview-row-columns")
            label = ctk.CTkLabel(
                frame,
                text="",
                anchor="w",
                justify="left",
                text_color=COLORS["text"],
                font=make_font("caption"),
            )
            label.grid(row=0, column=index, sticky="nsew", padx=(10, 5), pady=0)
            label.bind("<Button-1>", lambda _event, slot=frame: self._on_row_click(slot))
            labels.append(label)
        frame.bind("<Button-1>", lambda _event, slot=frame: self._on_row_click(slot))
        frame.bind("<MouseWheel>", self._on_mousewheel, add="+")
        frame.bind("<Button-4>", self._on_mousewheel_linux, add="+")
        frame.bind("<Button-5>", self._on_mousewheel_linux, add="+")
        for label in labels:
            label.bind("<MouseWheel>", self._on_mousewheel, add="+")
            label.bind("<Button-4>", self._on_mousewheel_linux, add="+")
            label.bind("<Button-5>", self._on_mousewheel_linux, add="+")
        window = self.canvas.create_window(
            0, 0, anchor="nw", window=frame, width=1, height=self._row_height_px
        )
        return {"frame": frame, "labels": labels, "window": window, "index": None}

    def _ensure_pool(self, required: int) -> None:
        while len(self._row_pool) < required:
            self._row_pool.append(self._create_row_slot())
        while len(self._row_pool) > required:
            slot = self._row_pool.pop()
            self.canvas.delete(slot["window"])
            slot["frame"].destroy()

    def _render_visible(self) -> None:
        if self._rendering or not self.winfo_exists() or not self._rows:
            return
        self._rendering = True
        try:
            width = max(1, self.canvas.winfo_width())
            height = max(1, self.canvas.winfo_height())
            required = pool_size_for_viewport(height, self._row_height_px, self.buffer, len(self._rows))
            self._ensure_pool(required)
            start, end = compute_visible_range(
                len(self._rows),
                max(0, self.canvas.canvasy(0)),
                height,
                self.row_height,
                self.buffer,
            )
            self.canvas.configure(scrollregion=(0, 0, width, max(height, len(self._rows) * self._row_height_px)))
            for pool_index, slot in enumerate(self._row_pool):
                row_index = start + pool_index
                if row_index >= end or row_index >= len(self._rows):
                    self.canvas.itemconfigure(slot["window"], state="hidden")
                    slot["index"] = None
                    continue
                row = self._rows[row_index]
                selected = row_index == self._selected_index
                frame_color = COLORS["surface_hover"] if selected else COLORS["surface"]
                slot["frame"].configure(
                    width=width,
                    height=self.row_height,
                    fg_color=frame_color,
                    border_width=1 if selected and self._has_focus else 0,
                    border_color=COLORS["focus"],
                )
                values = self._display_values(row)
                for label, value, column_key in zip(
                    slot["labels"], values, (item[0] for item in TABLE_COLUMNS)
                ):
                    color = COLORS["text"]
                    if column_key == "outcome":
                        color = {
                            "planned": COLORS["text"],
                            "quarantine": COLORS["warning"],
                            "skipped": COLORS["text_secondary"],
                            "error": COLORS["error"],
                        }.get(row.outcome, COLORS["text"])
                    label.configure(text=value, text_color=color)
                self.canvas.coords(slot["window"], 0, row_index * self._row_height_px)
                self.canvas.itemconfigure(
                    slot["window"], state="normal", width=width, height=self._row_height_px
                )
                slot["index"] = row_index
        finally:
            self._rendering = False

    def _display_values(self, row) -> tuple[str, ...]:
        return preview_cell_values(row, self.root_path)

    def _on_canvas_configure(self, _event) -> None:
        self._render_visible()

    def _on_yscroll(self, first, last) -> None:
        self.scrollbar.set(first, last)
        if not self._rendering:
            self._render_visible()

    def _on_scrollbar(self, *args) -> None:
        self.canvas.yview(*args)

    def _on_mousewheel(self, event):
        delta = int(getattr(event, "delta", 0))
        if delta:
            self.canvas.yview_scroll(-1 if delta > 0 else 1, "units")
        return "break"

    def _on_mousewheel_linux(self, event):
        self.canvas.yview_scroll(-1 if event.num == 4 else 1, "units")
        return "break"

    def _on_row_click(self, slot) -> None:
        index = slot["index"]
        if index is None:
            return
        self.canvas.focus_set()
        self._select_index(index)

    def _select_index(self, index: int) -> None:
        if not self._rows:
            return
        self._selected_index = max(0, min(len(self._rows) - 1, index))
        top = max(0, self.canvas.canvasy(0))
        bottom = top + max(1, self.canvas.winfo_height())
        row_top = self._selected_index * self._row_height_px
        row_bottom = row_top + self._row_height_px
        if row_top < top:
            self.canvas.yview_moveto(row_top / max(1, len(self._rows) * self._row_height_px))
        elif row_bottom > bottom:
            self.canvas.yview_moveto(
                max(0, row_bottom - self.canvas.winfo_height())
                / max(1, len(self._rows) * self.row_height)
            )
        self._render_visible()
        if self.on_select:
            self.on_select(self.selected_row)

    def _on_focus_in(self, _event) -> None:
        self._has_focus = True
        self._render_visible()

    def _on_focus_out(self, _event) -> None:
        self._has_focus = False
        self._render_visible()

    def _on_key_up(self, _event):
        self._select_index((self._selected_index or 0) - 1)
        return "break"

    def _on_key_down(self, _event):
        self._select_index(0 if self._selected_index is None else self._selected_index + 1)
        return "break"

    def _on_key_home(self, _event):
        self._select_index(0)
        return "break"

    def _on_key_end(self, _event):
        self._select_index(len(self._rows) - 1)
        return "break"

    def _on_key_return(self, _event):
        if self.on_select:
            self.on_select(self.selected_row)
        return "break"
