"""Isolated integration tests using the same MySQL 8.4 DDL as the local service."""
import argparse
import csv
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from verify_p05 import DDL, DEFAULT_BIN, SEED, SQL, sandbox

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.mysql import connect
from etl.snapshot import (FIELDS, FLAGS, HEADER, Snapshot, build_star, join_star,
                          production, reference_cells, require, sha)
from etl.pipeline import LOCK, pipeline, save_report
from etl.load import FACT, RAW
from clean_p03 import normalize, flags


def fixture(folder):
    raw, clean = folder / "raw.csv", folder / "clean.csv"
    with raw.open("w", encoding="utf-8", newline="") as a, clean.open("w", encoding="utf-8", newline="") as b:
        left, right = csv.writer(a), csv.writer(b)
        left.writerow(FIELDS)
        right.writerow(HEADER)
        for i in range(1, 5003):
            row = [f"A-{i}", "36 - 45", "1.0", "Rural", "", "96000.0", "None", "None",
                   "Not known", "Entering roundabout", "Hãng A", 'A,"B"', "Petrol", "Female",
                   "None", "No tow/articulation", "Did not leave carriageway", "0.0",
                   "Going ahead other", "1", "Car", "No", "Front", "2005"]
            if i == 1:
                row[5], row[11], row[17] = "", "None", ""
                for idx in (6, 7, 8, 14, 16, 18, 22):
                    row[idx] = "Data missing or out of range"
            elif i == 2:
                row[10], row[22] = "hãng A", "Data missing or out of range"
            left.writerow(row)
            cells, blank, marked = normalize(row)
            right.writerow([*cells, blank, marked, *flags(cells, i >= 3, i >= 3)])
    frame = pd.read_csv(clean, dtype=str, na_filter=False)
    fact, dims = build_star(frame)
    stats = {k: dict(known_members=len(d) - 1, unknown_rows=int(fact[k].eq(0).sum()))
             for k, d in dims.items()}
    return Snapshot(raw, clean, sha(raw), sha(clean), len(frame), stats,
                    reference_cells(join_star(fact, dims)), frame[FLAGS].astype(int).sum().to_dict())


def exercise(source, small):
    with sandbox(DEFAULT_BIN, include_channel=True) as (admin, channel):
        for path in [*DDL, SEED]:
            admin(path.read_text(encoding="utf-8"))
        grants = (SQL / "05_etl_account.sql").read_text(encoding="utf-8")
        # Exercise the exact production DCL too. Do not print the generated password.
        admin(grants, account="root")
        permissions = admin("""
            SELECT COUNT(*), COUNT(DISTINCT table_name)
            FROM information_schema.table_privileges
            WHERE REPLACE(grantee, CHAR(39), '') = 'pg14_etl@127.0.0.1'
              AND privilege_type IN ('INSERT', 'SELECT') AND is_grantable = 'NO'
        """, account="root")
        require(permissions == "18\t9", "project ETL grants")
        # Random, process-local shared-memory endpoint with TCP and X disabled.
        admin(grants.replace("'127.0.0.1'", "'localhost'").replace(" IDENTIFIED BY RANDOM PASSWORD", ""),
              account="root")
        options = ["--no-login-paths", "--protocol=MEMORY", f"--shared-memory-base-name={channel}",
                   "--user=pg14_etl", "--skip-password"]

        def run(read_only=False):
            report = {}
            with connect(options) as db:
                pipeline(db, source, report, verify_only=read_only)
            return report

        if small:
            with connect(options) as holder:
                require(holder.scalar(f"SELECT GET_LOCK('{LOCK}',0)") == 1, "lock")
                try:
                    run()
                except ValueError as exc:
                    require("already running" in str(exc), str(exc))
                else:
                    raise AssertionError("concurrent session accepted")
            admin("INSERT INTO projectgroup14_dw.Dim_Year VALUES (20, 2005)")
            with patch("etl.pipeline.verify_star", side_effect=InterruptedError("test")):
                try:
                    run()
                except InterruptedError:
                    pass
                else:
                    raise AssertionError("missing interruption")
            require(int(admin(f"SELECT COUNT(*) FROM {RAW}")) == source.size, "staging lost")
            require(admin(f"SELECT COUNT(*) FROM {FACT}") == "0", "partial facts")
            require(admin("SELECT COUNT(*) FROM projectgroup14_dw.Dim_Vehicle") == "1", "partial dimensions")
            print("PASS lock and rollback after simulated interruption", flush=True)
        first = run()
        second = run()
        audit = run(True)
        require(first["warehouse_added"]["facts"] == source.size, "initial load")
        require(first["staging_added"] == (0 if small else source.size), "resume")
        require(not second["staging_added"] and not any(second["warehouse_added"].values()), "rerun")
        require(first["kpi"] == second["kpi"] == audit["kpi"], "KPI drift")
        if small:
            require(first["warehouse_added"]["year_key"] == 0, "reused dimension")
            admin(f"UPDATE {FACT} SET age_of_vehicle=7 WHERE id='A-1'")
            try:
                run(True)
            except ValueError as exc:
                require("warehouse mismatch" in str(exc), str(exc))
            else:
                raise AssertionError("fact drift accepted")
            admin(f"UPDATE {RAW} SET model='drift' WHERE source_row=1")
            try:
                run()
            except ValueError as exc:
                require("staging differs" in str(exc), str(exc))
            else:
                raise AssertionError("staging drift accepted")
        print("PASS second load, independent audit and consistency checks", flush=True)
        if not small:
            save_report(SQL.parent / "reports/P06-sandbox.json", {
                "environment": "isolated MySQL 8.4 shared memory, not the local service",
                "first": first, "second": second, "audit": audit,
            })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        exercise(production() if args.full else fixture(Path(folder)), not args.full)
