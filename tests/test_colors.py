"""Tests for kplot color registry and palette resolution."""

from __future__ import annotations

from kplot import colors


def test_available_palettes_includes_builtin_names() -> None:
    assert "default" in colors.available_palettes()
    assert "grayscale" in colors.available_palettes()


def test_named_palette_cycles_to_requested_length() -> None:
    mapping = colors.resolve_palette("grayscale", ["a", "b", "c", "d", "e", "f"])
    assert list(mapping) == ["a", "b", "c", "d", "e", "f"]
    assert mapping["a"] != mapping["b"]
    assert mapping["f"] == mapping["a"]


def test_mapping_palette_falls_back_for_missing_keys() -> None:
    mapping = colors.resolve_palette(
        {"a": "red"},
        ["a", "b", "c"],
        fallback=["black", "gray"],
    )
    assert mapping["a"] == "red"
    assert mapping["b"] == "black"
    assert mapping["c"] == "gray"


def test_register_palette_adds_new_palette() -> None:
    colors.register_palette(
        "kplot_test_palette",
        ["#111111", "#222222"],
        overwrite=True,
    )
    assert colors.get_palette("kplot_test_palette") == ("#111111", "#222222")
