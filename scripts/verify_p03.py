"""Audit cells with csv.reader, then recompute the KPI sample with pandas."""
import csv
import json
from collections import Counter
from itertools import zip_longest

from check_p00 import ROOT, SHA

SOURCE = ROOT / "Vehicle.csv"
CLEAN = ROOT / "data/processed/Vehicle_clean.csv"
TARGET = """id age_band_of_driver age_of_vehicle driver_home_area_type driver_imd_decile
engine_cc hit_object_in_carriageway hit_object_off_carriageway journey_purpose_of_driver
junction_location make model propulsion_code sex_of_driver skidding_and_overturning
towing_and_articulation vehicle_leaving_carriageway restricted_lane_code vehicle_manoeuvre
vehicle_reference vehicle_type was_vehicle_left_hand_drive first_point_of_impact year
blank_fields marker_fields duplicate_23 duplicate_22 type_unmapped age_iqr cc_iqr
age_over_50 cc_over_10000 purpose_mixed purpose_unknown""".split()
MARKER = "Data missing or out of range"


def require(ok, error):
    if not ok:
        raise ValueError(error)


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def signatures(row):
    # The pinned input contains no ASCII control characters.
    return ("\x1f".join(row[1:]).encode(), "\x1f".join(row[1:19]+row[20:]).encode())


def duplicate_sets(source, fields):
    all23, all22 = Counter(), Counter()
    with source.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, strict=True)
        require(next(rows) == fields, "input header")
        for row in rows:
            require(len(row) == 24 and not any("\x1f" in s for s in row), "input structure")
            a, b = signatures(row)
            all23[a] += 1
            all22[b] += 1
    return {a for a, count in all23.items() if count > 1}, {b for b, count in all22.items() if count > 1}


def compare(raw, out, duplicate, near):
    if len(raw) != 24 or len(out) != len(TARGET):
        raise ValueError("column count")
    restored = out[:24]
    for i in (2, 4, 5, 17):
        if out[i]:
            require(out[i].isascii() and out[i].isdigit(), "integer format")
            restored[i] = str(int(out[i])) + ".0"
    blanks, markers = [], []
    for i, value in enumerate(raw):
        if value == "":
            blanks.append(TARGET[i])
        if value == MARKER:
            require(out[i] == "", "marker not cleared")
            restored[i] = MARKER
            markers.append(TARGET[i])
    require(out[24:26] == ["|".join(blanks), "|".join(markers)], "missing reasons")
    require(raw == restored, "round trip")
    age = float(raw[2])
    cc = float(raw[5]) if raw[5] else None
    expected = [duplicate, near, raw[20] in {"106", "108", "109"}, age > 23,
                cc is not None and (cc <= 250 or cc >= 3047), age >= 51,
                cc is not None and cc >= 10001, raw[8] == "Other/Not known (2005-10)",
                raw[8] == "Not known"]
    require(out[26:] == ["1" if bit else "0" for bit in expected], "quality flags")


def audit(source, output, baseline, report):
    fields = baseline["fields"]
    sets23, sets22 = duplicate_sets(source, fields)
    require((len(sets23), len(sets22)) == (775, 1311), "duplicate groups")
    years, flag_counts, missing, marked, integers = (Counter() for _ in range(5))
    changed = 0
    with source.open(encoding="utf-8-sig", newline="") as original, output.open(
            encoding="utf-8", newline="") as cleaned:
        left, right = csv.reader(original, strict=True), csv.reader(cleaned, strict=True)
        require(next(left) == fields and next(right) == TARGET, "header")
        for n, (raw, out) in enumerate(zip_longest(left, right), 1):
            require(raw is not None and out is not None, "missing or extra row")
            a, b = signatures(raw)
            try:
                compare(raw, out, a in sets23, b in sets22)
            except ValueError as exc:
                raise ValueError(f"record {n}: {exc}") from exc
            years[out[23]] += 1
            changed += out[:24] != raw
            if out[24]:
                missing.update(out[24].split("|"))
            if out[25]:
                marked.update(out[25].split("|"))
            for i in (2, 4, 5, 17):
                if out[i]:
                    integers[TARGET[i]] += 1
            for i in range(26, len(out)):
                if out[i] == "1":
                    flag_counts[TARGET[i]] += 1
    require(years == baseline["kpi"]["BQ01"] == report["by_year"], "year distribution")
    require(years.total() == report["kept"] == report["input_rows"] == 1048575
            and report["removed"] == 0 and report["changed_rows"] == changed, "balance")
    require(dict(flag_counts) == report["flags"], "flag totals")
    for name, dst in zip(fields, TARGET[:24], strict=True):
        require(report["columns"][name] == dict(target=dst, blank=missing[dst],
                marker_to_empty=marked[dst], integer_conversions=integers[dst]), name)
    print("PASS round trip, all flags, years, balanced rows", years.total(),
          "blanks", missing.total(), "markers", marked.total(), "casts", integers.total())


def verify_kpis(output, expected):
    """Recompute P01 reference cells from clean fields only, without audit flags."""
    import pandas as pd

    names = [TARGET[i] for i in (1, 2, 5, 8, 9, 10, 13, 14, 18, 20, 22, 23)]
    data = pd.read_csv(output, dtype=str, na_filter=False, usecols=names)
    age, years, engine, purpose, loc, make, sex, state, move, kind, point, year = (
        data[name] for name in names)
    cc = pd.to_numeric(engine, errors="raise")
    hit = point.isin(["Front", "Back", "Nearside", "Offside"])

    def top(values):
        return [values.mode()[0], int(values.value_counts().max()), len(values)]

    def share(group, condition):
        return [int((group & condition).sum()), int(group.sum())]

    bins = [cc.le(1000), cc.gt(1000) & cc.le(2000), cc.gt(2000), cc.isna()]
    skid = state.isin(["Skidded", "Skidded and overturned"])
    counts = [[int(b.sum()), int((b & state.ne("")).sum()), int((b & skid).sum())]
              for b in bins]
    types = top(kind[~kind.str.isdigit() & kind.ne("")])
    actual = [
        year.value_counts().to_dict(), top(age), [int(sex.eq("Female").sum()), len(data)],
        [*types[:2], len(data)], top(make), [int(years.eq("1").sum()), len(data)],
        counts, top(move[hit]), top(point[hit]),
        share(kind.eq("Car"), state.eq("Skidded and overturned")),
        share(age.eq("36 - 45"), purpose.eq("Journey as part of work")),
        share(loc.eq("Entering roundabout"), move.eq("Going ahead other")),
    ]
    for i, observed in enumerate(actual, 1):
        key = f"BQ{i:02}"
        require(observed == expected[key], key)
    print("PASS cleaned BQ01-BQ12")


def main():
    p02, p03 = [json.loads((ROOT / f"reports/P0{i}.json").read_text(encoding="utf-8"))
                for i in (2, 3)]
    require(sha(SOURCE) == SHA == p02["sha256"] == p03["input_sha256"], "input SHA")
    require(sha(CLEAN) == p03["output_sha256"], "output SHA")
    audit(SOURCE, CLEAN, p02, p03)
    verify_kpis(CLEAN, p02["kpi"])


if __name__ == "__main__":
    main()
