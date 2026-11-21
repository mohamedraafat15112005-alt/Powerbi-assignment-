"""Generate the Power BI semantic model (TMDL) of the dashboard from code.

Writes HotelBookingDashboard.SemanticModel/definition/: tables with typed columns,
the Power Query (M) that loads data/processed/*.csv, relationships, the calendar
table settings and all DAX measures (taken from powerbi/measures.tmdl).

Usage:
    python src/powerbi/build_model.py                      # data folder = this repo
    python src/powerbi/build_model.py --data-folder "D:\\my\\data\\"
"""
import argparse
import os
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEASURES_SRC = ROOT / "powerbi" / "measures.tmdl"

_parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
_parser.add_argument("--out", type=Path, default=ROOT / "HotelBookingDashboard.SemanticModel")
_parser.add_argument("--data-folder", default=str(ROOT / "data" / "processed") + os.sep,
                     help="absolute folder with the processed CSVs, as Power BI will see it")
_args = _parser.parse_args()
OUT = _args.out
DATA_FOLDER = _args.data_folder

NS = uuid.UUID("6f1c2b1e-8a43-4d1c-9a51-1b2c3d4e5f60")


def tag(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


# name, tmdl dataType, M type, options
FACT = [
    ("booking_id", "int64", "Int64.Type", dict(summ="none", hidden=True)),
    ("hotel", "string", "type text", {}),
    ("is_canceled", "int64", "Int64.Type", {}),
    ("reservation_status", "string", "type text", {}),
    ("arrival_date", "date", "type date", {}),
    ("booking_date", "date", "type date", {}),
    ("lead_time", "int64", "Int64.Type", {}),
    ("lead_time_group", "string", "type text", dict(sort="lead_time_group_order")),
    ("lead_time_group_order", "int64", "Int64.Type", dict(summ="none", hidden=True)),
    ("stays_in_weekend_nights", "int64", "Int64.Type", {}),
    ("stays_in_week_nights", "int64", "Int64.Type", {}),
    ("total_nights", "int64", "Int64.Type", {}),
    ("stay_length_group", "string", "type text", dict(sort="stay_length_group_order")),
    ("stay_length_group_order", "int64", "Int64.Type", dict(summ="none", hidden=True)),
    ("adults", "int64", "Int64.Type", {}),
    ("children", "int64", "Int64.Type", {}),
    ("babies", "int64", "Int64.Type", {}),
    ("total_guests", "int64", "Int64.Type", {}),
    ("has_kids", "string", "type text", {}),
    ("meal_plan", "string", "type text", {}),
    ("country", "string", "type text", dict(hidden=True)),
    ("market_segment", "string", "type text", {}),
    ("distribution_channel", "string", "type text", {}),
    ("guest_type", "string", "type text", {}),
    ("previous_cancellations", "int64", "Int64.Type", {}),
    ("reserved_room_type", "string", "type text", {}),
    ("assigned_room_type", "string", "type text", {}),
    ("room_changed", "string", "type text", {}),
    ("booking_changes", "int64", "Int64.Type", {}),
    ("deposit_type", "string", "type text", {}),
    ("agent", "int64", "Int64.Type", dict(summ="none")),
    ("days_in_waiting_list", "int64", "Int64.Type", {}),
    ("customer_type", "string", "type text", {}),
    ("adr", "double", "type number", dict(fmt="#,0.00")),
    ("booking_value", "double", "type number", dict(fmt="#,0.00")),
    ("required_car_parking_spaces", "int64", "Int64.Type", {}),
    ("total_of_special_requests", "int64", "Int64.Type", dict(summ="none")),
]

DATE = [
    ("date", "date", "type date", dict(key=True)),
    ("year", "int64", "Int64.Type", dict(summ="none", fmt="0")),
    ("quarter", "string", "type text", {}),
    ("month_num", "int64", "Int64.Type", dict(summ="none", hidden=True)),
    ("month_name", "string", "type text", dict(sort="month_num")),
    ("month_short", "string", "type text", dict(sort="month_num")),
    ("year_month", "string", "type text", {}),
    ("weekday_num", "int64", "Int64.Type", dict(summ="none", hidden=True)),
    ("weekday_name", "string", "type text", dict(sort="weekday_num")),
    ("is_weekend", "string", "type text", {}),
    ("season", "string", "type text", {}),
]

COUNTRY = [
    ("country", "string", "type text", dict(hidden=True)),
    ("country_name", "string", "type text", dict(category="Country")),
    ("continent", "string", "type text", dict(category="Continent")),
]


def column_tmdl(table, name, dtype, _mtype, opts):
    lines = [f"\tcolumn {name}"]
    if dtype == "date":
        lines.append("\t\tdataType: dateTime")
        lines.append("\t\tformatString: yyyy-mm-dd")
    else:
        lines.append(f"\t\tdataType: {dtype}")
        if "fmt" in opts:
            lines.append(f"\t\tformatString: {opts['fmt']}")
        elif dtype == "int64":
            lines.append("\t\tformatString: 0")
    if opts.get("key"):
        lines.append("\t\tisKey")
    if opts.get("hidden"):
        lines.append("\t\tisHidden")
    if "category" in opts:
        lines.append(f"\t\tdataCategory: {opts['category']}")
    lines.append(f"\t\tlineageTag: {tag(table, name)}")
    summ = opts.get("summ")
    if summ is None:
        summ = "sum" if dtype in ("int64", "double") else "none"
    lines.append(f"\t\tsummarizeBy: {summ}")
    lines.append(f"\t\tsourceColumn: {name}")
    if "sort" in opts:
        lines.append(f"\t\tsortByColumn: {opts['sort']}")
    lines.append("")
    if dtype == "date":
        lines.append("\t\tannotation UnderlyingDateTimeDataType = Date")
        lines.append("")
    if summ == "none" and dtype in ("int64", "double"):
        lines.append("\t\tannotation SummarizationSetBy = User")
        lines.append("")
    return "\n".join(lines) + "\n"


def partition_tmdl(table, cols):
    types = ", ".join(f'{{"{n}", {m}}}' for n, _, m, _ in cols)
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ]
    body = "\n".join("\t\t\t\t" + line for line in m)
    return f"\tpartition {table} = m\n\t\tmode: import\n\t\tsource =\n{body}\n\n"


