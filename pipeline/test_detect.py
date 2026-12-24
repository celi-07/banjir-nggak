import datetime as dt
import json
import unittest

import detect
import features

MODEL = json.loads(detect.MODEL.read_text(encoding="utf-8"))
PLACES = features.place_names(
    [{"name": "Kampung Melayu", "district": "Jatinegara", "city": "Jakarta Timur"}]
)


def report(i, text, day=4, photo="https://example.org/a.jpg", depth=50):
    return {
        "id": str(i),
        "text": text,
        "when": dt.datetime(2025, 3, day, 9, tzinfo=features.WIB),
        "lat": -6.2 - i / 10,
        "lon": 106.8,
        "photo": photo,
        "depth": depth,
        "wet": 40.0 if day == 4 else 0.0,
    }


def chances(reports, places=PLACES, jakarta=True):
    return detect.score(features.describe(reports, MODEL["usual_words"], places, jakarta), MODEL)


class Detect(unittest.TestCase):
    def test_a_real_flood_is_believed(self):
        self.assertGreater(
            chances(
                [
                    report(
                        1,
                        "Banjir di Jl Jatinegara Barat, Kampung Melayu, "
                        "air masuk rumah setinggi lutut",
                    )
                ]
            )[0],
            0.9,
        )

    def test_drills_and_tests_are_not_believed(self):
        texts = ["HKB BUDI SANTOSO", "Trainer Siti", "Test flood report 4", "#112challenge #banjir"]
        self.assertLess(
            max(
                chances([report(i, t, day=20, photo=None, depth=120) for i, t in enumerate(texts)])
            ),
            0.5,
        )

    def test_text_that_admits_it_is_made_up_counts_against_it(self):
        text = "Air sekitar 80 cm di jalan"
        self.assertLess(
            chances([report(1, text + ". laporan hanya untuk film")])[0],
            chances([report(1, text)])[0],
        )

    def test_it_works_outside_jakarta(self):
        places = features.regency_names([{"name": "Kota Semarang", "province": "Jawa Tengah"}])
        real, office = (
            chances([report(1, "Banjir di Genuk Semarang, air setinggi lutut")], places, False),
            chances([report(2, "BPBD KOTA BONTANG PUTRA PANGESTU", day=20)], places, False),
        )
        self.assertGreater(real[0], 0.9)
        self.assertLess(office[0], 0.5)

    def test_empty_text_works(self):
        self.assertTrue(0 <= chances([report(1, "")])[0] <= 1)

    def test_an_outdated_model_is_refused(self):
        with self.assertRaises(ValueError):
            detect.score([[0]], {**MODEL, "features": ["something else"]})


if __name__ == "__main__":
    unittest.main()
