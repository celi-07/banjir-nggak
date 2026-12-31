import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pipeline"))
import build  # noqa: E402
import tides  # noqa: E402


def box(west, south, east, north):
    return [(west, south), (east, south), (east, north), (west, north)]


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

    def test_only_the_sea_is_coast(self):
        # In hundredths of a degree. The four regencies leave a hole between them: the lake, with an
        # island in it.
        shapes = {
            "west": box(0, 0, 100, 300),
            "east": box(200, 0, 300, 300),
            "south": box(100, 0, 200, 100),
            "north": box(100, 200, 200, 300)[::-1],  # starts at the sea, not the lake
            "city": box(10, 130, 30, 150),
            "island": box(140, 140, 160, 160),
        }
        unit = build.SCALE // 100
        regencies = [
            {
                "rings": [[(x * unit, y * unit) for x, y in ring]],
                "rainPoint": [ring[0][1] / 100, ring[0][0] / 100],
            }
            for ring in shapes.values()
        ]

        def near(borders):
            return {i for m in tides.coasts(regencies, borders).values() for i, _, _ in m}

        # The city, and the island in the lake, are not at the sea.
        self.assertEqual(near([]), {0, 1, 2, 3})
        # With another country in the west, only the regency there loses its coast.
        border = {"type": "LineString", "coordinates": [[0.02, -1], [0.02, 4]]}
        self.assertEqual(near([border]), {1, 2, 3})

    def test_saved_tides_leave_out_inland_cities(self):
        regencies = build.load_gz(build.BASE / "national.json.gz")["regencies"]
        _, km = tides.daily_high(len(regencies), 10)
        far = {r["name"]: k for r, k in zip(regencies, km)}
        for name in ("Malang", "Sukabumi", "Magelang", "Bukittinggi", "Mojokerto", "Salatiga"):
            self.assertEqual(far["Kota " + name], np.inf, name)
        self.assertEqual(far["Kabupaten Samosir"], np.inf)  # an island in Lake Toba
        # Its nearest land outside Indonesia is Timor-Leste, not the sea.
        self.assertGreater(far["Kabupaten Belu"], 10)
        for name in ("Semarang", "Makassar", "Tegal", "Jakarta Utara"):
            self.assertLess(far["Kota " + name], 10, name)


if __name__ == "__main__":
    unittest.main()
