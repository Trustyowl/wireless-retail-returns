"""Generate an editable, self-contained Power BI project (PBIP/PBIR).

No Power BI service or retailer data connection is needed. Open the generated
PBIP in a current Windows Desktop installation and refresh the embedded model.
The generator does not claim to run Power BI Desktop on non-Windows hosts.
"""
import argparse
import csv
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from prepare_powerbi import COLUMNS, MEASURES, ROOT, row_expression, build_package
from validate_powerbi import expected_rows, write_expected

NAME = "Wireless Retail Returns"
TABLE_NAME = "Dashboard Sales"
REPORT = NAME + ".Report"
MODEL = NAME + ".SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
REPORT_SCHEMA = "item/report/definition/"
PAGE = hashlib.sha1(b"wireless-retail-overview").hexdigest()[:20]
WIDTH, HEIGHT = 1280, 720


def identifier(key):
    return hashlib.sha1(("wireless-returns:" + key).encode()).hexdigest()[:20]


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def schema(family, schema_version, **properties):
    return {"$schema": SCHEMA + family + "/" + schema_version + "/schema.json", **properties}


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def props(**values):
    return [{"properties": values}]


def column_or_measure(kind, name, source=None):
    return {kind: {"Expression": {"SourceRef": source or {"Entity": TABLE_NAME}},
                   "Property": name}}


def projection(kind, name):
    return {"field": column_or_measure(kind, name),
            "queryRef": f"{TABLE_NAME}.{name}", "nativeQueryRef": name}


def lineage(name):
    return str(uuid5(NAMESPACE_URL, "wireless-retail-returns/" + name))


def semantic_model(rows):
    columns = []
    for name, data_type, _ in COLUMNS:
        column = {"name": name, "sourceColumn": name, "dataType": data_type,
                  "summarizeBy": "none", "lineageTag": lineage("column/" + name)}
        if data_type == "dateTime":
            column["formatString"] = "yyyy-MM-dd"
        elif name == "sale_price_usd":
            column["formatString"] = "$#,##0.00"
        if name == "sale_id":
            column["isKey"] = True
        columns.append(column)
    fields = ", ".join(f"{name} = {m_type}" for name, _, m_type in COLUMNS)
    # Reuse the same safe literal encoding and typed embedded SQL export as
    # the TMDL generator. No absolute paths or credentials are stored.
    m = ["#table(", "    type table [" + fields + "],", "    {"]
    m.extend("        " + row_expression(row) + ("," if i + 1 < len(rows) else "")
             for i, row in enumerate(rows))
    m.extend(("    }", ")"))
    table = {
        "name": TABLE_NAME, "lineageTag": lineage("table"),
        "columns": columns,
        "measures": [{"name": name, "expression": expression, "formatString": fmt,
                      "lineageTag": lineage("measure/" + name)}
                     for name, expression, fmt in MEASURES],
        "partitions": [{"name": TABLE_NAME, "mode": "import",
                        "source": {"type": "m", "expression": m}}],
    }
    return {"name": NAME, "id": NAME, "compatibilityLevel": 1601, "model": {
        "culture": "en-US", "sourceQueryCulture": "en-US",
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "discourageImplicitMeasures": True,
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "tables": [table], "relationships": [],
    }}


def visual(key, visual_type, x, y, width, height, role_fields=None,
           objects=None, title=None, order=0):
    body = {"visualType": visual_type}
    if role_fields:
        body["query"] = {"queryState": {
            role: {"projections": [projection(kind, name) for kind, name in fields]}
            for role, fields in role_fields.items()
        }}
    if objects:
        body["objects"] = objects
    if title:
        body["visualContainerObjects"] = {
            "title": props(show=literal("true"), text=literal("'" + title + "'"))}
    return schema(REPORT_SCHEMA + "visualContainer", "2.5.0",
                  name=identifier(key),
                  position={"x": x, "y": y, "width": width, "height": height,
                            "z": order, "tabOrder": order},
                  visual=body)


def textbox(key, text, x, y, width, height, size, color="#142538", bold=False, order=0):
    item = visual(key, "textbox", x, y, width, height, objects={
        "general": props(paragraphs=[{"textRuns": [{"value": text, "textStyle": {
            "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
            "fontSize": f"{size}px", "color": color}}],
            "horizontalTextAlignment": "left"}])
    }, order=order)
    item["visual"]["visualContainerObjects"] = {
        "padding": props(**{side: literal("0D") for side in ("top", "bottom", "left", "right")}),
        "background": props(show=literal("false")),
    }
    return item


