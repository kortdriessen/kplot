"""Style resolution and render-profile management for kplot."""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import matplotlib as mpl
import matplotlib.font_manager as font_manager
from matplotlib.axes import Axes
from matplotlib.text import Text

from kplot.destinations import ResolvedDestination, resolve_destination

_STYLES_DIR = Path(__file__).parent
_BUILTIN_STYLES: dict[str, Path] = {
    "publication": _STYLES_DIR / "publication.mplstyle",
    "exploratory": _STYLES_DIR / "exploratory.mplstyle",
}
_DEFAULT_STYLE = "exploratory"
_PUBLICATION_FONT_FAMILY = "Arial"

FIGURE_PRESETS: dict[str, tuple[float, float]] = {
    "single_col": (3.5, 2.5),
    "one_and_half_col": (5.5, 3.5),
    "double_col": (7.2, 4.5),
    "full_page": (7.2, 9.0),
}

CropMode = Literal["canvas", "tight"]


@dataclass(frozen=True, slots=True)
class ResolvedStyle:
    """The resolved visual style used for a plotting call."""

    style_id: str
    path: Path
    is_builtin: bool


@dataclass(frozen=True, slots=True)
class ResolvedRenderProfile:
    """The resolved visual style plus downstream export destination settings."""

    style: ResolvedStyle
    destination: ResolvedDestination
    scale: float
    intended_figsize: tuple[float, float]
    render_figsize: tuple[float, float]
    figure_dpi: float
    crop: CropMode
    save_format: str
    save_dpi: float
    rc_params: Mapping[str, Any]
    required_font_family: str | None = None

    @property
    def style_id(self) -> str:
        return self.style.style_id

    @property
    def destination_id(self) -> str:
        return self.destination.destination_id

    @property
    def target_ppi(self) -> float | None:
        return self.destination.target_ppi

    @property
    def render_scale(self) -> float:
        return self.destination.render_scale


@contextmanager
def style_context(
    style: str | os.PathLike[str] | None = None,
    *,
    destination: str | None = None,
    target_ppi: float | None = None,
    scale: float | None = None,
    figsize: tuple[float, float] | str | None = None,
    dpi: int | float | None = None,
    crop: CropMode = "canvas",
) -> Iterator[ResolvedRenderProfile]:
    """Context manager that applies a full kplot render/export profile."""
    profile = build_render_profile(
        style,
        destination=destination,
        target_ppi=target_ppi,
        scale=scale,
        figsize=figsize,
        dpi=dpi,
        crop=crop,
    )

    with mpl.rc_context(rc=dict(profile.rc_params)):
        yield profile


def available_styles() -> tuple[str, ...]:
    """Return the built-in style names available in kplot."""
    return tuple(sorted(_BUILTIN_STYLES))


def resolve_style(style: str | os.PathLike[str] | None) -> ResolvedStyle:
    """Resolve a style argument into a built-in or custom style spec."""
    if style is None:
        style = _DEFAULT_STYLE

    if isinstance(style, str) and style in _BUILTIN_STYLES:
        return ResolvedStyle(
            style_id=style,
            path=_BUILTIN_STYLES[style],
            is_builtin=True,
        )

    candidate = Path(style).expanduser()
    if candidate.is_file():
        return ResolvedStyle(
            style_id=str(candidate),
            path=candidate,
            is_builtin=False,
        )

    raise ValueError(
        f"Unknown style {style!r}. Use one of {available_styles()} or pass a path "
        "to a .mplstyle file."
    )


def resolve_figsize(
    figsize: tuple[float, float] | str | None,
    *,
    destination: str | None = None,
    target_ppi: float | None = None,
) -> tuple[float, float] | None:
    """Resolve a final intended figsize, optionally scaling for a destination."""
    if figsize is None:
        return None

    resolved_size: tuple[float, float]
    if isinstance(figsize, str):
        if figsize not in FIGURE_PRESETS:
            raise KeyError(
                f"Unknown figure size preset: {figsize!r}. "
                f"Options: {list(FIGURE_PRESETS)}"
            )
        resolved_size = FIGURE_PRESETS[figsize]
    else:
        resolved_size = figsize

    if destination is None or destination == "default":
        return resolved_size
    if destination != "figma":
        raise ValueError(
            f"Unknown destination {destination!r}. Use 'default' or 'figma'."
        )

    resolved_target_ppi = 300.0 if target_ppi is None else float(target_ppi)
    if resolved_target_ppi <= 0:
        raise ValueError("target_ppi must be positive.")
    return _scale_figsize(resolved_size, resolved_target_ppi / 96.0)


