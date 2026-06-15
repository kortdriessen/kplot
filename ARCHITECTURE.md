# Kplot Architecture

This document describes the permanent design rules for extending `kplot`.

## Public contracts

- Plot constructors return `(Figure, Axes)`.
- Axes-mutating helpers return `Axes`.
- Every public plot constructor accepts `style`, `destination`, `scale`, `figsize`, `dpi`, `ax`, and `frame`.
- Every public plot constructor uses the shared plotting lifecycle instead of reimplementing style setup, figure creation, legend handling, or metadata storage.

## Foundation layers

### 1. Semantic normalization

Public plotting functions should not read raw arrays directly from user data objects.

Instead:

- Polars and Xarray inputs are normalized into typed internal series objects.
- The normalization layer decides grouping, ordering, labels, and semantic color keys.
- Plotting code consumes normalized series only.

This keeps semantic behavior in one place and prevents each new plot type from inventing its own interpretation of `x`, `y`, `hue`, `group`, or wide-form input.

### 2. Plot lifecycle

Use the shared lifecycle helpers for:

- scoped render-profile application,
- figure or axes creation,
- restyling passed-in axes,
- figure metadata registration,
- common axes options,
- structural frame presets,
- legends built only from artists created by the current plotting call.

If a new plot function bypasses this layer, it is probably breaking the intended architecture.

### 3. Figure metadata

Do not monkeypatch arbitrary attributes onto `Figure` objects.

`kplot` stores figure metadata in the internal registry keyed by figure object. That metadata currently carries:

- style identifier,
- destination identifier,
- target export ppi,
- scale,
- intended figure size,
- internal render figure size,
- crop policy,
- save format,
- save dpi.

`kplot.save()` reads from that registry.

### 4. Palette and ordering rules

Use the shared palette registry and resolution logic.

Precedence rules:

1. Explicit artist-level overrides like `color=` win.
2. `palette=` resolves colors for semantic categories.
3. `order=` controls the category order used for palette assignment and legends.
4. Style cycle colors are the fallback when no explicit palette is provided.

Wide-form input should behave like a convenience adapter into this same ordering and palette system, not like a separate plotting mode with separate rules.

## Semantic rules

### Line-like plots

The canonical semantic model is:

- `x`
- `y`
- optional `hue`
- optional `group`
- optional `order`
- optional `palette`

Interpretation:

- `group` identifies distinct plotted series.
- `hue` identifies the color category.
- If both are present, each group must map to exactly one hue value.
- Wide-form input is allowed, but only as an adapter into the same normalized series model.

### Raster-like plots

The canonical raster model is:

- `x`
- categorical row axis `y`
- optional `hue`
- optional row `order`
- optional `hue_order`
- optional `palette`

Interpretation:

- `y` identifies raster lanes, not a continuous numeric axis.
- Raster normalization maps row categories into integer lane positions.
- Row `order` may include extra blank lanes that are not present in the event table.
- `hue` controls color grouping and legend entries.

### Xarray policy

- 1D `DataArray`: infer the x dimension automatically when omitted.
- 2D `DataArray`: require `xname`, then split across the single remaining dimension.
- Non-string coordinate labels are allowed for series selection and ordering.
- Ambiguous higher-dimensional inputs should fail clearly rather than guess.

## Styling rules

- Styles are scoped only, never global.
- `style` controls the visual theme; `destination` controls downstream import/export behavior; `frame` controls axes chrome.
- Style validation should be friendly and discoverable through `kplot.styles.available_styles()`.
- Destination validation should be discoverable through `kplot.destinations.available_destinations()`.
- Passed-in axes must be fully restyled from active `rcParams`, not just partially patched.
- Figure size presets live in the styles module and should be reused instead of duplicated in plot code.
- Public `figsize` values represent the final intended physical size. Destination logic may inflate the internal Matplotlib canvas size to match downstream tools like Figma.
- `style="publication"` defaults to the `figma` destination.
- Publication mode must validate Arial availability and must not silently fall back to another font.
- `kplot.save()` must re-enter the stored render profile before saving so lazy text/tick generation and SVG/PDF text output stay correct.
- Exact canvas saving is the default; tight cropping must remain explicit.
- Scale bars and similar annotations should remain orthogonal helpers/configs, not style variants.
- Shared scale bars should support horizontal-only, vertical-only, and L-shaped bars.

## Testing and tooling rules

- `pytest` from the repo root must work in the shared environment.
- Local test configuration must guard against external pytest plugin interference.
- Matplotlib tests should use a non-interactive backend and writable config directory.
- New foundation code should remain Ruff-clean and Ty-clean.
- Wheel builds should continue to include packaged style assets.

## How to add a new plot type

1. Normalize user data into an internal typed structure.
2. Enter the shared plot lifecycle.
3. Draw artists from normalized data only.
4. Apply common axes options through the shared helper.
5. Apply frame presets through the shared helper instead of plot-specific stripping.
6. Build legends from current-call artists only.
7. Make sure any destination-aware save behavior is preserved through metadata.
8. Add tests for semantics, styling, reuse of existing axes, saving, destination behavior, and edge cases.
9. Update the README only for user-facing behavior; keep extension rules here.
