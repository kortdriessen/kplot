"""Tests for kplot.time.line()."""

from __future__ import annotations

import numpy as np
import polars as pl
import pytest
import xarray as xr

import kplot


class TestSingleSeries:
    def test_polars_basic(self) -> None:
        df = pl.DataFrame({"t": [0.0, 1.0, 2.0], "v": [1.0, 2.0, 3.0]})
        fig, ax = kplot.time.line(df, "t", "v")
        assert len(ax.lines) == 1

    def test_polars_requires_xname_and_yname(self) -> None:
        df = pl.DataFrame({"t": [0, 1], "v": [1, 2]})
        with pytest.raises(ValueError, match="xname is required"):
            kplot.time.line(df)
        with pytest.raises(ValueError, match="yname is required"):
            kplot.time.line(df, "t")

    def test_xarray_1d_infers_x(self) -> None:
        da = xr.DataArray(
            [30.0, 10.0, 20.0],
            dims=["time"],
            coords={"time": [2.0, 0.0, 1.0]},
            name="trace",
        )
        fig, ax = kplot.time.line(da)
        line_data = ax.lines[0]
        np.testing.assert_array_equal(line_data.get_xdata(), [0.0, 1.0, 2.0])
        np.testing.assert_array_equal(line_data.get_ydata(), [10.0, 20.0, 30.0])

    def test_xarray_2d_requires_explicit_xname(self) -> None:
        da = xr.DataArray(
            [[1.0, 2.0], [3.0, 4.0]],
            dims=["cell", "time"],
            coords={"cell": ["A", "B"], "time": [0.0, 1.0]},
        )
        with pytest.raises(ValueError, match="Pass xname explicitly"):
            kplot.time.line(da)

    def test_xarray_rejects_ambiguous_higher_dimensional_data(self) -> None:
        da = xr.DataArray(
            np.arange(8).reshape(2, 2, 2),
            dims=["cell", "trial", "time"],
            coords={"cell": ["A", "B"], "trial": [0, 1], "time": [0.0, 1.0]},
        )
        with pytest.raises(ValueError, match="Only 1D and 2D DataArrays"):
            kplot.time.line(da, xname="time")


