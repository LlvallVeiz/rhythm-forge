"""Render patterns to 16-bit PCM WAV with from-scratch synthesis.

Voices (all synthesised sample by sample, no audio files involved):

* ``click`` -- short sine burst (2 kHz) with exponential decay.
* ``kick``  -- sine whose pitch drops 150 Hz -> 50 Hz under an
  exponential decay envelope, the classic analogue kick recipe.
* ``hat``   -- white-noise burst, crudely high-passed by differencing
  successive samples, with a fast decay.
* ``snare`` -- noise burst plus a 190 Hz body tone.

Mixing is float; the final mix is peak-normalised to 0.89 so the 16-bit
output never clips, however many layers coincide.
"""

from __future__ import annotations

import math
import random
import struct
import wave
from dataclasses import dataclass

from .pattern import Pattern
from .poly import Polyrhythm
from .tempo import seconds_per_step, swing_times

VOICES = ("click", "kick", "hat", "snare")
_LAYER_VOICES = ("kick", "hat", "click", "snare")
_PEAK = 0.89
_TAIL_SECONDS = 0.25


@dataclass(frozen=True)
class RenderInfo:
    sample_rate: int
    frames: int
    duration_seconds: float
    events: int
    peak_before_normalize: float


def _envelope(i: int, sample_rate: int, decay_seconds: float) -> float:
    return math.exp(-i / (decay_seconds * sample_rate))


def synth_voice(voice: str, sample_rate: int = 44100,
                velocity: float = 1.0, seed: int = 0) -> list[float]:
    """One hit of ``voice`` as float samples in [-1, 1] (before velocity)."""
    if voice not in VOICES:
        raise ValueError(f"unknown voice {voice!r}; choose from {VOICES}")
    rng = random.Random(seed)
    if voice == "click":
        n = int(0.05 * sample_rate)
        return [velocity * math.sin(2 * math.pi * 2000 * i / sample_rate)
                * _envelope(i, sample_rate, 0.012) for i in range(n)]
    if voice == "kick":
        n = int(0.30 * sample_rate)
        out, phase = [], 0.0
        for i in range(n):
            freq = 50.0 + 100.0 * math.exp(-i / (0.03 * sample_rate))
            phase += 2 * math.pi * freq / sample_rate
            out.append(velocity * math.sin(phase)
                       * _envelope(i, sample_rate, 0.09))
        return out
    if voice == "hat":
        n = int(0.08 * sample_rate)
        out, prev = [], 0.0
        for i in range(n):
            noise = rng.uniform(-1.0, 1.0)
            out.append(velocity * 0.6 * (noise - prev)
                       * _envelope(i, sample_rate, 0.02))
            prev = noise
        return out
    # snare
    n = int(0.18 * sample_rate)
    return [velocity * (0.7 * rng.uniform(-1.0, 1.0)
                        * _envelope(i, sample_rate, 0.045)
                        + 0.5 * math.sin(2 * math.pi * 190 * i / sample_rate)
                        * _envelope(i, sample_rate, 0.06))
            for i in range(n)]


def _mix_events(events: list[tuple[float, str, float]],
                total_seconds: float,
                sample_rate: int) -> tuple[list[float], float]:
    """Sum (time, voice, velocity) events into a normalised sample buffer."""
    frames = int(math.ceil(total_seconds * sample_rate))
    buffer = [0.0] * frames
    for number, (when, voice, velocity) in enumerate(events):
        hit = synth_voice(voice, sample_rate, velocity, seed=number)
        start = int(round(when * sample_rate))
        for j, sample in enumerate(hit):
            if 0 <= start + j < frames:
                buffer[start + j] += sample
    peak = max((abs(s) for s in buffer), default=0.0)
    if peak > 0:
        scale = _PEAK / peak
        buffer = [s * scale for s in buffer]
    return buffer, peak


