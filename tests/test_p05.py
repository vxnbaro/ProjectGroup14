"""Offline contract checks. Run scripts/verify_p05.py for real engine tests."""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_p05 as db


class WarehouseContract(unittest.TestCase):
    def test_sql_matches_tested_files(self):
        report = json.loads(db.REPORT.read_text(encoding="utf-8"))
        for path in [*db.DDL, db.SEED, db.CHECK, db.VALID]:
            with self.subTest(path=path):
                sql = path.read_text(encoding="utf-8")
                self.assertEqual(hashlib.sha256(sql.encode()).hexdigest(),
                                 report["sql_sha256"][path.name])
        self.assertEqual(report["rejected"], {name: code for name, code, _ in db.invalid_cases()})
        for key in db.DIMENSIONS:
            self.assertEqual(report["rejected"]["orphan_" + key], 1452)

    def test_staging_fits_raw_snapshot(self):
        raw = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))
        ddl = db.DDL[0].read_text(encoding="utf-8")
        fields = re.findall(r"^ +`?([\w.]+)`? VARCHAR\((\d+)\) NOT NULL", ddl, re.MULTILINE)
        self.assertEqual([name for name, _ in fields], raw["fields"])
        for name, length in fields:
            observed = len("A-1048575") if name == "ID" else raw["columns"][name]["max_chars"]
            self.assertGreaterEqual(int(length), observed, name)

    def test_warehouse_uses_dictionary_types(self):
        mapping = json.loads((ROOT / "reports/P03.json").read_text(encoding="utf-8"))["columns"]
        dictionary = (ROOT / "docs/P02-dictionary.md").read_text(encoding="utf-8")
        ddl = db.DDL[1].read_text(encoding="utf-8")
        for row in dictionary.splitlines():
            if re.match(r"^\| \d+ \|", row):
                cells = [s.strip() for s in row.split("|")]
                name = mapping[cells[2]]["target"]
                self.assertRegex(ddl, rf"(?m)^ +`?{name}`? {re.escape(cells[6])}(?:,| NOT NULL)")


if __name__ == "__main__":
    unittest.main()
