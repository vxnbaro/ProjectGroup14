"""P03: produce a lossless, MySQL-friendly CSV for the pinned P00 input."""
import csv
import json
import tempfile
from collections import Counter
from pathlib import Path

import pandas as pd

from profile_p02 import ROOT, SHA, N, FIELDS, MISS, check, digest

SOURCE = ROOT / "Vehicle.csv"
OUTPUT = ROOT / "data/processed/Vehicle_clean.csv"
REPORT = ROOT / "reports/P03.json"
ALIASES = [name.lower() for name in FIELDS]
ALIASES[5] = "engine_cc"
ALIASES[17] = "restricted_lane_code"
ALIASES[22] = "first_point_of_impact"
FLAGS = ["duplicate_23", "duplicate_22", "type_unmapped", "age_iqr", "cc_iqr",
         "age_over_50", "cc_over_10000", "purpose_mixed", "purpose_unknown"]
HEADER = ALIASES + ["blank_fields", "marker_fields"] + FLAGS
DECIMAL = (2, 4, 5, 17)


def normalize(row):
    """Precondition: validated source domains; missing values remain reversible."""
    cells = list(row)
    blanks, markers = [], []
    for i, value in enumerate(row):
        if not value:
            blanks.append(ALIASES[i])
        elif value == MISS:
            markers.append(ALIASES[i])
            cells[i] = ""
    for i in DECIMAL:
        if cells[i]:
            digits = cells[i].removesuffix(".0")
            if not digits.isdecimal() or digits + ".0" != cells[i]:
                raise ValueError(f"bad integer representation in {FIELDS[i]}")
            cells[i] = digits
    return cells, "|".join(blanks), "|".join(markers)


def flags(cells, dup23, dup22):
    age = int(cells[2])
    cc = int(cells[5]) if cells[5] else None
    return (int(dup23), int(dup22), int(cells[20].isdigit()), int(age > 23),
            int(cc is not None and not 250.5 <= cc <= 3046.5),
            int(age > 50), int(cc is not None and cc > 10000),
            int(cells[8] == "Other/Not known (2005-10)"), int(cells[8] == "Not known"))


def load_snapshot(src, baseline):
    check(digest(src) == SHA == baseline["sha256"], "P00 or P02 hash mismatch")
    data = pd.read_csv(src, dtype=str, na_filter=False, skip_blank_lines=False,
                       encoding="utf-8-sig")
    check(list(data.columns) == FIELDS and len(data) == N, "schema/size")
    check(all(v == f"A-{i}" for i, v in enumerate(data.ID, 1)), "ID sequence")
    for name in FIELDS[1:]:
        check(data[name].value_counts().to_dict() == baseline["columns"][name]["frequencies"],
              "unexpected source domain: " + name)
    return data


def export(data, path, baseline):
    # Compare before converting the two different missing states to empty fields.
    dup23 = data.iloc[:, 1:].duplicated(keep=False).to_numpy()
    dup22 = data.drop(columns=["ID", "Vehicle_Reference"]).duplicated(keep=False).to_numpy()
    totals = [0] * len(FLAGS)
    years = Counter()
    changed = 0
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for row, first, second in zip(data.itertuples(index=False, name=None), dup23, dup22,
                                      strict=True):
            cells, blanks, markers = normalize(row)
            indicators = flags(cells, first, second)
            years[cells[23]] += 1
            changed += tuple(cells) != row
            for i, bit in enumerate(indicators):
                totals[i] += bit
            writer.writerow([*cells, blanks, markers, *indicators])
    check(years == baseline["kpi"]["BQ01"] and years.total() == N, "year totals")
    check(totals[:2] == [baseline["keys"][key]["involved"]
                         for key in ("without_ID", "without_ID_ref")], "duplicate totals")
    rules = {}
    for i, name in enumerate(FIELDS):
        col = baseline["columns"].get(name, {})
        empty, marked = col.get("blank", 0), col.get("marker", 0)
        rules[name] = dict(target=ALIASES[i], blank=empty, marker_to_empty=marked,
                           integer_conversions=N-empty-marked if i in DECIMAL else 0)
    return dict(version=1, input_sha256=SHA, output_sha256=digest(path),
                input_rows=len(data), kept=years.total(), removed=0, changed_rows=changed,
                columns=rules, flags=dict(zip(FLAGS, totals)), by_year=dict(years))


def publish(candidate, destination):
    # Windows can reject replacement while another program reads an existing file.
    if destination.is_file() and digest(candidate) == digest(destination):
        return
    candidate.replace(destination)


def main():
    baseline = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))
    data = load_snapshot(SOURCE, baseline)
    print("Validated source and P02 frequencies", flush=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as work:
        candidate = Path(work) / OUTPUT.name
        result = export(data, candidate, baseline)
        check(digest(SOURCE) == SHA, "source changed during run")
        manifest = Path(work) / REPORT.name
        manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        publish(candidate, OUTPUT)
        publish(manifest, REPORT)
    print(result["kept"], result["flags"], result["output_sha256"])


if __name__ == "__main__":
    main()
