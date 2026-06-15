# kplot

`kplot` is a scientific plotting library built on Matplotlib for fast, repeatable, publication-quality figures and exploratory data analysis.

The package is being built around a very specific goal: once a plot type exists in `kplot`, it should be fast to use, visually consistent, and easy to extend without rewriting styling, legend logic, or data plumbing every time.

## Why kplot exists

Publication plotting in raw Matplotlib is slow because the same work keeps getting repeated:

- choosing and applying a style,
- fixing fonts, ticks, spines, and export settings,
- reshaping data just to make a basic plot,
- redoing all of the above for exploratory vs publication figures.

`kplot` wraps those pieces into a reusable system:

- scoped render/export profiles that never leak global `rcParams`,
- style-aware saving,
- data-native support for Polars and Xarray,
- palette and ordering hooks,
- a consistent `(fig, ax)` plot-constructor contract.

## Current public surface

```python
import kplot

kplot.time.line(...)
kplot.time.raster(...)
kplot.time.ScaleBarSpec(...)
kplot.time.scalebar(...)
kplot.save(...)
kplot.destinations.available_destinations()
kplot.styles.available_styles()
kplot.colors.available_palettes()
```

## Core design principles

### 1. Render/export profiles are scoped, never global

Every public plot constructor applies its visual style plus downstream export destination inside a context manager. A publication/Figma plot and an exploratory/default plot can exist in the same notebook without fighting over Matplotlib state.

### 2. Semantic plotting comes first

The canonical model for line-like data is:

- `x` + `y`
- optional `hue`
- optional `group`
- optional `order`
- optional `palette`

Wide-form input is still supported, but it is treated as an adapter into that semantic model rather than the primary design center.

### 3. Figure size does not change visual weight

Fonts, ticks, spines, and line widths stay in absolute point sizes. Making a figure wider gives you more plotting area, not thinner-looking strokes.

Use `scale=` only when you intentionally want bigger visual elements, such as for slides or posters.

### 4. Plot constructors and helpers have different contracts

- Plot constructors return `(fig, ax)`.
- Axes-mutating helpers return `ax`.

That keeps plot creation consistent while making annotation helpers easy to chain.

### 5. Style, destination, and frame are separate concepts

- `style` controls the visual theme.
- `destination` controls downstream tool/import behavior.
- `frame` controls the structural axes chrome.

That keeps publication vs exploratory styling independent from choices like Figma-safe export behavior or full axes vs data-only views.

### 6. Publication means Figma-safe by default

`style="publication"` currently defaults to `destination="figma"`.

That means:

- Arial is required and validated up front,
- text is preserved as editable SVG text,
- figure size is compensated so SVGs import into Figma at the intended print size,
- exact canvas size is preserved by default when saving.

## Line plot semantics

### Polars

Polars line plots use explicit column names:

```python
import polars as pl
import kplot

df = pl.DataFrame(
    {
        "time_s": [0, 1, 2, 0, 1, 2],
        "dff": [0.1, 0.3, 0.2, 0.4, 0.2, 0.5],
        "unit": ["u1", "u1", "u1", "u2", "u2", "u2"],
        "condition": ["A", "A", "A", "B", "B", "B"],
    }
)

fig, ax = kplot.time.line(
    df,
    "time_s",
    "dff",
    group="unit",
    hue="condition",
    order=["B", "A"],
    palette="default",
    style="publication",
    figsize=(4.0, 1.0),  # final intended size, not the internal render canvas
)
```

Wide-form Polars input is still supported:

```python
df = pl.DataFrame(
    {
        "time_s": [0, 1, 2],
        "cell_a": [0.1, 0.5, 0.3],
        "cell_b": [0.2, 0.4, 0.1],
    }
)

fig, ax = kplot.time.line(df, "time_s", ["cell_a", "cell_b"])
```

### Xarray

Xarray is handled differently:

- 1D `DataArray`: infer the x dimension automatically.
- 2D `DataArray`: require `xname`, then auto-split along the remaining dimension when `yname` is omitted.
- Higher-dimensional ambiguous inputs are rejected with clear errors.

```python
import numpy as np
import xarray as xr
import kplot

trace = xr.DataArray(
    [0.1, 0.4, 0.2],
    dims=["time"],
    coords={"time": [0.0, 1.0, 2.0]},
)

fig, ax = kplot.time.line(trace, style="publication")

stacked = xr.DataArray(
    np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]),
    dims=["cell", "time"],
    coords={"cell": [10, 20], "time": [0.0, 1.0, 2.0]},
)

fig, ax = kplot.time.line(stacked, xname="time", order=[20, 10])
```