def build_render_profile(
    style: str | os.PathLike[str] | None = None,
    *,
    destination: str | None = None,
    target_ppi: float | None = None,
    scale: float | None = None,
    figsize: tuple[float, float] | str | None = None,
    dpi: int | float | None = None,
    crop: CropMode = "canvas",
    existing_render_figsize: tuple[float, float] | None = None,
) -> ResolvedRenderProfile:
    """Resolve the full render/export profile for one figure."""
    if crop not in {"canvas", "tight"}:
        raise ValueError("crop must be either 'canvas' or 'tight'.")

    resolved_style = resolve_style(style)
    resolved_destination = resolve_destination(
        destination,
        style_id=resolved_style.style_id,
        target_ppi=target_ppi,
    )

    resolved_scale = 1.0 if scale is None else float(scale)
    if resolved_scale <= 0:
        raise ValueError("scale must be positive.")

    base_rc = _load_style_rcparams(resolved_style.path)
    required_font_family = _required_font_family(resolved_style)
    if required_font_family is not None:
        _validate_required_font_family(required_font_family)

    intended_figsize = _resolve_intended_figsize(
        figsize,
        base_rc=base_rc,
        existing_render_figsize=existing_render_figsize,
        render_scale=resolved_destination.render_scale,
    )
    render_figsize = _scale_figsize(intended_figsize, resolved_destination.render_scale)

    rc_params = _scale_rc_params(
        base_rc,
        scale=resolved_scale * resolved_destination.render_scale,
    )
    rc_params["figure.figsize"] = list(render_figsize)

    default_figure_dpi = mpl.rcParamsDefault["figure.dpi"]
    base_figure_dpi = _resolve_numeric_rc_value(
        dpi if dpi is not None else rc_params.get("figure.dpi", default_figure_dpi)
    )
    figure_dpi = base_figure_dpi / resolved_destination.render_scale
    rc_params["figure.dpi"] = figure_dpi

    if resolved_destination.destination_id == "figma":
        if resolved_destination.target_ppi is None:
            raise AssertionError("Figma destination must resolve a target_ppi value.")
        rc_params["savefig.format"] = "svg"
        rc_params["savefig.dpi"] = float(resolved_destination.target_ppi)
        rc_params["svg.fonttype"] = "none"
        rc_params["pdf.fonttype"] = 42
        rc_params["ps.fonttype"] = 42

    save_format = str(rc_params.get("savefig.format", "png"))
    save_dpi = _resolve_numeric_rc_value(
        rc_params.get("savefig.dpi", mpl.rcParamsDefault["savefig.dpi"])
    )

    return ResolvedRenderProfile(
        style=resolved_style,
        destination=resolved_destination,
        scale=resolved_scale,
        intended_figsize=intended_figsize,
        render_figsize=render_figsize,
        figure_dpi=figure_dpi,
        crop=crop,
        save_format=save_format,
        save_dpi=save_dpi,
        rc_params=rc_params,
        required_font_family=required_font_family,
    )


