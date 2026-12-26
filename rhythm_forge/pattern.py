"""Immutable rhythm pattern: a cyclic sequence of onsets and rests.

Notation: ``x`` = onset, ``.`` = rest.  A pattern is cyclic -- step
``len(pattern)`` is step 0 of the next cycle -- which is why rotation,
cyclic inter-onset intervals and LCM overlay are the natural operations.
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Iterable, Iterator

_ONSET_CHARS = set("xX1oO")
_REST_CHARS = set(".-0_")


class Pattern:
    """An immutable cyclic rhythm pattern of onsets (True) and rests."""

    __slots__ = ("_steps",)

    def __init__(self, steps: Iterable[bool | int]) -> None:
        cleaned = tuple(bool(s) for s in steps)
        if not cleaned:
            raise ValueError("a pattern needs at least one step")
        self._steps = cleaned

    # -- construction / formatting -------------------------------------
    @classmethod
    def from_string(cls, text: str) -> "Pattern":
        """Parse ``x..x..x.`` style notation.

        Whitespace and ``|`` bar separators are ignored so grouped strings
        such as ``"x..x | ..x."`` parse fine.  Anything else raises
        ``ValueError`` -- silently guessing at a typo would corrupt a rhythm.
        """
        steps: list[bool] = []
        for ch in text:
            if ch in _ONSET_CHARS:
                steps.append(True)
            elif ch in _REST_CHARS:
                steps.append(False)
            elif ch.isspace() or ch == "|":
                continue
            else:
                raise ValueError(f"invalid pattern character: {ch!r}")
        return cls(steps)

    @classmethod
    def rests(cls, n: int) -> "Pattern":
        if n < 1:
            raise ValueError("n must be >= 1")
        return cls([False] * n)

    @classmethod
    def onsets(cls, n: int) -> "Pattern":
        if n < 1:
            raise ValueError("n must be >= 1")
        return cls([True] * n)

    def to_string(self) -> str:
        return "".join("x" if s else "." for s in self._steps)

    __str__ = to_string

    def __repr__(self) -> str:
        return f"Pattern({self.to_string()!r})"

    # -- container protocol --------------------------------------------
    def __len__(self) -> int:
        return len(self._steps)

    def __iter__(self) -> Iterator[bool]:
        return iter(self._steps)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return Pattern(self._steps[index])
        return self._steps[index % len(self._steps)]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Pattern) and self._steps == other._steps

    def __hash__(self) -> int:
        return hash(self._steps)

    @property
    def steps(self) -> tuple[bool, ...]:
        return self._steps

    # -- basic facts ----------------------------------------------------
    def onset_indices(self) -> list[int]:
        return [i for i, s in enumerate(self._steps) if s]

    @property
    def onset_count(self) -> int:
        return sum(self._steps)

    @property
    def density(self) -> float:
        """Fraction of steps that are onsets, in [0, 1]."""
        return self.onset_count / len(self)

    # -- transforms ------------------------------------------------------
    def rotate(self, amount: int = 1) -> "Pattern":
        """Rotate right by ``amount`` steps (onsets move later).

        Negative amounts rotate left.  Rotating by a multiple of the
        length is the identity.  This is the convention used everywhere
        in rhythm-forge, including ``euclidean(k, n, rotate=...)``.
        """
        n = len(self)
        r = amount % n
        if r == 0:
            return Pattern(self._steps)
        return Pattern(self._steps[-r:] + self._steps[:-r])

    def complement(self) -> "Pattern":
        """Swap onsets and rests (the inverse pattern)."""
        return Pattern([not s for s in self._steps])

    inverse = complement

    def retrograde(self) -> "Pattern":
        """Reverse the order of steps (play the cycle backwards)."""
        return Pattern(list(reversed(self._steps)))

    def concat(self, other: "Pattern") -> "Pattern":
        return Pattern(list(self._steps) + list(other._steps))

    __add__ = concat

    def repeat(self, times: int) -> "Pattern":
        if times < 1:
            raise ValueError("times must be >= 1")
        return Pattern(list(self._steps) * times)

    def overlay(self, other: "Pattern", op: str = "or") -> "Pattern":
        """Combine two cyclic patterns over their LCM length.

        Each pattern repeats until both align again, so overlaying a
        3-step and a 4-step pattern yields a 12-step pattern -- exactly
        how the two cycles phase against each other in performance.
        ``op`` is one of ``"or"``, ``"and"``, ``"xor"``.
        """
        op = op.lower()
        if op not in {"or", "and", "xor"}:
            raise ValueError(f"unknown overlay op: {op!r} (use or/and/xor)")
        length = math.lcm(len(self), len(other))
        out = []
        for i in range(length):
            a = self._steps[i % len(self)]
            b = other._steps[i % len(other)]
            out.append({"or": a or b, "and": a and b, "xor": a != b}[op])
        return Pattern(out)

    # -- analysis ---------------------------------------------------------
    def intervals(self) -> list[int]:
        """Cyclic inter-onset intervals, in steps, in onset order.

        For tresillo ``x..x..x.`` this is ``[3, 3, 2]``; the intervals
        always sum to the pattern length.  Empty for a pattern with no
        onsets; ``[len]`` for a single onset.
        """
        idx = self.onset_indices()
        if not idx:
            return []
        if len(idx) == 1:
            return [len(self)]
        gaps = [b - a for a, b in zip(idx, idx[1:])]
        gaps.append(len(self) - idx[-1] + idx[0])
        return gaps

    def interval_histogram(self) -> dict[int, int]:
        """Map inter-onset interval -> how many times it occurs."""
        return dict(sorted(Counter(self.intervals()).items()))

    def evenness(self) -> float:
        """How evenly the onsets are spaced, in [0, 1].

        Defined as ``1 - stdev(intervals) / mean(intervals)`` (population
        stdev), clipped to [0, 1].  A maximally even (Euclidean) rhythm
        scores close to 1; clustered onsets score lower.  Patterns with
        fewer than two onsets are defined as perfectly even (1.0).
        """
        gaps = self.intervals()
        if len(gaps) < 2:
            return 1.0
        mean = statistics.fmean(gaps)
        if mean == 0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - statistics.pstdev(gaps) / mean))

    def canonical(self) -> "Pattern":
        """The lexicographically smallest rotation (necklace representative).

        Two patterns that are rotations of each other share a canonical
        form, which is how rhythm theory compares rhythms "up to rotation".
        """
        rotations = [self.rotate(i).to_string() for i in range(len(self))]
        return Pattern.from_string(min(rotations))

    def is_rotation_of(self, other: "Pattern") -> bool:
        return len(self) == len(other) and self.canonical() == other.canonical()

    # -- display ------------------------------------------------------------
    def visualize(self, group: int = 4) -> str:
        """Linear ASCII grid with a step ruler, grouped for readability.

        >>> print(Pattern.from_string("x..x..x.").visualize())
        |x..x|..x.|
        |0   |4   |
        """
        if group < 1:
            raise ValueError("group must be >= 1")
        cells = [self.to_string()[i:i + group]
                 for i in range(0, len(self), group)]
        ruler = []
        for start in range(0, len(self), group):
            label = str(start)
            ruler.append(label.ljust(min(group, len(self) - start)))
        return "|" + "|".join(cells) + "|\n|" + "|".join(ruler) + "|"

    def circular(self) -> str:
        """Crude circular ('necklace') ASCII view, step 0 at the top.

        Steps are placed on a small character grid by angle; onsets are
        ``x`` and rests ``.``.  Best for lengths up to ~32.
        """
        n = len(self)
        radius = max(2, min(9, n // 2))
        size = 2 * radius + 1
        grid = [[" "] * (2 * size) for _ in range(size)]
        for i, step in enumerate(self._steps):
            angle = 2 * math.pi * i / n - math.pi / 2
            row = round(radius + radius * math.sin(angle))
            col = round(size + 2 * radius * math.cos(angle))
            grid[row][col] = "x" if step else "."
        return "\n".join("".join(row).rstrip() for row in grid)