def table_tmdl(table, cols, extra_header="", measures=""):
    out = f"table {table}\n{extra_header}\tlineageTag: {tag(table)}\n\n"
    out += measures
    for c in cols:
        out += column_tmdl(table, *c)
    out += partition_tmdl(table, cols)
    out += "\tannotation PBI_ResultType = Table\n"
    return out


def load_measures():
    text = MEASURES_SRC.read_text()
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip().startswith("ref table"))
    body = []
    for l in lines[start + 1:]:
        # measures.tmdl is indented 2 tabs under "ref table"; table files need 1
        body.append(l[1:] if l.startswith("\t") else l)
    # add lineage tags after each measure header line
    out = []
    for l in body:
        out.append(l)
        if l.startswith("\tmeasure "):
            name = l.split("=")[0].replace("\tmeasure", "").strip().strip("'")
            out.append(f"\t\tlineageTag: {tag('measure', name)}")
    return "\n".join(out).rstrip() + "\n\n"


def main():
    d = OUT / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)

    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1606\n\n")

    folder = DATA_FOLDER.replace('"', '""')
    (d / "expressions.tmdl").write_text(
        f'expression DataFolder = "{folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]\n'
        f"\tlineageTag: {tag('param', 'DataFolder')}\n\n"
        "\tannotation PBI_ResultType = Text\n\n"
    )

    (d / "model.tmdl").write_text(
        "model Model\n"
        "\tculture: en-GB\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-GB\n"
        "\tvalueFilterBehavior: independent\n"
        "\tdataAccessOptions\n"
        "\t\tlegacyRedirects\n"
        "\t\treturnErrorValuesAsNull\n\n"
        'annotation PBI_QueryOrder = ["DataFolder","fact_bookings","dim_date","dim_country"]\n\n'
        "annotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        'annotation PBI_ProTooling = ["DevMode"]\n\n'
        "ref table fact_bookings\n"
        "ref table dim_date\n"
        "ref table dim_country\n\n"
        "ref cultureInfo en-GB\n\n"
    )
    (d / "cultures").mkdir(exist_ok=True)
    (d / "cultures" / "en-GB.tmdl").write_text("cultureInfo en-GB\n\n")

    (d / "tables" / "fact_bookings.tmdl").write_text(table_tmdl("fact_bookings", FACT, measures=load_measures()))
    (d / "tables" / "dim_date.tmdl").write_text(table_tmdl("dim_date", DATE, extra_header="\tdataCategory: Time\n"))
    (d / "tables" / "dim_country.tmdl").write_text(table_tmdl("dim_country", COUNTRY))

    (d / "relationships.tmdl").write_text(
        f"relationship {tag('rel', 'arrival')}\n"
        "\tjoinOnDateBehavior: datePartOnly\n"
        "\tfromColumn: fact_bookings.arrival_date\n"
        "\ttoColumn: dim_date.date\n\n"
        f"relationship {tag('rel', 'booking')}\n"
        "\tisActive: false\n"
        "\tjoinOnDateBehavior: datePartOnly\n"
        "\tfromColumn: fact_bookings.booking_date\n"
        "\ttoColumn: dim_date.date\n\n"
        f"relationship {tag('rel', 'country')}\n"
        "\tfromColumn: fact_bookings.country\n"
        "\ttoColumn: dim_country.country\n\n"
    )
    print("model written to", d)


if __name__ == "__main__":
    main()
