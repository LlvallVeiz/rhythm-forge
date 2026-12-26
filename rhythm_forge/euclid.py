"""Euclidean rhythms via Bjorklund's algorithm.

A Euclidean rhythm E(k, n) distributes ``k`` onsets as evenly as possible
over ``n`` steps: every inter-onset interval is either floor(n/k) or
ceil(n/k), so intervals differ by at most one step (maximal evenness).
Godfried Toussaint showed that many traditional rhythms are Euclidean
necklaces -- tresillo is E(3, 8), cinquillo is E(5, 8), the bossa-nova
necklace is E(5, 16), and so on.

Rotation convention
-------------------
Bjorklund's algorithm produces a *necklace*: the pattern is only defined
up to rotation.  rhythm-forge normalises the raw output by rotating it so
that step 0 is an onset (when k > 0), which matches the usual musical
writing of these rhythms with the first hit on the downbeat:

    E(3, 8)  = x..x..x.            (tresillo)
    E(5, 8)  = x.xx.xx.            (cinquillo)
    E(5, 16) = x..x..x..x..x...    (bossa-nova necklace)
    E(7, 16) = x.x.x..x.x.x..x.    (a common bell-pattern necklace)

``rotate=`` then rotates right (onsets later) from that normalised form,
the same convention as :meth:`rhythm_forge.pattern.Pattern.rotate`.
"""

from __future__ import annotations

from .pattern import Pattern


def bjorklund(k: int, n: int) -> list[bool]:
    """Raw Bjorklund algorithm: distribute ``k`` onsets over ``n`` steps.

    Implemented with the counts/remainders formulation from Bjorklund's
    paper on timing systems (the same structure as the Euclidean
    algorithm for gcd(k, n)), then rotated so the first step is an onset.
    """
    if n < 1:
        raise ValueError("n must be >= 1")
    if not 0 <= k <= n:
        raise ValueError("k must satisfy 0 <= k <= n")
    if k == 0:
        return [False] * n
    if k == n:
        return [True] * n

    counts: list[int] = []
    remainders: list[int] = [k]
    divisor = n - k
    level = 0
    while True:
        counts.append(divisor // remainders[level])
        remainders.append(divisor % remainders[level])
        divisor = remainders[level]
        level += 1
        if remainders[level] <= 1:
            break
    counts.append(divisor)

    steps: list[bool] = []

    def build(lvl: int) -> None:
        if lvl == -1:
            steps.append(False)
        elif lvl == -2:
            steps.append(True)
        else:
            for _ in range(counts[lvl]):
                build(lvl - 1)
            if remainders[lvl] != 0:
                build(lvl - 2)

    build(level)

    # Normalise the necklace: rotate so step 0 is an onset.
    first = steps.index(True)
    return steps[first:] + steps[:first]


def euclidean(k: int, n: int, rotate: int = 0) -> Pattern:
    """Euclidean rhythm E(k, n) as a :class:`Pattern`, optionally rotated."""
    return Pattern(bjorklund(k, n)).rotate(rotate)


def is_maximally_even(pattern: Pattern) -> bool:
    """True when inter-onset intervals differ by at most one step."""
    gaps = pattern.intervals()
    if len(gaps) < 2:
        return True
    return max(gaps) - min(gaps) <= 1
