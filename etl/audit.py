"""Read the physical star independently of the key allocation performed by the loader."""
from itertools import zip_longest
from operator import itemgetter

import pandas as pd

from .load import FACT, batch_count, read_dimension
from .snapshot import DIMENSIONS, HEADER, ROOT, reference_cells, require


def verify_star(db, source, clean):
    require(batch_count(db, FACT, source) == source.size, "incomplete fact")
    stats = {}
    sums = ",".join(f"SUM({key}=0)" for key in DIMENSIONS)
    [unknown] = db.run(f"SELECT {sums} FROM {FACT} WHERE source_sha256=@batch")
    for (key, fields), used in zip(DIMENSIONS.items(), unknown, strict=True):
        members = read_dimension(db, key, fields)
        stats[key] = dict(known_members=len(members) - 1, unknown_rows=int(used))
        require(stats[key] == source.dimensions[key], f"dimension count {key}")

    sql = (ROOT / "sql/06_reconcile.sql").read_text(encoding="utf-8").strip().removesuffix(";")
    expected = clean.sort_values("id").itertuples(index=False, name=None)
    # Keep only the columns needed for P04's KPI formulas after comparing every field.
    subset = [0, 1, 2, 5, 8, 9, 10, 13, 14, 18, 20, 22, 23, 28, 35]
    project = itemgetter(*subset)
    observations = []
    for i, (row, values) in enumerate(zip_longest(db.rows(sql), expected), 1):
        require(row is not None and values is not None, f"join cardinality at {i}")
        if len(row) != 36 or row[-1] != "1" or tuple(row[:-1]) != values:
            raise ValueError(f"warehouse mismatch at ID {values[0]}")
        observations.append(project(row))
    require(len(observations) == source.size, "joined record count")
    names = HEADER + ["involvement_count"]
    data = pd.DataFrame.from_records(observations, columns=[names[i] for i in subset])
    del observations
    data["involvement_count"] = data.involvement_count.astype("int64")
    kpi = reference_cells(data)
    for code, observed in kpi.items():
        require(observed == source.kpi[code], f"warehouse KPI mismatch: {code}")
    source.validate_files()
    return dict(joined_rows=len(data), involvement_count=int(data.involvement_count.sum()),
                dimensions=stats, kpi=kpi)
