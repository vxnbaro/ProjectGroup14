import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_p09 as acceptance
from test_p09_keys import compare_keys
from verify_p08 import compare_groups


class Validation(unittest.TestCase):
    def test_wrong_relationship_can_preserve_total(self):
        db = Mock()
        db.rows.return_value = [("0", "0"), ("1", str(acceptance.N))]
        with self.assertRaisesRegex(ValueError, "distribution"):
            compare_keys(db, [["0", "1", "year_key"], ["1", str(acceptance.N - 1), "year_key"]])

    def test_evidence_covers_every_filter_and_kpi(self):
        result = json.loads(acceptance.REPORT.read_text(encoding="utf-8"))
        p07 = json.loads((ROOT / "reports/P07.json").read_text(encoding="utf-8"))
        self.assertEqual(result["port"], 3306)
        self.assertEqual(result["sql_sha256"], p07["sql_sha256"])
        self.assertEqual(result["warehouse"]["source_sha256"], p07["source_sha256"])
        self.assertEqual(result["kpi"].keys(), acceptance.CODES)
        for code, layers in result["kpi"].items():
            self.assertEqual(layers, {name: p07["kpi"][code] for name in ("csv", "star", "mysql", "dax")})
        self.assertEqual(result["cases"].keys(), acceptance.CASES.keys())
        for name, case in result["cases"].items():
            baseline = p07["cases"][name]
            self.assertEqual(case["rows"], baseline["rows"])
            self.assertEqual(result["sql_cells"][name], baseline["cells"])
            self.assertEqual(case["groups"], {code: size for code, size in baseline["by_code"].items()
                                              if code.startswith("BQ")})
            self.assertEqual(case["shares"] > 0, name != "empty")

    def test_display_rounding_cannot_hide_drift(self):
        ref = {("BQ03", "", "Female"): (1, 4, None, None, None, 25)}
        for ratio in ("0.250001", "", "1"):
            with self.subTest(ratio=ratio), self.assertRaises(ValueError):
                compare_groups([["Female", "1", ratio, "4", "BQ03"]], ref)
        groups, _, _ = compare_groups([["Female", "1", "0.25", "4", "BQ03"]], ref)
        self.assertEqual(groups["BQ03", "", "Female"][:2], (1, 4))

    def test_check_each_parent_separately(self):
        groups = {("BQ10", "Car", "None"): (2, 3), ("BQ10", "Car", ""): (1, 3),
                  ("BQ10", "Bus", "None"): (1, 1), ("BQ07", "", "1-1000"): (1, 5)}
        self.assertEqual(acceptance.check_shares(groups), 2)
        del groups["BQ10", "Car", ""]
        with self.assertRaisesRegex(ValueError, "incomplete shares"):
            acceptance.check_shares(groups)

    def test_empty_filter_must_have_blank_ratio(self):
        with self.assertRaisesRegex(ValueError, "empty ratio"):
            compare_groups([["1", "1", "1", "1", "0", "0", "filters"]], {})

    def test_duplicate_and_missing_groups_fail(self):
        row = ["2004", "3", "", "BQ01"]
        ref = {("BQ01", "", "2004"): (3, None, None, None, None, None)}
        for rows in ([], [row, row]):
            with self.assertRaises(ValueError):
                compare_groups(rows, ref)

    def test_error_preserves_last_acceptance(self):
        with patch.object(acceptance, "execute", return_value={}), \
                patch.object(acceptance, "source_counts", side_effect=ValueError("bad file")), \
                patch.object(acceptance, "save_report") as save:
            with self.assertRaisesRegex(ValueError, "bad file"):
                acceptance.run(1)
            save.assert_not_called()

    def test_saved_baselines_and_perturbations(self):
        def load(i):
            return json.loads((ROOT / f"reports/P0{i}.json").read_text(encoding="utf-8"))

        warehouse, sql, powerbi = map(load, (6, 7, 8))
        csv = load(2)["kpi"]
        desktop = {k: dict(rows=v["rows"], groups={code: n for code, n in v["by_code"].items()
                                                  if code.startswith("BQ")})
                   for k, v in sql["cases"].items()}
        args = (warehouse, sql, desktop, powerbi["kpi"], csv)
        for target, key in ((warehouse, "joined_rows"), (sql, "car_missing_skid"),
                            (desktop["dice"], "rows"), (desktop["car"]["groups"], "BQ10"),
                            (powerbi["kpi"], "BQ12")):
            with self.subTest(key=key), patch.dict(target, {key: -1}), self.assertRaises(ValueError):
                acceptance.reconcile(*args)
        self.assertEqual(len(acceptance.reconcile(*args)), 12)
