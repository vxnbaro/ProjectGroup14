"""Second pass using only the standard library, without pandas inference."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "703fc2ba735ef5aef655960bcc19786f543ec038c433ab5bd949857a9a6fee23"


def equal(actual, expected, label):
    if actual != expected:
        raise ValueError(f"Mismatch: {label}")


def rows(stream, header):
    reader = csv.reader(stream, strict=True)
    equal(next(reader, None), header, "header")
    for i, row in enumerate(reader, 1):
        equal(len(row), 24, f"width at {i}")
        equal(row[0], f"A-{i}", f"ID at {i}")
        yield row


def run():
    src = ROOT / "Vehicle.csv"
    with src.open("rb") as stream:
        equal(hashlib.file_digest(stream, "sha256").hexdigest(), EXPECTED, "SHA")
    report = json.loads((ROOT / "reports/P02.json").read_text(encoding="utf-8"))
    equal(report["sha256"], EXPECTED, "report source")
    fields = report["fields"]
    freq = [Counter() for _ in fields]
    signatures, short, pairs = Counter(), Counter(), Counter()
    n = blanks = markers = both = 0
    buckets = [[0, 0, 0] for _ in range(4)]
    moves, points = Counter(), Counter()
    cross = Counter()
    with src.open(encoding="utf-8-sig", newline="") as f:
        for r in rows(f, fields):
            n += 1
            for j in range(1, 24):
                freq[j][r[j]] += 1
            # Separator is forbidden here so this encoding is injective.
            if any("\x1f" in item for item in r):
                raise ValueError("reserved separator")
            signatures["\x1f".join(r[1:]).encode()] += 1
            short["\x1f".join(r[1:19]+r[20:]).encode()] += 1
            pairs[r[23], r[19]] += 1
            missing = "Data missing or out of range" in r
            blanks += "" in r
            markers += missing
            both += missing and "" in r
            cc = float(r[5]) if r[5] else None
            b = buckets[3 if cc is None else int(cc > 1000)+int(cc > 2000)]
            b[0] += 1
            b[1] += r[14] != "Data missing or out of range"
            b[2] += r[14].startswith("Skidded")
            if r[22] not in ("Did not impact", "Data missing or out of range"):
                points[r[22]] += 1
                moves[r[18]] += 1
            cross[10] += r[20] == "Car" and r[14] == "Skidded and overturned"
            cross[11] += r[1] == "36 - 45" and r[8] == "Journey as part of work"
            cross[12] += r[9] == "Entering roundabout" and r[18] == "Going ahead other"
    equal(n, 1048575, "rows")
    equal(report["rows"], n, "report rows")
    for field, counter in zip(fields[1:], freq[1:]):
        equal(dict(counter), report["columns"][field]["frequencies"], field)
    for label, counts in [("without_ID", signatures), ("without_ID_ref", short),
                          ("Vehicle_Reference", freq[19]), ("Year+ref", pairs)]:
        groups = sum(v > 1 for v in counts.values())
        equal(report["keys"][label], dict(distinct=len(counts), extra=n-len(counts),
              groups=groups, involved=n-len(counts)+groups), label)
    equal([report["quality"][k] for k in ("blank_rows","marker_rows","either")],
          [blanks, markers, blanks+markers-both], "missing")
    def top(counter):
        return [*counter.most_common(1)[0], counter.total()]
    expected = [dict(freq[23]), top(freq[1]), [freq[13]["Female"], n], top(freq[20]),
                top(freq[10]), [freq[2]["1.0"], n], buckets, top(moves), top(points),
                [cross[10], freq[20]["Car"]], [cross[11], freq[1]["36 - 45"]],
                [cross[12], freq[9]["Entering roundabout"]]]
    for i, item in enumerate(expected, 1):
        equal(report["kpi"][f"BQ{i:02}"], item, f"BQ{i:02}")
    print("PASS SHA, strict CSV, ordered IDs, 23 frequency tables, duplicates, missing, BQ01-12")


if __name__ == "__main__":
    run()