def apply_style_to_axes(ax: Axes) -> None:
    """Apply the active rcParams style to an existing axes."""
    rc = mpl.rcParams
    family = _font_family_from_rc(rc["font.family"])

    for side in ("top", "bottom", "left", "right"):
        spine = ax.spines[side]
        spine.set_visible(bool(rc[f"axes.spines.{side}"]))
        spine.set_linewidth(float(rc["axes.linewidth"]))
        spine.set_edgecolor(str(rc["axes.edgecolor"]))

    ax.figure.set_facecolor(str(rc["figure.facecolor"]))
    ax.figure.set_edgecolor(str(rc.get("figure.edgecolor", rc["figure.facecolor"])))
    ax.set_facecolor(str(rc["axes.facecolor"]))
    ax.xaxis.label.set_color(str(rc["axes.labelcolor"]))
    ax.yaxis.label.set_color(str(rc["axes.labelcolor"]))
    ax.xaxis.label.set_fontsize(_resolve_fontsize(rc["axes.labelsize"]))
    ax.yaxis.label.set_fontsize(_resolve_fontsize(rc["axes.labelsize"]))
    ax.xaxis.label.set_fontfamily(family)
    ax.yaxis.label.set_fontfamily(family)

    title_color = rc.get("axes.titlecolor", rc["axes.labelcolor"])
    if title_color == "auto":
        title_color = rc["axes.labelcolor"]
    title_color = str(title_color)
    title_objects: tuple[Any, ...] = (
        ax.title,
        getattr(ax, "_left_title", None),
        getattr(ax, "_right_title", None),
    )
    for title_object in title_objects:
        if title_object is None:
            continue
        title_object.set_fontsize(_resolve_fontsize(rc["axes.titlesize"]))
        title_object.set_fontweight(str(rc["axes.titleweight"]))
        title_object.set_color(title_color)
        title_object.set_fontfamily(family)

    ax.tick_params(
        axis="x",
        which="major",
        direction=str(rc["xtick.direction"]),
        length=float(rc["xtick.major.size"]),
        width=float(rc["xtick.major.width"]),
        colors=str(rc["xtick.color"]),
        bottom=bool(rc["xtick.bottom"]),
        top=bool(rc["xtick.top"]),
        labelsize=_resolve_fontsize(rc["xtick.labelsize"]),
        pad=float(rc["xtick.major.pad"]),
    )
    ax.tick_params(
        axis="y",
        which="major",
        direction=str(rc["ytick.direction"]),
        length=float(rc["ytick.major.size"]),
        width=float(rc["ytick.major.width"]),
        colors=str(rc["ytick.color"]),
        left=bool(rc["ytick.left"]),
        right=bool(rc["ytick.right"]),
        labelsize=_resolve_fontsize(rc["ytick.labelsize"]),
        pad=float(rc["ytick.major.pad"]),
    )
    ax.tick_params(
        axis="x",
        which="minor",
        direction=str(rc["xtick.direction"]),
        length=float(rc["xtick.minor.size"]),
        width=float(rc["xtick.minor.width"]),
        bottom=bool(rc["xtick.minor.visible"]),
        top=False,
    )
    ax.tick_params(
        axis="y",
        which="minor",
        direction=str(rc["ytick.direction"]),
        length=float(rc["ytick.minor.size"]),
        width=float(rc["ytick.minor.width"]),
        left=bool(rc["ytick.minor.visible"]),
        right=False,
    )
    _style_tick_text(ax.get_xticklabels(which="both"), family)
    _style_tick_text(ax.get_yticklabels(which="both"), family)
    _style_text(ax.xaxis.offsetText, family, rc["xtick.color"], rc["xtick.labelsize"])
    _style_text(ax.yaxis.offsetText, family, rc["ytick.color"], rc["ytick.labelsize"])

    if bool(rc["axes.grid"]):
        ax.grid(
            True,
            color=str(rc["grid.color"]),
            alpha=float(rc["grid.alpha"]),
            linestyle=str(rc["grid.linestyle"]),
            linewidth=float(rc["grid.linewidth"]),
        )
    else:
        ax.grid(False)

    legend = ax.get_legend()
    if legend is not None:
        legend.get_frame().set_visible(bool(rc["legend.frameon"]))
        legend.get_frame().set_alpha(float(rc.get("legend.framealpha", 0.8)))
        for text in legend.get_texts():
            _style_text(text, family, rc["text.color"], rc["legend.fontsize"])
        legend_title = legend.get_title()
        _style_text(
            legend_title,
            family,
            rc["text.color"],
            rc["legend.title_fontsize"],
        )


_SCALE_KEYS = [
    "axes.labelpad",
    "axes.linewidth",
    "axes.titlepad",
    "boxplot.boxprops.linewidth",
    "boxplot.capprops.linewidth",
    "boxplot.flierprops.linewidth",
    "boxplot.flierprops.markeredgewidth",
    "boxplot.flierprops.markersize",
    "boxplot.meanprops.linewidth",
    "boxplot.meanprops.markersize",
    "boxplot.medianprops.linewidth",
    "boxplot.whiskerprops.linewidth",
    "boxplot.whiskers",
    "errorbar.capsize",
    "figure.constrained_layout.h_pad",
    "figure.constrained_layout.hspace",
    "figure.constrained_layout.w_pad",
    "figure.constrained_layout.wspace",
    "font.size",
    "grid.linewidth",
    "hatch.linewidth",
    "legend.borderaxespad",
    "legend.fontsize",
    "legend.handlelength",
    "legend.title_fontsize",
    "lines.linewidth",
    "lines.markeredgewidth",
    "lines.markersize",
    "patch.linewidth",
    "xtick.labelsize",
    "xtick.major.pad",
    "xtick.major.size",
    "xtick.major.width",
    "xtick.minor.pad",
    "xtick.minor.size",
    "xtick.minor.width",
    "ytick.labelsize",
    "ytick.major.pad",
    "ytick.major.size",
    "ytick.major.width",
    "ytick.minor.pad",
    "ytick.minor.size",
    "ytick.minor.width",
    "axes.titlesize",
    "axes.labelsize",
    "figure.titlesize",
    "figure.labelsize",
]

_FONT_SIZE_KEYS = {
    "font.size",
    "axes.titlesize",
    "axes.labelsize",
    "xtick.labelsize",
    "ytick.labelsize",
    "legend.fontsize",
    "legend.title_fontsize",
    "figure.titlesize",
    "figure.labelsize",
}


def _load_style_rcparams(path: Path) -> dict[str, Any]:
    raw_rc = mpl.rc_params_from_file(path, use_default_template=False)
    return dict(raw_rc)


def _required_font_family(resolved_style: ResolvedStyle) -> str | None:
    if resolved_style.style_id == "publication":
        return _PUBLICATION_FONT_FAMILY
    return None


