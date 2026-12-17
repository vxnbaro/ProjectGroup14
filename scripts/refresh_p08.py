"""Export a consistent MySQL snapshot and prepare a local Power BI project."""
import argparse
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.mysql import connect

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "powerbi"
LOCAL = ROOT / "data/processed/P08"
MODEL = "Traffic.SemanticModel/model.bim"


def refresh(rebuild=False):
    baseline = json.loads((ROOT / "reports/P07.json").read_text(encoding="utf-8"))
    model = json.loads((SOURCE / MODEL).read_text(encoding="utf-8"))
    LOCAL.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL) as folder, connect() as db:
        db.run("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        db.run("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
        [[port, user]] = db.run("SELECT @@port,CURRENT_USER()")
        if (int(port), user) != (baseline["port"], baseline["account"]):
            raise ValueError("Unexpected MySQL service")
        digest = baseline["source_sha256"]
        [[size, known, total]] = db.run(
            f"SELECT COUNT(*),SUM(source_sha256=UNHEX('{digest}')),SUM(involvement_count) "
            "FROM projectgroup14_dw.Fact_Vehicle_Involvement")
        if not all(int(n) == baseline["cases"]["all"]["rows"] for n in (size, known, total)):
            raise ValueError("P07 batch mismatch")
        for table in model["model"]["tables"]:
            name = table["name"]
            columns = [col["sourceColumn"] for col in table["columns"]]
            sql = next(a["value"] for a in table["annotations"] if a["name"] == "P08Query")
            if not sql.startswith("SELECT ") or ";" in sql:
                raise ValueError(f"Invalid import query for {name}")
            with (Path(folder) / (name + ".csv")).open("w", encoding="utf-8", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(columns)
                i = 0
                for i, row in enumerate(db.rows(sql), 1):
                    if len(row) != len(columns):
                        raise ValueError(f"Column mismatch in {name}")
                    writer.writerow(row)
            if not i or (name == "Luot" and i != int(size)):
                raise ValueError(f"Unexpected row count in {name}")
            print(name, i, flush=True)
        db.run("COMMIT")
        for path in Path(folder).glob("*.csv"):
            path.replace(LOCAL / path.name)
    if rebuild or not (LOCAL / "Traffic.pbip").exists():
        shutil.copytree(SOURCE, LOCAL, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".pbi", "*.pbix", "*.gitkeep"))
        model["model"]["expressions"][0]["expression"] = f'"{LOCAL}"'
        (LOCAL / MODEL).write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
    print(LOCAL / "Traffic.pbip")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true", help="Replace local project definitions from Git")
    refresh(parser.parse_args().rebuild)
