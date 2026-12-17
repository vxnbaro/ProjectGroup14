from pathlib import Path
import hashlib
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SHA = "703fc2ba735ef5aef655960bcc19786f543ec038c433ab5bd949857a9a6fee23"


def require(ok, message):
    if not ok:
        raise SystemExit("FAIL " + message)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def main():
    require(sys.version_info[:2] == (3, 12), "Python 3.12")
    for rel in ("README.md", "docs/lo-trinh.md", "docs/P00.md", "requirements.txt",
                ".gitignore", "data/staging", "data/processed", "sql/staging",
                "sql/warehouse", "etl", "olap", "powerbi", "reports", "tests"):
        require((ROOT / rel).exists(), rel)
    require((ROOT / ".git").exists(), "Git")
    for path in ("Vehicle.csv", ".env", ".venv/pyvenv.cfg", "data/staging/test.tmp"):
        require(not git("ls-files", "--", path), "tracked " + path)
        require(git("check-ignore", "--", path), "unprotected " + path)
    print("PASS layout and Git")
    src = ROOT / "Vehicle.csv"
    require(src.is_file() and src.stat().st_size == 271389215, "Vehicle.csv size")
    with src.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == SHA, "SHA-256")
    print("PASS SHA-256", SHA)
    import pandas as pd
    count = 0
    years = set()
    for chunk in pd.read_csv(src, chunksize=50000, dtype=str, na_filter=False):
        require(len(chunk.columns) == 24, "column count")
        count += len(chunk)
        years.update(chunk["Year"])
    require(count == 1048575 and years == set(map(str, range(2004, 2012))), "rows/years")
    print("PASS pandas", pd.__version__, count, "rows, 24 columns, 2004-2011")


if __name__ == "__main__":
    main()