def return_only_filter():
    # A chart-scoped predicate keeps unreturned rows out of the reason chart,
    # without changing the denominator for the page's return rate.
    field = column_or_measure("Column", "is_returned")
    alias_field = column_or_measure("Column", "is_returned", {"Source": "s"})
    return {"filters": [{
        "name": identifier("returns-only-filter"), "field": field, "type": "Categorical",
        "howCreated": "User", "filter": {
            "Version": 2, "From": [{"Name": "s", "Entity": TABLE_NAME, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [alias_field],
                                             "Values": [[{"Literal": {"Value": "1L"}}]]}}}],
        },
    }]}


def report_visuals():
    visuals = [
        textbox("title", NAME, 20, 6, 850, 50, 26, bold=True),
        textbox("subtitle", "SIMULATED DATA  |  Fictional stores and phone models", 20, 56, 850, 30, 14, "#506174", order=1),
        textbox("filter-label", "Filter report by store and phone model", 20, 102, 430, 35, 15, order=2),
    ]
    for i, (field, title) in enumerate((("store", "Store"), ("phone_model", "Phone model"))):
        visuals.append(visual(field, "slicer", 460 + i * 400, 88, 380, 76,
                              {"Values": [("Column", field)]},
                              objects={"data": props(mode=literal("'Dropdown'")),
                                       "header": props(show=literal("true"), text=literal("'" + title + "'"))},
                              order=3+i))
    for i, (name, _, _) in enumerate(MEASURES):
        visuals.append(visual("card/" + name, "cardVisual", 20 + i*208, 172, 200, 100,
                              {"Data": [("Measure", name)]},
                              objects={
                                  "value": [{"properties": {"fontSize": literal("24D")},
                                             "selector": {"id": "default"}}],
                                  "label": [{"properties": {"fontSize": literal("11D")},
                                             "selector": {"id": "default"}}],
                              }, order=5+i))
    model_chart = visual("model-rates", "clusteredBarChart", 20, 280, 610, 196,
                         {"Category": [("Column", "phone_model")],
                          "Y": [("Measure", "Return Rate")],
                          "Tooltips": [("Measure", "Units Sold"), ("Measure", "Units Returned")]},
                         title="Return rate by phone model", order=11)
    model_chart["visual"]["query"]["sortDefinition"] = {
        "sort": [{"field": column_or_measure("Measure", "Return Rate"), "direction": "Descending"}],
        "isDefaultSort": False}
    visuals.append(model_chart)
    reasons = visual("reasons", "barChart", 642, 280, 618, 196,
                     {"Category": [("Column", "return_reason")],
                      "Series": [("Column", "store")],
                      "Y": [("Measure", "Units Returned")]},
                     title="Return reasons by store", order=12)
    reasons["filterConfig"] = return_only_filter()
    visuals.append(reasons)
    # A flat store/model summary stays expanded, so all six combinations are
    # visible without drill controls. DAX values retain their native formats.
    visuals.append(visual("summary", "tableEx", 20, 484, 1240, 196,
                          {"Values": [("Column", "store"), ("Column", "phone_model")] +
                           [("Measure", n) for n, _, _ in MEASURES]},
                          title="Store and model summary", order=13))
    visuals.append(textbox("caveat",
                           "Returned sales value = original sale price, not refunds, losses or profit. No-return average is blank. Small fictional sample.",
                           20, 684, 1240, 35, 13, "#506174", order=14))
    return visuals


