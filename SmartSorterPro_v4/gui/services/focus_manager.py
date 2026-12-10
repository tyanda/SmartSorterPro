"""Keyboard traversal and visible focus indicators for CustomTkinter controls."""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from gui.theme.tokens import COLORS


FOCUSABLE_CLASS_NAMES = {
    "CTkButton",
    "CTkEntry",
    "CTkOptionMenu",
    "CTkComboBox",
    "CTkCheckBox",
    "CTkRadioButton",
    "CTkSwitch",
    "CTkSlider",
    "CTkSegmentedButton",
    "CTkTextbox",
    "Entry",
    "Text",
}

TEXT_CLASS_NAMES = {"Text"}
EDITABLE_CLASS_NAMES = {"Entry", "Text", "TEntry", "TCombobox"}
CONTAINER_CLASS_NAMES = {"CTkFrame", "CTkScrollableFrame", "Frame", "Labelframe"}


def _class_name(widget) -> str:
    return type(widget).__name__


def _tk_class_name(widget) -> str:
    try:
        return str(widget.winfo_class())
    except Exception:
        return ""


def is_text_widget(widget) -> bool:
    """Return true for multiline text controls where Tab inserts text."""
    current = widget
    while current is not None:
        if _class_name(current) == "CTkTextbox" or _tk_class_name(current) in TEXT_CLASS_NAMES:
            return True
        current = getattr(current, "master", None)
    return False


def is_text_editing_widget(widget) -> bool:
    """Detect entry/text controls so application Undo never steals edit Undo."""
    current = widget
    while current is not None:
        if _class_name(current) in {"CTkEntry", "CTkTextbox", "CTkComboBox"}:
            return True
        if _tk_class_name(current) in EDITABLE_CLASS_NAMES:
            return True
        current = getattr(current, "master", None)
    return False


def collect_focusable_widgets(container) -> list:
    """Collect interactive controls in visual creation order, excluding CTk internals."""
    result = []

    def visit(parent):
        try:
            children = parent.winfo_children()
        except Exception:
            return
        internal_canvas = getattr(parent, "_canvas", None)
        for child in children:
            if child is internal_canvas:
                continue
            name = _class_name(child)
            if name in FOCUSABLE_CLASS_NAMES:
                result.append(child)
                continue
            if name == "Canvas" and _canvas_takes_focus(child):
                result.append(child)
                continue
            if isinstance(child, ctk.CTkFrame) or name in CONTAINER_CLASS_NAMES:
                visit(child)

    visit(container)
    return result


def _canvas_takes_focus(widget) -> bool:
    try:
        value = widget.cget("takefocus")
    except Exception:
        return False
    return str(value).strip().lower() in {"1", "true", "yes"}


