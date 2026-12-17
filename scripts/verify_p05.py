"""Run the P05 DDL on an isolated Windows MySQL 8.4 instance, without TCP."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from check_p00 import ROOT
from clean_p03 import FLAGS
from verify_p03 import require
from verify_p04 import DIMENSIONS, FACT_FIELDS

SQL = ROOT / "sql"
DDL = [SQL / "staging/01_vehicle_raw.sql", SQL / "warehouse/02_star.sql"]
SEED = SQL / "warehouse/03_unknown.sql"
CHECK = SQL / "04_check.sql"
VALID = ROOT / "tests/p05_valid.sql"
REPORT = ROOT / "reports/P05.json"
DEFAULT_BIN = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "MySQL/MySQL Server 8.4/bin"


@contextmanager
def sandbox(bin_dir, *, include_channel=False):
    """Never point a test at the system service, even if it is already running."""
    server = str(bin_dir / "mysqld.exe")
    client = str(bin_dir / "mysql.exe")
    version = subprocess.check_output([server, "--no-defaults", "--version"], text=True)
    require("Ver 8.4." in version, "MySQL 8.4 required")
    channel = "P05_" + uuid4().hex
    with tempfile.TemporaryDirectory(prefix="ProjectGroup14_P05_") as work:
        data = Path(work) / "data"
        common = [server, "--no-defaults", f"--datadir={data}", "--console",
                  "--skip-networking", "--mysqlx=OFF", "--skip-log-bin",
                  "--shared-memory", f"--shared-memory-base-name={channel}"]
        result = subprocess.run([*common, "--initialize-insecure"], capture_output=True, timeout=90)
        require(result.returncode == 0, result.stderr.decode(errors="replace"))

        def query(sql, *, account="pg14_test", error=None):
            result = subprocess.run(
                [client, "--no-defaults", "--no-login-paths", "--protocol=MEMORY",
                 f"--shared-memory-base-name={channel}", f"--user={account}", "--skip-password",
                 "--batch", "--skip-column-names", "--default-character-set=utf8mb4"],
                input=sql, text=True, encoding="utf-8", errors="replace", capture_output=True,
                timeout=30,
            )
            if error is not None:
                require(result.returncode != 0 and f"ERROR {error} " in result.stderr,
                        f"expected MySQL {error}: {result.stderr or sql}")
            elif result.returncode:
                raise RuntimeError(result.stderr)
            return result.stdout.strip()

        with (Path(work) / "server.log").open("wb") as log:
            process = subprocess.Popen(common, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                for _ in range(120):
                    if process.poll() is not None:
                        raise RuntimeError(Path(log.name).read_text(errors="replace"))
                    try:
                        location = query("SELECT @@datadir", account="root")
                        break
                    except RuntimeError:
                        time.sleep(0.25)
                else:
                    raise TimeoutError("P05 shared memory startup")
                require(Path(location).samefile(data), "unexpected MySQL data directory")
                query(r"""
                    CREATE USER 'pg14_test'@'localhost';
                    GRANT CREATE, SELECT, INSERT, UPDATE ON `projectgroup14\_staging`.*
                        TO 'pg14_test'@'localhost';
                    GRANT CREATE, SELECT, INSERT, UPDATE, REFERENCES ON `projectgroup14\_dw`.*
                        TO 'pg14_test'@'localhost';
                """, account="root")
                yield (query, channel) if include_channel else query
            finally:
                if process.poll() is None:
                    try:
                        query("SHUTDOWN", account="root")
                        process.wait(timeout=30)
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait(timeout=10)


def check_structure(query):
    """Compare real table columns, PKs and FK targets with the source and P04."""
    raw = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))["fields"]
    fact = "fact_vehicle_involvement"
    expected = {
        "vehicle_raw": ["source_sha256", "source_row", *raw],
        fact: ["source_sha256", *FACT_FIELDS, "involvement_count", *DIMENSIONS],
    }
    parents = {key: "dim_" + key.removesuffix("_key") for key in DIMENSIONS}
    for key, table in parents.items():
        expected[table] = [key, *DIMENSIONS[key]]
    columns = query("""
        SELECT LOWER(table_name), column_name, is_nullable, column_type
        FROM information_schema.columns
        WHERE table_schema IN ('projectgroup14_staging', 'projectgroup14_dw')
        ORDER BY table_name, ordinal_position
    """)
    actual = {}
    for line in columns.splitlines():
        table, name, nullable, sql_type = line.split("\t")
        actual.setdefault(table, []).append(name)
        if table in (fact, "vehicle_raw"):
            require(nullable == "NO", f"{table}.{name} nullable")
        if name in DIMENSIONS:
            require(sql_type == "int unsigned", f"{table}.{name} key type")
        if table == "vehicle_raw" and name in raw:
            require(sql_type.startswith("varchar("), f"raw type of {name}")
    require(set(expected) == set(actual), "unexpected tables")
    primary = query("""
        SELECT LOWER(table_name), GROUP_CONCAT(column_name ORDER BY ordinal_position)
        FROM information_schema.key_column_usage
        WHERE table_schema IN ('projectgroup14_staging', 'projectgroup14_dw')
          AND constraint_name = 'PRIMARY'
        GROUP BY table_name
    """)
    primary = dict(line.split("\t") for line in primary.splitlines())
    for table, fields in expected.items():
        require(sorted(actual[table]) == sorted(fields), f"columns of {table}")
        pk = fields[:2] if table in (fact, "vehicle_raw") else fields[:1]
        require(primary[table] == ",".join(pk), f"PK of {table}")
    require(actual["vehicle_raw"] == expected["vehicle_raw"], "raw CSV order")
    references = query("""
        SELECT column_name, LOWER(referenced_table_name), referenced_column_name
        FROM information_schema.key_column_usage
        WHERE table_schema = 'projectgroup14_dw' AND referenced_table_name IS NOT NULL
    """)
    require(set(references.splitlines()) == {f"{k}\t{t}\t{k}" for k, t in parents.items()},
            "P04 relationships")
    for key, table in parents.items():
        require(query(f"SELECT COUNT(*), SUM({key}=0) FROM projectgroup14_dw.{table}") == "1\t1",
                f"seed or rollback of {table}")


def invalid_cases():
    """Each mutation runs against the same valid fixture, rolled back on disconnect."""
    raw = "projectgroup14_staging.vehicle_raw"
    yield "staging_pk", 1062, f"INSERT INTO {raw} SELECT * FROM {raw}"
    yield "staging_row", 3819, f"UPDATE {raw} SET source_row=0"
    yield "staging_hash", 3819, f"UPDATE {raw} SET source_sha256=X'AB'"
    yield "fact_pk", 1062, "INSERT INTO Fact_Vehicle_Involvement SELECT * FROM Fact_Vehicle_Involvement"
    for table, values in {
        "Year": "2005", "Driver": "'36 - 45','Female','Rural',NULL",
        "Vehicle": "'109','Hãng A',NULL,NULL,NULL,NULL,NULL",
        "Journey": "'Not known'", "Collision": "NULL,'None',NULL,NULL,NULL",
        "Manoeuvre": "'Going ahead other'", "Junction": "'Entering roundabout',NULL",
    }.items():
        yield "unique_" + table, 1062, f"INSERT INTO Dim_{table} VALUES (99,{values})"
        yield "empty_" + table, 3819, f"INSERT INTO Dim_{table} ({table.lower()}_key) VALUES (99)"
    for name, sql in {
        "zero_member": "UPDATE Dim_Year SET year=2009 WHERE year_key=0",
        "imd": "UPDATE Dim_Driver SET driver_imd_decile=11 WHERE driver_key=1",
        "lane": "UPDATE Dim_Junction SET restricted_lane_code=10 WHERE junction_key=1",
        "cc": "UPDATE Dim_Vehicle SET engine_cc=0 WHERE vehicle_key=1",
        "empty_label": "UPDATE Dim_Vehicle SET model='' WHERE vehicle_key=2",
        "missing_make": "UPDATE Dim_Vehicle SET make=NULL WHERE vehicle_key=1",
        "drive": "UPDATE Dim_Vehicle SET was_vehicle_left_hand_drive='Maybe' WHERE vehicle_key=1",
    }.items():
        yield name, 3819, sql
    update = "UPDATE Fact_Vehicle_Involvement SET {} WHERE id='A-2'"
    for key in DIMENSIONS:
        yield "orphan_" + key, 1452, update.format(key + "=999")
        yield "unknown_" + key, 3819, update.format(key + "=0")
    yield "null_fk", 1048, update.format("journey_key=NULL")
    yield "referenced_parent", 1451, "UPDATE Dim_Driver SET driver_key=99 WHERE driver_key=1"
    for change in ["id='A-0'", "source_sha256=X'12'", "vehicle_reference=0", "involvement_count=2",
                   *[f"{name}=2" for name in FLAGS]]:
        yield change.split("=")[0], 3819, update.format(change)


def audit(query):
    version, port, account, isolated = query(
        "SELECT VERSION(), @@port, CURRENT_USER(), @@skip_networking").split("\t")
    require(isolated == "1" and account == "pg14_test@localhost", "sandbox identity")
    require(query("""SELECT COUNT(*) FROM information_schema.schemata
                     WHERE schema_name IN ('projectgroup14_dw','projectgroup14_staging')""") == "0",
            "schemas already exist")
    for path in [*DDL, SEED, SEED]:
        query(path.read_text(encoding="utf-8"))
    check_structure(query)
    check = CHECK.read_text(encoding="utf-8")
    summary = query(check).split("\t")
    require(summary == [version, port, account, "9", "7", "7", "24", "7", "0", "0"],
            f"unexpected schema summary {summary}")
    print("PASS MySQL", version, account, "DDL, P04 keys, checks, seed twice", flush=True)
    fixture = VALID.read_text(encoding="utf-8")
    valid = query(fixture + """
        SELECT COUNT(*) FROM projectgroup14_staging.vehicle_raw
        WHERE Driver_IMD_Decile = '' AND Hit_Object_in_Carriageway = 'None'
          AND Journey_Purpose_of_Driver = 'Data missing or out of range'
          AND `Engine_Capacity_.CC.` = '96000.0';
        SELECT COUNT(*), SUM(involvement_count), SUM(journey_key = 0), SUM(collision_key = 0)
        FROM Fact_Vehicle_Involvement
        JOIN Dim_Year USING (year_key) JOIN Dim_Driver USING (driver_key)
        JOIN Dim_Vehicle USING (vehicle_key) JOIN Dim_Journey USING (journey_key)
        JOIN Dim_Collision USING (collision_key) JOIN Dim_Manoeuvre USING (manoeuvre_key)
        JOIN Dim_Junction USING (junction_key)
        WHERE engine_cc = 96000 AND make = 'Hãng A' AND restricted_lane_code = 0;
        ROLLBACK;
    """)
    require(valid == "1\n3\t3\t2\t1", f"invalid join or raw data: {valid}")
    rejected = {}
    for case, code, statement in invalid_cases():
        query(fixture + "\n" + statement + ";", error=code)
        rejected[case] = code
    check_structure(query)
    require(query(check).split("\t") == summary, "test records persisted")
    print("PASS valid raw row, 3 joined facts,", len(rejected), "rejections, rollback")
    return dict(mysql=version, transport="shared memory", test_account=account,
                sql_sha256={p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                            for p in [*DDL, SEED, CHECK, VALID]},
                schema=dict(zip(["tables", "foreign_keys", "unique_keys", "checks", "unknowns",
                                 "raw_rows", "facts"], map(int, summary[3:]), strict=True)),
                joined_fixture_rows=3, rejected=rejected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, default=DEFAULT_BIN)
    parser.add_argument("--write-report", action="store_true")
    args = parser.parse_args()
    with sandbox(args.bin_dir) as query:
        result = audit(query)
    if args.write_report:
        REPORT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    expected = json.loads(REPORT.read_text(encoding="utf-8"))
    # Allow patch releases within 8.4, while retaining the exact version of the saved run.
    require(result["mysql"].startswith("8.4.") and expected["mysql"].startswith("8.4."), "version")
    require(result == {**expected, "mysql": result["mysql"]}, "P05 report mismatch")
    print("PASS reports/P05.json")


if __name__ == "__main__":
    main()
