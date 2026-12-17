import sys
import unittest
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_p07 import collect, compare, expected


def vehicle(cc="", skid="", brand="A", model="", point="Front"):
    row = [""] * 24
    row[1], row[2], row[5], row[10], row[11] = "36 - 45", "1.0", cc, brand, model
    row[14], row[20], row[22], row[23] = skid, "Car", point, "2010"
    return row


class OlapTests(unittest.TestCase):
    def test_ranking_ties_codes_and_missing(self):
        counts = {("BQ04", ""): Counter({"106": 5, "": 4, "Car": 2, "Bus": 2, "Van": 1})}
        data = expected(counts)
        self.assertEqual([data["BQ04", "", k][3] for k in counts["BQ04", ""]],
                         [None, None, 1, 1, 3])
        self.assertEqual(data["BQ04", "", "Car"][5], Decimal("14.29"))

    def test_no_delta_across_gap(self):
        data = expected({("BQ01", ""): Counter({"2007": 4, "2009": 7, "2010": 5})})
        self.assertIsNone(data["BQ01", "", "2009"][4])
        self.assertEqual(data["BQ01", "", "2010"][4], -2)

    def test_skid_bounds_missing_and_none(self):
        counts = defaultdict(Counter)
        for cc, state in [("1000", "Skidded"), ("1001", "None"), ("2000", "Overturned"),
                          ("2001", ""), ("", "Skidded and overturned")]:
            collect(counts, vehicle(cc, state))
        data = expected(counts)
        self.assertEqual(data["BQ07", "", "1-1000"][:3], (1, 1, 1))
        self.assertEqual(data["BQ07", "", "1001-2000"][:3], (0, 2, 2))
        self.assertIsNone(data["BQ07", "", "2001+"][5])
        self.assertIsNone(data["BQ07", "", ""][5])
        self.assertEqual(data["BQ10", "Car", ""][:2], (1, 5))
        self.assertEqual(data["BQ10", "Car", "None"][:2], (1, 5))

    def test_hierarchy_and_impact_base(self):
        counts = defaultdict(Counter)
        collect(counts, vehicle(model="X"))
        collect(counts, vehicle(brand="B", model="X", point="Did not impact"))
        collect(counts, vehicle(point=""))
        data = expected(counts)
        self.assertEqual(data["MODEL", "A", "X"][:2], (1, 2))
        self.assertEqual(data["MODEL", "B", "X"][:2], (1, 1))
        self.assertEqual(data["MODEL", "A", ""][:2], (1, 2))
        self.assertEqual(data["BQ08", "", ""][:2], (1, 1))
        self.assertEqual(data["BQ09", "", "Front"][:2], (1, 1))

    def test_empty_missing_duplicate_and_drift(self):
        reference = expected({})
        row = ["TOTAL", "", "", "0"] + ["NULL"] * 5
        self.assertEqual(compare([row], reference), reference)
        for rows in ([], [row, row], [row[:-1] + ["0"]]):
            with self.assertRaises(ValueError):
                compare(rows, reference)
