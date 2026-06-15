"""Scale bar helpers for time-series plots."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

ScaleBarLocation = Literal[
    "lower right",
    "lower left",
    "upper right",
    "upper left",
]

_VALID_LOCATIONS = {
    "lower right",
    "lower left",
    "upper right",
    "upper left",
}


@dataclass(frozen=True, slots=True)
class ScaleBarSpec:
    """Typed configuration for a scale bar annotation."""

    x_size: float | None = None
    y_size: float | None = None
    x_label: str | None = None
    y_label: str | None = None
    loc: ScaleBarLocation = "lower right"
    font_size: float | None = None
    linewidth: float | None = None
    color: str | None = None
    pad: float = 0.05
    text_pad: float = 3.0
    y_rotation: float = 0.0
    zorder: float | None = None

    def __post_init__(self) -> None:
        if self.x_size is None and self.y_size is None:
            raise ValueError(
                "At least one of ScaleBarSpec.x_size or ScaleBarSpec.y_size "
                "must be provided."
            )
        if self.x_size is not None and self.x_size <= 0:
            raise ValueError("ScaleBarSpec.x_size must be positive.")
        if self.y_size is not None and self.y_size <= 0:
            raise ValueError("ScaleBarSpec.y_size must be positive.")
        if self.x_size is None and self.x_label is not None:
            raise ValueError("x_label requires x_size to be provided.")
        if self.y_size is None and self.y_label is not None:
            raise ValueError("y_label requires y_size to be provided.")
        if self.loc not in _VALID_LOCATIONS:
            raise ValueError(
                f"Unknown scale bar location {self.loc!r}. "
                f"Use one of {tuple(sorted(_VALID_LOCATIONS))}."
            )


def normalize_scalebar_spec(
    scalebar: ScaleBarSpec | Mapping[str, object],
) -> ScaleBarSpec:
    """Coerce a public scale bar configuration into a typed spec."""
    if isinstance(scalebar, ScaleBarSpec):
        return scalebar
    return ScaleBarSpec(**dict(scalebar))


def scalebar(
    ax: Axes,
    x_size: float | None = None,
    y_size: float | None = None,
    *,
    x_label: str | None = None,
    y_label: str | None = None,
    loc: ScaleBarLocation = "lower right",
    font_size: float | None = None,
    linewidth: float | None = None,
    color: str | None = None,
    pad: float = 0.05,
    text_pad: float = 3.0,
    y_rotation: float = 0.0,
    zorder: float | None = None,
) -> Axes:
    """Add a horizontal, vertical, or L-shaped scale bar and return the axes."""
    spec = ScaleBarSpec(
        x_size=x_size,
        y_size=y_size,
        x_label=x_label,
        y_label=y_label,
        loc=loc,
        font_size=font_size,
        linewidth=linewidth,
        color=color,
        pad=pad,
        text_pad=text_pad,
        y_rotation=y_rotation,
        zorder=zorder,
    )
    return apply_scalebar(ax, spec)


def apply_scalebar(ax: Axes, spec: ScaleBarSpec) -> Axes:
    """Draw a scale bar from a typed spec without mutating axes chrome."""
    rc = plt.rcParams
    font_size = spec.font_size
    if font_size is None:
        font_size = float(rc["font.size"])

    linewidth = spec.linewidth
    if linewidth is None:
        linewidth = float(rc["axes.linewidth"]) * 2.5

    color = spec.color
    if color is None:
        color = str(rc["axes.labelcolor"])

    zorder = spec.zorder
    if zorder is None:
        zorder = _default_scalebar_zorder(ax)

    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    x_span = abs(xlim[1] - xlim[0])
    y_span = abs(ylim[1] - ylim[0])

    right_edge = xlim[1]
    left_edge = xlim[0]
    lower_edge = ylim[0]
    upper_edge = ylim[1]

    is_right = spec.loc.endswith("right")
    is_lower = spec.loc.startswith("lower")

    if is_right:
        corner_x = right_edge + _x_visual_delta(ax, spec.pad * x_span, toward="left")
    else:
        corner_x = left_edge + _x_visual_delta(ax, spec.pad * x_span, toward="right")

    if is_lower:
        corner_y = lower_edge + _y_visual_delta(ax, spec.pad * y_span, toward="up")
    else:
        corner_y = upper_edge + _y_visual_delta(ax, spec.pad * y_span, toward="down")
    horizontal_start: float | None = None
    horizontal_end: float | None = None
    if spec.x_size is not None:
        if is_right:
            horizontal_start = corner_x + _x_visual_delta(
                ax,
                spec.x_size,
                toward="left",
            )
            horizontal_end = corner_x
        else:
            horizontal_start = corner_x
            horizontal_end = corner_x + _x_visual_delta(
                ax,
                spec.x_size,
                toward="right",
            )
        ax.plot(
            [horizontal_start, horizontal_end],
            [corner_y, corner_y],
            color=color,
            linewidth=linewidth,
            solid_capstyle="butt",
            clip_on=False,
            zorder=zorder,
            label="_nolegend_",
        )

    vertical_start: float | None = None
    vertical_end: float | None = None
    if spec.y_size is not None:
        if is_lower:
            vertical_start = corner_y
            vertical_end = corner_y + _y_visual_delta(ax, spec.y_size, toward="up")
        else:
            vertical_start = corner_y
            vertical_end = corner_y + _y_visual_delta(ax, spec.y_size, toward="down")
        ax.plot(
            [corner_x, corner_x],
            [vertical_start, vertical_end],
            color=color,
            linewidth=linewidth,
            solid_capstyle="butt",
            clip_on=False,
            zorder=zorder,
            label="_nolegend_",
        )

    has_horizontal_label = (
        spec.x_label is not None
        and horizontal_start is not None
        and horizontal_end is not None
    )
    if has_horizontal_label:
        assert spec.x_label is not None
        assert horizontal_start is not None
        assert horizontal_end is not None
        x_mid = (horizontal_start + horizontal_end) / 2
        x_offset = -spec.text_pad if is_lower else spec.text_pad
        ax.annotate(
            spec.x_label,
            xy=(x_mid, corner_y),
            xytext=(0, x_offset),
            textcoords="offset points",
            ha="center",
            va="top" if is_lower else "bottom",
            fontsize=font_size,
            color=color,
            zorder=zorder,
            annotation_clip=False,
        )

    has_vertical_label = (
        spec.y_label is not None
        and vertical_start is not None
        and vertical_end is not None
    )
    if has_vertical_label:
        assert spec.y_label is not None
        assert vertical_start is not None
        assert vertical_end is not None
        y_mid = (vertical_start + vertical_end) / 2
        x_offset = spec.text_pad if is_right else -spec.text_pad
        ax.annotate(
            spec.y_label,
            xy=(corner_x, y_mid),
            xytext=(x_offset, 0),
            textcoords="offset points",
            ha="left" if is_right else "right",
            va="center",
            fontsize=font_size,
            color=color,
            rotation=spec.y_rotation,
            zorder=zorder,
            annotation_clip=False,
        )

    return ax


def _default_scalebar_zorder(ax: Axes) -> float:
    """Place the scalebar above plotted data but below legends by default."""
    base_zorder = 2.0
    zorders = [line.get_zorder() for line in ax.lines]
    zorders.extend(collection.get_zorder() for collection in ax.collections)
    if zorders:
        base_zorder = max(zorders)
    return base_zorder + 0.1


def _x_visual_delta(
    ax: Axes,
    distance: float,
    *,
    toward: Literal["left", "right"],
) -> float:
    """Translate a visual horizontal direction into a data-space delta."""
    if toward == "left":
        return distance if ax.xaxis_inverted() else -distance
    return -distance if ax.xaxis_inverted() else distance


def _y_visual_delta(
    ax: Axes,
    distance: float,
    *,
    toward: Literal["up", "down"],
) -> float:
    """Translate a visual vertical direction into a data-space delta."""
    if toward == "up":
        return -distance if ax.yaxis_inverted() else distance
    return distance if ax.yaxis_inverted() else -distance


__all__ = [
    "ScaleBarSpec",
    "apply_scalebar",
    "normalize_scalebar_spec",
    "scalebar",
]
