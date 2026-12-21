"""Export the simulated sales dataset for the Power BI report."""

import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path


def export_dashboard(project_dir: Path, output_path: Path) -> int:
    with closing(sqlite3.connect(":memory:")) as database:
        database.executescript((project_dir / "sql" / "schema.sql").read_text(encoding="utf-8"))

        for filename, insert in (
            ("sales.csv", "INSERT INTO sales VALUES (?, ?, ?, ?, ?)"),
            ("returns.csv", "INSERT INTO returns VALUES (?, ?, ?)"),
        ):
            with (project_dir / "data" / filename).open(encoding="utf-8-sig", newline="") as source:
                rows = csv.reader(source)
                next(rows)
                database.executemany(insert, rows)

        query = (project_dir / "sql" / "dashboard_sales.sql").read_text(encoding="utf-8")
        results = database.execute(query)
        rows = results.fetchall()
        headers = [column[0] for column in results.description]

    with output_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.writer(destination)
        writer.writerow(headers)
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dashboard_sales.csv"),
                        help="Destination CSV (default: dashboard_sales.csv)")
    args = parser.parse_args()
    row_count = export_dashboard(Path(__file__).resolve().parent, args.output)
    print(f"Exported {row_count} sales to {args.output}")


if __name__ == "__main__":
    main()
