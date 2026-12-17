import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import clean_p03 as clean
import verify_p03 as audit


def example():
    row = ["label"] * 24
    row[0], row[2], row[4], row[5], row[17] = "A-1", "1.0", "", "96000.0", "0.0"
    row[8], row[11], row[14] = "Not known", 'Model, "A"', "None"
    row[19], row[20], row[21], row[23] = "1", "109", clean.MISS, "2004"
    return row


def output(row):
    cells, blanks, markers = clean.normalize(row)
    return cells + [blanks, markers] + list(map(str, clean.flags(cells, False, False)))


class CleaningTests(unittest.TestCase):
    def test_preserve_missing_reasons_and_literals(self):
        original = example()
        out = output(original)
        self.assertEqual([out[i] for i in (4, 5, 14, 17, 20, 21)],
                         ["", "96000", "None", "0", "109", ""])
        self.assertEqual(out[24:26], ["driver_imd_decile", "was_vehicle_left_hand_drive"])
        self.assertEqual(out[26:], list("001010101"))
        stream = io.StringIO()
        csv.writer(stream).writerow(out)
        stream.seek(0)
        audit.compare(original, next(csv.reader(stream)), False, False)
        self.assertEqual(original, example())

    def test_boundaries(self):
        for cc, iqr, large in [("", 0, 0), ("250.0", 1, 0), ("251.0", 0, 0),
                               ("3046.0", 0, 0), ("3047.0", 1, 0), ("10000.0", 1, 0),
                               ("10001.0", 1, 1)]:
            row = example()
            row[5] = cc
            out = output(row)
            self.assertEqual((int(out[30]), int(out[32])), (iqr, large))
            audit.compare(row, out, False, False)
        for age, iqr, old in [(23, 0, 0), (24, 1, 0), (50, 1, 0), (51, 1, 1)]:
            row = example()
            row[2] = f"{age}.0"
            out = output(row)
            self.assertEqual((int(out[29]), int(out[31])), (iqr, old))

    def test_no_rounding(self):
        for value in ["2.5", "1e4", "invalid", "3.00", "0.9"]:
            row = example()
            row[5] = value
            with self.assertRaises(ValueError):
                clean.normalize(row)

    def test_duplicate_groups_ignore_only_selected_fields(self):
        first = example()
        other = example()
        other[0], other[19] = "A-2", "2"
        x, y = audit.signatures(first), audit.signatures(other)
        self.assertNotEqual(x[0], y[0])
        self.assertEqual(x[1], y[1])
        other[19] = "1"
        self.assertEqual(x, audit.signatures(other))
        other[21] = ""
        self.assertNotEqual(x, audit.signatures(other))

    def test_wrong_snapshot_cannot_replace_outputs(self):
        with tempfile.TemporaryDirectory() as work:
            src, dest, report = [Path(work) / s for s in ("raw", "out", "summary")]
            for file in (src, dest, report):
                file.write_bytes(b"sentinel")
            with patch.multiple(clean, SOURCE=src, OUTPUT=dest, REPORT=report):
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    clean.main()
            for file in (src, dest, report):
                self.assertEqual(file.read_bytes(), b"sentinel")

    def test_republish_does_not_replace_identical_open_file(self):
        with tempfile.TemporaryDirectory() as work:
            new, dest = Path(work) / "candidate", Path(work) / "old"
            new.write_bytes(b"same")
            clean.publish(new, dest)
            new.write_bytes(b"same")
            with dest.open("rb") as reader, patch.object(Path, "replace", side_effect=PermissionError):
                clean.publish(new, dest)
                new.write_bytes(b"diff")
                with self.assertRaises(PermissionError):
                    clean.publish(new, dest)
                self.assertEqual(reader.read(), b"same")
            clean.publish(new, dest)
            self.assertEqual(dest.read_bytes(), b"diff")

    def test_audit_detects_corruption(self):
        row = example()
        for idx, bad in [(0, "A-2"), (14, ""), (17, "0.0"), (21, "No"), (24, ""),
                         (25, "model"), (26, "1"), (28, "0")]:
            out = output(row)
            out[idx] = bad
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                audit.compare(row, out, False, False)
        with self.assertRaises(ValueError):
            audit.compare(row, output(row)[:-1], False, False)


if __name__ == "__main__":
    unittest.main()
