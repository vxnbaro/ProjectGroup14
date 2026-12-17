import argparse

from .snapshot import preview, production


def main():
    parser = argparse.ArgumentParser(description="P06 Vehicle.csv → MySQL 8.4")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="validate inputs and model offline")
    mode.add_argument("--load", action="store_true", help="load and reconcile on localhost:3306")
    mode.add_argument("--accept", action="store_true",
                      help="load twice on localhost:3306, then audit in a fresh read-only session")
    args = parser.parse_args()
    if args.dry_run:
        preview(production())
    elif args.accept:
        from .pipeline import accept
        _, _, audit = accept()
        print(f"PASS P06 on port {audit['port']}: {audit['joined_rows']} rows, "
              "zero repeat inserts, independent audit passed")
    else:
        from .pipeline import execute
        execute()


if __name__ == "__main__":
    main()
