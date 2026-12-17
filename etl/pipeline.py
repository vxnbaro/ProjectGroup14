"""P06 coordinator. Staging and the star have separate commit points."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from .audit import verify_star
from .load import FACT, RAW, batch_count, load_star, stage
from .mysql import connect
from .snapshot import DIMENSIONS, ROOT, production, require

LOCK = "projectgroup14.p06"
REPORT = ROOT / "reports/P06.json"


def begin(db, source, report):
    [[version, user, strict, fk]] = db.run(
        "SELECT VERSION(), CURRENT_USER(), @@sql_mode, @@foreign_key_checks")
    require(version.startswith("8.4.") and user in ("pg14_etl@127.0.0.1", "pg14_etl@localhost"),
            "expected MySQL 8.4 pg14_etl")
    require("STRICT_" in strict and fk == "1", "strict mode and foreign keys required")
    require(db.scalar(f"SELECT GET_LOCK('{LOCK}', 2)") == 1, "P06 already running")
    db.run(f"SET @batch=UNHEX('{source.digest}')")
    check = (ROOT / "sql/04_check.sql").read_text(encoding="utf-8").strip().removesuffix(";")
    [summary] = db.run(check)
    require(summary[3:8] == ["9", "7", "7", "24", "7"], "P05 DDL/seed drift")
    report.update(mysql=version, account=user, port=int(summary[1]))


def pipeline(db, source, report, *, verify_only=False):
    start = time.monotonic()
    report.update(source_sha256=source.digest, clean_sha256=source.clean_digest,
                  source_rows=source.size, phase="inputs", timings={})

    def phase(name):
        nonlocal start
        now = time.monotonic()
        report["timings"][report["phase"]] = round(now - start, 2)
        report["phase"] = name
        start = now
        print(f"P06 {name}", flush=True)

    source.validate_files()
    clean = source.read_clean()
    begin(db, source, report)
    raw_before = batch_count(db, RAW, source)
    fact_before = batch_count(db, FACT, source)
    require(raw_before or not fact_before, "fact without staging")
    phase("staging")
    db.run("START TRANSACTION READ ONLY" if raw_before or verify_only else "START TRANSACTION")
    count = stage(db, source, clean, not verify_only)
    source.validate_files()
    db.run("COMMIT")
    report.update(staging_rows=count, staging_added=count - raw_before)
    phase("warehouse")
    db.run("START TRANSACTION READ ONLY" if fact_before or verify_only else "START TRANSACTION")
    added = dict.fromkeys([*DIMENSIONS, "facts"], 0)
    if not fact_before:
        require(not verify_only, "missing warehouse batch")
        added = load_star(db, source, clean)
    phase("reconcile")
    actual = verify_star(db, source, clean)
    db.run("COMMIT")
    report.update(warehouse_added=added, **actual, rejected_rows=0)
    phase("complete")
    print("PASS staging, joined P03 fields, BQ01-BQ12", count, "added", added["facts"], flush=True)


def save_report(path, result):
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                            delete=False) as out:
        json.dump(result, out, indent=2, ensure_ascii=False)
        out.write("\n")
    Path(out.name).replace(path)


def execute(verify_only=False):
    current = dict(started=datetime.now(timezone.utc).isoformat(), phase="connect")
    try:
        with connect() as db:
            pipeline(db, production(), current, verify_only=verify_only)
            if not verify_only:
                # Keep the named lock through publication so a concurrent rerun
                # cannot overwrite the history between reading it and replacing it.
                publish(current)
            return current
    except (ValueError, RuntimeError, OSError) as exc:
        # Local failure log only. Never overwrite the last successful report.
        with (ROOT / "reports/P06-errors.log").open("a", encoding="utf-8") as log:
            issue = type(exc).__name__
            if isinstance(exc, ValueError):
                issue = str(exc)
            elif isinstance(exc, RuntimeError) and str(exc).startswith("ERROR "):
                issue = "MySQL " + str(exc).split()[1]
            log.write(json.dumps(dict(time=current["started"], phase=current["phase"], error=issue)) + "\n")
        raise SystemExit(f"P06 failed during {current['phase']}: {exc}") from exc


def accept(run=execute):
    """Require a repeat with zero inserts and matching results from three sessions."""
    print("P06 1/3: load or resume", flush=True)
    first = run()
    print("P06 2/3: repeat load", flush=True)
    repeat = run()
    if repeat["staging_added"] or any(repeat["warehouse_added"].values()):
        raise SystemExit("P06 failed: repeat load inserted rows")
    print("P06 3/3: independent read-only audit", flush=True)
    audit = run(verify_only=True)
    for field in ("mysql", "port", "account", "source_sha256", "clean_sha256", "source_rows",
                  "staging_rows", "joined_rows", "involvement_count", "rejected_rows",
                  "dimensions", "kpi"):
        if not first[field] == repeat[field] == audit[field]:
            raise SystemExit(f"P06 failed: {field} differs between sessions")
    return first, repeat, audit


def publish(current):
    runs = []
    if REPORT.exists():
        previous = json.loads(REPORT.read_text(encoding="utf-8"))
        if previous["source_sha256"] == current["source_sha256"]:
            runs = previous["runs"]
    fields = ("started", "timings", "staging_added", "warehouse_added")
    runs.append({k: current[k] for k in fields})
    summary = {k: v for k, v in current.items() if k not in fields}
    save_report(REPORT, dict(summary, runs=runs))
