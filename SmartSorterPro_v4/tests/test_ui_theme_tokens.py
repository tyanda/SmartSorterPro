import re

from gui.theme.colors import COLORS
from gui.theme.metrics import CONTENT_PADDING, NAV_WIDTH, RADIUS, SPACE, WINDOW
from gui.theme.typography import FONT_SIZES
from gui.components.responsive_grid import metric_columns_for_width, wraplength_for_width


def test_color_tokens_are_valid_light_dark_pairs():
    assert COLORS
    for name, pair in COLORS.items():
        assert isinstance(pair, tuple), name
        assert len(pair) == 2, name
        for value in pair:
            assert re.fullmatch(r"#[0-9A-Fa-f]{6}", value), (name, value)


def test_typography_uses_only_the_approved_scale():
    assert set(FONT_SIZES.values()) == {12, 14, 16, 20, 24, 32}


def test_spacing_and_radius_tokens_match_the_design_system():
    assert SPACE == {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}
    assert RADIUS == {"control": 6, "card": 8, "panel": 12}
    assert CONTENT_PADDING == 24
    assert NAV_WIDTH == 216
    assert WINDOW["min_width"] <= WINDOW["width"]
    assert WINDOW["min_height"] <= WINDOW["height"]


def test_single_brand_accent_is_separate_from_semantic_status_colors():
    assert "accent" in COLORS
    assert "accent_hover" in COLORS
    assert {"success", "warning", "error"} <= set(COLORS)
    assert COLORS["accent"] != COLORS["success"]


def test_metric_grid_switches_to_two_columns_at_compact_widths():
    assert metric_columns_for_width(759) == 2
    assert metric_columns_for_width(760) == 4
    assert metric_columns_for_width(1180) == 4

 

def test_wraplength_tracks_available_width_and_respects_bounds():
    assert wraplength_for_width(900) == 760
    assert wraplength_for_width(500) == 464
    assert wraplength_for_width(180) == 144
    assert wraplength_for_width(20) == 1
    assert wraplength_for_width(5000) == 760
