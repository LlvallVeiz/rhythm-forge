import unittest

from rhythm_forge.euclid import bjorklund, euclidean, is_maximally_even
from rhythm_forge.pattern import Pattern


class TestBjorklund(unittest.TestCase):
    def test_tresillo(self):
        self.assertEqual(str(euclidean(3, 8)), "x..x..x.")

    def test_cinquillo(self):
        self.assertEqual(str(euclidean(5, 8)), "x.xx.xx.")

    def test_bossa_necklace(self):
        self.assertEqual(str(euclidean(5, 16)), "x..x..x..x..x...")

    def test_seven_sixteen(self):
        self.assertEqual(str(euclidean(7, 16)), "x.x.x..x.x.x..x.")

    def test_more_known_patterns(self):
        self.assertEqual(str(euclidean(4, 12)), "x..x..x..x..")
        self.assertEqual(str(euclidean(2, 5)), "x.x..")
        self.assertEqual(str(euclidean(3, 7)), "x.x.x..")
        self.assertEqual(str(euclidean(5, 12)), "x.x..x.x..x.")

    def test_edge_cases(self):
        self.assertEqual(str(euclidean(0, 4)), "....")
        self.assertEqual(str(euclidean(4, 4)), "xxxx")
        self.assertEqual(str(euclidean(1, 4)), "x...")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            bjorklund(5, 4)
        with self.assertRaises(ValueError):
            bjorklund(1, 0)
        with self.assertRaises(ValueError):
            bjorklund(-1, 8)

    def test_maximal_evenness_property(self):
        for n in range(1, 25):
            for k in range(0, n + 1):
                pattern = euclidean(k, n)
                self.assertEqual(len(pattern), n)
                self.assertEqual(pattern.onset_count, k)
                self.assertTrue(is_maximally_even(pattern), f"E({k},{n})")
                gaps = pattern.intervals()
                if gaps:
                    self.assertEqual(sum(gaps), n)
                    self.assertLessEqual(max(gaps) - min(gaps), 1)

    def test_rotation_convention(self):
        # rotate=1 moves every onset one step later.
        self.assertEqual(str(euclidean(3, 8, rotate=1)), ".x..x..x")
        self.assertEqual(str(euclidean(3, 8, rotate=-1)), "..x..x.x")
        self.assertEqual(euclidean(3, 8, rotate=8), euclidean(3, 8))

    def test_starts_on_onset(self):
        for n in range(2, 20):
            for k in range(1, n):
                self.assertTrue(euclidean(k, n)[0], f"E({k},{n})")


class TestPattern(unittest.TestCase):
    def test_parse_and_format(self):
        pattern = Pattern.from_string("x..x | ..x.")
        self.assertEqual(str(pattern), "x..x..x.")
        self.assertEqual(pattern.onset_indices(), [0, 3, 6])

    def test_parse_rejects_garbage(self):
        with self.assertRaises(ValueError):
            Pattern.from_string("x..q")
        with self.assertRaises(ValueError):
            Pattern.from_string("")

    def test_density(self):
        self.assertAlmostEqual(Pattern.from_string("x..x..x.").density, 3 / 8)
        self.assertEqual(Pattern.from_string("....").density, 0.0)

    def test_rotate(self):
        pattern = Pattern.from_string("x...")
        self.assertEqual(str(pattern.rotate(1)), ".x..")
        self.assertEqual(str(pattern.rotate(-1)), "...x")
        self.assertEqual(pattern.rotate(4), pattern)

    def test_complement(self):
        pattern = Pattern.from_string("x..x..x.")
        self.assertEqual(str(pattern.complement()), ".xx.xx.x")
        self.assertAlmostEqual(
            pattern.density + pattern.complement().density, 1.0)
        self.assertEqual(pattern.complement().complement(), pattern)

    def test_retrograde(self):
        pattern = Pattern.from_string("x..x....")
        self.assertEqual(str(pattern.retrograde()), "....x..x")
        self.assertEqual(pattern.retrograde().retrograde(), pattern)

    def test_concat_and_repeat(self):
        pattern = Pattern.from_string("x.") + Pattern.from_string("..x")
        self.assertEqual(str(pattern), "x...x")
        self.assertEqual(str(Pattern.from_string("x.").repeat(3)), "x.x.x.")

    def test_overlay_lcm(self):
        a = Pattern.from_string("x.")    # length 2
        b = Pattern.from_string("x..")   # length 3 -> LCM 6
        self.assertEqual(str(a.overlay(b, "or")), "x.xxx.")
        self.assertEqual(str(a.overlay(b, "and")), "x.....")
        self.assertEqual(str(a.overlay(b, "xor")), "..xxx.")

    def test_overlay_bad_op(self):
        with self.assertRaises(ValueError):
            Pattern.from_string("x.").overlay(Pattern.from_string("x."), "nand")

    def test_intervals_and_histogram(self):
        tresillo = Pattern.from_string("x..x..x.")
        self.assertEqual(tresillo.intervals(), [3, 3, 2])
        self.assertEqual(tresillo.interval_histogram(), {2: 1, 3: 2})
        self.assertEqual(Pattern.from_string("....").intervals(), [])
        self.assertEqual(Pattern.from_string("x...").intervals(), [4])

    def test_evenness(self):
        self.assertEqual(Pattern.from_string("x.x.x.x.").evenness(), 1.0)
        clustered = Pattern.from_string("xxx.....").evenness()
        self.assertLess(clustered, euclidean(3, 8).evenness())
        self.assertTrue(0.0 <= clustered <= 1.0)

    def test_canonical_and_rotation_equivalence(self):
        tresillo = Pattern.from_string("x..x..x.")
        self.assertTrue(tresillo.is_rotation_of(tresillo.rotate(3)))
        self.assertFalse(tresillo.is_rotation_of(Pattern.from_string("x.xx.xx.")))
        self.assertEqual(tresillo.canonical(), tresillo.rotate(5).canonical())

    def test_visualize_and_circular(self):
        text = Pattern.from_string("x..x..x.").visualize()
        self.assertIn("|x..x|..x.|", text)
        circular = Pattern.from_string("x..x..x.").circular()
        self.assertEqual(circular.count("x"), 3)


if __name__ == "__main__":
    unittest.main()