## Data-only frame presets

Use `frame="minimal"` for raw/data-only views that keep the data but remove the
axes chrome:

```python
fig, ax = kplot.time.line(
    trace,
    style="publication",
    frame="minimal",
)
```

## Raster plot semantics

`kplot.time.raster(...)` is a Polars-first event-table plot for things like spike
times, detected events, or channel-wise rasters:

```python
import polars as pl
import kplot

events = pl.DataFrame(
    {
        "time_s": [0.1, 0.3, 0.5, 0.2],
        "channel": [1, 1, 2, 3],
        "condition": ["A", "A", "B", "B"],
    }
)

fig, ax = kplot.time.raster(
    events,
    "time_s",
    "channel",
    hue="condition",
    order=[3, 2, 1, 0],  # extra blank row 0 is allowed
    hue_order=["B", "A"],
    frame="minimal",
    scalebar={"x_size": 1.0, "x_label": "1 s"},
    style="publication",
)
```

Raster rows are categorical lanes, not a continuous y-axis:

- numeric rows sort ascending by default,
- string rows preserve first-seen order by default,
- `order=` may include extra blank lanes that are not present in the event table.

For the common one-call scale-bar view, combine `frame="minimal"` with
`scalebar={...}`:

```python
fig, ax = kplot.time.line(
    trace,
    style="publication",
    frame="minimal",
    scalebar={
        "x_size": 1.0,
        "y_size": 0.2,
        "x_label": "1 s",
        "y_label": "20%",
    },
)
```

## Styles and palettes

Built-in styles:

```python
import kplot

kplot.styles.available_styles()
# ('exploratory', 'publication')
```

Built-in destinations:

```python
import kplot

kplot.destinations.available_destinations()
# ('default', 'figma')
```

Built-in palettes:

```python
import kplot

kplot.colors.available_palettes()
# ('default', 'grayscale', 'warm')
```

Custom style paths are also supported:

```python
fig, ax = kplot.time.line(df, "time_s", "dff", style="/path/to/custom.mplstyle")
```

You can also override the downstream destination explicitly:

```python
fig, ax = kplot.time.line(
    df,
    "time_s",
    "dff",
    style="publication",
    destination="default",
)
```

For manual multi-panel Matplotlib work, use `kplot.style_context(...)` directly:

```python
import matplotlib.pyplot as plt
import kplot

with kplot.style_context(style="publication", destination="figma"):
    fig, axs = plt.subplots(
        1,
        2,
        figsize=kplot.styles.resolve_figsize((7.2, 3.0), destination="figma"),
    )
```

## Saving

`kplot.save()` uses figure metadata registered during plotting:

- publication figures default to `.svg`,
- exploratory figures default to `.png`,
- exact canvas size is preserved by default,
- tight cropping is opt-in with `crop="tight"`,
- explicit file extensions still win.

```python
fig, ax = kplot.time.line(trace, style="publication")

kplot.save(fig, "figure_1")                    # -> figure_1.svg
kplot.save(fig, "figure_1.pdf")                # -> figure_1.pdf
kplot.save(fig, "figure_1_tight", crop="tight")
```

## Scale bar helper

`kplot.time.scalebar(...)` mutates an existing axes and returns that axes. It adds
the scale bar itself, but does not strip the axes chrome. It supports horizontal-only,
vertical-only, or L-shaped bars:

```python
fig, ax = kplot.time.line(trace, style="publication", frame="minimal")
ax = kplot.time.scalebar(ax, x_size=1.0, y_size=0.2, x_label="1 s", y_label="20%")

fig, ax = kplot.time.raster(events, "time_s", "channel", frame="minimal")
ax = kplot.time.scalebar(ax, x_size=1.0, x_label="1 s")
```

## Figure size presets

Named presets are available through `figsize=`:

| Preset | Size (inches) |
| --- | --- |
| `"single_col"` | `3.5 x 2.5` |
| `"one_and_half_col"` | `5.5 x 3.5` |
| `"double_col"` | `7.2 x 4.5` |
| `"full_page"` | `7.2 x 9.0` |

When using `style="publication"`, these sizes are interpreted as the final intended
physical figure size. `kplot` scales the internal Matplotlib canvas automatically so
the saved SVG imports into Figma at that final size.

## Developer notes

The user-facing README is intentionally lightweight. The permanent extension rules now live in [ARCHITECTURE.md](./ARCHITECTURE.md), including:

- semantic mapping rules,
- wide-form adapter policy,
- helper-vs-plot return contracts,
- palette/order/style precedence,
- figure metadata and lifecycle conventions,
- how to add a new plot type without bypassing the shared foundation.
