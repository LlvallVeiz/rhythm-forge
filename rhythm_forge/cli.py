"""Command-line interface: ``python -m rhythm_forge <command> ...``."""

from __future__ import annotations

import argparse
import sys

from .analyze import estimate_bpm, quantize
from .euclid import euclidean
from .library import get as get_rhythm
from .library import list_rhythms
from .pattern import Pattern
from .poly import Layer, Polyrhythm
from .render import VOICES, render_pattern, render_polyrhythm, write_wav
from .tempo import bpm_from_ms_per_beat, ms_per_beat, ms_per_step


def _parse_layers(spec: str) -> Polyrhythm:
    """``3,4`` (hit counts) or ``x..x,x.x`` (patterns) -> Polyrhythm."""
    layers = []
    for i, token in enumerate(spec.split(",")):
        token = token.strip()
        if token.isdigit():
            pattern = Pattern.onsets(int(token))
            name = token
        else:
            pattern = Pattern.from_string(token)
            name = f"layer{i + 1}"
        layers.append(Layer(name, pattern))
    return Polyrhythm(layers)


def _show_pattern(pattern: Pattern, label: str = "") -> None:
    if label:
        print(label)
    print(pattern.visualize())
    print(f"onsets {pattern.onset_count}/{len(pattern)}  "
          f"density {pattern.density:.3f}  "
          f"intervals {pattern.intervals()}  "
          f"evenness {pattern.evenness():.3f}")


def _cmd_euclid(args: argparse.Namespace) -> int:
    pattern = euclidean(args.k, args.n, rotate=args.rotate)
    _show_pattern(pattern, f"E({args.k},{args.n})"
                  + (f" rotated {args.rotate}" if args.rotate else ""))
    if args.circular:
        print(pattern.circular())
    return 0


def _cmd_pattern(args: argparse.Namespace) -> int:
    pattern = Pattern.from_string(args.pattern)
    if args.rotate:
        pattern = pattern.rotate(args.rotate)
    if args.complement:
        pattern = pattern.complement()
    if args.retrograde:
        pattern = pattern.retrograde()
    if args.overlay:
        pattern = pattern.overlay(Pattern.from_string(args.overlay), args.op)
    _show_pattern(pattern)
    if args.circular:
        print(pattern.circular())
    return 0


def _cmd_poly(args: argparse.Namespace) -> int:
    poly = _parse_layers(args.layers)
    print(f"grid {poly.grid_length} steps; "
          f"coincidences at {poly.coincidences()}")
    print(poly.render_ascii())
    return 0


def _cmd_library(args: argparse.Namespace) -> int:
    if args.name:
        rhythm = get_rhythm(args.name)
        _show_pattern(rhythm.pattern, f"{rhythm.name} ({rhythm.grid})")
        print(rhythm.description)
    else:
        for rhythm in list_rhythms():
            print(f"{rhythm.name:<20} {rhythm.pattern}  {rhythm.grid}")
    return 0


def _cmd_render(args: argparse.Namespace) -> int:
    if args.poly:
        poly = _parse_layers(args.poly)
        samples, info = render_polyrhythm(
            poly, bpm=args.bpm, bars=args.bars,
            beats_per_bar=args.beats_per_bar, swing=args.swing)
    else:
        if args.euclid:
            k, n = (int(part) for part in args.euclid.split(","))
            pattern = euclidean(k, n)
        elif args.library:
            pattern = get_rhythm(args.library).pattern
        else:
            pattern = Pattern.from_string(args.pattern)
        samples, info = render_pattern(
            pattern, bpm=args.bpm, bars=args.bars,
            steps_per_beat=args.steps_per_beat, swing=args.swing,
            voice=args.voice)
    write_wav(args.out, samples, info.sample_rate)
    print(f"wrote {args.out}: {info.events} hits, "
          f"{info.duration_seconds:.2f}s, {info.sample_rate} Hz mono 16-bit")
    return 0


