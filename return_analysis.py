"""Summarize the simulated financial exposure and time to return by store and model."""
import argparse
import csv
import json
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

from export_dashboard import export_dashboard

ROOT = Path(__file__).resolve().parent


def summarize(rows):
    """Sale price measures exposure, not profit or a verified refund amount."""
    sold = len(rows)
    returned = [row for row in rows if row["is_returned"] == "1"]
    gross = sum(int(row["sale_price_usd"]) for row in rows)
    exposure = sum(int(row["sale_price_usd"]) for row in returned)
    days = [(date.fromisoformat(row["return_date"]) - date.fromisoformat(row["sale_date"])).days
            for row in returned]
    return {
        "units_sold": sold,
        "units_returned": len(returned),
        "return_rate_pct": round(100 * len(returned) / sold, 2) if sold else None,
        "gross_sales_usd": gross,
        "returned_sales_value_usd": exposure,
        "average_days_to_return": round(sum(days) / len(days), 2) if days else None,
    }


def group(rows, field):
    groups = defaultdict(list)
    for row in rows:
        groups[row[field]].append(row)
    return {key: summarize(groups[key]) for key in sorted(groups)}


def build_report(project_dir: Path):
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "dashboard.csv"
        export_dashboard(project_dir, output)
        with output.open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
    return {
        "data_notice": "Simulated data; returned sales value is exposure, not actual refunds or lost profit.",
        "overall": summarize(rows),
        "by_store": group(rows, "store"),
        "by_phone_model": group(rows, "phone_model"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional JSON output path; otherwise print")
    args = parser.parse_args()
    result = json.dumps(build_report(ROOT), indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
        print(f"Report saved to {args.output}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
