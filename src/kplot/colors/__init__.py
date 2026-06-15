"""Palette registry and color resolution for kplot."""

from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from itertools import cycle, islice
from typing import cast

type PaletteLike = str | Sequence[str] | Mapping[Hashable, str]

_PALETTES: dict[str, tuple[str, ...]] = {
    "default": (
        "#1F77B4",
        "#D55E00",
        "#009E73",
        "#8E6FBD",
        "#E68600",
        "#56B1F7",
        "#CC79A7",
        "#6E7783",
    ),
    "grayscale": (
        "#111111",
        "#444444",
        "#777777",
        "#AAAAAA",
        "#CCCCCC",
    ),
    "warm": (
        "#8C2D04",
        "#CC4C02",
        "#EC7014",
        "#FE9929",
        "#FEC44F",
    ),
}


def available_palettes() -> tuple[str, ...]:
    """Return the built-in palette names available in kplot."""
    return tuple(sorted(_PALETTES))


def get_palette(name: str) -> tuple[str, ...]:
    """Return a registered palette by name."""
    if name not in _PALETTES:
        raise ValueError(
            f"Unknown palette {name!r}. Available palettes: {available_palettes()}."
        )
    return _PALETTES[name]


def register_palette(
    name: str,
    colors: Sequence[str],
    *,
    overwrite: bool = False,
) -> None:
    """Register a palette for later reuse."""
    if not colors:
        raise ValueError("Palette colors must not be empty.")
    if name in _PALETTES and not overwrite:
        raise ValueError(
            f"Palette {name!r} is already registered. "
            "Pass overwrite=True to replace it."
        )
    _PALETTES[name] = tuple(colors)


def resolve_palette(
    palette: PaletteLike | None,
    keys: Sequence[Hashable],
    *,
    fallback: Sequence[str] | None = None,
) -> dict[Hashable, str]:
    """Resolve a palette argument into a key -> color mapping."""
    ordered_keys = tuple(keys)
    if not ordered_keys:
        return {}

    fallback_colors = tuple(fallback) if fallback else get_palette("default")
    if not fallback_colors:
        raise ValueError("Fallback colors must not be empty.")

    if palette is None:
        return _cycle_colors(ordered_keys, fallback_colors)

    if isinstance(palette, str):
        return _cycle_colors(ordered_keys, get_palette(palette))

    if isinstance(palette, Mapping):
        palette_mapping = {key: str(value) for key, value in palette.items()}
        missing = [key for key in ordered_keys if key not in palette_mapping]
        if not missing:
            return {key: palette_mapping[key] for key in ordered_keys}

        filled = _cycle_colors(tuple(missing), fallback_colors)
        return {
            key: palette_mapping[key] if key in palette_mapping else filled[key]
            for key in ordered_keys
        }

    explicit_colors = tuple(cast(Sequence[str], palette))
    if not explicit_colors:
        raise ValueError("Palette sequences must not be empty.")
    return _cycle_colors(ordered_keys, explicit_colors)


def _cycle_colors(
    keys: Sequence[Hashable],
    colors: Sequence[str],
) -> dict[Hashable, str]:
    cycled_colors = list(islice(cycle(colors), len(keys)))
    return {key: str(color) for key, color in zip(keys, cycled_colors, strict=True)}


from kplot.colors.flex import flex as flex
from kplot.colors.tol import tol as tol

__all__ = [
    "PaletteLike",
    "available_palettes",
    "flex",
    "get_palette",
    "register_palette",
    "resolve_palette",
    "tol",
]
