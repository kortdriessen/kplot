"""kplot -- scientific plotting for fast, repeatable figure generation."""

from . import colors, destinations, img, stat, styles, time
from ._io import save
from .styles import style_context

__all__ = [
    "colors",
    "destinations",
    "img",
    "save",
    "stat",
    "style_context",
    "styles",
    "time",
]
