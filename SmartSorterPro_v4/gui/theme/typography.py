"""Segoe UI typography tokens."""

import customtkinter as ctk

FONT_FAMILY = "Segoe UI"
FONT_SIZES = {
    "caption": 12,
    "body": 14,
    "body_large": 16,
    "section": 20,
    "page": 24,
    "display": 32,
}


def make_font(role: str = "body", weight: str = "normal") -> ctk.CTkFont:
    """Create a font from the shared scale."""
    if role not in FONT_SIZES:
        raise KeyError(f"Unknown typography role: {role}")
    return ctk.CTkFont(family=FONT_FAMILY, size=FONT_SIZES[role], weight=weight)


def font_at(size: int, weight: str = "normal") -> ctk.CTkFont:
    """Create a font for explicitly sized controls."""
    if size not in {12, 14, 16, 20, 24, 32}:
        raise ValueError("Font size must use the approved 12/14/16/20/24/32 scale")
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)
