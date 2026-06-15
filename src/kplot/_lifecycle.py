"""Shared plotting lifecycle helpers for kplot."""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal, cast

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from kplot._metadata import FigureMetadata, register_figure_metadata
from kplot.styles import (
    CropMode,
    ResolvedRenderProfile,
    apply_style_to_axes,
    build_render_profile,
)


@dataclass(frozen=True, slots=True)
class PlotSession:
    """The active figure, axes, and resolved render profile for one plot call."""

    fig: Figure
    ax: Axes
    profile: ResolvedRenderProfile


FrameMode = Literal["full", "minimal"]


@contextmanager
def plot_session(
    *,
    style: str | os.PathLike[str] | None,
    destination: str | None,
    target_ppi: float | None,
    scale: float | None,
    figsize: tuple[float, float] | str | None,
    dpi: int | None,
    ax: Axes | None,
    crop: CropMode = "canvas",
) -> Iterator[PlotSession]:
    """Create or reuse plotting primitives inside a scoped render profile."""
    existing_render_figsize: tuple[float, float] | None = None
    if ax is not None:
        figure_obj = ax.get_figure()
        if not isinstance(figure_obj, Figure):
            raise TypeError("Expected ax.get_figure() to return a matplotlib Figure.")
        render_width, render_height = figure_obj.get_size_inches()
        existing_render_figsize = (
            float(render_width),
            float(render_height),
        )

    profile = build_render_profile(
        style,
        destination=destination,
        target_ppi=target_ppi,
        scale=scale,
        figsize=figsize,
        dpi=dpi,
        crop=crop,
        existing_render_figsize=existing_render_figsize,
    )

    with mpl.rc_context(rc=dict(profile.rc_params)):
        if ax is None:
            fig, working_ax = plt.subplots(
                figsize=profile.render_figsize,
                dpi=profile.figure_dpi,
            )
        else:
            fig = figure_obj
            working_ax = ax
            apply_style_to_axes(working_ax)

        register_figure_metadata(
            fig,
            FigureMetadata(
                style_id=profile.style_id,
                destination_id=profile.destination_id,
                target_ppi=profile.target_ppi,
                scale=profile.scale,
                intended_figsize=profile.intended_figsize,
                render_figsize=profile.render_figsize,
                crop=profile.crop,
                save_format=profile.save_format,
                save_dpi=profile.save_dpi,
            ),
        )
        yield PlotSession(fig=fig, ax=working_ax, profile=profile)
        fig.canvas.draw()


def resolve_frame(frame: str) -> FrameMode:
    """Validate and normalize a frame preset name."""
    if frame not in {"full", "minimal"}:
        raise ValueError(f"Unknown frame {frame!r}. Use 'full' or 'minimal'.")
    return cast(FrameMode, frame)


def apply_axes_options(
    ax: Axes,
    *,
    title: str | None,
    xlabel: str | None,
    ylabel: str | None,
    xticks: bool,
    yticks: bool,
    xlim: tuple[float, float] | None,
    ylim: tuple[float, float] | None,
    grid: bool | None,
    frame: FrameMode = "full",
) -> None:
    """Apply common axes formatting options for public plot functions."""
    if title is not None:
        ax.set_title(title)
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    if ylabel is not None:
        ax.set_ylabel(ylabel)
    if not xticks:
        ax.tick_params(axis="x", which="both", length=0, labelbottom=False)
    if not yticks:
        ax.tick_params(axis="y", which="both", length=0, labelleft=False)
    if xlim is not None:
        ax.set_xlim(xlim)
    if ylim is not None:
        ax.set_ylim(ylim)
    if grid is not None:
        ax.grid(grid)
    apply_frame_to_axes(ax, frame)


def apply_frame_to_axes(ax: Axes, frame: FrameMode) -> None:
    """Apply a structural axes frame preset."""
    resolved_frame = resolve_frame(frame)
    if resolved_frame == "full":
        return

    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.tick_params(
        axis="both",
        which="both",
        length=0,
        labelbottom=False,
        labelleft=False,
        bottom=False,
        top=False,
        left=False,
        right=False,
    )
    ax.xaxis.offsetText.set_visible(False)
    ax.yaxis.offsetText.set_visible(False)
    ax.grid(False)


def apply_legend(
    ax: Axes,
    *,
    legend: bool | None,
    handles: Sequence[Artist],
    labels: Sequence[str],
    title: str | None = None,
) -> None:
    """Create a legend using only the artists created in the current call."""
    if legend is None:
        show_legend = len(labels) > 1
    else:
        show_legend = legend

    if not show_legend or not handles or not labels:
        return

    ax.legend(handles, labels, title=title)