def _pattern_events(pattern: Pattern, bpm: float, bars: int,
                    steps_per_beat: int, swing: float, voice: str,
                    accent_downbeat: bool) -> list[tuple[float, str, float]]:
    n_steps = len(pattern) * bars
    times = swing_times(n_steps, bpm, steps_per_beat, swing)
    events = []
    for i, when in enumerate(times):
        if pattern[i % len(pattern)]:
            downbeat = i % len(pattern) == 0
            velocity = 1.0 if (downbeat and accent_downbeat) else 0.75
            events.append((when, voice, velocity))
    return events


def render_pattern(pattern: Pattern, bpm: float = 120.0, bars: int = 4,
                   steps_per_beat: int = 2, swing: float = 0.5,
                   voice: str = "click", accent_downbeat: bool = True,
                   sample_rate: int = 44100) -> tuple[list[float], RenderInfo]:
    """Render one pattern repeated for ``bars`` cycles.

    One cycle of the pattern is one "bar" here; ``steps_per_beat`` sets
    the grid (2 = eighth notes, so an 8-step tresillo at 120 BPM lasts
    2 seconds per bar).
    """
    if bars < 1:
        raise ValueError("bars must be >= 1")
    events = _pattern_events(pattern, bpm, bars, steps_per_beat, swing,
                             voice, accent_downbeat)
    total = (len(pattern) * bars * seconds_per_step(bpm, steps_per_beat)
             + _TAIL_SECONDS)
    samples, peak = _mix_events(events, total, sample_rate)
    return samples, RenderInfo(sample_rate, len(samples),
                               len(samples) / sample_rate, len(events), peak)


def render_polyrhythm(poly: Polyrhythm, bpm: float = 120.0, bars: int = 2,
                      beats_per_bar: int = 4, swing: float = 0.5,
                      sample_rate: int = 44100
                      ) -> tuple[list[float], RenderInfo]:
    """Render every layer over the LCM grid, one voice per layer.

    All layers span the same bar of ``beats_per_bar`` beats, so one grid
    step lasts ``beats_per_bar * 60 / bpm / grid_length`` seconds --
    that is what makes 3 against 4 a polyrhythm rather than two loops
    of different lengths.  Layers without an explicit voice cycle
    through kick/hat/click/snare.  ``bars`` counts full bar cycles.
    Swing, if used, applies to consecutive grid-step pairs.
    """
    if bars < 1 or beats_per_bar < 1:
        raise ValueError("bars and beats_per_bar must be >= 1")
    grid = poly.grid_length
    grid_step = beats_per_bar * 60.0 / bpm / grid
    # Reuse swing_times by expressing the grid step as a subdivision:
    # swing_times(n, bpm', 1) with bpm' chosen so 60/bpm' == grid_step.
    times = swing_times(grid * bars, 60.0 / grid_step, 1, swing)
    events: list[tuple[float, str, float]] = []
    for layer_index, layer in enumerate(poly.layers):
        voice = layer.voice or _LAYER_VOICES[layer_index % len(_LAYER_VOICES)]
        expanded = poly.expanded(layer)
        for i, when in enumerate(times):
            if expanded[i % grid]:
                events.append((when, voice, 0.9 if i % grid == 0 else 0.7))
    total = grid * bars * grid_step + _TAIL_SECONDS
    samples, peak = _mix_events(events, total, sample_rate)
    return samples, RenderInfo(sample_rate, len(samples),
                               len(samples) / sample_rate, len(events), peak)


def write_wav(path: str, samples: list[float], sample_rate: int = 44100) -> None:
    """Write float samples as a mono 16-bit PCM WAV file."""
    frames = b"".join(
        struct.pack("<h", max(-32768, min(32767, round(s * 32767))))
        for s in samples)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(frames)


def render_pattern_to_wav(path: str, pattern: Pattern, **kwargs) -> RenderInfo:
    samples, info = render_pattern(pattern, **kwargs)
    write_wav(path, samples, info.sample_rate)
    return info
