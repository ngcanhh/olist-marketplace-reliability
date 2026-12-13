"""Run a SQL analysis against the project database and export its result."""

import argparse
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql_file", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    sql_file = args.sql_file if args.sql_file.is_absolute() else ROOT / args.sql_file
    output = args.output or Path("outputs/sql") / f"{sql_file.stem}.csv"
    output = output if output.is_absolute() else ROOT / output
    database = ROOT / "data/processed/olist.duckdb"
    if not database.is_file():
        raise SystemExit("Database missing. Run python scripts/build_database.py first.")
    with duckdb.connect(str(database), read_only=True) as connection:
        result = connection.execute(sql_file.read_text(encoding="utf-8")).df()
    output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output, index=False)
    print(result.head(10).to_string(index=False))
    print(f"\nExported {len(result):,} result rows to {output}")


if __name__ == "__main__":
    main()
