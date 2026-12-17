"""Read-only P02 analysis of the P00 snapshot. No database required."""
import hashlib
import json

import pandas as pd

from check_p00 import ROOT, SHA

FIELDS = """ID Age_Band_of_Driver Age_of_Vehicle Driver_Home_Area_Type Driver_IMD_Decile
Engine_Capacity_.CC. Hit_Object_in_Carriageway Hit_Object_off_Carriageway
Journey_Purpose_of_Driver Junction_Location make model Propulsion_Code Sex_of_Driver
Skidding_and_Overturning Towing_and_Articulation Vehicle_Leaving_Carriageway
Vehicle_Location.Restricted_Lane Vehicle_Manoeuvre Vehicle_Reference Vehicle_Type
Was_Vehicle_Left_Hand_Drive X1st_Point_of_Impact Year""".split()
MISS = "Data missing or out of range"
SKID = ["Skidded", "Skidded and overturned"]
VALID = SKID + ["None", "Overturned", "Jackknifed", "Jackknifed and overturned"]
POINTS = ["Front", "Back", "Offside", "Nearside"]
N = 1048575


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def repeats(frame):
    extra = int(frame.duplicated().sum())
    involved = int(frame.duplicated(keep=False).sum()) if extra else 0
    return dict(distinct=len(frame)-extra, extra=extra, involved=involved, groups=involved-extra)


def describe(series):
    v = series.value_counts()
    normalized = v.index.str.strip().str.casefold()
    return dict(distinct=len(v), blank=int(v.get("", 0)), marker=int(v.get(MISS, 0)),
                none_literal=int(v.get("None", 0)), max_chars=int(v.index.str.len().max()),
                edge_spaces=int(v[v.index.str.strip() != v.index].sum()),
                control=int(v[v.index.str.contains(r"[\x00-\x1f\x7f]")].sum()),
                normalization_collisions=int(len(v)-normalized.nunique()),
                frequencies={str(k): int(v[k]) for k in sorted(v.index)})


def numeric(series):
    valid = series[series != ""]
    values = pd.to_numeric(valid, errors="raise")
    check(((values % 1) == 0).all(), series.name + " fractional")
    q1, q3 = values.quantile([.25, .75])
    margin = 1.5 * (q3-q1)
    return dict(min=int(values.min()), q1=float(q1), median=float(values.median()),
                q3=float(q3), max=int(values.max()),
                outside_iqr=int(((values < q1-margin) | (values > q3+margin)).sum()),
                invalid_format=int((~valid.str.fullmatch(
                    r"\d+" if series.name in ("Year", "Vehicle_Reference") else r"\d+\.0")).sum()))


def profile(d):
    check(list(d.columns) == FIELDS and len(d) == N, "schema or row count")
    check(d.ID.eq(pd.Series(["A-"+str(i) for i in range(1, N+1)])).all(), "ID sequence")
    # Sequence equality proves both ID uniqueness and full-row uniqueness.
    columns = {c: describe(d[c]) for c in FIELDS[1:]}
    zero = dict(distinct=N, extra=0, involved=0, groups=0)
    keys = {"ID": zero, "all24": zero, "Vehicle_Reference": repeats(d[["Vehicle_Reference"]]),
            "Year+ref": repeats(d[["Year", "Vehicle_Reference"]]),
            "without_ID": repeats(d.iloc[:, 1:]),
            "without_ID_ref": repeats(d.drop(columns=["ID", "Vehicle_Reference"]))}
    numbers = {FIELDS[i]: numeric(d.iloc[:, i]) for i in [2, 4, 5, 17, 19, 23]}
    a, age, imd, eng, journey, loc, make, model, sex, state, move, kind, point, year = (
        d.iloc[:, i] for i in [1, 2, 4, 5, 8, 9, 10, 11, 13, 14, 18, 20, 22, 23])
    blank = d.eq("").any(axis=1)
    marker = d.eq(MISS).any(axis=1)
    code = kind.str.isdigit()
    cc = pd.to_numeric(eng)
    valid, skid = state.isin(VALID), state.isin(SKID)
    check((valid | state.eq(MISS)).all(), "unknown skid state")
    check((cc.isna() | cc.gt(0)).all(), "nonpositive engine")
    buckets = [cc.le(1000), cc.gt(1000) & cc.le(2000), cc.gt(2000), cc.isna()]
    engine = [[int(b.sum()), int((b & valid).sum()), int((b & skid).sum())] for b in buckets]
    impact = point.isin(POINTS)
    hit = int(impact.sum())
    def top(s):
        v = s.value_counts()
        return [v.index[0], int(v.iloc[0]), len(s)]
    def share(mask, numerator):
        return [int((mask & numerator).sum()), int(mask.sum())]
    leader = top(kind[~code & kind.ne(MISS)])
    kpi = {
        "BQ01": {k: int(v) for k, v in year.value_counts().sort_index().items()},
        "BQ02": top(a), "BQ03": [int(sex.eq("Female").sum()), N],
        "BQ04": [leader[0], leader[1], N],
        "BQ05": top(make), "BQ06": [int(age.eq("1.0").sum()), N],
        "BQ07": engine, "BQ08": top(move[impact]), "BQ09": top(point[impact]),
        "BQ10": share(kind.eq("Car"), state.eq(SKID[1])),
        "BQ11": share(a.eq("36 - 45"), journey.eq("Journey as part of work")),
        "BQ12": share(loc.eq("Entering roundabout"), move.eq("Going ahead other"))}
    check(hit + point.isin(["Did not impact", MISS]).sum() == N, "impact domain")
    brands = make[model.ne("")].groupby(model).nunique()
    by_year = pd.DataFrame(dict(rows=year.notna(), blank=blank, marker=marker,
                                type_code=code, no_cc=eng.eq(""), no_imd=imd.eq(""),
                                mixed=journey.eq("Other/Not known (2005-10)"),
                                missing_purpose=journey.eq(MISS))).groupby(year).sum()
    quality = dict(blank_rows=int(blank.sum()), marker_rows=int(marker.sum()),
                   either=int((blank | marker).sum()), numeric_type=int(code.sum()),
                   models_multiple_makes=int(brands.gt(1).sum()),
                   make_model_pairs=int(brands.sum()), cc_gt_10000=int(cc.gt(10000).sum()),
                   age_gt_50=int(pd.to_numeric(age).gt(50).sum()),
                   cc_missing_by_type=kind[eng.eq("")].value_counts().to_dict(),
                   year_sorted=bool(year.is_monotonic_increasing))
    return dict(sha256=SHA, rows=N, fields=FIELDS, ID="A-1..A-1048575 in order",
                columns=columns, numeric=numbers, keys=keys, quality=quality,
                by_year=by_year.to_dict("index"), kpi=kpi)


def main():
    src = ROOT / "Vehicle.csv"
    check(digest(src) == SHA, "source differs from P00")
    data = pd.read_csv(src, dtype=str, na_filter=False, encoding="utf-8-sig", skip_blank_lines=False)
    result = profile(data)
    check(digest(src) == SHA, "source changed during run")
    path = ROOT / "reports" / "P02.json"
    payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(payload, encoding="utf-8", newline="\n")
    tmp.replace(path)
    print(json.dumps({k: result[k] for k in ["numeric","keys","quality","by_year","kpi"]}))


if __name__ == "__main__":
    main()
