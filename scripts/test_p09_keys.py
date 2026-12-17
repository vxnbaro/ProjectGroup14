"""Compare the distribution of facts by every dimension key, including unused keys."""
import argparse
from collections import defaultdict

from verify_p08 import desktop_port, read
from etl.load import FACT, table_for
from etl.mysql import connect
from etl.snapshot import DIMENSIONS, N, require


def key_queries():
    for key in DIMENSIONS:
        table = key.removesuffix("_key").title()
        yield (f"EVALUATE SUMMARIZECOLUMNS('{table}'[{key}], "
               f'"facts", COALESCE(COUNTROWS(Luot), 0), "dimension", "{key}")')


def compare_keys(db, rows):
    imported = defaultdict(dict)
    for member, facts, key in rows:
        require(key in DIMENSIONS and member != "", f"orphan or unexpected dimension {key}")
        require(int(member) not in imported[key], f"duplicate key {key}={member}")
        imported[key][int(member)] = int(facts)
    for key in DIMENSIONS:
        result = db.rows(f"SELECT d.{key}, COUNT(f.{key}) FROM {table_for(key)} d "
                         f"LEFT JOIN {FACT} f USING ({key}) GROUP BY d.{key}")
        expected = {int(member): int(count) for member, count in result}
        require(sum(expected.values()) == N and 0 in expected, f"incomplete SQL join {key}")
        require(imported[key] == expected, f"SQL vs Desktop distribution {key}")
        print(f"PASS {key}: {len(expected)} members, {expected[0]} facts at key 0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int)
    port = parser.parse_args().port or desktop_port()
    with connect() as db:
        db.run("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
        compare_keys(db, read(port, key_queries()))
        db.run("COMMIT")
