"""Raster plot functions for time-series event data."""

from __future__ import annotations

import os
from collections.abc import Hashable, Mapping, Sequence
from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import polars as pl
from matplotlib.artist import Artist

from kplot._data import NormalizedRasterCollection, normalize_raster_data
from kplot._lifecycle import (
    FrameMode,
    apply_axes_options,
    apply_legend,
    plot_session,
)
from kplot.colors import PaletteLike, resolve_palette
from kplot.time._scalebar import ScaleBarSpec, apply_scalebar, normalize_scalebar_spec

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure


def raster(
    data: pl.DataFrame,
    xname: str,
    yname: str,
    *,
    hue: str | None = None,
    order: Sequence[Hashable] | None = None,
    hue_order: Sequence[Hashable] | None = None,
    palette: PaletteLike | None = None,
    style: str | os.PathLike[str] | None = None,
    destination: str | None = None,
    target_ppi: float | None = None,
    scale: float | None = None,
    figsize: tuple[float, float] | str | None = None,
    width: float | None = None,
    inches_per_row: float = 0.05,
    vertical_margin_inches: float = 0.05,
    dpi: int | None = None,
    ax: Axes | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    xticks: bool = True,
    yticks: bool = True,
    legend: bool | None = None,
    xlim: tuple[float, float] | None = None,
    grid: bool | None = None,
    frame: FrameMode = "full",
    scalebar: ScaleBarSpec | Mapping[str, object] | None = None,
    color: str | None = None,
    marker: str = "o",
    marker_size: float | None = None,
    alpha: float | None = None,
) -> tuple[Figure, Axes]:
    """Plot a time-based event raster from a Polars DataFrame."""
    resolved_scalebar = None
    if scalebar is not None:
        resolved_scalebar = normalize_scalebar_spec(scalebar)

    normalized = normalize_raster_data(
        data,
        xname=xname,
        yname=yname,
        hue=hue,
        order=order,
        hue_order=hue_order,
    )
    computed_figsize, use_auto_vertical_margins = _resolve_raster_layout(
        figsize=figsize,
        width=width,
        inches_per_row=inches_per_row,
        vertical_margin_inches=vertical_margin_inches,
        n_rows=normalized.n_rows,
        ax=ax,
    )

    with plot_session(
        style=style,
        destination=destination,
        target_ppi=target_ppi,
        scale=scale,
        figsize=computed_figsize,
        dpi=dpi,
        ax=ax,
    ) as session:
        fallback_cycle = tuple(
            plt.rcParams["axes.prop_cycle"].by_key().get("color", [])
        )
        palette_map = None
        if color is None and hue is not None:
            palette_map = resolve_palette(
                palette,
                normalized.ordered_color_keys(),
                fallback=fallback_cycle,
            )

        created_handles: dict[Hashable, Artist] = {}
        marker_area = _resolve_marker_area(marker_size)

        for layer in normalized.layers:
            scatter_color: str | None = None
            if color is not None:
                scatter_color = color
            elif palette_map is not None and layer.color_key is not None:
                scatter_color = palette_map[layer.color_key]
            elif fallback_cycle:
                scatter_color = fallback_cycle[0]

            artist = session.ax.scatter(
                layer.x,
                layer.row_positions,
                s=marker_area,
                color=scatter_color,
                marker=marker,
                alpha=alpha,
                linewidths=0.0,
                label=layer.label,
            )
            if layer.legend_key is not None and layer.legend_key not in created_handles:
                created_handles[layer.legend_key] = artist

        session.ax.set_ylim(-0.5, normalized.n_rows - 0.5)
        session.ax.set_yticks(range(normalized.n_rows))
        session.ax.set_yticklabels(normalized.row_labels)

        apply_axes_options(
            session.ax,
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
            xticks=xticks,
            yticks=yticks,
            xlim=xlim,
            ylim=None,
            grid=grid,
            frame=frame,
        )
        legend_handles, legend_labels = _legend_payload(normalized, created_handles)
        apply_legend(
            session.ax,
            legend=legend,
            handles=legend_handles,
            labels=legend_labels,
            title=normalized.legend_title,
        )
        if resolved_scalebar is not None:
            apply_scalebar(session.ax, resolved_scalebar)
        if use_auto_vertical_margins:
            _apply_auto_vertical_margins(
                session.fig,
                vertical_margin_inches=(
                    vertical_margin_inches * session.profile.render_scale
                ),
            )
        return session.fig, session.ax


def _resolve_raster_layout(
    *,
    figsize: tuple[float, float] | str | None,
    width: float | None,
    inches_per_row: float,
    vertical_margin_inches: float,
    n_rows: int,
    ax: Axes | None,
) -> tuple[tuple[float, float] | str | None, bool]:
    if ax is not None or figsize is not None:
        return figsize, False

    if inches_per_row <= 0:
        raise ValueError("inches_per_row must be positive.")
    if vertical_margin_inches < 0:
        raise ValueError("vertical_margin_inches must be non-negative.")

    figure_width = width
    if figure_width is None:
        figure_width = float(plt.rcParams["figure.figsize"][0])

    figure_height = n_rows * inches_per_row + 2 * vertical_margin_inches
    return (figure_width, figure_height), True


def _apply_auto_vertical_margins(
    fig: Figure,
    *,
    vertical_margin_inches: float,
) -> None:
    figure_height = fig.get_figheight()
    if figure_height <= 0:
        return

    margin_fraction = vertical_margin_inches / figure_height
    subplotpars = fig.subplotpars
    fig.subplots_adjust(
        left=subplotpars.left,
        right=subplotpars.right,
        bottom=margin_fraction,
        top=1 - margin_fraction,
    )


def _resolve_marker_area(marker_size: float | None) -> float:
    if marker_size is not None:
        return marker_size
    marker_diameter = float(plt.rcParams["lines.markersize"])
    return marker_diameter**2


def _legend_payload(
    normalized: NormalizedRasterCollection,
    created_handles: Mapping[Hashable, Artist],
) -> tuple[list[Artist], list[str]]:
    handles: list[Artist] = []
    labels: list[str] = []
    for entry in normalized.legend_entries:
        handle = created_handles.get(entry.key)
        if handle is None:
            continue
        handles.append(handle)
        labels.append(entry.label)
    return handles, labels
