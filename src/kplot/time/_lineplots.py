"""Line plot functions for time-series data."""

from __future__ import annotations

import os
from collections.abc import Hashable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

import matplotlib.pyplot as plt
from matplotlib.artist import Artist

from kplot._data import NormalizedSeriesCollection, normalize_line_data
from kplot._lifecycle import (
    FrameMode,
    apply_axes_options,
    apply_legend,
    plot_session,
)
from kplot.colors import PaletteLike, resolve_palette
from kplot.time._scalebar import ScaleBarSpec, apply_scalebar, normalize_scalebar_spec

if TYPE_CHECKING:
    import polars as pl
    import xarray as xr
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure


def line(
    data: pl.DataFrame | xr.DataArray,
    xname: str | None = None,
    yname: str | Sequence[Hashable] | None = None,
    *,
    hue: str | None = None,
    group: str | None = None,
    order: Sequence[Hashable] | None = None,
    palette: PaletteLike | None = None,
    style: str | os.PathLike[str] | None = None,
    destination: str | None = None,
    target_ppi: float | None = None,
    scale: float | None = None,
    figsize: tuple[float, float] | str | None = None,
    dpi: int | None = None,
    ax: Axes | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    xticks: bool = True,
    yticks: bool = True,
    legend: bool | None = None,
    xlim: tuple[float, float] | None = None,
    ylim: tuple[float, float] | None = None,
    grid: bool | None = None,
    frame: FrameMode = "full",
    scalebar: ScaleBarSpec | Mapping[str, object] | None = None,
    color: str | Sequence[str] | None = None,
    linewidth: float | None = None,
    alpha: float | None = None,
    linestyle: str | None = None,
) -> tuple[Figure, Axes]:
    """Plot one or more lines from a polars DataFrame or xarray DataArray.

    The canonical semantic model is x/y plus optional `hue` and `group`.
    Wide-form input via `yname=[...]` remains supported as a convenience
    adapter into that same internal series model.
    """
    resolved_scalebar = None
    if scalebar is not None:
        resolved_scalebar = normalize_scalebar_spec(scalebar)

    normalized = normalize_line_data(
        data,
        xname=xname,
        yname=yname,
        hue=hue,
        group=group,
        order=order,
    )
    explicit_colors = _resolve_explicit_colors(color, len(normalized.series))

    with plot_session(
        style=style,
        destination=destination,
        target_ppi=target_ppi,
        scale=scale,
        figsize=figsize,
        dpi=dpi,
        ax=ax,
    ) as session:
        fallback_cycle = tuple(
            plt.rcParams["axes.prop_cycle"].by_key().get("color", [])
        )
        palette_map = None
        if explicit_colors is None:
            palette_map = resolve_palette(
                palette,
                normalized.ordered_color_keys(),
                fallback=fallback_cycle,
            )

        created_handles: dict[Hashable, Artist] = {}
        current_artists: list[Artist] = []

        for index, series in enumerate(normalized.series):
            plot_kwargs: dict[str, Any] = {}
            if linewidth is not None:
                plot_kwargs["linewidth"] = linewidth
            if alpha is not None:
                plot_kwargs["alpha"] = alpha
            if linestyle is not None:
                plot_kwargs["linestyle"] = linestyle
            if explicit_colors is not None:
                plot_kwargs["color"] = explicit_colors[index]
            elif palette_map is not None and series.color_key is not None:
                plot_kwargs["color"] = palette_map[series.color_key]

            line_artist = session.ax.plot(
                series.x,
                series.y,
                label=series.label,
                **plot_kwargs,
            )[0]
            current_artists.append(line_artist)
            if (
                series.legend_key is not None
                and series.legend_key not in created_handles
            ):
                created_handles[series.legend_key] = line_artist

        apply_axes_options(
            session.ax,
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
            xticks=xticks,
            yticks=yticks,
            xlim=xlim,
            ylim=ylim,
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
        return session.fig, session.ax


def _resolve_explicit_colors(
    color: str | Sequence[str] | None,
    n_series: int,
) -> list[str] | None:
    if color is None:
        return None
    if isinstance(color, str):
        return [color] * n_series

    color_list = [str(value) for value in color]
    if len(color_list) != n_series:
        raise ValueError(f"Expected {n_series} explicit colors, got {len(color_list)}.")
    return color_list


def _legend_payload(
    normalized: NormalizedSeriesCollection,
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
