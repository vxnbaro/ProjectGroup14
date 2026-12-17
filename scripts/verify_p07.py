"""Check MySQL ROLAP against independent, one-pass counts from Vehicle.csv."""
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.mysql import connect
from etl.pipeline import save_report
from etl.snapshot import ROOT, FIELDS, N, SHA, SOURCE, require, sha

SQL = ROOT / "olap/p07.sql"
CASES = {"all": (None, None, None), "car": (None, "Car", None),
         "2004": (2004, None, None), "dice": (2010, "Car", "36 - 45"),
         "empty": (1999, None, None)}
BANDS = ("1-1000", "1001-2000", "2001+", "")
SKID = {"Skidded", "Skidded and overturned"}
VALID = SKID | {"None", "Overturned", "Jackknifed", "Jackknifed and overturned"}
POINTS = {"Front", "Back", "Offside", "Nearside"}
RANKED = {"BQ02", "BQ04", "BQ05", "BQ08", "BQ09"}


def collect(counts, row):
    age, cc, kind, skid, action, point = (row[i] for i in (1, 5, 20, 14, 18, 22))
    capacity = int(cc.removesuffix(".0")) if cc else None
    band = "" if capacity is None else BANDS[(capacity > 1000) + (capacity > 2000)]
    counts["TOTAL", ""][""] += 1
    for code, item in (("BQ01", row[23]), ("BQ02", age), ("BQ03", row[13]), ("BQ04", kind),
                       ("BQ05", row[10]), ("BQ06", str(int(float(row[2])))), ("IMPACT", point)):
        counts[code, ""][item] += 1
    counts["MODEL", row[10]][row[11]] += 1
    counts["BQ07", ""][band] += int(skid in SKID)
    counts["valid", ""][band] += int(skid in VALID)
    counts["group", ""][band] += 1
    if point in POINTS:
        counts["BQ08", ""][action] += 1
        counts["BQ09", ""][point] += 1
    counts["BQ10", kind][skid] += 1
    counts["BQ11", age][row[8]] += 1
    counts["BQ12", row[9]][action] += 1


def source_counts():
    require(sha(SOURCE) == SHA, "source SHA-256")
    cases = {name: defaultdict(Counter) for name in CASES}
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        require(next(rows) == FIELDS, "CSV header")
        for row in rows:
            row = ["" if x == "Data missing or out of range" else x for x in row]
            for name, (year, kind, age) in CASES.items():
                if ((year is None or str(year) == row[23]) and (kind is None or kind == row[20])
                        and (age is None or age == row[1])):
                    collect(cases[name], row)
    require(cases["all"]["TOTAL", ""][""] == N and sha(SOURCE) == SHA, "source changed")
    return cases


def expected(counts):
    result = {("TOTAL", "", ""): (0, None, None, None, None, None)}
    for (code, parent), items in counts.items():
        if code in ("group", "valid"):
            continue
        eligible = {k: v for k, v in items.items() if code in RANKED and k
                    and not (code == "BQ04" and k.isdigit())}
        total = sum(items.values())
        for item, qty in items.items():
            base, group, rank, delta, pct = total, None, None, None, None
            if item in eligible:
                rank = 1 + sum(v > qty for v in eligible.values())
            if code in ("BQ01", "TOTAL"):
                base = None
                if code == "BQ01" and str(int(item)-1) in items:
                    delta = qty - items[str(int(item)-1)]
            if code == "BQ07":
                base, group = counts["valid", ""][item], counts["group", ""][item]
            if base and not (code == "BQ07" and not item):
                pct = (Decimal(100 * qty) / base).quantize(Decimal("0.01"), ROUND_HALF_UP)
            result[code, parent, item] = (qty, base, group, rank, delta, pct)
    return result


def compare(rows, reference):
    actual = {}
    for code, parent, item, *values in rows:
        key = code, parent, item
        require(key not in actual, f"duplicate {key}")
        measures = tuple(None if x == "NULL" else Decimal(x) for x in values)
        require(reference.get(key) == measures, f"{key}: SQL {measures}, CSV {reference.get(key)}")
        actual[key] = measures
    require(actual.keys() == reference.keys(), f"missing {list(reference.keys() - actual.keys())[:3]}")
    return actual


