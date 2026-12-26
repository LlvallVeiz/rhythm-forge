"""Named traditional rhythm patterns.

Patterns are written on an eighth-note grid unless the description says
otherwise, starting at the barline (step 0 = beat 1).  Clave patterns
span two bars of 4/4, hence 16 eighth-note steps.  These are the
standard textbook spellings of each traditional pattern; regional
performance practice varies in accent and microtiming, not in which
steps carry onsets.
"""

from __future__ import annotations

from dataclasses import dataclass

from .pattern import Pattern


@dataclass(frozen=True)
class NamedRhythm:
    name: str
    pattern: Pattern
    grid: str          # what one step means, e.g. "eighth notes, 1 bar of 4/4"
    description: str


def _r(name: str, text: str, grid: str, description: str) -> NamedRhythm:
    return NamedRhythm(name, Pattern.from_string(text), grid, description)


_EIGHTHS_1BAR = "eighth notes, 1 bar of 4/4"
_EIGHTHS_2BAR = "eighth notes, 2 bars of 4/4"

_LIBRARY: dict[str, NamedRhythm] = {r.name: r for r in [
    _r("tresillo", "x..x..x.", _EIGHTHS_1BAR,
       "Afro-Cuban tresillo (E(3,8)): hits on 1, the 'and' of 2, and 4. "
       "The backbone of countless pop and Latin grooves."),
    _r("cinquillo", "x.xx.xx.", _EIGHTHS_1BAR,
       "Cinquillo (E(5,8)): five hits, the tresillo filled in; classic "
       "danzon and contradanza figure."),
    _r("son-clave-3-2", "x..x..x...x.x...", _EIGHTHS_2BAR,
       "Son clave, 3-2 direction: three hits in bar 1 (1, and-of-2, 4), "
       "two in bar 2 (2, 3). The organising rhythm of salsa."),
    _r("son-clave-2-3", "..x.x...x..x..x.", _EIGHTHS_2BAR,
       "Son clave, 2-3 direction: the 2-side (2, 3) first, then the "
       "3-side (1, and-of-2, 4)."),
    _r("rumba-clave-3-2", "x..x...x..x.x...", _EIGHTHS_2BAR,
       "Rumba clave, 3-2: like son clave but the third hit is delayed "
       "by one eighth (to the 'and' of 4), giving a tenser feel."),
    _r("rumba-clave-2-3", "..x.x...x..x...x", _EIGHTHS_2BAR,
       "Rumba clave, 2-3 direction, with the delayed third hit on the "
       "'and' of 4 in bar 2."),
    _r("bossa-nova-clave", "x..x..x...x..x..", _EIGHTHS_2BAR,
       "Bossa nova clave: son-clave-like figure whose last hit falls on "
       "the 'and' of 3 in bar 2, as played on rim click in bossa nova."),
    _r("aksak-2-2-3", "x.x.x..", "eighth notes, 7/8 (2+2+3)",
       "Aksak ('limping') rhythm of Balkan/Turkish music: groups of "
       "2+2+3 eighths, onsets at each group start."),
    _r("aksak-2-3-2", "x.x..x.", "eighth notes, 7/8 (2+3+2)",
       "Aksak grouping 2+3+2 eighths."),
    _r("aksak-3-2-2", "x..x.x.", "eighth notes, 7/8 (3+2+2)",
       "Aksak grouping 3+2+2 eighths."),
    _r("four-on-the-floor", "x...x...x...x...",
       "sixteenth notes, 1 bar of 4/4",
       "Disco/house kick drum on every quarter-note beat."),
    _r("offbeat-hat", "..x...x...x...x.",
       "sixteenth notes, 1 bar of 4/4",
       "Open hi-hat on every offbeat eighth -- the house-music staple "
       "that pairs with four-on-the-floor."),
]}


def list_rhythms() -> list[NamedRhythm]:
    """All named rhythms, sorted by name."""
    return [_LIBRARY[name] for name in sorted(_LIBRARY)]


def get(name: str) -> NamedRhythm:
    """Look up a rhythm by name (case-insensitive, spaces = hyphens)."""
    key = name.strip().lower().replace(" ", "-").replace("_", "-")
    try:
        return _LIBRARY[key]
    except KeyError:
        known = ", ".join(sorted(_LIBRARY))
        raise KeyError(f"unknown rhythm {name!r}; known: {known}") from None
