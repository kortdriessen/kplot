"""Tests for kplot.time.raster()."""

from __future__ import annotations

import matplotlib.colors as mcolors
import polars as pl
import pytest
import xarray as xr

import kplot
from kplot._data import normalize_raster_data


class TestRasterNormalization:
    def test_basic_polars_event_table_creates_expected_lanes_and_marks(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2, 0.3], "chan": [2, 2, 3]})
        normalized = normalize_raster_data(df, xname="t", yname="chan")
        assert normalized.n_rows == 2
        assert normalized.row_keys == (2, 3)
        assert normalized.layers[0].x.tolist() == [0.1, 0.2, 0.3]
        assert normalized.layers[0].row_positions.tolist() == [0.0, 0.0, 1.0]

    def test_numeric_rows_sort_ascending_by_default(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2, 0.3], "chan": [3, 1, 2]})
        normalized = normalize_raster_data(df, xname="t", yname="chan")
        assert normalized.row_keys == (1, 2, 3)

    def test_string_rows_preserve_observed_order_by_default(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2, 0.3], "chan": ["b", "a", "c"]})
        normalized = normalize_raster_data(df, xname="t", yname="chan")
        assert normalized.row_keys == ("b", "a", "c")

    def test_order_allows_extra_blank_rows(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2], "chan": [2, 4]})
        normalized = normalize_raster_data(
            df,
            xname="t",
            yname="chan",
            order=[4, 3, 2, 1],
        )
        assert normalized.row_keys == (4, 3, 2, 1)
        assert normalized.n_rows == 4


class TestRasterRendering:
    def test_raster_rejects_non_polars_data(self) -> None:
        data = xr.DataArray([1, 2], dims=["t"], coords={"t": [0, 1]})
        with pytest.raises(TypeError, match="polars DataFrames"):
            kplot.time.raster(data, "t", "row")  # type: ignore[arg-type]

    def test_hue_order_controls_legend_and_palette_assignment(self) -> None:
        df = pl.DataFrame(
            {
                "t": [0.1, 0.2, 0.3, 0.4],
                "chan": [1, 2, 1, 2],
                "cond": ["A", "A", "B", "B"],
            }
        )
        fig, ax = kplot.time.raster(
            df,
            "t",
            "chan",
            hue="cond",
            hue_order=["B", "A"],
            palette=["red", "blue"],
        )
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["B", "A"]
        assert mcolors.to_hex(ax.collections[0].get_facecolors()[0]) == "#ff0000"
        assert mcolors.to_hex(ax.collections[1].get_facecolors()[0]) == "#0000ff"

    def test_minimal_frame_with_x_only_scalebar_preserves_marks(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2, 0.3], "chan": [1, 2, 3]})
        fig, ax = kplot.time.raster(
            df,
            "t",
            "chan",
            frame="minimal",
            scalebar={"x_size": 0.1, "x_label": "100 ms"},
        )
        assert len(ax.collections) == 1
        assert len(ax.lines) == 1
        assert len(ax.texts) == 1
        assert not any(spine.get_visible() for spine in ax.spines.values())

    def test_reused_axes_legend_ignores_preexisting_artists(self) -> None:
        import matplotlib.pyplot as plt

        df = pl.DataFrame(
            {
                "t": [0.1, 0.2, 0.3, 0.4],
                "chan": [1, 2, 1, 2],
                "cond": ["A", "A", "B", "B"],
            }
        )
        fig, ax = plt.subplots()
        ax.plot([0, 1], [0, 1], label="pre")
        kplot.time.raster(df, "t", "chan", hue="cond", ax=ax)
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["A", "B"]

    def test_full_frame_yticklabels_match_resolved_order(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2], "chan": [2, 4]})
        fig, ax = kplot.time.raster(
            df,
            "t",
            "chan",
            order=[4, 3, 2, 1],
        )
        assert [text.get_text() for text in ax.get_yticklabels()] == [
            "4",
            "3",
            "2",
            "1",
        ]
        assert ax.get_ylim() == (-0.5, 3.5)

    def test_figsize_overrides_auto_height(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2], "chan": [1, 2]})
        fig, ax = kplot.time.raster(
            df,
            "t",
            "chan",
            figsize=(5.0, 5.0),
            inches_per_row=0.1,
            vertical_margin_inches=0.2,
        )
        assert fig.get_figheight() == pytest.approx(5.0)

    def test_auto_height_uses_resolved_row_count_including_blank_rows(self) -> None:
        df = pl.DataFrame({"t": [0.1, 0.2], "chan": [1, 3]})
        fig, ax = kplot.time.raster(
            df,
            "t",
            "chan",
            order=[1, 2, 3, 4],
            width=6.0,
            inches_per_row=0.1,
            vertical_margin_inches=0.2,
        )
        assert fig.get_figwidth() == pytest.approx(6.0)
        assert fig.get_figheight() == pytest.approx(0.8)
