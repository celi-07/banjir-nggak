import unittest

import build
import groundsource


class Groundsource(unittest.TestCase):
    def test_the_version_comes_from_zenodos_answer(self):
        record = {
            "id": 7,
            "files": [
                {"key": "readme.txt", "checksum": "md5:x", "links": {"self": "no"}},
                {"key": "groundsource.parquet", "checksum": "md5:abc", "links": {"self": "yes"}},
            ],
        }
        self.assertEqual(groundsource.describe(record), {"record": 7, "url": "yes", "md5": "abc"})

    def test_only_another_file_is_new(self):
        saved = {"groundsource": {"record": 7, "md5": "abc"}}
        self.assertFalse(groundsource.is_new({"record": 8, "md5": "abc"}, saved))
        self.assertTrue(groundsource.is_new({"record": 8, "md5": "def"}, saved))

    def test_the_saved_floods_know_their_version(self):
        saved = build.load_gz(build.BASE / "national.json.gz")
        self.assertEqual(len(saved["groundsource"]["md5"]), 32)


if __name__ == "__main__":
    unittest.main()
