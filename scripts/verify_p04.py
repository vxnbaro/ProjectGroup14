"""Exercise the logical star in memory against the P03 snapshot. No database writes."""
import argparse
import json

import pandas as pd

from check_p00 import ROOT, SHA
from profile_p02 import POINTS, SKID, VALID
from verify_p03 import CLEAN, TARGET, require, sha

REPORT = ROOT / "reports/P04.json"
CLEAN_SHA = "2ed79a451681e636fc42f35cc87883fba7a837adfcd1d978e40c44e54f903b31"
DIMENSIONS = {
    "year_key": ["year"],
    "driver_key": ["age_band_of_driver", "sex_of_driver", "driver_home_area_type",
                   "driver_imd_decile"],
    "vehicle_key": ["vehicle_type", "make", "model", "propulsion_code", "engine_cc",
                    "was_vehicle_left_hand_drive", "towing_and_articulation"],
    "journey_key": ["journey_purpose_of_driver"],
    "collision_key": ["first_point_of_impact", "skidding_and_overturning",
                      "hit_object_in_carriageway", "hit_object_off_carriageway",
                      "vehicle_leaving_carriageway"],
    "manoeuvre_key": ["vehicle_manoeuvre"],
    "junction_key": ["junction_location", "restricted_lane_code"],
}
FACT_FIELDS = ["id", "vehicle_reference", "age_of_vehicle", *TARGET[24:]]


def build_star(clean):
    require(list(clean.columns) == TARGET, "P03 header")
    fact = clean[FACT_FIELDS].copy()
    fact["source_sha256"] = SHA
    fact["involvement_count"] = 1
    dimensions = {}
    for key, fields in DIMENSIONS.items():
        # The CSV encodes missing attributes as "". Only the all-empty tuple gets key 0.
        attributes = clean[fields]
        unknown = pd.DataFrame([dict.fromkeys(fields, "")])
        members = pd.concat([unknown, attributes.drop_duplicates()], ignore_index=True)
        members = members.drop_duplicates(ignore_index=True).rename_axis(key)
        dimensions[key] = members
        lookup = attributes.merge(members.reset_index(), on=fields, how="left",
                                  validate="many_to_one")
        fact[key] = lookup[key].to_numpy()
    return fact, dimensions


def join_star(fact, dimensions):
    require(fact.source_sha256.eq(SHA).all() and fact.id.ne("").all()
            and not fact.duplicated(["source_sha256", "id"]).any(), "fact grain")
    require(fact.involvement_count.eq(1).all(), "involvement_count")
    parts = [fact]
    for key, fields in DIMENSIONS.items():
        members = dimensions[key]
        require(members.index.is_unique and not members.duplicated(fields).any(),
                f"duplicate member in {key}")
        require(0 in members.index and members.loc[0, fields].eq("").all(),
                f"unknown member in {key}")
        require(fact[key].isin(members.index).all(), f"orphan {key}")
        parts.append(members.loc[fact[key], fields].set_axis(fact.index))
    return pd.concat(parts, axis=1)


def reference_cells(rows):
    """Aggregate the rejoined fact using the same reference cells as P01/P02."""
    count = rows.involvement_count
    point = rows.first_point_of_impact
    state = rows.skidding_and_overturning
    impact = point.isin(POINTS)
    valid, skid = state.isin(VALID), state.isin(SKID)
    cc = pd.to_numeric(rows.engine_cc)
    require((cc.isna() | cc.gt(0)).all(), "engine_cc")
    groups = [cc.le(1000), cc.gt(1000) & cc.le(2000), cc.gt(2000), cc.isna()]
    age, kind = rows.age_band_of_driver, rows.vehicle_type

    def top(labels, base=count):
        ranked = base.groupby(labels).sum().drop(index="", errors="ignore")
        return [ranked.idxmax(), int(ranked.max()), int(base.sum())]

    def share(match, base=None):
        if base is None:
            return [int(count[match].sum()), int(count.sum())]
        return [int(count[base & match].sum()), int(count[base].sum())]

    return {
        "BQ01": count.groupby(rows.year).sum().sort_index().to_dict(),
        "BQ02": top(age),
        "BQ03": share(rows.sex_of_driver.eq("Female")),
        "BQ04": top(kind.where(rows.type_unmapped.eq("0"), "")),
        "BQ05": top(rows.make),
        "BQ06": share(rows.age_of_vehicle.eq("1")),
        "BQ07": [[int(count[b].sum()), int(count[b & valid].sum()), int(count[b & skid].sum())]
                 for b in groups],
        "BQ08": top(rows.vehicle_manoeuvre, count[impact]),
        "BQ09": top(point, count[impact]),
        "BQ10": share(state.eq("Skidded and overturned"), kind.eq("Car")),
        "BQ11": share(rows.journey_purpose_of_driver.eq("Journey as part of work"),
                      age.eq("36 - 45")),
        "BQ12": share(rows.vehicle_manoeuvre.eq("Going ahead other"),
                      rows.junction_location.eq("Entering roundabout")),
    }


def audit():
    p02, p03 = [json.loads((ROOT / f"reports/P0{i}.json").read_text(encoding="utf-8"))
                for i in (2, 3)]
    require(p02["sha256"] == p03["input_sha256"] == SHA, "source lineage")
    require(sha(CLEAN) == CLEAN_SHA == p03["output_sha256"], "P03 SHA-256")
    clean = pd.read_csv(CLEAN, dtype=str, na_filter=False, skip_blank_lines=False)
    require(len(clean) == p03["kept"] == p02["rows"], "P03 row count")
    fact, dimensions = build_star(clean)
    rows = join_star(fact, dimensions)
    require(rows[TARGET].equals(clean), "round trip to P03")
    stats = {}
    for key, members in dimensions.items():
        stats[key] = dict(known_members=len(members) - 1,
                          unknown_rows=int(fact[key].eq(0).sum()))
    print("PASS fact grain, 7 dimension joins, 35 fields", len(rows), flush=True)
    observed = reference_cells(rows)
    for code, result in observed.items():
        require(result == p02["kpi"][code], code)
    require(observed["BQ01"] == p03["by_year"], "P03 years")
    require(sha(CLEAN) == CLEAN_SHA, "P03 changed during audit")
    print("PASS BQ01-BQ12")
    return dict(source_sha256=SHA, clean_sha256=CLEAN_SHA, fact_rows=len(fact),
                joined_rows=len(rows), involvement_count=int(rows.involvement_count.sum()),
                dimensions=stats, kpi=observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-report", action="store_true", help="refresh reports/P04.json")
    args = parser.parse_args()
    result = audit()
    if args.write_report:
        REPORT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    require(result == json.loads(REPORT.read_text(encoding="utf-8")), "P04 report mismatch")
    print("PASS reports/P04.json")


if __name__ == "__main__":
    main()
