import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from etl.pipeline import accept, pipeline, publish
from etl.load import batch_count, FACT, fact_sql, literal, member_sql
from test_p06_mysql import fixture


class EtlContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.source = fixture(Path(cls.tmp.name))

    def test_wrong_hash_cannot_start_mysql_work(self):
        for field in ("digest", "clean_digest"):
            db = Mock()
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "SHA-256"):
                pipeline(db, replace(self.source, **{field: "0" * 64}), {})
            self.assertEqual(db.mock_calls, [])

    def test_reject_duplicate_id_even_with_correct_size(self):
        data = self.source.read_clean()
        data.loc[1, "id"] = data.loc[0, "id"]
        with self.assertRaisesRegex(ValueError, "row 2: P03 mismatch at id"):
            self.source.reconcile(data)

    def test_each_reason_and_literal_is_required(self):
        for column, value in (("blank_fields", ""), ("marker_fields", ""), ("model", ""),
                              ("restricted_lane_code", "0"), ("type_unmapped", "1")):
            data = self.source.read_clean()
            data.loc[0, column] = value
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, column):
                self.source.reconcile(data)

    def test_partial_foreign_or_missing_stage_cannot_pass(self):
        for totals in [["2", "2"], ["5002", "0"], ["5003", "5002"]]:
            db = Mock()
            db.run.return_value = [totals]
            with self.assertRaisesRegex(ValueError, "partial or unrelated"):
                batch_count(db, FACT, self.source)
        with self.assertRaisesRegex(ValueError, "staging differs"):
            self.source.reconcile(self.source.read_clean(), iter([]))

    def test_text_numeric_and_null_storage(self):
        label = "Hãng 'A', B\\C"
        self.assertEqual(literal(label), f"X'{label.encode().hex()}'")
        self.assertEqual(member_sql(1, ("0", "", "None"), ["restricted_lane_code", "model", "make"]),
                         "(1,0,NULL,X'4e6f6e65')")
        with self.assertRaises(ValueError):
            member_sql(1, ("9.9",), ["engine_cc"])
        with self.assertRaises(ValueError):
            fact_sql(("A-1", "1", "-5", "", "", 0))

    def test_accept_rejects_inserts_on_repeat(self):
        for raw, dim, fact in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            repeat = dict(staging_added=raw, warehouse_added={"year_key": dim, "facts": fact})
            run = Mock(side_effect=[{}, repeat])
            with self.subTest(repeat=repeat), self.assertRaisesRegex(SystemExit, "inserted rows"):
                accept(run)
            self.assertEqual(run.call_count, 2)

    def test_accept_requires_fresh_matching_audit(self):
        repeat = dict(mysql="8.4.13", port=3306, staging_added=0, warehouse_added={"facts": 0})
        run = Mock(side_effect=[repeat, repeat, dict(repeat, port=0)])
        with self.assertRaisesRegex(SystemExit, "port differs"):
            accept(run)
        run.assert_called_with(verify_only=True)

    def test_report_retains_initial_and_repeat_runs(self):
        report = Path(self.tmp.name) / "P06.json"
        with patch("etl.pipeline.REPORT", report):
            for added in (5002, 0):
                publish(dict(started="test", timings={}, source_sha256=self.source.digest,
                             staging_added=added, warehouse_added={"facts": added}, joined_rows=5002))
        result = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual([run["warehouse_added"]["facts"] for run in result["runs"]], [5002, 0])
        self.assertEqual(result["joined_rows"], 5002)
