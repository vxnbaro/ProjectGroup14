import csv
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import profile_p02 as p
import verify_p02 as verify


class ExceptionsP02(unittest.TestCase):
    def test_bad_csv(self):
        header = ",".join(p.FIELDS) + "\n"
        for row in ["", "A-1" + ","*22, "A-1" + ","*24, "A-2" + ","*23, 'A-1,"open']:
            with self.subTest(row=row), self.assertRaises((ValueError, csv.Error)):
                list(verify.rows(io.StringIO(header + row + "\n"), p.FIELDS))
        with self.assertRaises(ValueError):
            list(verify.rows(io.StringIO(header.replace("ID,", "key,")), p.FIELDS))

    def test_literal_and_empty(self):
        result = p.describe(pd.Series(["None", "", p.MISS, "None", " none "]))
        self.assertEqual([result[k] for k in ("none_literal", "blank", "marker",
                         "edge_spaces", "normalization_collisions")], [2, 1, 1, 1, 1])

    def test_numbers(self):
        for value in ["1.5", "invalid"]:
            with self.assertRaises(ValueError):
                p.numeric(pd.Series([value], name="cc"))
        self.assertEqual(p.numeric(pd.Series(["96000.0", ""], name="cc"))["max"], 96000)

    def test_repeated_group(self):
        self.assertEqual(p.repeats(pd.DataFrame({"key": [1, 1, 1, 2, 2, 3]})),
                         dict(groups=2, extra=3, distinct=3, involved=5))

    def test_source_guard(self):
        with patch.object(p, "digest", return_value="wrong"), patch.object(p.pd, "read_csv") as read:
            with self.assertRaisesRegex(ValueError, "P00"):
                p.main()
            read.assert_not_called()

    def test_kpi_denominators(self):
        data = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))
        bins = data["kpi"]["BQ07"]
        self.assertEqual(bins, [[115437, 115433, 23933], [635910, 635893, 78952],
                                [203099, 203092, 20083], [94129, 94119, 11105]])
        self.assertEqual(sum(total-valid for total, valid, _ in bins), 38)
        self.assertEqual(data["kpi"]["BQ08"][-1], 1048575-63299-1298)
        self.assertEqual(data["kpi"]["BQ09"][-1], data["kpi"]["BQ08"][-1])
        self.assertEqual(data["kpi"]["BQ10"], [14545, 687410])


class Deliverables(unittest.TestCase):
    def test_dictionary_and_summary(self):
        data = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))
        doc = (ROOT / "docs/P02-dictionary.md").read_text(encoding="utf-8")
        rows = [[c.strip() for c in line.split("|")[1:-1]] for line in doc.splitlines()
                if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
        self.assertEqual([r[1] for r in rows], data["fields"])
        for r in rows[1:]:
            v = data["columns"][r[1]]
            f = v["frequencies"]
            self.assertEqual(sum(f.values()), data["rows"])
            self.assertEqual(int(r[7]), len(f))
            self.assertEqual(r[8], f"{f.get('', 0)}/{f.get(p.MISS, 0)}")
            self.assertEqual(r[6] == "Có", r[8] != "0/0")
            if r[5].startswith("VARCHAR"):
                size = int(r[5][8:-1])
                self.assertLessEqual(max(len(s) for s in f if s != p.MISS), size)
        self.assertEqual(sum(x["rows"] for x in data["by_year"].values()), data["rows"])
        self.assertEqual(len(data["kpi"]), 12)


if __name__ == "__main__":
    unittest.main()
