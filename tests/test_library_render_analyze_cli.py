import contextlib
import io
import math
import os
import struct
import tempfile
import unittest
import wave

from rhythm_forge.analyze import estimate_bpm, quantize
from rhythm_forge.cli import main
from rhythm_forge.library import get, list_rhythms
from rhythm_forge.pattern import Pattern
from rhythm_forge.poly import against
from rhythm_forge.render import (render_pattern, render_polyrhythm,
                                 synth_voice, write_wav)

EXPECTED_LIBRARY = {
    "tresillo": "x..x..x.",
    "cinquillo": "x.xx.xx.",
    "son-clave-3-2": "x..x..x...x.x...",
    "son-clave-2-3": "..x.x...x..x..x.",
    "rumba-clave-3-2": "x..x...x..x.x...",
    "rumba-clave-2-3": "..x.x...x..x...x",
    "bossa-nova-clave": "x..x..x...x..x..",
    "aksak-2-2-3": "x.x.x..",
    "aksak-2-3-2": "x.x..x.",
    "aksak-3-2-2": "x..x.x.",
    "four-on-the-floor": "x...x...x...x...",
    "offbeat-hat": "..x...x...x...x.",
}


class TestLibrary(unittest.TestCase):
    def test_exact_patterns(self):
        for name, expected in EXPECTED_LIBRARY.items():
            self.assertEqual(str(get(name).pattern), expected, name)

    def test_clave_onset_counts_and_length(self):
        for name in ("son-clave-3-2", "son-clave-2-3", "rumba-clave-3-2",
                     "rumba-clave-2-3", "bossa-nova-clave"):
            rhythm = get(name)
            self.assertEqual(len(rhythm.pattern), 16, name)
            self.assertEqual(rhythm.pattern.onset_count, 5, name)

    def test_clave_directions_are_rotations(self):
        self.assertTrue(get("son-clave-3-2").pattern.is_rotation_of(
            get("son-clave-2-3").pattern))
        self.assertTrue(get("rumba-clave-3-2").pattern.is_rotation_of(
            get("rumba-clave-2-3").pattern))

    def test_aksak_lengths(self):
        for name in ("aksak-2-2-3", "aksak-2-3-2", "aksak-3-2-2"):
            self.assertEqual(len(get(name).pattern), 7)

    def test_lookup_normalisation_and_unknown(self):
        self.assertEqual(get("Son Clave 3-2").name, "son-clave-3-2")
        with self.assertRaises(KeyError):
            get("not-a-rhythm")
        self.assertEqual(len(list_rhythms()), len(EXPECTED_LIBRARY))


