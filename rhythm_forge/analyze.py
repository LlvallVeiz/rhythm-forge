"""Analyse performed onset times: estimate tempo, quantize to a grid."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


@dataclass(frozen=True)
class QuantizeResult:
    bpm: float
    steps_per_beat: int
    step_seconds: float
    origin: float                    # time of grid step 0
    step_indices: list[int]          # nearest grid step per onset
    quantized_times: list[float]
    errors_ms: list[float]           # signed: performed - quantized
    mean_abs_error_ms: float
    max_abs_error_ms: float
    rms_error_ms: float


def _check_onsets(onsets: list[float]) -> list[float]:
    times = sorted(float(t) for t in onsets)
    if len(times) < 2:
        raise ValueError("need at least two onset times")
    if any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("onset times must be distinct")
    return times


def estimate_bpm(onsets: list[float], steps_per_beat: int = 1,
                 fold: bool = True) -> float:
    """Estimate BPM from onset times in seconds.

    The median inter-onset interval is taken as one grid step (median,
    not mean, so a missing or extra hit does not wreck the estimate);
    ``steps_per_beat`` says how many such steps make a beat -- pass 2 if
    the onsets are eighth notes, 4 for sixteenths, 1 if they fall on
    beats.  With ``fold=True`` (default) the result is folded by octaves
    into the conventional 40-240 BPM range, since a bare pulse train is
    genuinely ambiguous by factors of two.
    """
    if steps_per_beat < 1:
        raise ValueError("steps_per_beat must be >= 1")
    times = _check_onsets(onsets)
    iois = [b - a for a, b in zip(times, times[1:])]
    step = statistics.median(iois)
    bpm = 60.0 / (step * steps_per_beat)
    if fold:
        while bpm < 40.0:
            bpm *= 2.0
        while bpm > 240.0:
            bpm /= 2.0
    return bpm


def quantize(onsets: list[float], bpm: float | None = None,
             steps_per_beat: int = 4,
             origin: float | None = None) -> QuantizeResult:
    """Snap onset times to the nearest step of a tempo grid.

    If ``bpm`` is omitted it is estimated from the onsets (treating the
    median interval as one step).  ``origin`` is the time of step 0 and
    defaults to the first onset.  Error statistics are in milliseconds;
    a tight performance quantizes with mean absolute error under ~15 ms.
    """
    times = _check_onsets(onsets)
    if steps_per_beat < 1:
        raise ValueError("steps_per_beat must be >= 1")
    if bpm is None:
        bpm = estimate_bpm(times, steps_per_beat=steps_per_beat, fold=False)
    if bpm <= 0:
        raise ValueError("bpm must be positive")
    step_seconds = 60.0 / bpm / steps_per_beat
    origin = times[0] if origin is None else float(origin)

    indices, quantized, errors = [], [], []
    for t in times:
        index = round((t - origin) / step_seconds)
        snapped = origin + index * step_seconds
        indices.append(index)
        quantized.append(snapped)
        errors.append((t - snapped) * 1000.0)

    abs_errors = [abs(e) for e in errors]
    return QuantizeResult(
        bpm=bpm,
        steps_per_beat=steps_per_beat,
        step_seconds=step_seconds,
        origin=origin,
        step_indices=indices,
        quantized_times=quantized,
        errors_ms=errors,
        mean_abs_error_ms=statistics.fmean(abs_errors),
        max_abs_error_ms=max(abs_errors),
        rms_error_ms=math.sqrt(statistics.fmean([e * e for e in errors])),
    )
