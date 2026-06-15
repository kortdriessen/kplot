"""Figure metadata registry for kplot-managed figures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from weakref import WeakKeyDictionary

from matplotlib.figure import Figure

CropMode = Literal["canvas", "tight"]


@dataclass(frozen=True, slots=True)
class FigureMetadata:
    """Metadata stored for figures created or managed by kplot."""

    style_id: str
    destination_id: str
    target_ppi: float | None
    scale: float
    intended_figsize: tuple[float, float]
    render_figsize: tuple[float, float]
    crop: CropMode
    save_format: str
    save_dpi: float


_FIGURE_METADATA: WeakKeyDictionary[Figure, FigureMetadata] = WeakKeyDictionary()


def register_figure_metadata(fig: Figure, metadata: FigureMetadata) -> None:
    """Register metadata for a figure managed by kplot."""
    _FIGURE_METADATA[fig] = metadata


def get_figure_metadata(fig: Figure) -> FigureMetadata | None:
    """Return registered metadata for a figure, if present."""
    return _FIGURE_METADATA.get(fig)

