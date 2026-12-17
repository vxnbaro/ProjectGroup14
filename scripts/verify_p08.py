"""Exercise the measures of the open Traffic Desktop model through ADOMD."""
import argparse
import json
import os
import subprocess
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from verify_p07 import ROOT, RANKED, checkpoints, expected, source_counts, require
from etl.pipeline import save_report

AXES = [
    "'Year'[Nam]", "Driver[TuoiLai]", "Driver[Gioi]", "Vehicle[Loai]", "Vehicle[Hang]",
    "Luot[TuoiXe]", "Vehicle[DungTich]", "Manoeuvre[ThaoTac]", "Collision[Diem]",
    "Vehicle[Loai],Collision[TrangThai]", "Driver[TuoiLai],Journey[MucDich]",
    "Junction[ViTri],Manoeuvre[ThaoTac]",
]


def desktop_port():
    root = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Power BI Desktop/AnalysisServicesWorkspaces"
    ports = list(root.glob("*/Data/msmdsrv.port.txt"))
    require(len(ports) == 1, "Open Traffic alone or specify --port")
    return int(ports[0].read_text(encoding="utf-16-le").strip("\ufeff\x00\r\n "))


def queries(filters=()):
    context = "".join(f"{f}," for f in filters)
    for n, axes in enumerate(AXES, 1):
        code = f"BQ{n:02d}"
        measures = ["Va chạm" if n in (8, 9) else "Lượt"]
        if n == 1:
            measures += ["Chênh lệch"]
        elif n == 7:
            measures += ["Có trạng thái", "Trượt", "Tỷ lệ trượt"]
        else:
            measures += [code + " %"]
            if code in RANKED:
                measures += [code + " hạng"]
        fields = ",".join(f'"v{i}",[{m}]' for i, m in enumerate(measures))
        if n not in (1, 7):
            axis = axes.split(",")[-1]
            fields += f', "baseN", IGNORE(CALCULATE([{measures[0]}], ALLSELECTED({axis})))'
        yield f'EVALUATE ADDCOLUMNS(SUMMARIZECOLUMNS({axes},{context}{fields}), "code", "{code}")'
    yield """EVALUATE ROW("all",[Tổng lượt],
        "car", CALCULATE([Tổng lượt], Vehicle[Loai]="Car"),
        "2004", CALCULATE([Tổng lượt], 'Year'[Nam]=2004),
        "dice", CALCULATE([Tổng lượt], 'Year'[Nam]=2010, Vehicle[Loai]="Car", Driver[TuoiLai]="36 - 45"),
        "empty", CALCULATE([Tổng lượt], 'Year'[Nam]=1999),
        "empty_pct", CALCULATE([BQ03 %], 'Year'[Nam]=1999), "code","filters")"""


def read(port, statements=None):
    command = ["powershell.exe", "-NoProfile", "-File", str(Path(__file__).with_name("read_p08.ps1")),
               "-Port", str(port)]
    output = subprocess.check_output(command, input=json.dumps(list(queries() if statements is None else statements)).encode())
    return [line.split("\t") for line in output.decode("utf-8-sig").splitlines()]


def compare_groups(rows, reference):
    counts = Counter()
    actual = {}
    filters = None
    for *values, code in rows:
        if code == "filters":
            require(filters is None and values.pop() == "", "empty ratio")
            filters = dict(zip(("all", "car", "2004", "dice", "empty"), map(int, values), strict=True))
            continue
        parent = values.pop(0) if code in ("BQ10", "BQ11", "BQ12") else ""
        item = values.pop(0)
        key = (code, "" if parent == "Chưa rõ" else parent, "" if item == "Chưa rõ" else item)
        require(key in reference and key not in actual, f"unexpected DAX group {key}")
        qty, base, group, rank, delta, pct = reference[key]
        if code == "BQ01":
            wanted = [qty, delta]
        elif code == "BQ07":
            wanted = [group, base, qty, pct]
        else:
            wanted = [qty, pct] + ([rank] if code in RANKED else []) + [base]
        observed = [Decimal(x) if x else None for x in values]
        if code != "BQ01":
            idx = 3 if code == "BQ07" else 1
            if observed[idx] is not None:
                require(base and abs(observed[idx] - Decimal(qty) / base) < Decimal("1e-12"),
                        f"{key}: unrounded share mismatch")
                observed[idx] = (observed[idx] * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        require(observed == wanted, f"{key}: DAX {observed}, expected {wanted}")
        actual[key] = (observed[2], observed[1], observed[0], None) if code == "BQ07" else (
            observed[0], observed[-1] if code != "BQ01" else None, None,
            observed[2] if code in RANKED else None)
        counts[code] += 1
    require(actual.keys() == {k for k in reference if k[0].startswith("BQ")}, "missing cells")
    return actual, counts, filters


def audit(rows, baseline, reference):
    actual, counts, filters = compare_groups(rows, reference)
    require(filters == {k: v["rows"] for k, v in baseline["cases"].items()}, "filter mismatch")
    kpi = checkpoints(actual)
    require(kpi == baseline["kpi"], "P07 mismatch")
    return dict(engine="Power BI Desktop ADOMD", source_sha256=baseline["source_sha256"],
                filters=filters, groups=counts, kpi=kpi)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int)
    rows = read(parser.parse_args().port or desktop_port())
    print("Desktop rows", len(rows), flush=True)
    baseline = json.loads((ROOT / "reports/P07.json").read_text(encoding="utf-8"))
    result = audit(rows, baseline, expected(source_counts()["all"]))
    save_report(ROOT / "reports/P08.json", result)
    print("PASS Power BI Desktop BQ01-BQ12", result["groups"], result["filters"])