def _cmd_tempo(args: argparse.Namespace) -> int:
    if args.ms_per_beat is not None:
        bpm = bpm_from_ms_per_beat(args.ms_per_beat)
        print(f"{args.ms_per_beat:g} ms/beat = {bpm:.2f} BPM")
        return 0
    print(f"{args.bpm:g} BPM = {ms_per_beat(args.bpm):.2f} ms/beat, "
          f"{ms_per_step(args.bpm, args.steps_per_beat):.2f} ms/step "
          f"({args.steps_per_beat} steps/beat)")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    onsets = [float(part) for part in args.onsets.split(",")]
    bpm = args.bpm or estimate_bpm(onsets,
                                   steps_per_beat=args.steps_per_beat)
    result = quantize(onsets, bpm=bpm, steps_per_beat=args.steps_per_beat)
    print(f"bpm {result.bpm:.2f}  step {result.step_seconds * 1000:.1f} ms  "
          f"mean |error| {result.mean_abs_error_ms:.1f} ms  "
          f"max {result.max_abs_error_ms:.1f} ms")
    for onset, index, error in zip(onsets, result.step_indices,
                                   result.errors_ms):
        print(f"  {onset:8.3f}s -> step {index:3d}  ({error:+.1f} ms)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rhythm-forge",
        description="Euclidean rhythm + polyrhythm toolkit")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("euclid", help="Euclidean rhythm E(k,n)")
    p.add_argument("k", type=int)
    p.add_argument("n", type=int)
    p.add_argument("--rotate", type=int, default=0)
    p.add_argument("--circular", action="store_true")
    p.set_defaults(func=_cmd_euclid)

    p = sub.add_parser("pattern", help="show / transform a pattern")
    p.add_argument("pattern")
    p.add_argument("--rotate", type=int, default=0)
    p.add_argument("--complement", action="store_true")
    p.add_argument("--retrograde", action="store_true")
    p.add_argument("--overlay", metavar="PATTERN")
    p.add_argument("--op", choices=["or", "and", "xor"], default="or")
    p.add_argument("--circular", action="store_true")
    p.set_defaults(func=_cmd_pattern)

    p = sub.add_parser("poly", help="polyrhythm, e.g. poly 3,4 or poly x..x,x.x")
    p.add_argument("layers")
    p.set_defaults(func=_cmd_poly)

    p = sub.add_parser("library", help="list named rhythms, or show one")
    p.add_argument("name", nargs="?")
    p.set_defaults(func=_cmd_library)

    p = sub.add_parser("render", help="render a pattern/polyrhythm to WAV")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--pattern")
    source.add_argument("--euclid", metavar="K,N")
    source.add_argument("--library", metavar="NAME")
    source.add_argument("--poly", metavar="LAYERS")
    p.add_argument("--out", required=True)
    p.add_argument("--bpm", type=float, default=120.0)
    p.add_argument("--bars", type=int, default=4)
    p.add_argument("--steps-per-beat", type=int, default=2)
    p.add_argument("--beats-per-bar", type=int, default=4,
                   help="for --poly: beats in the shared bar")
    p.add_argument("--swing", type=float, default=0.5)
    p.add_argument("--voice", choices=VOICES, default="click")
    p.set_defaults(func=_cmd_render)

    p = sub.add_parser("tempo", help="BPM <-> milliseconds conversions")
    p.add_argument("--bpm", type=float, default=120.0)
    p.add_argument("--ms-per-beat", type=float)
    p.add_argument("--steps-per-beat", type=int, default=4)
    p.set_defaults(func=_cmd_tempo)

    p = sub.add_parser("analyze", help="onset times (s, comma-sep) -> BPM/grid")
    p.add_argument("onsets")
    p.add_argument("--bpm", type=float)
    p.add_argument("--steps-per-beat", type=int, default=4)
    p.set_defaults(func=_cmd_analyze)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
