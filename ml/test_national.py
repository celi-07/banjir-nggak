import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "pipeline"))
import build  # noqa: E402
import national  # noqa: E402


def version(floods, until="2026-07-31", names=("Kota Malang",)):
    return {
        "floodsUntil": until,
        "regencies": [{"name": n} for n in names],
        "floods": [[0, "2025-01-01", 0, 0, 100, "x"]] * floods,
    }


class CompareWithLast(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = mock.patch.object(national, "BASE", pathlib.Path(folder.name))
        base.start()
        self.addCleanup(base.stop)
        build.save_gz(national.BASE / "national.json.gz", version(100))

    def test_a_longer_version_is_accepted(self):
        national.compare_with_last(version(95, "2026-10-31"))

    def test_a_version_that_lost_data_is_refused(self):
        for bad in (version(70), version(100, "2026-06-30"), version(100, names=("Kota Batu",))):
            with self.assertRaises(build.BadData):
                national.compare_with_last(bad)


if __name__ == "__main__":
    unittest.main()