def build_project(project_dir, target):
    """Create a new output directory; never overwrite an existing report."""
    target = Path(target)
    if target.exists():
        raise FileExistsError(f"Choose a new output directory: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".wireless-pbip-", dir=target.parent) as work:
        folder = Path(work) / "project"
        evidence = folder / "validation"
        build_package(Path(project_dir), evidence)
        write_expected(expected_rows(Path(project_dir)), evidence / "expected_slicers.csv")
        with (evidence / "dashboard_sales.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        model_dir = folder / MODEL
        report_dir = folder / REPORT
        definition = report_dir / "definition"
        write_json(folder / (NAME + ".pbip"), schema("pbip/pbipProperties", "1.0.0",
                   version="1.0", artifacts=[{"report": {"path": REPORT}}],
                   settings={"enableAutoRecovery": True}))
        for directory, kind in ((report_dir, "Report"), (model_dir, "SemanticModel")):
            write_json(directory / ".platform", schema("gitIntegration/platformProperties", "2.0.0",
                       metadata={"type": kind, "displayName": NAME},
                       config={"version": "2.0", "logicalId": lineage("platform/" + kind)}))
        write_json(model_dir / "definition.pbism",
                   schema("item/semanticModel/definitionProperties", "1.0.0",
                          version="1.0", settings={"qnaEnabled": False}))
        write_json(model_dir / "model.bim", semantic_model(rows))
        write_json(report_dir / "definition.pbir",
                   schema("item/report/definitionProperties", "2.0.0",
                          version="4.0", datasetReference={"byPath": {"path": "../" + MODEL}}))
        write_json(definition / "version.json",
                   schema(REPORT_SCHEMA + "versionMetadata", "1.0.0", version="2.0.0"))
        version = {"visual": "2.11.0", "report": "3.4.0", "page": "2.3.1"}
        theme = {"name": "WirelessRetail.json", "reportVersionAtImport": version, "type": "RegisteredResources"}
        base = {"name": "Fluent2-CY26SU10", "reportVersionAtImport": version, "type": "SharedResources"}
        write_json(definition / "report.json",
                   schema(REPORT_SCHEMA + "report", "3.3.0",
                          themeCollection={"baseTheme": base, "customTheme": theme},
                          resourcePackages=[
                              {"name": "SharedResources", "type": "SharedResources",
                               "items": [{"name": base["name"], "path": "BaseThemes/" + base["name"] + ".json",
                                          "type": "BaseTheme"}]},
                              {"name": "RegisteredResources", "type": "RegisteredResources",
                               "items": [{"name": "WirelessRetail.json", "path": "WirelessRetail.json",
                                          "type": "CustomTheme"}]}],
                          settings={"useStylableVisualContainerHeader": True,
                                    "exportDataMode": "AllowSummarized",
                                    "defaultDrillFilterOtherVisuals": True,
                                    "allowChangeFilterTypes": True,
                                    "useEnhancedTooltips": True,
                                    "useDefaultAggregateDisplayName": True}))
        base_theme = report_dir / "StaticResources" / "SharedResources" / "BaseThemes" / (base["name"] + ".json")
        base_theme.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(project_dir) / "power-bi-base-theme.json", base_theme)
        custom_theme = report_dir / "StaticResources" / "RegisteredResources" / "WirelessRetail.json"
        custom_theme.parent.mkdir(parents=True, exist_ok=True)
        theme_payload = json.loads((evidence / "power-bi-theme.json").read_text(encoding="utf-8"))
        theme_payload["name"] = "WirelessRetail.json"
        write_json(custom_theme, theme_payload)
        write_json(definition / "pages" / "pages.json",
                   schema(REPORT_SCHEMA + "pagesMetadata", "1.1.0",
                          pageOrder=[PAGE], activePageName=PAGE))
        page_dir = definition / "pages" / PAGE
        visuals = report_visuals()
        slicers = [v for v in visuals if v["visual"]["visualType"] == "slicer"]
        interactions = [{"source": s["name"], "target": v["name"], "type": "DataFilter"}
                        for s in slicers for v in visuals
                        if v["name"] != s["name"] and v["visual"]["visualType"] != "textbox"]
        write_json(page_dir / "page.json",
                   schema(REPORT_SCHEMA + "page", "2.1.0", name=PAGE,
                          displayName="Returns overview", displayOption="FitToPage",
                          width=WIDTH, height=HEIGHT, visualInteractions=interactions))
        for item in visuals:
            write_json(page_dir / "visuals" / item["name"] / "visual.json", item)
        (folder / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n", encoding="utf-8")
        folder.rename(target)
    return target / (NAME + ".pbip")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("wireless_powerbi"))
    args = parser.parse_args()
    report = build_project(ROOT, args.output_dir)
    print(f"Created {report}; open in Power BI Desktop, refresh and validate.")


if __name__ == "__main__":
    main()
