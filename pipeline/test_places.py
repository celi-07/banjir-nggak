import unittest

import places


def row(name, lat=-6.1, lon=106.7, kind="historic_site", address=None, sure=0.6):
    return name, kind, sure, address, lat, lon


class Places(unittest.TestCase):
    def test_homes_and_businesses_are_left_out(self):
        for name in (
            "Rumah Nur Garden",
            "Komplek Citra 2 Blok A8 No. 23",
            "Kos Griya Indah",
            "Jual Rumah Citra Garden",
            "H26 Perum Widuri",
            "Citra",
        ):
            self.assertIsNone(places.tidy(name), name)
        self.assertEqual(places.tidy("citra garden 3, Kalideres"), "Citra Garden 3")

    def test_shops_nearby_confirm_an_estate_and_its_place(self):
        found = places.choose(
            [
                row("Citra Garden 3"),
                row("Alfamart Citra Garden 3", -6.101, 106.701, "shopping"),
                row("Bakmi", -6.102, 106.702, "restaurant", "Citra Garden III Blok A"),
            ]
        )
        self.assertEqual(found, [("Citra Garden 3", -6.101, 106.701, 3)])

    def test_another_number_is_another_estate(self):
        self.assertEqual(
            places.choose([row("Citra Garden"), row("Alfamart Citra Garden 3", kind="shopping")]),
            [],
        )

    def test_a_single_wrong_pin_elsewhere_is_dropped(self):
        found = places.choose(
            [row("Bumi Asri", -6.1 + i / 1000) for i in range(4)] + [row("Bumi Asri", -7.5, 110)]
        )
        self.assertEqual([f[3] for f in found], [4])


if __name__ == "__main__":
    unittest.main()
