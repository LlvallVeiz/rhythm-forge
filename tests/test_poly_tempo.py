import unittest

from rhythm_forge.pattern import Pattern
from rhythm_forge.poly import Layer, Polyrhythm, against
from rhythm_forge.tempo import (bar_duration_seconds, bpm_from_ms_per_beat,
                                bpm_from_step_ms, humanize, ms_per_beat,
                                ms_per_step, steps_per_bar, swing_times)


class TestPolyrhythm(unittest.TestCase):
    def test_three_against_four(self):
        poly = against(3, 4)
        self.assertEqual(poly.grid_length, 12)
        self.assertEqual(poly.coincidences(), [0])
        self.assertEqual(poly.full_coincidences(), [0])
        self.assertEqual(str(poly.expanded(poly.layers[0])), "x...x...x...")
        self.assertEqual(str(poly.expanded(poly.layers[1])), "x..x..x..x..")
        self.assertEqual(poly.combined().onset_count, 6)

    def test_five_against_four(self):
        poly = against(5, 4)
        self.assertEqual(poly.grid_length, 20)
        self.assertEqual(poly.coincidences(), [0])

    def test_pattern_layers_coincide(self):
        poly = Polyrhythm([
            Layer("a", Pattern.from_string("x..x")),
            Layer("b", Pattern.from_string("x.x.")),
        ])
        self.assertEqual(poly.grid_length, 4)
        self.assertEqual(poly.coincidences(), [0])
        self.assertEqual(str(poly.combined()), "x.xx")

    def test_coincidence_min_layers(self):
        poly = Polyrhythm([
            Layer("a", Pattern.from_string("xx..")),
            Layer("b", Pattern.from_string("xx..")),
            Layer("c", Pattern.from_string("x...")),
        ])
        self.assertEqual(poly.coincidences(min_layers=2), [0, 1])
        self.assertEqual(poly.full_coincidences(), [0])

    def test_render_ascii(self):
        text = against(3, 4).render_ascii()
        self.assertIn("x...x...x...", text)
        self.assertIn("^ = coincidence", text)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Polyrhythm([Layer("a", Pattern.from_string("x."))])
        with self.assertRaises(ValueError):
            against(0, 4)


class TestTempo(unittest.TestCase):
    def test_ms_per_beat(self):
        self.assertEqual(ms_per_beat(120), 500.0)
        self.assertEqual(ms_per_beat(60), 1000.0)
        self.assertAlmostEqual(bpm_from_ms_per_beat(500), 120.0)

    def test_ms_per_step(self):
        self.assertEqual(ms_per_step(120, steps_per_beat=4), 125.0)
        self.assertEqual(ms_per_step(120, steps_per_beat=2), 250.0)
        self.assertAlmostEqual(bpm_from_step_ms(125, steps_per_beat=4), 120.0)

    def test_steps_per_bar(self):
        self.assertEqual(steps_per_bar(4, 4, subdivision=16), 16)
        self.assertEqual(steps_per_bar(3, 4, subdivision=8), 6)
        self.assertEqual(steps_per_bar(6, 8, subdivision=16), 12)
        self.assertEqual(steps_per_bar(7, 8, subdivision=8), 7)
        with self.assertRaises(ValueError):
            steps_per_bar(1, 3, subdivision=16)

    def test_bar_duration(self):
        self.assertEqual(bar_duration_seconds(120, 4, 4), 2.0)
        self.assertEqual(bar_duration_seconds(120, 3, 4), 1.5)
        self.assertEqual(bar_duration_seconds(60, 6, 8), 3.0)

    def test_swing_straight(self):
        self.assertEqual(swing_times(4, 120, steps_per_beat=2, swing=0.5),
                         [0.0, 0.25, 0.5, 0.75])

    def test_swing_hard_shuffle(self):
        times = swing_times(4, 120, steps_per_beat=2, swing=0.75)
        self.assertEqual(times, [0.0, 0.375, 0.5, 0.875])

    def test_swing_monotonic_and_pair_starts_fixed(self):
        for swing in (0.5, 0.6, 2 / 3, 0.75):
            times = swing_times(32, 140, steps_per_beat=4, swing=swing)
            self.assertTrue(all(b > a for a, b in zip(times, times[1:])))
            # Even steps never move: pair starts stay on the straight grid.
            step = 60 / 140 / 4
            for i in range(0, 32, 2):
                self.assertAlmostEqual(times[i], i * step)

    def test_swing_range_validated(self):
        with self.assertRaises(ValueError):
            swing_times(4, 120, swing=0.4)
        with self.assertRaises(ValueError):
            swing_times(4, 120, swing=0.9)

    def test_humanize_bounded_and_seeded(self):
        times = [i * 0.25 for i in range(16)]
        a = humanize(times, amount_ms=10, seed=42)
        b = humanize(times, amount_ms=10, seed=42)
        self.assertEqual(a, b)  # reproducible
        for original, jittered in zip(times, a):
            self.assertLessEqual(abs(jittered - original), 0.0101)
        self.assertTrue(all(y > x for x, y in zip(a, a[1:])))

    def test_humanize_zero_amount(self):
        times = [0.0, 0.5, 1.0]
        self.assertEqual(humanize(times, amount_ms=0, seed=1), times)


if __name__ == "__main__":
    unittest.main()
