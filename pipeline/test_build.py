import gzip
import json
import pathlib
import tempfile
import unittest

import build


class Geometry(unittest.TestCase):
    def test_inside(self):
        square = [[(0, 0), (10, 0), (10, 10), (0, 10)]]
        self.assertTrue(build.inside(5, 5, square))
        self.assertFalse(build.inside(15, 5, square))

    def test_inner_point_of_a_u_shape_is_inside(self):
        u = [[(0, 0), (30, 0), (30, 30), (20, 30), (20, 10), (10, 10), (10, 30), (0, 30)]]
        self.assertTrue(build.inside(*build.inner_point(u), u))

    def test_neighbours_keep_the_same_shared_border(self):
        wiggle = [(100, y) if y % 20 else (101, y) for y in range(0, 101, 10)]
        left = [(0, 0)] + wiggle + [(0, 100)]
        right = [(200, 100)] + wiggle[::-1] + [(200, 0)]
        (a,), (b,) = build.simplify_together([[left], [right]], 5)
        self.assertEqual({p for p in a if p[0] in (100, 101)}, {p for p in b if p[0] in (100, 101)})
        self.assertLess(len(a), len(left))


class Areas(unittest.TestCase):
    REGENCY = [[(0, 0), (100, 0), (100, 100), (0, 100)]]
    CITY = [[(40, 40), (60, 40), (60, 60), (40, 60)]]

    def at(self, x, y, near=0):
        return build.Finder([self.REGENCY, self.CITY], near).at(y / build.SCALE, x / build.SCALE)

    def test_a_city_inside_a_regency_wins(self):
        self.assertEqual((self.at(50, 50), self.at(10, 10)), (1, 0))

    def test_a_point_just_outside_takes_the_nearest_area(self):
        self.assertEqual(
            (self.at(105, 50), self.at(105, 50, near=10), self.at(150, 50, near=10)),
            (None, 0, None),
        )


class OlderFloodsCountLess(unittest.TestCase):
    def test_same_total_but_newer_floods_weigh_more(self):
        old, new = build.per_year([[10, 0, 0, 0], [0, 0, 0, 10], [5, 10, 10, 5]], 1.5)[:2]
        self.assertGreater(new, 2 * old)

    def test_one_half_life_halves_the_weight(self):
        two_years_ago, last_year = build.per_year([[10, 0, 0], [0, 0, 10], [0, 10, 0]], 2)[:2]
        self.assertAlmostEqual(two_years_ago * 2, last_year)

    def test_more_news_in_one_year_does_not_make_places_worse(self):
        few, many = build.per_year([[1, 5], [1, 5]], 1.5), build.per_year([[100, 5], [100, 5]], 1.5)
        self.assertEqual(few, many)


class SafetyChecks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(setattr, build, "OUT", build.OUT)
        build.OUT = pathlib.Path(self.folder.name)
        (build.OUT / "dataset.json.gz").write_bytes(
            gzip.compress(json.dumps(self.data(100, 100)).encode())
        )

    @staticmethod
    def data(events, reports):
        return {
            "years": [2018],
            "areas": [{"kind": "kelurahan", "years": [events]}],
            "reports": [{}] * reports,
            "news": [[]] * 100,
        }

    def test_normal_update_passes(self):
        build.compare_with_last(self.data(101, 104))

    def test_missing_events_are_refused(self):
        with self.assertRaises(build.BadData):
            build.compare_with_last(self.data(60, 104))

    def test_missing_reports_are_refused(self):
        with self.assertRaises(build.BadData):
            build.compare_with_last(self.data(101, 50))


if __name__ == "__main__":
    unittest.main()
