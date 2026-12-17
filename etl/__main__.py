import argparse

from .snapshot import preview, production


def main():
    parser = argparse.ArgumentParser(description="P06 Vehicle.csv → MySQL 8.4")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="validate inputs and model offline")
    mode.add_argument("--load", action="store_true", help="load and reconcile on localhost:3306")
    args = parser.parse_args()
    if args.dry_run:
        preview(production())
    else:
        from .pipeline import execute
        execute()


if __name__ == "__main__":
    main()
