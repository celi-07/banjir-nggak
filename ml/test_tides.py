import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pipeline"))
import tides  # noqa: E402


class Tides(unittest.TestCase):
    def test_a_year_of_sea_levels_gives_the_tide_in_other_years(self):
        truth = np.zeros(1 + 2 * len(tides.SPEEDS))
        truth[[0, 1, 9, 12]] = [0.8, 0.4, 0.3, 0.2]
        year = tides.cycles(np.arange(100_000, 108_000, dtype=float)) @ truth
        found = tides.fit([None if i % 50 == 0 else v for i, v in enumerate(year)], 100_000)
        other = np.arange(5_000, 6_000, dtype=float)
        np.testing.assert_allclose(
            tides.cycles(other) @ found, tides.cycles(other) @ truth, atol=1e-3
        )

    def test_the_sea_is_only_near_the_coast(self):
        high, km = tides.daily_high(514, 800)
        self.assertGreater(np.isfinite(km).sum(), 300)
        self.assertTrue((high[np.isinf(km)] == 0).all())
        self.assertAlmostEqual(float(high[np.isfinite(km)].std()), 1, places=2)


if __name__ == "__main__":
    unittest.main()
