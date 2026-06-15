"""Tests for kplot metadata, save semantics, and publication persistence."""

from __future__ import annotations

import re

import matplotlib.pyplot as plt
import polars as pl
import pytest
import xarray as xr

import kplot
from kplot._metadata import get_figure_metadata


def test_line_registers_full_figure_metadata() -> None:
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(
        da,
        style="publication",
        frame="minimal",
        scalebar={"x_size": 0.5, "y_size": 0.5},
    )
    metadata = get_figure_metadata(fig)
    assert metadata is not None
    assert metadata.style_id == "publication"
    assert metadata.destination_id == "figma"
    assert metadata.target_ppi == pytest.approx(300.0)
    assert metadata.crop == "canvas"
    assert metadata.save_format == "svg"
    assert metadata.render_figsize == pytest.approx((10.9375, 7.8125))


def test_raster_registers_full_figure_metadata() -> None:
    fig, ax = kplot.time.raster(
        pl.DataFrame({"t": [0.1, 0.2], "row": [1, 2]}),
        "t",
        "row",
        style="publication",
    )
    metadata = get_figure_metadata(fig)
    assert metadata is not None
    assert metadata.style_id == "publication"
    assert metadata.destination_id == "figma"
    assert metadata.save_format == "svg"


def test_publication_draw_persists_after_rcdefaults() -> None:
    plt.rcdefaults()
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(da, style="publication", title="Title", xlabel="Time")
    plt.rcdefaults()
    fig.canvas.draw()
    assert ax.title.get_fontproperties().get_name() == "Arial"
    assert ax.xaxis.label.get_fontproperties().get_name() == "Arial"


def test_save_uses_registered_metadata_and_preserves_text(tmp_path) -> None:
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(
        da,
        style="publication",
        figsize=(4.0, 1.0),
        title="Title",
        xlabel="Time",
        ylabel="Value",
    )
    path = kplot.save(fig, tmp_path / "test_figure")
    text = path.read_text(encoding="utf-8")
    assert path.suffix == ".svg"
    assert path.exists()
    assert "<text" in text
    assert "Arial" in text
    match = re.search(r'width="([^"]+)" height="([^"]+)"', text)
    assert match is not None
    assert match.group(1) == "900pt"
    assert match.group(2) == "225pt"


def test_save_canvas_is_default_but_tight_crop_is_opt_in(tmp_path) -> None:
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(
        da,
        style="publication",
        figsize=(4.0, 1.0),
        title="Title",
    )
    exact_path = kplot.save(fig, tmp_path / "exact")
    tight_path = kplot.save(fig, tmp_path / "tight", crop="tight")
    exact_text = exact_path.read_text(encoding="utf-8")
    tight_text = tight_path.read_text(encoding="utf-8")
    exact_match = re.search(r'width="([^"]+)" height="([^"]+)"', exact_text)
    tight_match = re.search(r'width="([^"]+)" height="([^"]+)"', tight_text)
    assert exact_match is not None
    assert tight_match is not None
    assert exact_match.group(1) == "900pt"
    assert exact_match.group(2) == "225pt"
    assert tight_match.groups() != exact_match.groups()


def test_custom_style_with_figma_destination_scales_canvas(tmp_path) -> None:
    style_file = tmp_path / "custom.mplstyle"
    style_file.write_text(
        "figure.figsize: 2, 1\nlines.linewidth: 2\n",
        encoding="utf-8",
    )
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(
        da,
        style=style_file,
        destination="figma",
        figsize=(2.0, 1.0),
    )
    assert fig.get_size_inches().tolist() == pytest.approx([6.25, 3.125])


def test_scalebar_returns_axes() -> None:
    da = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
    fig, ax = kplot.time.line(da)
    assert kplot.time.scalebar(ax, x_size=1, y_size=1) is ax


def test_scalebar_does_not_strip_axes_chrome() -> None:
    fig, ax = plt.subplots()
    assert ax.spines["bottom"].get_visible()
    kplot.time.scalebar(ax, x_size=1, y_size=1)
    assert ax.spines["bottom"].get_visible()