def _validate_required_font_family(family: str) -> None:
    available_names = {
        entry.name.casefold() for entry in font_manager.fontManager.ttflist
    }
    if family.casefold() not in available_names:
        raise RuntimeError(
            f"kplot publication mode requires the {family!r} font to be installed. "
            "Install Arial or choose a non-publication style/destination."
        )


def _resolve_intended_figsize(
    figsize: tuple[float, float] | str | None,
    *,
    base_rc: Mapping[str, Any],
    existing_render_figsize: tuple[float, float] | None,
    render_scale: float,
) -> tuple[float, float]:
    if figsize is not None:
        resolved = resolve_figsize(figsize)
        if resolved is None:
            raise AssertionError(
                "resolve_figsize() returned None for a non-None input."
            )
        return resolved

    if existing_render_figsize is not None:
        return (
            float(existing_render_figsize[0]) / render_scale,
            float(existing_render_figsize[1]) / render_scale,
        )

    figure_size = base_rc.get("figure.figsize", mpl.rcParamsDefault["figure.figsize"])
    return _as_figsize(figure_size)


def _scale_rc_params(rc_params: Mapping[str, Any], *, scale: float) -> dict[str, Any]:
    scaled = dict(rc_params)
    base_font_size = _resolve_fontsize(
        rc_params.get("font.size", mpl.rcParamsDefault["font.size"]),
        base_size=10.0,
    )
    for key in _SCALE_KEYS:
        if key not in scaled:
            continue
        value = scaled[key]
        if key in _FONT_SIZE_KEYS:
            scaled[key] = _resolve_fontsize(value, base_size=base_font_size) * scale
        elif isinstance(value, (int, float)):
            scaled[key] = float(value) * scale
    return scaled


def _apply_scale(scale: float) -> None:
    """Adjust the active rcParams in-place for aesthetic scaling."""
    scaled = _scale_rc_params(mpl.rcParams, scale=scale)
    for key in _SCALE_KEYS:
        if key in scaled:
            mpl.rcParams[key] = scaled[key]


def _scale_figsize(
    figsize: tuple[float, float],
    scale: float,
) -> tuple[float, float]:
    return (float(figsize[0]) * scale, float(figsize[1]) * scale)


def _as_figsize(value: object) -> tuple[float, float]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise TypeError(f"Unsupported figure size value: {value!r}")
    if len(value) != 2:
        raise ValueError(f"Expected a 2-element figure size, got {value!r}.")
    return (float(value[0]), float(value[1]))


def _resolve_numeric_rc_value(value: object) -> float:
    if value == "figure":
        return float(mpl.rcParamsDefault["figure.dpi"])
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        return float(value)
    raise TypeError(f"Unsupported numeric rcParam value: {value!r}")


def _style_tick_text(texts: Sequence[Text], family: list[str]) -> None:
    for text in texts:
        text.set_fontfamily(family)


def _style_text(
    text: Text,
    family: list[str],
    color: object,
    fontsize: object,
) -> None:
    text.set_fontfamily(family)
    text.set_color(str(color))
    text.set_fontsize(_resolve_fontsize(fontsize))


def _font_family_from_rc(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Sequence):
        return [str(entry) for entry in value]
    raise TypeError(f"Unsupported font family value: {value!r}")


def _resolve_fontsize(value: object, *, base_size: float | None = None) -> float:
    """Resolve numeric or named Matplotlib font sizes to points."""
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        raise TypeError(f"Unsupported font size value: {value!r}")

    try:
        return float(value)
    except ValueError:
        resolved_base_size = base_size
        if resolved_base_size is None:
            default_base = mpl.rcParams.get(
                "font.size",
                mpl.rcParamsDefault["font.size"],
            )
            if default_base == value:
                resolved_base_size = 10.0
            else:
                resolved_base_size = _resolve_fontsize(default_base, base_size=10.0)
        scaling = font_manager.font_scalings.get(value)
        if scaling is None:
            raise ValueError(
                f"Unsupported Matplotlib font size name: {value!r}."
            ) from None
        return float(resolved_base_size) * float(scaling)


def get_style_path(style: str) -> Path:
    """Return the filesystem path for a built-in style name."""
    if style in _BUILTIN_STYLES:
        return _BUILTIN_STYLES[style]
    raise KeyError(
        f"Unknown built-in style: {style!r}. Options: {list(_BUILTIN_STYLES)}"
    )


__all__ = [
    "CropMode",
    "FIGURE_PRESETS",
    "ResolvedRenderProfile",
    "ResolvedStyle",
    "_SCALE_KEYS",
    "_apply_scale",
    "apply_style_to_axes",
    "available_styles",
    "build_render_profile",
    "get_style_path",
    "resolve_figsize",
    "resolve_style",
    "style_context",
]
