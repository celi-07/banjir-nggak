import copy
import unittest

import risk


def model():
    return {
        "regencies": {"Kota Batam": {"chance": [0.03, 0.08, 0.2, None]}},
        "results": {
            "test": {
                "everything": {"auc": 0.83},
                "by_rain_band": [[0.015, 0.02, 9], [0.04, 0.05, 9], [0.09, 0.09, 9], [0.2, 0.2, 9]],
            }
        },
    }


class Problems(unittest.TestCase):
    def setUp(self):
        self.old, self.new = model(), copy.deepcopy(model())

    def test_a_similar_model_is_accepted(self):
        self.new["results"]["test"]["everything"]["auc"] = 0.82
        self.new["regencies"]["Kota Batam"]["chance"] = [0.04, 0.1, 0.25, 0.4]
        self.assertEqual(risk.problems(self.old, self.new), [])

    def test_a_worse_model_is_refused(self):
        self.new["results"]["test"]["everything"]["auc"] = 0.8
        self.assertIn("AUC", risk.problems(self.old, self.new)[0])

    def test_chances_that_do_not_come_true_are_refused(self):
        self.new["results"]["test"]["by_rain_band"][3] = [0.63, 0.11, 9]
        self.assertIn("50 mm", risk.problems(self.old, self.new)[0])

    def test_a_jump_in_one_city_is_refused(self):
        self.new["regencies"]["Kota Batam"]["chance"][2] = 0.6
        self.assertIn("Kota Batam", risk.problems(self.old, self.new)[0])


if __name__ == "__main__":
    unittest.main()
