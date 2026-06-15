"""Tests for kplot style and destination system."""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import pytest

from kplot.destinations import available_destinations
from kplot.styles import (
    _SCALE_KEYS,
    _apply_scale,
    apply_style_to_axes,
    available_styles,
    resolve_figsize,
    style_context,
)


class TestStyleContext:
    def test_default_exploratory_style_does_not_leak(self) -> None:
        original_linewidth = mpl.rcParams["lines.linewidth"]
        original_font = mpl.rcParams["font.size"]

        with style_context("exploratory"):
            assert mpl.rcParams["font.size"] == 10
            assert mpl.rcParams["lines.linewidth"] == 1.6

        assert mpl.rcParams["lines.linewidth"] == original_linewidth
        assert mpl.rcParams["font.size"] == original_font

    def test_publication_defaults_to_figma_destination(self) -> None:
        with style_context("publication") as profile:
            assert profile.destination_id == "figma"
            assert profile.target_ppi == pytest.approx(300.0)
            assert mpl.rcParams["font.size"] == pytest.approx(18.75)
            assert mpl.rcParams["figure.dpi"] == pytest.approx(48.0)

    def test_publication_can_use_unscaled_default_destination(self) -> None:
        with style_context("publication", destination="default") as profile:
            assert profile.destination_id == "default"
            assert mpl.rcParams["font.size"] == pytest.approx(6.0)
            assert mpl.rcParams["lines.linewidth"] == pytest.approx(1.0)
            assert mpl.rcParams["figure.dpi"] == pytest.approx(150.0)

    def test_available_surfaces_report_builtins(self) -> None:
        assert available_styles() == ("exploratory", "publication")
        assert available_destinations() == ("default", "figma")

    def test_invalid_style_raises_friendly_error(self) -> None:
        with pytest.raises(ValueError, match="Unknown style"):
            with style_context("not_a_real_style"):
                pass

    def test_custom_style_path_is_supported(self, tmp_path: Path) -> None:
        style_file = tmp_path / "custom.mplstyle"
        style_file.write_text("lines.linewidth: 42\n", encoding="utf-8")
        with style_context(style_file):
            assert mpl.rcParams["lines.linewidth"] == 42

    def test_default_style_is_exploratory(self) -> None:
        with style_context():
            assert mpl.rcParams["figure.figsize"] == [8.0, 5.0]


class TestResolveFigsize:
    def test_preset_returns_tuple(self) -> None:
        assert resolve_figsize("single_col") == (3.5, 2.5)
        assert resolve_figsize("double_col") == (7.2, 4.5)

    def test_destination_scaling_applies_for_figma(self) -> None:
        assert resolve_figsize(
            (4.0, 1.0),
            destination="figma",
            target_ppi=300,
        ) == pytest.approx((12.5, 3.125))

    def test_tuple_passthrough(self) -> None:
        assert resolve_figsize((10, 5)) == (10, 5)

    def test_none_returns_none(self) -> None:
        assert resolve_figsize(None) is None

    def test_unknown_preset_raises(self) -> None:
        with pytest.raises(KeyError, match="Unknown figure size preset"):
            resolve_figsize("nonexistent")


class TestApplyScale:
    def test_scale_modifies_expected_keys(self) -> None:
        with style_context("publication", destination="default"):
            original_values = {key: mpl.rcParams[key] for key in _SCALE_KEYS}
            _apply_scale(2.0)
            for key in _SCALE_KEYS:
                updated = mpl.rcParams[key]
                if isinstance(original_values[key], (int, float)):
                    assert updated == pytest.approx(float(original_values[key]) * 2.0)

    def test_scale_handles_named_font_sizes(self) -> None:
        fig, ax = plt.subplots()
        with style_context():
            apply_style_to_axes(ax)
            _apply_scale(2.0)
            apply_style_to_axes(ax)
            assert ax.xaxis.label.get_fontsize() > 0


class TestApplyStyleToAxes:
    def test_restyle_spine_width(self) -> None:
        fig, ax = plt.subplots()
        with style_context("publication", destination="default"):
            apply_style_to_axes(ax)
            assert ax.spines["bottom"].get_linewidth() == pytest.approx(0.6)

    def test_restyle_hides_top_right_spines(self) -> None:
        fig, ax = plt.subplots()
        with style_context("publication", destination="default"):
            apply_style_to_axes(ax)
            assert not ax.spines["top"].get_visible()
            assert not ax.spines["right"].get_visible()

    def test_restyle_grid_and_tick_sizes(self) -> None:
        fig, ax = plt.subplots()
        with style_context("exploratory"):
            apply_style_to_axes(ax)
            assert len(ax.xaxis.get_gridlines()) > 0
            assert ax.xaxis.label.get_fontsize() == pytest.approx(11.0)

    def test_restyle_applies_publication_font_family(self) -> None:
        fig, ax = plt.subplots()
        with style_context("publication"):
            apply_style_to_axes(ax)
            ax.set_title("Title")
            fig.canvas.draw()
            assert ax.title.get_fontproperties().get_name() == "Arial"
