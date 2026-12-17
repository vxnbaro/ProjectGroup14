"""Write only new rows. No DDL, UPDATE, REPLACE or disabled constraints."""
from itertools import batched

from .snapshot import DIMENSIONS, FACT_FIELDS, FIELDS, build_star, require

RAW = "projectgroup14_staging.vehicle_raw"
DW = "projectgroup14_dw."
FACT = DW + "Fact_Vehicle_Involvement"
BATCH_SIZE = 5000


def table_for(key):
    return DW + "Dim_" + key.removesuffix("_key").title()


def columns(names):
    return ", ".join(f"`{name}`" for name in names)


def literal(value):
    # Hex keeps quotes, newlines and mysql client commands out of the SQL grammar.
    return "X'" + value.encode("utf-8").hex() + "'"


def insert(db, table, fields, values):
    prefix = f"INSERT INTO {table} ({columns(fields)}) VALUES "
    inserted = 0
    for chunk in batched(values, BATCH_SIZE):
        result = db.run(prefix + ",".join(chunk) + ";\nSELECT ROW_COUNT(), @@warning_count")
        require(result == [[str(len(chunk)), "0"]], f"{table}: row count or warning at {inserted + 1}")
        inserted += len(chunk)
        if inserted % 100000 == 0:
            print(table, inserted, flush=True)
    return inserted


def batch_count(db, table, source):
    [[total, same]] = db.run(
        f"SELECT COUNT(*), COUNT(IF(source_sha256=@batch,1,NULL)) FROM {table}")
    require(total == same and int(same) in (0, source.size),
            f"{table}: partial or unrelated batch ({same}/{total})")
    return int(same)


def stage(db, source, clean, write):
    count = batch_count(db, RAW, source)
    if not count:
        require(write, "missing staging batch")
        values = (f"(@batch,{i}," + ",".join(map(literal, row)) + ")"
                  for i, row in enumerate(source.raw_rows(), 1))
        count = insert(db, RAW, ["source_sha256", "source_row", *FIELDS], values)
        require(count == source.size, "staging insert")
    staged = db.rows(f"SELECT source_row,{columns(FIELDS)} FROM {RAW} "
                     "WHERE source_sha256=@batch ORDER BY source_row")
    source.reconcile(clean, staged)
    return count


def read_dimension(db, key, fields):
    attrs = ",".join(f"IFNULL(CAST(`{f}` AS CHAR),'')" for f in fields)
    result = {}
    for number, *row in db.rows(f"SELECT {key},{attrs} FROM {table_for(key)}"):
        member = tuple(row)
        require(member not in result and len(row) == len(fields), f"ambiguous {key}")
        result[member] = int(number)
    require(result.get(("",) * len(fields)) == 0, f"invalid unknown member in {key}")
    return result


def member_sql(number, row, fields):
    values = []
    for name, value in zip(fields, row, strict=True):
        if not value:
            values.append("NULL")
        elif name in {"year", "driver_imd_decile", "engine_cc", "restricted_lane_code"}:
            require(value.isascii() and value.isdecimal(), f"invalid {name}")
            values.append(value)
        else:
            values.append(literal(value))
    return f"({number}," + ",".join(values) + ")"


def load_star(db, source, clean):
    fact, dims = build_star(clean)
    added = {}
    for key, fields in DIMENSIONS.items():
        existing = read_dimension(db, key, fields)
        tuples = list(dims[key].itertuples(index=False, name=None))
        require(len(tuples) == source.dimensions[key]["known_members"] + 1, key)
        missing = [row for row in tuples if row not in existing]
        first = max(existing.values()) + 1
        added[key] = insert(db, table_for(key), [key, *fields],
                            (member_sql(i, row, fields) for i, row in enumerate(missing, first)))
        # Resolve by the complete tuple including missing positions, never by model alone.
        lookup = read_dimension(db, key, fields)
        require(len(lookup) == len(tuples) and lookup.keys() == set(tuples), f"{key} domain")
        keys = [lookup[row] for row in tuples]
        fact[key] = fact[key].map(dict(enumerate(keys)))
        require(fact[key].notna().all(), f"missing {key}")

    names = [*FACT_FIELDS, *DIMENSIONS]
    values = (fact_sql(row) for row in fact[names].itertuples(index=False, name=None))
    added["facts"] = insert(db, FACT, ["source_sha256", *names], values)
    require(added["facts"] == source.size, "fact inserts")
    return added


def fact_sql(row):
    ident, reference, age, blanks, markers, *bits_and_keys = row
    numbers = [reference, age, *map(str, bits_and_keys)]
    require(all(n.isascii() and n.isdecimal() for n in numbers), "invalid fact number")
    return ("(@batch," + ",".join([literal(ident), reference, age, literal(blanks),
                                    literal(markers), *numbers[2:]]) + ")")
