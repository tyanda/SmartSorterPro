from gui.views.settings import format_list_field, parse_list_field


def test_parse_list_field_trims_and_ignores_empty_values():
    assert parse_list_field(" .jpg, , .png , .webp ") == [".jpg", ".png", ".webp"]


def test_format_list_field_uses_stable_comma_separated_values():
    assert format_list_field([".jpg", ".png"]) == ".jpg, .png"
    assert format_list_field([]) == ""
