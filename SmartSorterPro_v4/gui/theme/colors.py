"""NEXUS / Dark Graphite semantic color tokens for CustomTkinter."""

COLORS = {
    "app": ("#F2F3F4", "#17181A"),
    "surface": ("#FFFFFF", "#1E1F22"),
    "surface_alt": ("#E9EBED", "#25272B"),
    "surface_hover": ("#E3E6E8", "#2B2E33"),
    "border": ("#D4D8DC", "#383A3E"),
    "text": ("#17191B", "#EDEDED"),
    "text_secondary": ("#5E6368", "#A4A6A9"),
    "text_muted": ("#7E858B", "#777B80"),
    "accent": ("#536A79", "#718C9D"),
    "accent_hover": ("#465D6C", "#8099A9"),
    "on_accent": ("#FFFFFF", "#17181A"),
    "success": ("#557A63", "#719782"),
    "warning": ("#927542", "#B59A68"),
    "error": ("#985E63", "#B7777B"),
    "focus": ("#536A79", "#9CB2C0"),
    "track": ("#E1E5E8", "#30343A"),
    "log_bg": ("#F7F8F9", "#151719"),
}


def get_color(token: str):
    """Return a CustomTkinter light/dark color pair."""
    try:
        return COLORS[token]
    except KeyError as exc:
        raise KeyError(f"Unknown design color token: {token}") from exc
