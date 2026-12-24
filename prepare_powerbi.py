"""Build a portable Power BI semantic-model script and slicer validation query.

The TMDL embeds only the project's simulated SQL export. Apply it to a new
blank Power BI Desktop document, then refresh. No local CSV path is required.
"""
import argparse
import csv
import shutil
from datetime import date
from pathlib import Path

from export_dashboard import export_dashboard

ROOT = Path(__file__).resolve().parent
TABLE = "'Dashboard Sales'"
COLUMNS = (
    ("sale_id", "int64", "Int64.Type"),
    ("sale_date", "dateTime", "date"),
    ("store", "string", "text"),
    ("phone_model", "string", "text"),
    ("sale_price_usd", "decimal", "Currency.Type"),
    ("is_returned", "int64", "Int64.Type"),
    ("return_date", "dateTime", "nullable date"),
    ("return_reason", "string", "nullable text"),
)
MEASURES = (
    ("Units Sold", f"COALESCE(COUNTROWS({TABLE}), 0)", "#,##0"),
    ("Units Returned", f"COALESCE(SUM({TABLE}[is_returned]), 0)", "#,##0"),
    ("Return Rate", "DIVIDE([Units Returned], [Units Sold])", "0.00%"),
    ("Gross Sales Value", f"COALESCE(SUM({TABLE}[sale_price_usd]), 0)", "$#,##0.00"),
    ("Returned Sales Value",
     f"COALESCE(CALCULATE(SUM({TABLE}[sale_price_usd]), KEEPFILTERS({TABLE}[is_returned] = 1)), 0)",
     "$#,##0.00"),
    ("Avg Days to Return",
     f"AVERAGEX(FILTER({TABLE}, {TABLE}[is_returned] = 1), "
     f"DATEDIFF({TABLE}[sale_date], {TABLE}[return_date], DAY))", "0.00"),
)


def m_text(value):
    # M treats quotes and '#(...)' specially inside quoted text.
    return '"' + (value.replace("#", "#(#)").replace('"', '""')
                  .replace("\r", "#(cr)").replace("\n", "#(lf)").replace("\t", "#(tab)")) + '"'


def m_date(value):
    if not value:
        return "null"
    parsed = date.fromisoformat(value)
    return f"#date({parsed.year}, {parsed.month}, {parsed.day})"


def row_expression(row):
    return "{" + ", ".join((
        str(int(row["sale_id"])), m_date(row["sale_date"]), m_text(row["store"]),
        m_text(row["phone_model"]), str(int(row["sale_price_usd"])),
        str(int(row["is_returned"])), m_date(row["return_date"]),
        m_text(row["return_reason"]) if row["return_reason"] else "null",
    )) + "}"


def build_tmdl(rows):
    lines = ["createOrReplace", "", f"\ttable {TABLE}", ""]
    for name, expression, format_string in MEASURES:
        lines.extend((f"\t\tmeasure '{name}' = {expression}",
                      f"\t\t\tformatString: {format_string}", ""))
    for name, data_type, _ in COLUMNS:
        lines.extend((f"\t\tcolumn {name}", f"\t\t\tdataType: {data_type}",
                      "\t\t\tsummarizeBy: none", f"\t\t\tsourceColumn: {name}"))
        if data_type == "dateTime":
            lines.append("\t\t\tformatString: yyyy-MM-dd")
        if name == "sale_price_usd":
            lines.append("\t\t\tformatString: $#,##0.00")
        lines.append("")
    fields = ", ".join(f"{name} = {m_type}" for name, _, m_type in COLUMNS)
    lines.extend(("\t\tpartition 'Dashboard Sales' = m", "\t\t\tmode: import", "\t\t\tsource =",
                  "\t\t\t\t#table(", f"\t\t\t\t\ttype table [{fields}],", "\t\t\t\t\t{"))
    for i, row in enumerate(rows):
        comma = "," if i < len(rows) - 1 else ""
        lines.append("\t\t\t\t\t\t" + row_expression(row) + comma)
    lines.extend(("\t\t\t\t\t}", "\t\t\t\t)", ""))
    return "\n".join(lines)


def dax_text(value):
    return '"' + value.replace('"', '""') + '"'


def scenarios(rows):
    stores = sorted({row["store"] for row in rows})
    models = sorted({row["phone_model"] for row in rows})
    yield ("All stores and models", ())
    for store in stores:
        yield ("Store: " + store, (("store", store),))
    for model in models:
        yield ("Model: " + model, (("phone_model", model),))
    for store in stores:
        for model in models:
            yield (f"{store} / {model}", (("store", store), ("phone_model", model)))


def build_dax_query(rows):
    expressions = []
    for label, filters in scenarios(rows):
        args = [f'"Scenario", {dax_text(label)}']
        for name, _, _ in MEASURES:
            measure = f"[{name}]"
            conditions = ", ".join(f"{TABLE}[{field}] = {dax_text(value)}" for field, value in filters)
            calc = f"CALCULATE({measure}, {conditions})" if conditions else measure
            args.append(f"{dax_text(name)}, {calc}")
        expressions.append("ROW(" + ", ".join(args) + ")")
    if len(expressions) == 1:
        return "EVALUATE\n" + expressions[0] + "\n"
    return "EVALUATE\nUNION(\n    " + ",\n    ".join(expressions) + "\n)\nORDER BY [Scenario]\n"


def build_package(project_dir, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "dashboard_sales.csv"
    export_dashboard(project_dir, csv_path)
    with csv_path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    (output_dir / "dashboard-sales.tmdl").write_text(build_tmdl(rows), encoding="utf-8")
    (output_dir / "check_slicers.dax").write_text(build_dax_query(rows), encoding="utf-8")
    shutil.copyfile(project_dir / "power-bi-theme.json", output_dir / "power-bi-theme.json")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("powerbi_build"),
                        help="Folder for generated Power BI model, query, CSV and theme")
    args = parser.parse_args()
    count = build_package(ROOT, args.output_dir)
    print(f"Generated Power BI package with {count} sales in {args.output_dir}")


if __name__ == "__main__":
    main()
