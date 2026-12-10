from gui.app import SmartSorterApp
from gui.services.focus_manager import (
    FocusManager,
    collect_focusable_widgets,
    is_text_editing_widget,
)
from gui.theme.tokens import COLORS


class FakeRoot:
    def __init__(self):
        self.bindings = {}
        self.focused = None

    def bind_all(self, sequence, callback, add=None):
        self.bindings[sequence] = callback

    def focus_get(self):
        return self.focused


class CTkButton:
    def __init__(
        self,
        master,
        *,
        visible=True,
        state="normal",
        border_width=0,
        border_color=("old-light", "old-dark"),
    ):
        self.master = master
        self.visible = visible
        self.values = {
            "state": state,
            "border_width": border_width,
            "border_color": border_color,
        }
        self.bindings = {}
        self.invocations = 0

    def winfo_viewable(self):
        return self.visible

    def cget(self, key):
        return self.values[key]

    def configure(self, **kwargs):
        self.values.update(kwargs)

    def bind(self, sequence, callback, add=None):
        self.bindings[sequence] = callback

    def focus_set(self):
        self.master.focused = self

    def invoke(self):
        self.invocations += 1


class FakeText:
    def __init__(self, master):
        self.master = master

    def winfo_class(self):
        return "Text"


class FakeEntry:
    def __init__(self, master):
        self.master = master

    def winfo_class(self):
        return "Entry"


class CTkFrame:
    def __init__(self, children):
        self._canvas = object()
        self._children = [self._canvas, *children]

    def winfo_children(self):
        return self._children


class Canvas:
    def __init__(self, master, takefocus="1"):
        self.master = master
        self._values = {
            "takefocus": takefocus,
            "highlightthickness": 2,
            "highlightbackground": "old-border",
            "highlightcolor": "old-focus",
        }
        self.bindings = {}

    def cget(self, key):
        return self._values[key]

    def configure(self, **kwargs):
        self._values.update(kwargs)

    def bind(self, sequence, callback, add=None):
        self.bindings[sequence] = callback

    def winfo_viewable(self):
        return True

    def focus_set(self):
        self.master.focused = self


def test_tab_and_shift_tab_cycle_visible_enabled_controls():
    root = FakeRoot()
    first = CTkButton(root)
    disabled = CTkButton(root, state="disabled")
    hidden = CTkButton(root, visible=False)
    last = CTkButton(root)
    manager = FocusManager(root, lambda: [first, disabled, hidden, last])
    manager.refresh()

    root.focused = first
    assert manager._on_tab() == "break"
    assert root.focused is last

    assert manager._on_shift_tab() == "break"
    assert root.focused is first

    root.focused = None
    assert manager._on_tab() == "break"
    assert root.focused is first


def test_tab_does_not_steal_tab_character_from_multiline_text():
    root = FakeRoot()
    button = CTkButton(root)
    text = FakeText(root)
    manager = FocusManager(root, lambda: [button])
    root.focused = text

    assert manager._on_tab() is None
    assert root.focused is text
    assert manager._on_control_tab() == "break"
    assert root.focused is button


def test_focus_ring_is_visible_and_restores_original_button_style():
    root = FakeRoot()
    button = CTkButton(root, border_width=0)
    manager = FocusManager(root, lambda: [button])
    manager.refresh()

    button.bindings["<FocusIn>"](None)
    assert button.values["border_width"] == 3
    assert button.values["border_color"] == COLORS["focus"]

    button.bindings["<FocusOut>"](None)
    assert button.values["border_width"] == 0
    assert button.values["border_color"] == ("old-light", "old-dark")


def test_focused_button_activates_with_enter_and_space():
    root = FakeRoot()
    button = CTkButton(root)
    manager = FocusManager(root, lambda: [button])
    manager.refresh()

    assert button.bindings["<Return>"](None) == "break"
    assert button.bindings["<space>"](None) == "break"
    assert button.invocations == 2


def test_focusable_tree_includes_table_canvas_but_skips_ctk_internal_canvas():
    root_button = CTkButton(None)
    table_canvas = Canvas(None, takefocus="1")
    frame = CTkFrame([root_button, table_canvas])

    assert collect_focusable_widgets(frame) == [root_button, table_canvas]


def test_text_editing_focus_is_detected_through_tk_child_widget():
    root = FakeRoot()
    assert is_text_editing_widget(FakeEntry(root)) is True
    assert is_text_editing_widget(FakeText(root)) is True
    assert is_text_editing_widget(CTkButton(root)) is False


def test_application_shortcuts_are_contextual_and_preserve_text_undo():
    class Settings:
        _dirty = True

        def __init__(self):
            self.saves = 0

        def _save_category(self):
            self.saves += 1

    class Analysis:
        def __init__(self):
            self.search_focused = 0

        def focus_search(self):
            self.search_focused += 1

    class FakeApp:
        def __init__(self):
            self.active_view = "settings"
            self.settings = Settings()
            self.analysis = Analysis()
            self.views = {
                "settings": self.settings,
                "analysis": self.analysis,
            }
            self.focused = None
            self.undo_calls = 0

        def focus_get(self):
            return self.focused

        def start_undo_thread(self):
            self.undo_calls += 1

    app = FakeApp()
    assert SmartSorterApp._handle_ctrl_s(app) == "break"
    assert app.settings.saves == 1

    app.active_view = "analysis"
    assert SmartSorterApp._handle_ctrl_f(app) == "break"
    assert app.analysis.search_focused == 1

    app.active_view = "recovery"
    app.focused = FakeEntry(None)
    assert SmartSorterApp._handle_ctrl_z(app) is None
    assert app.undo_calls == 0

    app.focused = CTkButton(None)
    assert SmartSorterApp._handle_ctrl_z(app) == "break"
    assert app.undo_calls == 1



def test_application_imports_focus_manager_dependencies():
    import gui.app as app_module

    assert app_module.FocusManager is FocusManager
    assert callable(app_module.collect_focusable_widgets)
    assert callable(app_module.is_text_editing_widget)



class CTkRadioButton(CTkButton):
    pass


def test_radio_button_activates_command_with_enter_and_space():
    root = FakeRoot()
    radio = CTkRadioButton(root)
    manager = FocusManager(root, lambda: [radio])
    manager.refresh()

    assert radio.bindings["<Return>"](None) == "break"
    assert radio.bindings["<space>"](None) == "break"
    assert radio.invocations == 2