class FocusManager:
    """Adds Tab/Shift+Tab traversal, visible focus, and keyboard activation."""

    def __init__(self, root, get_widgets, *, on_focus_out=None):
        self.root = root
        self.get_widgets = get_widgets
        self.on_focus_out = on_focus_out
        self._bound_ids = set()
        self._original_styles = {}

        self.root.bind_all("<Tab>", self._on_tab, add="+")
        self.root.bind_all("<Shift-Tab>", self._on_shift_tab, add="+")
        self.root.bind_all("<ISO_Left_Tab>", self._on_shift_tab, add="+")
        self.root.bind_all("<Control-Tab>", self._on_control_tab, add="+")
        self.root.bind_all("<Control-Shift-Tab>", self._on_control_shift_tab, add="+")
        self.root.bind_all("<Map>", self._on_map, add="+")

    def refresh(self) -> None:
        """Attach focus behavior to current-view controls without changing their order."""
        widgets = self._visible_widgets(include_disabled=True)
        for widget in widgets:
            self._bind_widget(widget)
        focused = self._find_owner(self._safe_focus_get(), widgets)
        if focused is not None:
            self._restore_focus_style(focused, notify=False)
            self._apply_focus_style(focused)

    def _on_map(self, _event=None):
        self.refresh()
        return None

    def _visible_widgets(self, *, include_disabled: bool = False) -> list:
        try:
            candidates = list(self.get_widgets() or ())
        except Exception:
            return []
        result = []
        seen = set()
        for widget in candidates:
            if widget is None or id(widget) in seen or not self._is_visible(widget):
                continue
            if not include_disabled and not self._is_enabled(widget):
                continue
            seen.add(id(widget))
            result.append(widget)
        return result

    @staticmethod
    def _is_visible(widget) -> bool:
        try:
            return bool(widget.winfo_viewable())
        except Exception:
            return True

    @staticmethod
    def _is_enabled(widget) -> bool:
        try:
            return str(widget.cget("state")).lower() != "disabled"
        except Exception:
            return True

    def _bind_widget(self, widget) -> None:
        key = id(widget)
        if key in self._bound_ids:
            return
        self._bound_ids.add(key)
        self._bind(widget, "<FocusIn>", lambda _event, item=widget: self._apply_focus_style(item))
        self._bind(widget, "<FocusOut>", lambda _event, item=widget: self._restore_focus_style(item))
        self._bind_activation(widget)

    @staticmethod
    def _bind(widget, sequence, callback) -> None:
        try:
            widget.bind(sequence, callback, add="+")
        except (AttributeError, TypeError, tk.TclError):
            return

    def _bind_activation(self, widget) -> None:
        name = _class_name(widget)
        if name == "CTkButton":
            action, keys = "invoke", ("<Return>", "<space>")
        elif name == "CTkRadioButton":
            action, keys = "invoke", ("<Return>", "<space>")
        elif name in {"CTkCheckBox", "CTkSwitch"}:
            action, keys = "toggle", ("<space>",)
        elif name in {"CTkOptionMenu", "CTkComboBox"}:
            action, keys = "_open_dropdown_menu", ("<Return>", "<space>")
        else:
            return
        for sequence in keys:
            self._bind(
                widget,
                sequence,
                lambda _event, item=widget, method=action: self._activate(item, method),
            )

    @staticmethod
    def _activate(widget, method):
        action = getattr(widget, method, None)
        if callable(action):
            try:
                action()
            except (tk.TclError, RuntimeError):
                return None
            return "break"
        return None

    def _apply_focus_style(self, widget) -> None:
        name = _class_name(widget)
        style = self._focus_style(name, widget)
        if not style:
            return
        key = id(widget)
        if key not in self._original_styles:
            original = {}
            for option in style:
                try:
                    original[option] = widget.cget(option)
                except Exception:
                    continue
            if not original:
                return
            self._original_styles[key] = (widget, original)
        try:
            widget.configure(**style)
        except (tk.TclError, TypeError, ValueError):
            self._original_styles.pop(key, None)

    @staticmethod
    def _focus_style(name, widget) -> dict:
        focus = COLORS["focus"]
        if name == "Canvas":
            canvas_focus = (
                COLORS["focus"][0]
                if ctk.get_appearance_mode().lower() == "light"
                else COLORS["focus"][1]
            )
            return {
                "highlightthickness": 3,
                "highlightbackground": canvas_focus,
                "highlightcolor": canvas_focus,
            }
        if name == "CTkButton":
            try:
                width = max(3, int(float(widget.cget("border_width"))))
            except Exception:
                width = 3
            return {"border_width": width, "border_color": focus}
        if name in {"CTkEntry", "CTkComboBox", "CTkTextbox"}:
            try:
                width = max(3, int(float(widget.cget("border_width"))))
            except Exception:
                width = 3
            return {"border_width": width, "border_color": focus}
        if name in {"CTkCheckBox", "CTkSwitch"}:
            try:
                width = max(3, int(float(widget.cget("border_width"))))
            except Exception:
                width = 3
            style = {"border_width": width, "border_color": focus}
            if name == "CTkSwitch":
                style["button_color"] = focus
            return style
        if name == "CTkRadioButton":
            return {
                "border_width_unchecked": 4,
                "border_width_checked": 7,
                "border_color": focus,
            }
        if name == "CTkOptionMenu":
            return {"fg_color": COLORS["surface_hover"], "button_color": focus}
        if name == "CTkSlider":
            return {"button_color": focus, "button_hover_color": focus}
        if name == "CTkSegmentedButton":
            return {"border_width": 3, "fg_color": COLORS["surface_hover"]}
        return {}

    def _restore_focus_style(self, widget, *, notify: bool = True) -> None:
        stored = self._original_styles.pop(id(widget), None)
        if stored:
            _item, original = stored
            try:
                widget.configure(**original)
            except (tk.TclError, TypeError, ValueError):
                pass
        if notify and self.on_focus_out is not None:
            try:
                self.on_focus_out(widget)
            except Exception:
                pass

    def _safe_focus_get(self):
        try:
            return self.root.focus_get()
        except (AttributeError, tk.TclError):
            return None

    @staticmethod
    def _find_owner(focused, widgets):
        current = focused
        candidates = {id(widget): widget for widget in widgets}
        while current is not None:
            owner = candidates.get(id(current))
            if owner is not None:
                return owner
            current = getattr(current, "master", None)
        return None

    def _on_tab(self, _event=None):
        return self._move_focus(reverse=False)

    def _on_shift_tab(self, _event=None):
        return self._move_focus(reverse=True)

    def _on_control_tab(self, _event=None):
        return self._move_focus(reverse=False, allow_text=True)

    def _on_control_shift_tab(self, _event=None):
        return self._move_focus(reverse=True, allow_text=True)

    def _move_focus(self, *, reverse: bool, allow_text: bool = False):
        focused = self._safe_focus_get()
        if is_text_widget(focused) and not allow_text:
            return None
        widgets = self._visible_widgets()
        if not widgets:
            return "break"
        self.refresh()
        owner = self._find_owner(focused, widgets)
        if owner is None:
            index = 0 if reverse else -1
        else:
            index = widgets.index(owner)
        next_index = (index - 1 if reverse else index + 1) % len(widgets)
        try:
            widgets[next_index].focus_set()
        except (AttributeError, tk.TclError):
            return None
        return "break"
