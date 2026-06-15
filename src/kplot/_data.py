"""Typed data normalization for series-based plotting in kplot."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from numbers import Real
from typing import Any, cast

import numpy as np
import numpy.typing as npt
import polars as pl
import xarray as xr

type Array1D = npt.NDArray[Any]
type SeriesKey = Hashable


@dataclass(frozen=True, slots=True)
class LegendEntry:
    """A legend item produced by normalized plotting data."""

    key: SeriesKey
    label: str


@dataclass(frozen=True, slots=True)
class NormalizedSeries:
    """One plotted line after semantic normalization."""

    key: SeriesKey
    label: str
    color_key: SeriesKey | None
    legend_key: SeriesKey | None
    x: Array1D
    y: Array1D


@dataclass(frozen=True, slots=True)
class NormalizedSeriesCollection:
    """A normalized collection of series ready for plotting."""

    series: tuple[NormalizedSeries, ...]
    legend_entries: tuple[LegendEntry, ...]
    legend_title: str | None = None

    def ordered_color_keys(self) -> tuple[SeriesKey, ...]:
        """Return unique color keys in the intended legend/palette order."""
        if self.legend_entries:
            return tuple(entry.key for entry in self.legend_entries)

        seen: list[SeriesKey] = []
        for series in self.series:
            if series.color_key is None or series.color_key in seen:
                continue
            seen.append(series.color_key)
        return tuple(seen)


@dataclass(frozen=True, slots=True)
class NormalizedRasterLayer:
    """One plotted raster mark layer after semantic normalization."""

    key: SeriesKey
    label: str
    color_key: SeriesKey | None
    legend_key: SeriesKey | None
    x: Array1D
    row_positions: Array1D


@dataclass(frozen=True, slots=True)
class NormalizedRasterCollection:
    """A normalized collection of raster layers ready for plotting."""

    layers: tuple[NormalizedRasterLayer, ...]
    legend_entries: tuple[LegendEntry, ...]
    row_keys: tuple[SeriesKey, ...]
    row_labels: tuple[str, ...]
    legend_title: str | None = None

    @property
    def n_rows(self) -> int:
        """Return the number of raster lanes."""
        return len(self.row_keys)

    def ordered_color_keys(self) -> tuple[SeriesKey, ...]:
        """Return unique color keys in the intended legend/palette order."""
        if self.legend_entries:
            return tuple(entry.key for entry in self.legend_entries)

        seen: list[SeriesKey] = []
        for layer in self.layers:
            if layer.color_key is None or layer.color_key in seen:
                continue
            seen.append(layer.color_key)
        return tuple(seen)


def normalize_line_data(
    data: pl.DataFrame | xr.DataArray,
    *,
    xname: str | None = None,
    yname: str | Sequence[SeriesKey] | None = None,
    hue: str | None = None,
    group: str | None = None,
    order: Sequence[SeriesKey] | None = None,
) -> NormalizedSeriesCollection:
    """Normalize supported input data into a typed series collection."""
    if isinstance(data, pl.DataFrame):
        return _normalize_polars_line_data(
            data,
            xname=xname,
            yname=yname,
            hue=hue,
            group=group,
            order=order,
        )
    if isinstance(data, xr.DataArray):
        return _normalize_xarray_line_data(
            data,
            xname=xname,
            yname=yname,
            hue=hue,
            group=group,
            order=order,
        )
    raise TypeError(f"Unsupported data type: {type(data)!r}")


def normalize_raster_data(
    data: pl.DataFrame,
    *,
    xname: str,
    yname: str,
    hue: str | None = None,
    order: Sequence[SeriesKey] | None = None,
    hue_order: Sequence[SeriesKey] | None = None,
) -> NormalizedRasterCollection:
    """Normalize a Polars event table into typed raster plotting data."""
    if not isinstance(data, pl.DataFrame):
        raise TypeError(
            "Raster plots currently support only polars DataFrames."
        )

    required = [xname, yname]
    if hue is not None:
        required.append(hue)
    _require_columns(data, *required)

    filtered = data.filter(pl.col(xname).is_not_null(), pl.col(yname).is_not_null())
    if hue is not None:
        filtered = filtered.filter(pl.col(hue).is_not_null())

    observed_rows = filtered[yname].unique(maintain_order=True).to_list()
    row_keys = _resolve_raster_row_order(
        observed=observed_rows,
        requested=list(order) if order is not None else None,
    )
    if not row_keys:
        raise ValueError(
            "Raster plots require at least one row. Provide data with non-null "
            f"{yname!r} values or pass order=[...] to define blank lanes."
        )

    row_index = {key: index for index, key in enumerate(row_keys)}
    row_labels = tuple(_stringify(key) for key in row_keys)

    if hue is None:
        x_values = np.asarray(filtered[xname].to_numpy())
        row_values = np.asarray(
            [row_index[value] for value in filtered[yname].to_list()],
            dtype=float,
        )
        x_sorted, row_positions = _sorted_pair(x_values, row_values)
        return NormalizedRasterCollection(
            layers=(
                NormalizedRasterLayer(
                    key=yname,
                    label=yname,
                    color_key=None,
                    legend_key=None,
                    x=x_sorted,
                    row_positions=row_positions,
                ),
            ),
            legend_entries=(),
            row_keys=tuple(row_keys),
            row_labels=row_labels,
        )

    observed_hues = filtered[hue].unique(maintain_order=True).to_list()
    hue_values = _apply_requested_order(
        observed=observed_hues,
        requested=list(hue_order) if hue_order is not None else None,
        context_label=f"{hue} order",
    )

    layers: list[NormalizedRasterLayer] = []
    for hue_value in hue_values:
        subset = filtered.filter(pl.col(hue) == hue_value)
        x_values = np.asarray(subset[xname].to_numpy())
        row_values = np.asarray(
            [row_index[value] for value in subset[yname].to_list()],
            dtype=float,
        )
        x_sorted, row_positions = _sorted_pair(x_values, row_values)
        layers.append(
            NormalizedRasterLayer(
                key=hue_value,
                label=_stringify(hue_value),
                color_key=hue_value,
                legend_key=hue_value,
                x=x_sorted,
                row_positions=row_positions,
            )
        )

    legend_entries = tuple(
        LegendEntry(key=hue_value, label=_stringify(hue_value))
        for hue_value in hue_values
    )
    return NormalizedRasterCollection(
        layers=tuple(layers),
        legend_entries=legend_entries,
        row_keys=tuple(row_keys),
        row_labels=row_labels,
        legend_title=hue,
    )


def _normalize_polars_line_data(
    data: pl.DataFrame,
    *,
    xname: str | None,
    yname: str | Sequence[SeriesKey] | None,
    hue: str | None,
    group: str | None,
    order: Sequence[SeriesKey] | None,
) -> NormalizedSeriesCollection:
    if xname is None:
        raise ValueError("xname is required for polars DataFrames.")

    wide_selectors = _coerce_selector_sequence(yname)
    if wide_selectors is not None:
        if hue is not None or group is not None:
            raise ValueError(
                "Wide-form yname=[...] cannot be combined with hue or group."
            )
        return _normalize_polars_wide(
            data=data,
            xname=xname,
            yselectors=wide_selectors,
            order=order,
        )

    if not isinstance(yname, str):
        raise ValueError("yname is required for polars DataFrames.")

    return _normalize_polars_semantic(
        data=data,
        xname=xname,
        yname=yname,
        hue=hue,
        group=group,
        order=order,
    )


def _normalize_polars_wide(
    *,
    data: pl.DataFrame,
    xname: str,
    yselectors: Sequence[SeriesKey],
    order: Sequence[SeriesKey] | None,
) -> NormalizedSeriesCollection:
    _require_columns(data, xname)

    requested = list(yselectors)
    if not requested:
        raise ValueError("At least one y selector is required for wide-form data.")

    column_names = [selector for selector in requested if not isinstance(selector, str)]
    if column_names:
        raise ValueError(
            "Wide-form polars input requires yname selectors to be column names."
        )

    selected_columns = cast(
        list[str],
        _apply_requested_order(
        observed=[cast(str, selector) for selector in requested],
        requested=list(order) if order is not None else None,
        context_label="wide-form y selectors",
        ),
    )
    _require_columns(data, xname, *selected_columns)

    filtered = data.filter(pl.col(xname).is_not_null())
    x_raw = np.asarray(filtered[xname].to_numpy())
    sorted_x, order_idx = _sorted_x_and_order(x_raw)

    series = tuple(
        NormalizedSeries(
            key=column_name,
            label=column_name,
            color_key=column_name,
            legend_key=column_name if len(selected_columns) > 1 else None,
            x=sorted_x,
            y=np.asarray(filtered[column_name].to_numpy())[order_idx],
        )
        for column_name in selected_columns
    )

    legend_entries = tuple(
        LegendEntry(key=column_name, label=column_name)
        for column_name in selected_columns
    )
    if len(legend_entries) == 1:
        legend_entries = ()

    return NormalizedSeriesCollection(
        series=series,
        legend_entries=legend_entries,
    )


def _normalize_polars_semantic(
    *,
    data: pl.DataFrame,
    xname: str,
    yname: str,
    hue: str | None,
    group: str | None,
    order: Sequence[SeriesKey] | None,
) -> NormalizedSeriesCollection:
    required = [xname, yname]
    if hue is not None:
        required.append(hue)
    if group is not None:
        required.append(group)
    _require_columns(data, *required)

    filtered = data.filter(pl.col(xname).is_not_null())
    if hue is not None:
        filtered = filtered.filter(pl.col(hue).is_not_null())
    if group is not None:
        filtered = filtered.filter(pl.col(group).is_not_null())

    if group is None and hue is None:
        x, y = _sorted_pair(
            np.asarray(filtered[xname].to_numpy()),
            np.asarray(filtered[yname].to_numpy()),
        )
        return NormalizedSeriesCollection(
            series=(
                NormalizedSeries(
                    key=yname,
                    label=yname,
                    color_key=yname,
                    legend_key=None,
                    x=x,
                    y=y,
                ),
            ),
            legend_entries=(),
        )

    if group is None and hue is not None:
        hue_values = _apply_requested_order(
            observed=filtered[hue].unique(maintain_order=True).to_list(),
            requested=list(order) if order is not None else None,
            context_label=f"{hue} order",
        )
        series = tuple(
            _build_grouped_series(
                subset=filtered.filter(pl.col(hue) == hue_value),
                xname=xname,
                yname=yname,
                key=hue_value,
                label=_stringify(hue_value),
                color_key=hue_value,
                legend_key=hue_value,
            )
            for hue_value in hue_values
        )
        legend_entries = tuple(
            LegendEntry(key=hue_value, label=_stringify(hue_value))
            for hue_value in hue_values
        )
        return NormalizedSeriesCollection(
            series=series,
            legend_entries=legend_entries,
            legend_title=hue,
        )

    assert group is not None
    group_values = filtered[group].unique(maintain_order=True).to_list()
    if hue is None:
        group_values = _apply_requested_order(
            observed=group_values,
            requested=list(order) if order is not None else None,
            context_label=f"{group} order",
        )

    if hue is not None:
        hue_values = _apply_requested_order(
            observed=filtered[hue].unique(maintain_order=True).to_list(),
            requested=list(order) if order is not None else None,
            context_label=f"{hue} order",
        )
        legend_entries = tuple(
            LegendEntry(key=hue_value, label=_stringify(hue_value))
            for hue_value in hue_values
        )
    else:
        legend_entries = tuple(
            LegendEntry(key=group_value, label=_stringify(group_value))
            for group_value in group_values
        )

    series_list: list[NormalizedSeries] = []
    for group_value in group_values:
        subset = filtered.filter(pl.col(group) == group_value)
        if hue is None:
            color_key: SeriesKey | None = group_value
            legend_key: SeriesKey | None = group_value
        else:
            hue_values_for_group = subset[hue].unique(maintain_order=True).to_list()
            if len(hue_values_for_group) != 1:
                raise ValueError(
                    f"Each {group!r} group must map to exactly one {hue!r} value."
                )
            color_key = hue_values_for_group[0]
            legend_key = color_key

        series_list.append(
            _build_grouped_series(
                subset=subset,
                xname=xname,
                yname=yname,
                key=group_value,
                label=_stringify(group_value),
                color_key=color_key,
                legend_key=legend_key,
            )
        )

    return NormalizedSeriesCollection(
        series=tuple(series_list),
        legend_entries=legend_entries,
        legend_title=hue if hue is not None else group,
    )


def _normalize_xarray_line_data(
    data: xr.DataArray,
    *,
    xname: str | None,
    yname: str | Sequence[SeriesKey] | None,
    hue: str | None,
    group: str | None,
    order: Sequence[SeriesKey] | None,
) -> NormalizedSeriesCollection:
    if hue is not None or group is not None:
        raise ValueError("hue and group are only supported for polars DataFrames.")

    if data.ndim == 1:
        axis_name = _resolve_xarray_axis_name(data, xname)
        x, y = _sorted_pair(
            np.asarray(data.coords[axis_name].values),
            np.asarray(data.values),
        )
        series_name = data.name if data.name is not None else axis_name
        return NormalizedSeriesCollection(
            series=(
                NormalizedSeries(
                    key=series_name,
                    label=_stringify(series_name),
                    color_key=series_name,
                    legend_key=None,
                    x=x,
                    y=y,
                ),
            ),
            legend_entries=(),
        )

    if data.ndim != 2:
        raise ValueError(
            f"DataArray has {data.ndim} dimensions {data.dims}. "
            "Only 1D and 2D DataArrays are supported for line plots."
        )

    if xname is None:
        raise ValueError(
            f"DataArray has dimensions {data.dims}. Pass xname explicitly to "
            "choose the x-axis dimension for 2D line plots."
        )
    if xname not in data.dims:
        raise ValueError(f"{xname!r} is not a dimension on this DataArray.")

    other_dims = [dim for dim in data.dims if dim != xname]
    if len(other_dims) != 1:
        raise ValueError(
            f"Expected exactly one non-x dimension, got {other_dims!r}."
        )
    series_dim = other_dims[0]
    if not isinstance(series_dim, str):
        raise TypeError("kplot requires xarray series dimensions to have string names.")

    observed_selectors = list(data.coords[series_dim].values.tolist())
    requested_selectors = _selectors_from_yname(yname)
    if requested_selectors is None:
        selectors = _apply_requested_order(
            observed=observed_selectors,
            requested=list(order) if order is not None else None,
            context_label=f"{series_dim} order",
        )
    else:
        selectors = _apply_requested_order(
            observed=list(requested_selectors),
            requested=list(order) if order is not None else None,
            context_label=f"{series_dim} order",
        )
        unknown = [
            selector for selector in selectors if selector not in observed_selectors
        ]
        if unknown:
            raise ValueError(
                f"Unknown selectors for xarray dimension {series_dim!r}: {unknown!r}."
            )

    x_raw = np.asarray(data.coords[xname].values)
    sorted_x, order_idx = _sorted_x_and_order(x_raw)

    series = tuple(
        NormalizedSeries(
            key=selector,
            label=_stringify(selector),
            color_key=selector,
            legend_key=selector if len(selectors) > 1 else None,
            x=sorted_x,
            y=np.asarray(data.sel({series_dim: selector}).values)[order_idx],
        )
        for selector in selectors
    )
    legend_entries = tuple(
        LegendEntry(key=selector, label=_stringify(selector))
        for selector in selectors
    )
    if len(legend_entries) == 1:
        legend_entries = ()

    return NormalizedSeriesCollection(
        series=series,
        legend_entries=legend_entries,
        legend_title=series_dim if len(series) > 1 else None,
    )


def _build_grouped_series(
    *,
    subset: pl.DataFrame,
    xname: str,
    yname: str,
    key: SeriesKey,
    label: str,
    color_key: SeriesKey | None,
    legend_key: SeriesKey | None,
) -> NormalizedSeries:
    x, y = _sorted_pair(
        np.asarray(subset[xname].to_numpy()),
        np.asarray(subset[yname].to_numpy()),
    )
    return NormalizedSeries(
        key=key,
        label=label,
        color_key=color_key,
        legend_key=legend_key,
        x=x,
        y=y,
    )


def _resolve_xarray_axis_name(data: xr.DataArray, xname: str | None) -> str:
    if xname is not None:
        if xname not in data.dims:
            raise ValueError(f"{xname!r} is not a dimension on this DataArray.")
        return xname

    if data.ndim == 1:
        dim_name = data.dims[0]
        if not isinstance(dim_name, str):
            raise TypeError("kplot requires xarray dimensions to have string names.")
        return dim_name

    raise ValueError(
        f"DataArray has dimensions {data.dims}. Pass xname explicitly to "
        "choose the x-axis dimension."
    )


def _selectors_from_yname(
    yname: str | Sequence[SeriesKey] | None,
) -> list[SeriesKey] | None:
    selectors = _coerce_selector_sequence(yname)
    if selectors is not None:
        return selectors
    if yname is None:
        return None
    return [yname]


def _coerce_selector_sequence(
    yname: str | Sequence[SeriesKey] | None,
) -> list[SeriesKey] | None:
    if yname is None or isinstance(yname, str):
        return None
    return list(cast(Sequence[SeriesKey], yname))


def _apply_requested_order(
    *,
    observed: Sequence[SeriesKey],
    requested: Sequence[SeriesKey] | None,
    context_label: str,
) -> list[SeriesKey]:
    ordered = list(observed)
    if requested is None:
        return ordered

    requested_list = list(requested)
    if len(requested_list) != len(set(requested_list)):
        raise ValueError(f"{context_label} contains duplicate values.")

    unknown = [value for value in requested_list if value not in ordered]
    if unknown:
        raise ValueError(
            f"{context_label} contains values not present in the data: {unknown!r}."
        )

    remaining = [value for value in ordered if value not in requested_list]
    return requested_list + remaining


def _resolve_raster_row_order(
    *,
    observed: Sequence[SeriesKey],
    requested: Sequence[SeriesKey] | None,
) -> list[SeriesKey]:
    ordered_observed = _default_raster_row_order(observed)
    if requested is None:
        return ordered_observed

    requested_list = list(requested)
    if len(requested_list) != len(set(requested_list)):
        raise ValueError("Raster row order contains duplicate values.")

    remaining = [value for value in ordered_observed if value not in requested_list]
    return requested_list + remaining


def _default_raster_row_order(observed: Sequence[SeriesKey]) -> list[SeriesKey]:
    ordered = list(observed)
    if not ordered:
        return ordered
    if all(_is_numeric_key(value) for value in ordered):
        numeric_values = np.asarray(
            [float(cast(Real, value)) for value in ordered],
            dtype=float,
        )
        numeric_order = np.argsort(numeric_values)
        return [ordered[int(index)] for index in numeric_order]
    return ordered


def _is_numeric_key(value: SeriesKey) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def _require_columns(data: pl.DataFrame, *columns: str) -> None:
    missing = [column for column in columns if column not in data.columns]
    if missing:
        raise ValueError(f"Missing required polars columns: {missing!r}.")


def _sorted_pair(x: Array1D, y: Array1D) -> tuple[Array1D, Array1D]:
    sorted_x, order = _sorted_x_and_order(x)
    return sorted_x, y[order]


def _sorted_x_and_order(x: Array1D) -> tuple[Array1D, Array1D]:
    order = np.argsort(x)
    return x[order], order


def _stringify(value: SeriesKey) -> str:
    return str(value)
