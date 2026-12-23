"""Regenerate the embedded browser data from the same SQLite export as Power BI."""
import argparse
import csv
import json
import re
import tempfile
from pathlib import Path

from export_dashboard import export_dashboard

ROOT = Path(__file__).resolve().parent
DATA_TAG = re.compile(r'(<script type="application/json" id="sales-data">)(.*?)(</script>)', re.S)


def regenerate(project_dir: Path, check: bool = False) -> bool:
    html_path = project_dir / "dashboard.html"
    html = html_path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "dashboard.csv"
        export_dashboard(project_dir, output)
        with output.open(newline="", encoding="utf-8") as source:
            rows = [[int(row["sale_id"]), row["store"], row["phone_model"], row["return_reason"] or None]
                    for row in csv.DictReader(source)]
    # Escape '<' so any future text cannot terminate the HTML script element.
    serialized = ("[\n" + ",\n".join("  " + json.dumps(row, ensure_ascii=True) for row in rows)
                  + "\n]").replace("<", "\\u003c")
    matches = list(DATA_TAG.finditer(html))
    if len(matches) != 1:
        raise ValueError("Expected exactly one sales-data script in dashboard.html")
    match = matches[0]
    if check:
        return json.loads(match.group(2)) == rows
    updated = html[:match.start(2)] + "\n" + serialized + "\n  " + html[match.end(2):]
    html_path.write_text(updated, encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Exit nonzero if the snapshot is stale")
    args = parser.parse_args()
    if not regenerate(ROOT, args.check):
        parser.exit(1, "Dashboard snapshot is stale; run python sync_dashboard.py\n")
    print("Snapshot is current" if args.check else "Dashboard snapshot regenerated")


if __name__ == "__main__":
    main()