class TestRender(unittest.TestCase):
    def test_voices(self):
        for voice in ("click", "kick", "hat", "snare"):
            samples = synth_voice(voice, seed=7)
            self.assertGreater(len(samples), 1000, voice)
            self.assertGreater(max(abs(s) for s in samples), 0.1, voice)
        self.assertEqual(synth_voice("hat", seed=3), synth_voice("hat", seed=3))
        with self.assertRaises(ValueError):
            synth_voice("cowbell")

    def test_render_pattern_shape_and_peak(self):
        samples, info = render_pattern(Pattern.from_string("x..x..x."),
                                       bpm=120, bars=2, steps_per_beat=2)
        # 16 eighth-note steps at 120 BPM = 4.0 s + 0.25 s tail.
        self.assertAlmostEqual(info.duration_seconds, 4.25, places=3)
        self.assertEqual(info.events, 6)
        peak = max(abs(s) for s in samples)
        self.assertLessEqual(peak, 0.89 + 1e-9)   # normalised, no clipping
        self.assertGreater(peak, 0.5)             # ...but not silent
        rms = math.sqrt(sum(s * s for s in samples) / len(samples))
        self.assertGreater(rms, 0.01)

    def test_wav_round_trip(self):
        samples, info = render_pattern(Pattern.from_string("x..x..x."),
                                       bpm=120, bars=1, steps_per_beat=2,
                                       voice="kick")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tresillo.wav")
            write_wav(path, samples, info.sample_rate)
            with wave.open(path, "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 44100)
                self.assertEqual(wav.getnframes(), info.frames)
                raw = wav.readframes(info.frames)
        values = struct.unpack(f"<{info.frames}h", raw)
        self.assertGreater(max(abs(v) for v in values), 10000)
        self.assertLessEqual(max(abs(v) for v in values), 32767)

    def test_render_polyrhythm(self):
        samples, info = render_polyrhythm(against(3, 4), bpm=120, bars=1)
        self.assertEqual(info.events, 7)  # 3 + 4 hits on the 12-step grid
        # One shared 4-beat bar at 120 BPM = 2.0 s + 0.25 s tail.
        self.assertAlmostEqual(info.duration_seconds, 2.25, places=3)
        self.assertLessEqual(max(abs(s) for s in samples), 0.89 + 1e-9)

    def test_swing_changes_timing_not_length(self):
        pattern = Pattern.from_string("xxxxxxxx")  # offbeats present
        straight, _ = render_pattern(pattern, swing=0.5)
        swung, _ = render_pattern(pattern, swing=0.75)
        self.assertEqual(len(straight), len(swung))
        self.assertNotEqual(straight, swung)


class TestAnalyze(unittest.TestCase):
    def test_estimate_bpm_from_eighths(self):
        onsets = [i * 0.25 for i in range(8)]  # eighth notes at 120 BPM
        self.assertAlmostEqual(estimate_bpm(onsets, steps_per_beat=2), 120.0)

    def test_estimate_bpm_median_robust_to_missing_hit(self):
        onsets = [0.0, 0.5, 1.0, 2.0, 2.5, 3.0]  # one beat missing at 1.5
        self.assertAlmostEqual(estimate_bpm(onsets, steps_per_beat=1), 120.0)

    def test_estimate_bpm_folding(self):
        slow = [0.0, 2.0, 4.0, 6.0]  # 30 BPM pulse -> folded to 60
        self.assertAlmostEqual(estimate_bpm(slow, steps_per_beat=1), 60.0)
        self.assertAlmostEqual(
            estimate_bpm(slow, steps_per_beat=1, fold=False), 30.0)

    def test_quantize_exact_grid(self):
        onsets = [step * 0.125 for step in (0, 3, 6, 8, 11, 14)]
        result = quantize(onsets, bpm=120, steps_per_beat=4)
        self.assertEqual(result.step_indices, [0, 3, 6, 8, 11, 14])
        self.assertAlmostEqual(result.max_abs_error_ms, 0.0)

    def test_quantize_error_stats(self):
        onsets = [0.010, 0.375 - 0.020, 0.75 + 0.005]  # +10, -20, +5 ms
        result = quantize(onsets, bpm=120, steps_per_beat=4, origin=0.0)
        self.assertEqual(result.step_indices, [0, 3, 6])
        self.assertAlmostEqual(result.mean_abs_error_ms, 35 / 3, places=6)
        self.assertAlmostEqual(result.max_abs_error_ms, 20.0, places=6)

    def test_quantize_estimates_bpm_when_omitted(self):
        onsets = [i * 0.25 for i in range(6)]
        result = quantize(onsets, steps_per_beat=2)
        self.assertAlmostEqual(result.bpm, 120.0)


def run_cli(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue()


class TestCli(unittest.TestCase):
    def test_euclid_command(self):
        code, out = run_cli(["euclid", "3", "8"])
        self.assertEqual(code, 0)
        self.assertIn("|x..x|..x.|", out)

    def test_pattern_overlay_command(self):
        code, out = run_cli(["pattern", "x.", "--overlay", "x..", "--op", "or"])
        self.assertEqual(code, 0)
        self.assertIn("|x.xx|x.|", out)

    def test_poly_command(self):
        code, out = run_cli(["poly", "3,4"])
        self.assertEqual(code, 0)
        self.assertIn("grid 12 steps", out)
        self.assertIn("coincidences at [0]", out)

    def test_library_commands(self):
        code, out = run_cli(["library"])
        self.assertEqual(code, 0)
        self.assertIn("son-clave-3-2", out)
        code, out = run_cli(["library", "tresillo"])
        self.assertEqual(code, 0)
        self.assertIn("|x..x|..x.|", out)

    def test_tempo_command(self):
        code, out = run_cli(["tempo", "--bpm", "120"])
        self.assertEqual(code, 0)
        self.assertIn("500.00 ms/beat", out)

    def test_analyze_command(self):
        code, out = run_cli(["analyze", "0,0.25,0.5,0.75",
                             "--steps-per-beat", "2"])
        self.assertEqual(code, 0)
        self.assertIn("bpm 120.00", out)

    def test_render_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.wav")
            code, out = run_cli(["render", "--euclid", "3,8", "--out", path,
                                 "--bars", "1"])
            self.assertEqual(code, 0)
            self.assertIn("wrote", out)
            with wave.open(path, "rb") as wav:
                self.assertGreater(wav.getnframes(), 0)

    def test_bad_input_returns_error_code(self):
        code, _ = run_cli(["euclid", "9", "8"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
