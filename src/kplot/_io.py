"""I/O helpers for kplot."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from kplot._metadata import CropMode, FigureMetadata, get_figure_metadata
from kplot.styles import style_context


def save(
    fig: Figure,
    path: str | Path,
    *,
    fmt: str | None = None,
    dpi: int | float | None = None,
    transparent: bool = False,
    crop: CropMode | None = None,
    pad_inches: float = 0.02,
) -> Path:
    """Save a figure with destination-aware defaults.

    If no file extension is provided, the format is determined by:
    1. The *fmt* argument if given.
    2. The kplot metadata stored for the figure.
    3. ``rcParams['savefig.format']`` as a final fallback.
    """
    path = Path(path)
    metadata = get_figure_metadata(fig)

    if not path.suffix:
        if fmt is not None:
            ext = fmt
        elif metadata is not None:
            ext = metadata.save_format
        else:
            ext = str(plt.rcParams.get("savefig.format", "png"))
        path = path.with_suffix(f".{ext}")

    if dpi is None:
        save_dpi = _resolve_save_dpi(fig, metadata)
    else:
        save_dpi = float(dpi)

    resolved_crop = _resolve_crop(metadata, crop)
    if metadata is None:
        _save_with_crop(
            fig,
            path,
            dpi=save_dpi,
            transparent=transparent,
            crop=resolved_crop,
            pad_inches=pad_inches,
        )
        return path

    with style_context(
        style=metadata.style_id,
        destination=metadata.destination_id,
        target_ppi=metadata.target_ppi,
        scale=metadata.scale,
        figsize=metadata.intended_figsize,
        crop=resolved_crop,
    ):
        fig.canvas.draw()
        _save_with_crop(
            fig,
            path,
            dpi=save_dpi,
            transparent=transparent,
            crop=resolved_crop,
            pad_inches=pad_inches,
        )
    return path


def _resolve_crop(metadata: FigureMetadata | None, crop: CropMode | None) -> CropMode:
    if crop is not None:
        return crop
    if metadata is not None:
        return metadata.crop
    return "canvas"


def _resolve_save_dpi(
    fig: Figure,
    metadata: FigureMetadata | None,
) -> float:
    if metadata is not None:
        return metadata.save_dpi
    rc_dpi = plt.rcParams.get("savefig.dpi", 300)
    if rc_dpi == "figure":
        return float(fig.dpi)
    return float(rc_dpi)


def _save_with_crop(
    fig: Figure,
    path: Path,
    *,
    dpi: float,
    transparent: bool,
    crop: CropMode,
    pad_inches: float,
) -> None:
    if crop == "tight":
        fig.savefig(
            path,
            dpi=dpi,
            transparent=transparent,
            bbox_inches="tight",
            pad_inches=pad_inches,
        )
        return
    fig.savefig(path, dpi=dpi, transparent=transparent)
