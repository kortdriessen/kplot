"""Destination profiles for downstream figure editors and exporters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast

DestinationId = Literal["default", "figma"]

_DEFAULT_DESTINATIONS: tuple[DestinationId, ...] = ("default", "figma")
_DEFAULT_FIGMA_PPI = 300.0
_FIGMA_IMPORT_PPI = 96.0


@dataclass(frozen=True, slots=True)
class ResolvedDestination:
    """Resolved export destination settings for one plotting call."""

    destination_id: DestinationId
    target_ppi: float | None
    render_scale: float


def available_destinations() -> tuple[str, ...]:
    """Return the built-in destination ids available in kplot."""
    return tuple(_DEFAULT_DESTINATIONS)


def default_destination_for_style(style_id: str) -> DestinationId:
    """Return the default downstream destination for a given style id."""
    if style_id == "publication":
        return "figma"
    return "default"


def resolve_destination(
    destination: str | None,
    *,
    style_id: str,
    target_ppi: float | None = None,
) -> ResolvedDestination:
    """Resolve a destination id into its render-time scaling settings."""
    resolved_destination = destination or default_destination_for_style(style_id)
    if resolved_destination not in _DEFAULT_DESTINATIONS:
        raise ValueError(
            f"Unknown destination {resolved_destination!r}. "
            f"Use one of {available_destinations()}."
        )

    destination_id = cast(DestinationId, resolved_destination)
    if destination_id == "figma":
        resolved_target_ppi = (
            _DEFAULT_FIGMA_PPI if target_ppi is None else float(target_ppi)
        )
        if resolved_target_ppi <= 0:
            raise ValueError("target_ppi must be positive.")
        return ResolvedDestination(
            destination_id=destination_id,
            target_ppi=resolved_target_ppi,
            render_scale=resolved_target_ppi / _FIGMA_IMPORT_PPI,
        )

    if target_ppi is not None:
        raise ValueError("target_ppi is only supported for destination='figma'.")
    return ResolvedDestination(
        destination_id=destination_id,
        target_ppi=None,
        render_scale=1.0,
    )


__all__ = [
    "ResolvedDestination",
    "available_destinations",
    "default_destination_for_style",
    "resolve_destination",
]
