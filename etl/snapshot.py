"""P03 row-level contract shared by preview, staging reconciliation and verification."""
import csv
import json
import sys
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from clean_p03 import FIELDS, FLAGS, HEADER, N, SHA, SOURCE, OUTPUT, flags, normalize
from verify_p03 import require, sha
from verify_p04 import CLEAN_SHA, DIMENSIONS, FACT_FIELDS, build_star, join_star, reference_cells


@dataclass(frozen=True)
class Snapshot:
    source: Path
    clean: Path
    digest: str
    clean_digest: str
    size: int
    dimensions: dict
    kpi: dict
    flags: dict

    def validate_files(self):
        require(sha(self.source) == self.digest, "Vehicle.csv SHA-256")
        require(sha(self.clean) == self.clean_digest, "Vehicle_clean.csv SHA-256")

    def raw_rows(self):
        with self.source.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.reader(stream, strict=True)
            require(next(rows, None) == FIELDS, "source header")
            n = 0
            for n, row in enumerate(rows, 1):
                require(len(row) == len(FIELDS) and row[0] == f"A-{n}", f"source row {n}: ID or width")
                yield row
            require(n == self.size, "source count")

    def read_clean(self):
        data = pd.read_csv(self.clean, dtype=str, na_filter=False, skip_blank_lines=False)
        require(list(data.columns) == HEADER and len(data) == self.size, "P03 header or size")
        require(data.id.is_unique, "duplicate ID in P03")
        require(data[FLAGS].isin(["0", "1"]).all().all(), "invalid P03 flag")
        require(data[FLAGS].astype("int8").sum().to_dict() == self.flags, "P03 flag totals")
        return data

    def reconcile(self, clean, staged=None):
        """Recalculate the transform from the original or the exact staging readback."""
        records = clean.itertuples(index=False, name=None)
        sources = [self.raw_rows(), records]
        if staged is not None:
            sources.append(staged)
        for n, items in enumerate(zip_longest(*sources), 1):
            raw, out = items[:2]
            require(raw is not None and out is not None, f"row {n}: source/clean count")
            if staged is not None:
                row = items[2]
                require(row is not None and row[0] == str(n) and row[1:] == raw,
                        f"row {n}: staging differs from source")
                raw = row[1:]
            cells, blanks, markers = normalize(raw)
            # The two whole-batch duplicate indicators come from the hash-pinned P03 file.
            bits = flags(cells, int(out[26]), int(out[27]))
            expected = (*cells, blanks, markers, *map(str, bits))
            if out != expected:
                field = next(k for k, a, b in zip(HEADER, expected, out) if a != b)
                raise ValueError(f"row {n}: P03 mismatch at {field}")


def production():
    p02, p03, p04 = [json.loads((ROOT / f"reports/P0{i}.json").read_text(encoding="utf-8"))
                      for i in (2, 3, 4)]
    require(SHA == p02["sha256"] == p03["input_sha256"] == p04["source_sha256"], "source lineage")
    require(CLEAN_SHA == p03["output_sha256"] == p04["clean_sha256"], "P03 lineage")
    require(N == p02["rows"] == p03["kept"] == p04["fact_rows"], "baseline counts")
    require(p02["kpi"] == p04["kpi"] and len(p04["kpi"]) == 12, "KPI baselines")
    return Snapshot(SOURCE, OUTPUT, SHA, CLEAN_SHA, N, p04["dimensions"], p04["kpi"], p03["flags"])


def preview(source):
    source.validate_files()
    clean = source.read_clean()
    source.reconcile(clean)
    fact, dims = build_star(clean)
    rows = join_star(fact, dims)
    require(rows[HEADER].equals(clean), "P04 round trip")
    for key, members in dims.items():
        require(source.dimensions[key] == dict(known_members=len(members) - 1,
                unknown_rows=int(fact[key].eq(0).sum())), key)
    require(reference_cells(rows) == source.kpi, "preview KPI")
    source.validate_files()
    print(f"PASS dry-run: {len(rows)} rows, 7 dimensions, BQ01-BQ12. No MySQL connection.")
