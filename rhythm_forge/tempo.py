"""Tempo, subdivision, swing and humanisation math.

Conventions: a *beat* is one quarter note at the given BPM unless stated
otherwise; a *step* is one grid position of a pattern.  ``steps_per_beat``
says how the grid subdivides the beat: 1 = quarter notes, 2 = eighth
notes, 4 = sixteenth notes.
"""

from __future__ import annotations

import random


def _check_bpm(bpm: float) -> None:
    if bpm <= 0:
        raise ValueError("bpm must be positive")


def ms_per_beat(bpm: float) -> float:
    """Milliseconds per beat (quarter note) at ``bpm``."""
    _check_bpm(bpm)
    return 60_000.0 / bpm


def bpm_from_ms_per_beat(ms: float) -> float:
    if ms <= 0:
        raise ValueError("ms must be positive")
    return 60_000.0 / ms


def seconds_per_beat(bpm: float) -> float:
    _check_bpm(bpm)
    return 60.0 / bpm


def ms_per_step(bpm: float, steps_per_beat: int = 4) -> float:
    """Milliseconds per grid step at ``bpm`` with the given subdivision."""
    if steps_per_beat < 1:
        raise ValueError("steps_per_beat must be >= 1")
    return ms_per_beat(bpm) / steps_per_beat


def seconds_per_step(bpm: float, steps_per_beat: int = 4) -> float:
    return ms_per_step(bpm, steps_per_beat) / 1000.0


def bpm_from_step_ms(step_ms: float, steps_per_beat: int = 4) -> float:
    if step_ms <= 0 or steps_per_beat < 1:
        raise ValueError("step_ms and steps_per_beat must be positive")
    return bpm_from_ms_per_beat(step_ms * steps_per_beat)


def steps_per_bar(numerator: int, denominator: int,
                  subdivision: int = 16) -> int:
    """Grid steps in one bar of ``numerator/denominator`` time.

    ``subdivision`` is the note value of one step (16 = sixteenth notes).
    Example: 4/4 at sixteenths -> 16; 3/4 at eighths -> 6; 6/8 at
    sixteenths -> 12.  Raises if the subdivision does not divide the bar
    evenly (e.g. triplet grids are a different tool).
    """
    if numerator < 1 or denominator < 1 or subdivision < 1:
        raise ValueError("time signature and subdivision must be positive")
    total = numerator * subdivision
    if total % denominator != 0:
        raise ValueError(
            f"{numerator}/{denominator} does not divide into "
            f"1/{subdivision} steps evenly")
    return total // denominator


def bar_duration_seconds(bpm: float, numerator: int = 4,
                         denominator: int = 4) -> float:
    """Duration of one bar; a beat is a quarter note (denominator 4)."""
    _check_bpm(bpm)
    beats = numerator * 4 / denominator
    return beats * seconds_per_beat(bpm)


def swing_times(n_steps: int, bpm: float, steps_per_beat: int = 4,
                swing: float = 0.5) -> list[float]:
    """Onset time (seconds) of each of ``n_steps`` grid steps, with swing.

    Swing delays every offbeat step.  Steps are paired (0,1), (2,3), ...;
    within a pair the first step lasts ``2 * swing`` step-lengths and the
    second ``2 * (1 - swing)``.  ``swing=0.5`` is straight time,
    ``swing=2/3`` is triplet swing, ``swing=0.75`` is hard shuffle.
    Pair starts stay exactly on the straight grid, so swing never drifts.
    """
    if n_steps < 0:
        raise ValueError("n_steps must be >= 0")
    if not 0.5 <= swing <= 0.75:
        raise ValueError("swing ratio must be between 0.5 and 0.75")
    step = seconds_per_step(bpm, steps_per_beat)
    times = []
    for i in range(n_steps):
        pair_start = (i // 2) * 2 * step
        times.append(pair_start if i % 2 == 0
                     else pair_start + 2 * swing * step)
    return times


def humanize(times: list[float], amount_ms: float = 8.0,
             seed: int | None = None) -> list[float]:
    """Add bounded, seeded timing jitter to onset times.

    Each time moves by at most ``amount_ms`` milliseconds (uniform
    distribution), never below 0, and the result stays strictly
    increasing so onsets cannot swap order.  The same seed always gives
    the same groove -- humanised, but reproducible.
    """
    if amount_ms < 0:
        raise ValueError("amount_ms must be >= 0")
    rng = random.Random(seed)
    amount = amount_ms / 1000.0
    out: list[float] = []
    for t in times:
        jittered = t + rng.uniform(-amount, amount)
        jittered = max(0.0, jittered)
        if out and jittered <= out[-1]:
            jittered = out[-1] + 0.001
        out.append(jittered)
    return out
