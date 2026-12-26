"""Polyrhythms: several layers dividing the same bar differently.

Each layer is a pattern whose length is its steps-per-bar, and every
layer spans the *same* bar duration: a 3-step layer's steps are each
4/3 as long as a 4-step layer's.  The common grid that can represent
both is the LCM of the lengths -- 3 against 4 lives on a 12-step grid
(the 3-layer hits at 0, 4, 8; the 4-layer at 0, 3, 6, 9) and the two
coincide only at step 0; 5 against 4 needs 20 steps.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pattern import Pattern


@dataclass(frozen=True)
class Layer:
    name: str
    pattern: Pattern
    voice: str | None = None

    @property
    def steps_per_bar(self) -> int:
        return len(self.pattern)


class Polyrhythm:
    """Two or more layers repeating over their LCM grid."""

    def __init__(self, layers: list[Layer]) -> None:
        if len(layers) < 2:
            raise ValueError("a polyrhythm needs at least two layers")
        names = [layer.name for layer in layers]
        if len(set(names)) != len(names):
            raise ValueError("layer names must be unique")
        self.layers = list(layers)

    @property
    def grid_length(self) -> int:
        """Steps until every layer realigns (LCM of the layer lengths)."""
        return math.lcm(*(len(layer.pattern) for layer in self.layers))

    def expanded(self, layer: Layer) -> Pattern:
        """One layer stretched onto the full LCM grid.

        Each step of the layer occupies ``grid / len(layer)`` grid steps;
        an onset lands on the first of those and the rest are rests, so
        a 3-step all-onset layer on a 12-grid becomes ``x...x...x...``.
        """
        stretch = self.grid_length // len(layer.pattern)
        steps = [False] * self.grid_length
        for i, onset in enumerate(layer.pattern):
            if onset:
                steps[i * stretch] = True
        return Pattern(steps)

    def combined(self, op: str = "or") -> Pattern:
        """All layers overlaid on the LCM grid (or/and/xor)."""
        result = self.expanded(self.layers[0])
        for layer in self.layers[1:]:
            result = result.overlay(self.expanded(layer), op)
        return result

    def onset_counts(self) -> list[int]:
        """Per grid step, how many layers have an onset there."""
        expanded = [self.expanded(layer) for layer in self.layers]
        return [sum(1 for pat in expanded if pat[i])
                for i in range(self.grid_length)]

    def coincidences(self, min_layers: int = 2) -> list[int]:
        """Grid steps where at least ``min_layers`` layers hit together."""
        if min_layers < 2:
            raise ValueError("min_layers must be >= 2")
        return [i for i, c in enumerate(self.onset_counts())
                if c >= min_layers]

    def full_coincidences(self) -> list[int]:
        """Grid steps where *every* layer hits together."""
        return self.coincidences(min_layers=len(self.layers))

    def render_ascii(self) -> str:
        """One row per layer plus a combined row, over the LCM grid."""
        width = max(len(layer.name) for layer in self.layers)
        lines = []
        for layer in self.layers:
            lines.append(f"{layer.name:<{width}} |{self.expanded(layer)}|")
        lines.append(f"{'all':<{width}} |{self.combined()}|")
        marks = "".join("^" if c >= 2 else " " for c in self.onset_counts())
        lines.append(f"{'':<{width}}  {marks}  (^ = coincidence)")
        return "\n".join(lines)


def against(a: int, b: int, names: tuple[str, str] | None = None) -> Polyrhythm:
    """Classic ``a`` against ``b``: every step of each layer is an onset.

    ``against(3, 4)`` is three evenly spaced hits against four, over a
    12-step grid, coinciding only at step 0.
    """
    if a < 1 or b < 1:
        raise ValueError("layer lengths must be >= 1")
    name_a, name_b = names or (f"{a}", f"{b}")
    return Polyrhythm([
        Layer(name_a, Pattern.onsets(a)),
        Layer(name_b, Pattern.onsets(b)),
    ])