def checkpoints(data):
    def share(code, item, parent=""):
        return list(map(int, data[code, parent, item][:2]))

    def top(code):
        names = [k for (c, _, k), v in data.items() if c == code and v[3] == 1]
        require(len(names) == 1, f"{code} leader on pinned CSV")
        return [names[0], *share(code, names[0])]

    return {
        "BQ01": {k: int(v[0]) for (c, _, k), v in data.items() if c == "BQ01"},
        "BQ02": top("BQ02"), "BQ03": share("BQ03", "Female"), "BQ04": top("BQ04"),
        "BQ05": top("BQ05"), "BQ06": share("BQ06", "1"),
        "BQ07": [list(map(int, data["BQ07", "", b][:3][::-1])) for b in BANDS],
        "BQ08": top("BQ08"), "BQ09": top("BQ09"),
        "BQ10": share("BQ10", "Skidded and overturned", "Car"),
        "BQ11": share("BQ11", "Journey as part of work", "36 - 45"),
        "BQ12": share("BQ12", "Going ahead other", "Entering roundabout"),
    }


def audit_mysql(cases):
    sql_hash = sha(SQL)
    query = SQL.read_text(encoding="utf-8").strip().removesuffix(";")
    baseline = json.loads((ROOT / "reports/P06.json").read_text(encoding="utf-8"))
    require(baseline["source_sha256"] == SHA, "P06 lineage")
    with connect() as db:
        db.run("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        db.run("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
        [[version, port, user]] = db.run("SELECT VERSION(), @@port, CURRENT_USER()")
        require(version.startswith("8.4.") and port == "3306" and user == baseline["account"], "server")
        report = dict(mysql=version, port=int(port), account=user, source_sha256=SHA,
                      sql_sha256=sql_hash, cases={})
        [[size, batch, ids, total]] = db.run(
            f"SELECT COUNT(*), SUM(source_sha256=UNHEX('{SHA}')), COUNT(DISTINCT id), "
            "SUM(involvement_count) FROM projectgroup14_dw.Fact_Vehicle_Involvement")
        require(all(int(x) == N for x in (size, batch, ids, total)), "fact batch")
        raw = db.run("SELECT `Year`, COUNT(*) FROM projectgroup14_staging.vehicle_raw GROUP BY `Year`")
        report["staging_by_year"] = {year: int(n) for year, n in sorted(raw)}
        for name, filters in CASES.items():
            print("Checking", name, flush=True)
            for variable, value in zip(("year", "type", "age"), filters, strict=True):
                literal = "NULL" if value is None else "X'" + str(value).encode().hex() + "'"
                db.run(f"SET @p07_{variable}={literal}")
            data = compare(db.rows(query), expected(cases[name]))
            qty = int(data["TOTAL", "", ""][0])
            require((qty == 0) == (name == "empty"), f"unexpected volume {name}")
            report["cases"][name] = dict(rows=qty, cells=len(data),
                                         by_code=dict(sorted(Counter(k[0] for k in data).items())))
            if name == "all":
                kpi = checkpoints(data)
                require(kpi == baseline["kpi"] and len(kpi) == 12, "P06 KPI")
                require(kpi["BQ01"] == report["staging_by_year"], "staging by year")
                report["kpi"] = kpi
                report["delta_2010"] = int(data["BQ01", "", "2010"][4])
                report["car_missing_skid"] = int(data["BQ10", "Car", ""][0])
            print("PASS", name, qty, len(data), flush=True)
        db.run("COMMIT")
    require(sha(SQL) == sql_hash and sha(SOURCE) == SHA, "input changed")
    return report


def main():
    report = audit_mysql(source_counts())
    save_report(ROOT / "reports/P07.json", report)
    print("PASS P07 MySQL 3306, BQ01-BQ12 against Vehicle.csv")


if __name__ == "__main__":
    main()