class TestMultiSeriesSemantics:
    def test_polars_wide_form_remains_supported(self) -> None:
        df = pl.DataFrame({"t": [0, 1, 2], "a": [1, 2, 3], "b": [3, 2, 1]})
        fig, ax = kplot.time.line(df, "t", ["a", "b"])
        assert len(ax.lines) == 2
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["a", "b"]

    def test_polars_wide_form_order_reorders_lines(self) -> None:
        df = pl.DataFrame({"t": [0, 1], "a": [1, 2], "b": [3, 4]})
        fig, ax = kplot.time.line(df, "t", ["a", "b"], order=["b", "a"])
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["b", "a"]
        assert ax.lines[0].get_label() == "b"
        assert ax.lines[1].get_label() == "a"

    def test_xarray_2d_auto_splits_when_yname_is_omitted(self) -> None:
        da = xr.DataArray(
            [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
            dims=["cell", "time"],
            coords={"cell": [0, 1], "time": [0.0, 1.0, 2.0]},
        )
        fig, ax = kplot.time.line(da, xname="time")
        assert len(ax.lines) == 2
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["0", "1"]

    def test_xarray_2d_accepts_non_string_series_selectors(self) -> None:
        da = xr.DataArray(
            [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
            dims=["cell", "time"],
            coords={"cell": [10, 20], "time": [0.0, 1.0, 2.0]},
        )
        fig, ax = kplot.time.line(da, xname="time", yname=[20, 10], order=[20, 10])
        assert len(ax.lines) == 2
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["20", "10"]

    def test_group_and_hue_create_multiple_lines_with_hue_legend(self) -> None:
        df = pl.DataFrame(
            {
                "t": [0, 1, 0, 1, 0, 1, 0, 1],
                "value": [1, 2, 3, 4, 5, 6, 7, 8],
                "unit": ["u1", "u1", "u2", "u2", "u3", "u3", "u4", "u4"],
                "cond": ["A", "A", "A", "A", "B", "B", "B", "B"],
            }
        )
        fig, ax = kplot.time.line(
            df,
            "t",
            "value",
            group="unit",
            hue="cond",
            order=["B", "A"],
        )
        assert len(ax.lines) == 4
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["B", "A"]

    def test_group_requires_unique_hue_per_group(self) -> None:
        df = pl.DataFrame(
            {
                "t": [0, 1, 0, 1],
                "value": [1, 2, 3, 4],
                "unit": ["u1", "u1", "u1", "u1"],
                "cond": ["A", "A", "B", "B"],
            }
        )
        with pytest.raises(ValueError, match="exactly one"):
            kplot.time.line(df, "t", "value", group="unit", hue="cond")


class TestOrderingAndColorResolution:
    def test_hue_order_controls_palette_assignment(self) -> None:
        df = pl.DataFrame(
            {
                "t": [0, 1, 0, 1],
                "value": [1, 2, 3, 4],
                "unit": ["u1", "u1", "u2", "u2"],
                "cond": ["A", "A", "B", "B"],
            }
        )
        fig, ax = kplot.time.line(
            df,
            "t",
            "value",
            group="unit",
            hue="cond",
            order=["B", "A"],
            palette=["red", "blue"],
        )
        assert ax.lines[0].get_color() == "blue"
        assert ax.lines[1].get_color() == "red"
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["B", "A"]

    def test_explicit_colors_override_palette(self) -> None:
        df = pl.DataFrame({"t": [0, 1], "a": [1, 2], "b": [3, 4]})
        fig, ax = kplot.time.line(
            df,
            "t",
            ["a", "b"],
            palette=["red", "blue"],
            color=["black", "gray"],
        )
        assert [line.get_color() for line in ax.lines] == ["black", "gray"]


class TestReuseAndConvenienceOptions:
    def test_reused_axes_legend_ignores_preexisting_artists(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.plot([0, 1], [10, 20], label="pre")
        kplot.time.line(pl.DataFrame({"t": [0, 1], "v": [1, 2]}), "t", "v", ax=ax)
        assert ax.get_legend() is None

    def test_passed_in_axes_are_restyled(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        kplot.time.line(
            pl.DataFrame({"t": [0, 1], "v": [1, 2]}),
            "t",
            "v",
            ax=ax,
            style="publication",
            title="Title",
        )
        assert ax.spines["bottom"].get_linewidth() == pytest.approx(1.875)
        assert not ax.spines["top"].get_visible()
        assert ax.get_title("left") == "Title"

    @pytest.mark.parametrize("style", ["publication", "exploratory"])
    def test_minimal_frame_hides_axes_chrome(self, style: str) -> None:
        df = pl.DataFrame({"t": [0, 1, 2], "v": [1, 2, 3]})
        fig, ax = kplot.time.line(
            df,
            "t",
            "v",
            style=style,
            frame="minimal",
            title="T",
            xlabel="X",
            ylabel="Y",
        )
        assert len(ax.lines) == 1
        assert not any(spine.get_visible() for spine in ax.spines.values())
        assert not any(label.get_visible() for label in ax.get_xticklabels())
        assert not any(label.get_visible() for label in ax.get_yticklabels())
        assert not ax.xaxis.offsetText.get_visible()
        assert not ax.yaxis.offsetText.get_visible()
        assert ax.get_title("left") == "T" or ax.get_title() == "T"
        assert ax.get_xlabel() == "X"
        assert ax.get_ylabel() == "Y"

    def test_minimal_frame_applies_on_reused_axes(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        kplot.time.line(
            pl.DataFrame({"t": [0, 1], "v": [1, 2]}),
            "t",
            "v",
            ax=ax,
            style="exploratory",
            frame="minimal",
        )
        assert not any(spine.get_visible() for spine in ax.spines.values())
        assert all(
            not gridline.get_visible()
            for gridline in [*ax.get_xgridlines(), *ax.get_ygridlines()]
        )

    def test_one_call_scalebar_keeps_legend_data_only(self) -> None:
        df = pl.DataFrame({"t": [0, 1], "a": [1, 2], "b": [3, 4]})
        fig, ax = kplot.time.line(
            df,
            "t",
            ["a", "b"],
            frame="minimal",
            scalebar={
                "x_size": 0.5,
                "y_size": 0.5,
                "x_label": "0.5 s",
                "y_label": "0.5 mV",
            },
        )
        assert [text.get_text() for text in ax.get_legend().get_texts()] == ["a", "b"]
        assert [line.get_label() for line in ax.lines[-2:]] == [
            "_nolegend_",
            "_nolegend_",
        ]

    def test_xlim_ylim_and_grid_are_applied(self) -> None:
        df = pl.DataFrame({"t": [0, 1, 2], "v": [1, 2, 3]})
        fig, ax = kplot.time.line(
            df,
            "t",
            "v",
            xlim=(0, 10),
            ylim=(-5, 5),
            grid=True,
            title="T",
            xlabel="X",
            ylabel="Y",
        )
        assert ax.get_xlim() == (0, 10)
        assert ax.get_ylim() == (-5, 5)
        assert ax.xaxis.get_gridlines()[0].get_visible()
        assert ax.get_title("left") == "T" or ax.get_title() == "T"
        assert ax.get_xlabel() == "X"
        assert ax.get_ylabel() == "Y"


class TestScaleBar:
    def test_lower_right_scalebar_geometry_and_horizontal_y_label(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 20)
        kplot.time.scalebar(ax, x_size=2, y_size=5, x_label="2 s", y_label="5 mV")

        horizontal = ax.lines[0]
        vertical = ax.lines[1]
        np.testing.assert_allclose(horizontal.get_xdata(), [7.5, 9.5])
        np.testing.assert_allclose(horizontal.get_ydata(), [1.0, 1.0])
        np.testing.assert_allclose(vertical.get_xdata(), [9.5, 9.5])
        np.testing.assert_allclose(vertical.get_ydata(), [1.0, 6.0])
        assert ax.texts[1].get_rotation() == 0.0
        assert ax.texts[1].get_ha() == "left"

    def test_x_only_scalebar_draws_horizontal_segment(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 20)
        kplot.time.scalebar(ax, x_size=2, x_label="2 s")

        horizontal = ax.lines[0]
        np.testing.assert_allclose(horizontal.get_xdata(), [7.5, 9.5])
        np.testing.assert_allclose(horizontal.get_ydata(), [1.0, 1.0])
        assert len(ax.lines) == 1
        assert ax.texts[0].get_text() == "2 s"

    def test_y_only_scalebar_draws_vertical_segment(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 20)
        kplot.time.scalebar(ax, y_size=5, y_label="5 mV")

        vertical = ax.lines[0]
        np.testing.assert_allclose(vertical.get_xdata(), [9.5, 9.5])
        np.testing.assert_allclose(vertical.get_ydata(), [1.0, 6.0])
        assert len(ax.lines) == 1
        assert ax.texts[0].get_rotation() == 0.0

    def test_scalebar_suppresses_labels_independently(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        kplot.time.scalebar(ax, x_size=2, y_size=2)
        assert len(ax.texts) == 0

    def test_scalebar_allows_y_rotation_override(self) -> None:
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots()
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 10)
        kplot.time.scalebar(ax, x_size=2, y_size=2, y_label="2 mV", y_rotation=90)
        assert ax.texts[0].get_rotation() == 90.0
