import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_p04 as model


def sample():
    row = dict.fromkeys(model.TARGET, "")
    row.update(dict.fromkeys(model.TARGET[26:], "0"))
    row.update(year="2005", vehicle_reference="1", age_of_vehicle="1", make="A",
               model="Shared", vehicle_type="Car", restricted_lane_code="0",
               age_band_of_driver="36 - 45", sex_of_driver="Female",
               driver_home_area_type="Rural", blank_fields="driver_imd_decile",
               journey_purpose_of_driver="Not known", purpose_unknown="1",
               junction_location="Entering roundabout", vehicle_manoeuvre="Going ahead other",
               first_point_of_impact="Front", skidding_and_overturning="None",
               engine_cc="1000")
    return pd.DataFrame([dict(row, id=f"A-{i}") for i in range(1, 7)])


class LogicalStar(unittest.TestCase):
    def test_every_field_has_one_destination(self):
        fields = model.FACT_FIELDS + [f for group in model.DIMENSIONS.values() for f in group]
        self.assertCountEqual(fields, model.TARGET)
        self.assertEqual(len(model.DIMENSIONS), 7)

    def test_unknown_partial_and_repeated_profiles(self):
        clean = sample()
        clean.loc[0, model.DIMENSIONS["collision_key"]] = ""
        clean.loc[0, "journey_purpose_of_driver"] = ""
        clean.loc[1, "make"] = "B"
        clean.loc[2, "age_of_vehicle"] = "95"
        clean.loc[3, "restricted_lane_code"] = ""
        fact, dims = model.build_star(clean)
        self.assertEqual(fact.collision_key.tolist(), [0, 1, 1, 1, 1, 1])
        self.assertEqual(fact.journey_key.tolist(), [0, 1, 1, 1, 1, 1])
        self.assertEqual(fact.vehicle_key.tolist(), [1, 2, 1, 1, 1, 1])
        self.assertNotEqual(fact.junction_key[3], fact.junction_key[0])
        self.assertTrue(fact.junction_key.gt(0).all())
        joined = model.join_star(fact, dims)
        pd.testing.assert_frame_equal(joined[model.TARGET], clean)
        self.assertEqual(joined.involvement_count.sum(), len(clean))

    def test_bad_grain_count_or_foreign_key(self):
        fact, dims = model.build_star(sample())
        for column, value in [("id", "A-2"), ("involvement_count", 2), ("driver_key", 999)]:
            corrupted = fact.copy()
            corrupted.loc[0, column] = value
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, "grain|count|orphan"):
                model.join_star(corrupted, dims)

    def test_duplicate_member_or_missing_zero(self):
        fact, dims = model.build_star(sample())
        year = dims["year_key"]
        for bad in [year.drop(0), pd.concat([year, year]), pd.concat([year, year], ignore_index=True)]:
            with self.subTest(), self.assertRaisesRegex(ValueError, "member"):
                model.join_star(fact, dict(dims, year_key=bad))

    def test_denominators_after_joins(self):
        clean = sample()
        clean["engine_cc"] = ["1000", "1001", "2000", "2001", "96000", ""]
        clean["skidding_and_overturning"] = [
            "None", "Skidded", "Overturned", "", "Skidded and overturned", "Skidded"]
        clean.loc[0:2, ["vehicle_type", "type_unmapped"]] = ["109", "1"]
        clean.loc[3, "vehicle_manoeuvre"] = ""
        clean.loc[4, "first_point_of_impact"] = "Did not impact"
        clean.loc[5, "first_point_of_impact"] = ""
        joined = model.join_star(*model.build_star(clean))
        cells = model.reference_cells(joined)
        self.assertEqual(cells["BQ04"], ["Car", 3, 6])
        self.assertEqual(cells["BQ07"], [[1, 1, 0], [2, 2, 1], [2, 1, 1], [1, 1, 1]])
        self.assertEqual(cells["BQ08"], ["Going ahead other", 3, 4])
        self.assertEqual(cells["BQ09"], ["Front", 4, 4])
        self.assertEqual(cells["BQ10"], [1, 3])
        self.assertEqual(cells["BQ12"], [5, 6])

    def test_wrong_snapshot_stops_before_reading_rows(self):
        with patch.object(model, "sha", return_value="wrong"), patch.object(pd, "read_csv") as read:
            with self.assertRaisesRegex(ValueError, "P03 SHA"):
                model.audit()
            read.assert_not_called()


class ModelDocumentation(unittest.TestCase):
    def test_dimension_mapping_and_report(self):
        doc = (ROOT / "docs/P04.md").read_text(encoding="utf-8")
        report = json.loads(model.REPORT.read_text(encoding="utf-8"))
        documented = {}
        for line in doc.splitlines():
            if not line.startswith("| Dim_"):
                continue
            table, pk, fields, members, unknown = [s.strip() for s in line.split("|")[1:-1]]
            key = pk.strip("`")
            self.assertIn(f"{table}<br/>PK {key}", doc)
            self.assertNotIn(key, documented)
            documented[key] = re.findall(r"`(\w+)`", fields)
            self.assertEqual(report["dimensions"][key], {
                "known_members": int(members.replace(".", "")),
                "unknown_rows": int(unknown.replace(".", "")),
            })
        self.assertEqual(documented, model.DIMENSIONS)
        self.assertCountEqual(re.findall(r"^\| (BQ\d+) \|", doc, re.MULTILINE), report["kpi"])


if __name__ == "__main__":
    unittest.main()
