"""Responsive layout helpers for compact metric-card grids."""


def metric_columns_for_width(width: int, breakpoint: int = 760) -> int:
    """Use two columns when the available grid width is compact."""
    return 2 if width < breakpoint else 4


def bind_responsive_metric_grid(frame, cards, *, breakpoint: int = 760) -> None:
    """Reflow metric cards between two and four columns as the frame resizes."""
    state = {"columns": None}

    def relayout(event):
        columns = metric_columns_for_width(event.width, breakpoint)
        if columns == state["columns"]:
            return

        for column in range(4):
            frame.grid_columnconfigure(
                column,
                weight=1 if column < columns else 0,
                uniform="responsive-metrics" if column < columns else "",
                minsize=0,
            )

        for index, card in enumerate(cards):
            card.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=6,
                pady=6,
            )
        state["columns"] = columns

    frame.bind("<Configure>", relayout, add="+")
    frame._metric_grid_resize_callback = relayout
