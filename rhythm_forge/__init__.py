"""rhythm-forge: Euclidean rhythm + polyrhythm toolkit.

Quick start::

    >>> from rhythm_forge import euclidean, against
    >>> str(euclidean(3, 8))
    'x..x..x.'
    >>> against(3, 4).coincidences()
    [0]
"""

from .analyze import QuantizeResult, estimate_bpm, quantize
from .euclid import bjorklund, euclidean, is_maximally_even
from .library import NamedRhythm, get as get_rhythm, list_rhythms
from .pattern import Pattern
from .poly import Layer, Polyrhythm, against
from .render import render_pattern, render_polyrhythm, write_wav
from .tempo import humanize, ms_per_beat, ms_per_step, swing_times

__version__ = "0.1.0"

__all__ = [
    "Layer", "NamedRhythm", "Pattern", "Polyrhythm", "QuantizeResult",
    "against", "bjorklund", "estimate_bpm", "euclidean", "get_rhythm",
    "humanize", "is_maximally_even", "list_rhythms", "ms_per_beat",
    "ms_per_step", "quantize", "render_pattern", "render_polyrhythm",
    "swing_times", "write_wav",
]
