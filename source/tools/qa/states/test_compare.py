"""Synthetic perturbations of the independent released-game table."""
import gzip
from pathlib import Path
import tempfile
import unittest

from compare import EXPECTED, COLUMNS, compare


class Controls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.observed = Path(temp.name) / "actual.tsv.gz"
        self.expected = Path(temp.name) / "expected.tsv.gz"
        with gzip.open(EXPECTED, "rt") as ref:
            self.rows = [next(ref).rstrip("\n").split("\t") for i in range(5)]
        self.write(self.rows, self.expected)

    def write(self, rows, path=None):
        with gzip.open(path or self.observed, "wt") as out:
            for fields in rows:
                out.write("\t".join(fields) + "\n")

    def test_same_small_subset_is_incomplete(self):
        self.write(self.rows)
        diff = compare(self.expected, self.observed)
        self.assertEqual(diff["states_compared"], 5)
        self.assertEqual(diff["differences"], [])
        self.assertFalse(diff["matches"])

    def test_missing(self):
        removed = self.rows.pop(1)
        self.write(self.rows)
        self.assertEqual(compare(self.expected, self.observed)["missing"], [removed[:2]])

    def test_extra(self):
        self.write(self.rows[1:])
        self.assertEqual(compare(self.observed, self.expected)["extra"], [self.rows[0][:2]])

    def test_wrong_geometry_water_and_signals(self):
        before = self.rows[2]
        columns = ("collision", "outline", "visual", "fluid", "direct.west", "signal.up", "random_tick")
        for key in columns:
            before[COLUMNS.index(key)] = "changed"
        self.write(self.rows)
        diff = compare(self.expected, self.observed)
        self.assertEqual(diff["affected_fields"], dict.fromkeys(columns, 1))
        self.assertEqual(len(diff["differences"]), 1)
        self.assertEqual(diff["differences"][0]["state"], before[1])

    def test_duplicate(self):
        self.write([self.rows[0]] + self.rows)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compare(self.expected, self.observed)

    def test_unordered(self):
        self.write(self.rows[::-1])
        with self.assertRaisesRegex(ValueError, "unordered"):
            compare(self.expected, self.observed)

    def test_missing_columns(self):
        self.write([self.rows[0][:-1]])
        with self.assertRaisesRegex(ValueError, "Invalid row"):
            compare(self.expected, self.observed)


if __name__ == "__main__":
    unittest.main()
