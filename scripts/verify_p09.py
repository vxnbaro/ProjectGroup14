"""Live read-only acceptance across CSV, staging, star, SQL and Power BI Desktop."""
import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fractions import Fraction

from verify_p07 import CASES, N, ROOT, audit_mysql, checkpoints, expected, require, source_counts
from verify_p08 import compare_groups, desktop_port, queries, read
from etl.pipeline import execute, save_report
from etl.snapshot import production

REPORT = ROOT / "reports/P09.json"
CODES = {f"BQ{i:02d}" for i in range(1, 13)}


def check_shares(groups):
    totals = defaultdict(Fraction)
    for (code, parent, _), (qty, base, *_) in groups.items():
        if code in ("BQ01", "BQ07"):
            continue
        require(base is not None and base > 0 and 0 <= qty <= base, f"invalid ratio {code}")
        totals[code, parent] += Fraction(int(qty), int(base))
    for key, value in totals.items():
        require(value == 1, f"incomplete shares {key}")
    return len(totals)


def desktop_cases(port, cases):
    report = {}
    for name, values in CASES.items():
        axes = ("'Year'[Nam]", "Vehicle[Loai]", "Driver[TuoiLai]")
        filters = [f"TREATAS({{{json.dumps(v)}}}, {axis})"
                   for axis, v in zip(axes, values, strict=True) if v is not None]
        rows = read(port, queries(filters))
        groups, counts, totals = compare_groups(rows, expected(cases[name]))
        require(totals == {k: c["TOTAL", ""][""] for k, c in cases.items()}, "DAX totals")
        if name == "all":
            require(counts.keys() == CODES, "missing KPI")
            kpi = checkpoints(groups)
        if name in ("all", "car"):
            require(groups["BQ10", "Car", ""][:2] == (18, 687410), "missing Car states")
        report[name] = dict(rows=totals[name], groups=dict(counts), shares=check_shares(groups))
        print("PASS Desktop", name, totals[name], len(groups), flush=True)
    return report, kpi


def reconcile(warehouse, sql, desktop, dax, csv):
    require(warehouse["port"] == sql["port"] == 3306 and warehouse["mysql"] == sql["mysql"],
            "MySQL service")
    require(warehouse["source_sha256"] == sql["source_sha256"] == production().digest, "lineage")
    for field in ("source_rows", "staging_rows", "joined_rows", "involvement_count"):
        require(warehouse[field] == N, field)
    require(warehouse["rejected_rows"] == 0 and sql["car_missing_skid"] == 18, "lost rows")
    require(csv.keys() == CODES and csv == warehouse["kpi"] == sql["kpi"] == dax, "KPI drift")
    for name in CASES:
        mysql = sql["cases"][name]
        by_code = {k: v for k, v in mysql["by_code"].items() if k in CODES}
        require(desktop[name]["rows"] == mysql["rows"] and desktop[name]["groups"] == by_code,
                f"SQL vs DAX {name}")
    return {code: dict(csv=csv[code], star=warehouse["kpi"][code],
                       mysql=sql["kpi"][code], dax=dax[code]) for code in sorted(CODES)}


def run(port):
    started = datetime.now(timezone.utc).isoformat()
    with ThreadPoolExecutor(max_workers=2) as pool:
        star = pool.submit(execute, verify_only=True)
        cases = source_counts()
        print("PASS CSV all filters", flush=True)
        sql_job = pool.submit(audit_mysql, cases)
        desktop, dax = desktop_cases(port, cases)
        warehouse, sql = star.result(), sql_job.result()
    csv = checkpoints(expected(cases["all"]))
    kpi = reconcile(warehouse, sql, desktop, dax, csv)
    production().validate_files()
    summary = {k: warehouse[k] for k in ("source_rows", "staging_rows", "joined_rows",
               "involvement_count", "rejected_rows", "dimensions", "source_sha256", "clean_sha256")}
    result = dict(started_utc=started, completed_utc=datetime.now(timezone.utc).isoformat(),
                  mysql=sql["mysql"], port=sql["port"], sql_sha256=sql["sql_sha256"],
                  desktop="Power BI Desktop ADOMD", warehouse=summary, cases=desktop,
                  sql_cells={k: v["cells"] for k, v in sql["cases"].items()},
                  car_missing_skid=sql["car_missing_skid"], kpi=kpi)
    save_report(REPORT, result)
    print("PASS P09 CSV / MySQL / Power BI, 12 KPIs, 5 cases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, help="Power BI Desktop Analysis Services port")
    run(parser.parse_args().port or desktop_port())
