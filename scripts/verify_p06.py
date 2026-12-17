"""Read-only P06 audit. Recheck the actual staging and star, not the saved report."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.pipeline import execute

if __name__ == "__main__":
    execute(verify_only=True)
