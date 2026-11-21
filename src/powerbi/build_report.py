"""Generate the Power BI report pages (PBIR format) of the dashboard from code.

Writes HotelBookingDashboard.Report/definition/pages/: 3 pages, ~40 visuals
(KPI cards, slicers, line / bar / column charts, treemap, matrix), their
layout on a 1920x1080 canvas, sorting, Top-N filters and conditional colors.

Usage:
    python src/powerbi/build_report.py
Then open HotelBookingDashboard.pbip in Power BI Desktop.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "HotelBookingDashboard.Report"
VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
FACT = "fact_bookings"

W, H = 1920, 1080
M = 30          # outer margin
GAP = 18
TOP_KPI, KPI_H = 118, 112
ROW1_Y, ROW_H = 248, 400
ROW2_Y = ROW1_Y + ROW_H + 16


# ---------- expression helpers -------------------------------------------------
def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s(text):  # string literal
    return lit("'" + text.replace("'", "''") + "'")


def measure(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": FACT}}, "Property": name}}


def column(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def proj(field, display=None):
    kind = "Measure" if "Measure" in field else "Column"
    ent = field[kind]["Expression"]["SourceRef"]["Entity"]
    prop = field[kind]["Property"]
    p = {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def container(title=None, show_bg=True, show_border=True):
    o = {}
    if title:
        o["title"] = [{"properties": {"show": lit("true"), "text": s(title), "fontSize": lit("14D"), "bold": lit("true")}}]
    else:
        o["title"] = [{"properties": {"show": lit("false")}}]
    o["subTitle"] = [{"properties": {"show": lit("false")}}]
    if not show_bg:
        o["background"] = [{"properties": {"show": lit("false")}}]
    if not show_border:
        o["border"] = [{"properties": {"show": lit("false")}}]
    return o


def not_blank_filter(name, table, col):
    """Visual-level filter: <col> is not blank (hides the '(Blank)' slicer item)."""
    return {
        "name": name,
        "field": column(table, col),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "d", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"Not": {"Expression": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": col}}],
                "Values": [[{"Literal": {"Value": "null"}}]],
            }}}}}],
        },
    }


def topn_filter(name, table, col, n, by_measure):
    return {
        "name": name,
        "field": column(table, col),
        "type": "TopN",
        "filter": {
            "Version": 2,
            "From": [
                {
                    "Name": "subquery",
                    "Expression": {"Subquery": {"Query": {
                        "Version": 2,
                        "From": [{"Name": "d", "Entity": table, "Type": 0},
                                 {"Name": "f", "Entity": FACT, "Type": 0}],
                        "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": col},
                                    "Name": "field"}],
                        "OrderBy": [{"Direction": 2, "Expression": {"Measure": {
                            "Expression": {"SourceRef": {"Source": "f"}}, "Property": by_measure}}}],
                        "Top": n,
                    }}},
                    "Type": 2,
                },
                {"Name": "d", "Entity": table, "Type": 0},
            ],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": col}}],
                "Table": {"SourceRef": {"Source": "subquery"}},
            }}}],
        },
    }


# ---------- visual builders ----------------------------------------------------
class Page:
    def __init__(self, name, display):
        self.name, self.display, self.visuals = name, display, []

    def add(self, vname, x, y, w, h, visual, filters=None):
        v = {
            "$schema": VISUAL_SCHEMA,
            "name": vname,
            "position": {"x": round(x, 2), "y": round(y, 2), "z": len(self.visuals) * 1000,
                         "height": round(h, 2), "width": round(w, 2), "tabOrder": len(self.visuals) * 1000},
            "visual": visual,
        }
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)


def textbox(text, size="24pt"):
    return {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": text, "textStyle": {"fontWeight": "bold", "fontSize": size}}]}]}}]},
        "visualContainerObjects": container(show_bg=False, show_border=False),
        "drillFilterOtherVisuals": True,
    }


def card(measure_name, label_size="30D", show_category=True, transparent=False, display=None):
    v = {
        "visualType": "card",
        "query": {"queryState": {"Values": {"projections": [proj(measure(measure_name), display)]}}},
        "objects": {
            "labels": [{"properties": {"fontSize": lit(label_size)}}],
            "categoryLabels": [{"properties": {"show": lit("true" if show_category else "false"),
                                               "fontSize": lit("12D")}}],
        },
        "visualContainerObjects": container(show_bg=not transparent, show_border=not transparent),
        "drillFilterOtherVisuals": True,
    }
    return v


def slicer(table, col, display):
    return {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [proj(column(table, col), display)]}}},
        "objects": {
            "data": [{"properties": {"mode": s("Dropdown")}}],
            "header": [{"properties": {"show": lit("true"), "fontSize": lit("11D")}}],
        },
        "visualContainerObjects": container(),
        "drillFilterOtherVisuals": True,
    }


def chart(vtype, title, category, values, series=None, sort=None, labels=False,
          categorical_axis=False, extra_objects=None, category_role="Category", value_role="Y"):
    qs = {category_role: {"projections": [proj(*category)]},
          value_role: {"projections": [proj(*v) for v in values]}}
    if series:
        qs["Series"] = {"projections": [proj(*series)]}
    query = {"queryState": qs}
    if sort:
        field, direction = sort
        query["sortDefinition"] = {"sort": [{"field": field, "direction": direction}], "isDefaultSort": True}
    objects = {}
    if labels:
        objects["labels"] = [{"properties": {"show": lit("true"), "fontSize": lit("11D")}}]
    if categorical_axis:
        objects["categoryAxis"] = [{"properties": {"axisType": s("Categorical")}}]
    if extra_objects:
        objects.update(extra_objects)
    v = {"visualType": vtype, "query": query, "visualContainerObjects": container(title),
         "drillFilterOtherVisuals": True}
    if objects:
        v["objects"] = objects
    return v


def matrix(title, rows, values):
    return {
        "visualType": "pivotTable",
        "query": {"queryState": {
            "Rows": {"projections": [proj(*rows)]},
            "Values": {"projections": [proj(*v) for v in values]},
        }},
        "objects": {
            "values": [{"properties": {"fontSize": lit("12D")}}],
            "columnHeaders": [{"properties": {"fontSize": lit("12D")}}],
            "rowHeaders": [{"properties": {"fontSize": lit("12D")}}],
        },
        "visualContainerObjects": container(title),
        "drillFilterOtherVisuals": True,
    }


# ---------- layout helpers -----------------------------------------------------
def header(page, third_slicer, prefix):
    page.add(f"{prefix}Title", M, 12, 760, 56, textbox("Hotel Booking Demand"))
    page.add(f"{prefix}Subtitle", M, 62, 640, 44, card("Report Subtitle", "13D", show_category=False, transparent=True))
    sw, sh = 230, 74
    slicers = [(FACT, "hotel", "Hotel"), ("dim_date", "year", "Year"), third_slicer]
    for i, (t, c, d) in enumerate(slicers):
        x = W - M - (len(slicers) - i) * sw - (len(slicers) - 1 - i) * GAP
        flt = [not_blank_filter(f"{prefix}Slicer{i + 1}NotBlank", t, c)] if t == "dim_date" else None
        page.add(f"{prefix}Slicer{i + 1}", x, 18, sw, sh, slicer(t, c, d), flt)


def kpis(page, names, prefix):
    n = len(names)
    w = (W - 2 * M - GAP * (n - 1)) / n
    for i, name in enumerate(names):
        name, display = name if isinstance(name, tuple) else (name, None)
        page.add(f"{prefix}Kpi{i + 1}", M + i * (w + GAP), TOP_KPI, w, KPI_H, card(name, display=display))


def row(page, y, items):
    avail = W - 2 * M - GAP * (len(items) - 1)
    total = sum(i[0] for i in items)
    x = M
    for weight, vname, visual, *flt in items:
        w = avail * weight / total
        page.add(vname, x, y, w, ROW_H, visual, flt[0] if flt else None)
        x += w + GAP


# ---------- pages ---------------------------------------------------------------
HOTEL = (column(FACT, "hotel"), "Hotel")
YM = (column("dim_date", "year_month"), "Month")
MONTH = (column("dim_date", "month_short"), "Arrival Month")


def m(name):
    return (measure(name),)


overview = Page("97e1f0642b952b08d6a6", "Overview")
header(overview, (FACT, "market_segment", "Market Segment"), "ov")
kpis(overview, ["Total Bookings", "Revenue", "Avg Daily Rate", "Cancellation Rate",
                ("Avg Lead Time", "Avg Lead Time (days)"), ("Avg Length of Stay", "Avg Length of Stay (nights)")], "ov")
row(overview, ROW1_Y, [
    (62, "ovRevenueTrend", chart("lineChart", "Revenue by Month", YM, [m("Revenue")], series=HOTEL,
                                 sort=(column("dim_date", "year_month"), "Ascending"))),
    (38, "ovSegments", chart("clusteredBarChart", "Bookings by Market Segment",
                             (column(FACT, "market_segment"), "Market Segment"), [m("Total Bookings")],
                             sort=(measure("Total Bookings"), "Descending"), labels=True)),
])
row(overview, ROW2_Y, [
    (62, "6d58bb50e0de0ae15008", chart("clusteredColumnChart", "Bookings by Arrival Month", MONTH,
                                       [m("Total Bookings")], series=HOTEL,
                                       sort=(column("dim_date", "month_short"), "Ascending"))),
    (38, "ovTopCountries", chart("clusteredBarChart", "Top 10 Countries by Bookings",
                                 (column("dim_country", "country_name"), "Country"), [m("Total Bookings")],
                                 sort=(measure("Total Bookings"), "Descending"), labels=True),
     [topn_filter("ovTopCountriesFilter", "dim_country", "country_name", 10, "Total Bookings")]),
])

cancel = Page("pageCancellations", "Cancellations")
header(cancel, (FACT, "customer_type", "Customer Type"), "ca")
kpis(cancel, ["Canceled Bookings", "Cancellation Rate", "Lost Revenue", "Confirmed Bookings"], "ca")
color_by_rate = {"dataPoint": [{
    "properties": {"fill": {"solid": {"color": {"expr": measure("Cancellation Rate Color")}}}},
    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]},
}]}
row(cancel, ROW1_Y, [
    (55, "caTrend", chart("lineChart", "Cancellation Rate by Month", YM, [m("Cancellation Rate")], series=HOTEL,
                          sort=(column("dim_date", "year_month"), "Ascending"))),
    (45, "caLeadTime", chart("clusteredColumnChart", "Cancellation Rate by Lead Time",
                             (column(FACT, "lead_time_group"), "Lead Time"), [m("Cancellation Rate")],
                             sort=(column(FACT, "lead_time_group"), "Ascending"), labels=True,
                             extra_objects=color_by_rate)),
])
row(cancel, ROW2_Y, [
    (1, "caDeposit", chart("clusteredBarChart", "Cancellation Rate by Deposit Type",
                           (column(FACT, "deposit_type"), "Deposit Type"), [m("Cancellation Rate")],
                           sort=(measure("Cancellation Rate"), "Descending"), labels=True)),
    (1, "caSegment", chart("clusteredBarChart", "Cancellation Rate by Market Segment",
                           (column(FACT, "market_segment"), "Market Segment"), [m("Cancellation Rate")],
                           sort=(measure("Cancellation Rate"), "Descending"), labels=True)),
    (1, "caRequests", chart("clusteredColumnChart", "Cancellation Rate by # Special Requests",
                            (column(FACT, "total_of_special_requests"), "Special Requests"),
                            [m("Cancellation Rate")],
                            sort=(column(FACT, "total_of_special_requests"), "Ascending"),
                            labels=True, categorical_axis=True)),
])

guests = Page("pageGuests", "Guests & Revenue")
header(guests, ("dim_country", "continent", "Continent"), "gu")
kpis(guests, ["Total Guests", "Repeat Guest %", "Avg Special Requests", "Room Nights"], "gu")
row(guests, ROW1_Y, [
    (50, "guCountries", chart("treemap", "Bookings by Country (Top 15)",
                              (column("dim_country", "country_name"), "Country"), [m("Total Bookings")],
                              category_role="Group", value_role="Values", labels=True,
                              extra_objects={
                                  "dataPoint": [{"properties": {"fill": {"solid": {"color": s("#2a78d6")}}},
                                                 "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}],
                                  "legend": [{"properties": {"show": lit("false")}}],
                              }),
     [topn_filter("guCountriesFilter", "dim_country", "country_name", 15, "Total Bookings")]),
    (50, "guAdr", chart("lineChart", "Average Daily Rate by Arrival Month", MONTH, [m("Avg Daily Rate")],
                        series=HOTEL, sort=(column("dim_date", "month_short"), "Ascending"))),
])
row(guests, ROW2_Y, [
    (1, "guCustomerType", chart("clusteredBarChart", "Bookings by Customer Type",
                                (column(FACT, "customer_type"), "Customer Type"), [m("Total Bookings")],
                                sort=(measure("Total Bookings"), "Descending"), labels=True)),
    (1, "guMeal", chart("clusteredBarChart", "Bookings by Meal Plan",
                        (column(FACT, "meal_plan"), "Meal Plan"), [m("Total Bookings")],
                        sort=(measure("Total Bookings"), "Descending"), labels=True)),
    (1.2, "guSeason", matrix("Season Summary", (column("dim_date", "season"), "Season"),
                             [m("Revenue"), m("Avg Daily Rate"), m("Room Nights"), m("Cancellation Rate")])),
])

PAGES = [overview, cancel, guests]


def main():
    d = OUT / "definition" / "pages"
    d.mkdir(parents=True, exist_ok=True)
    (d / "pages.json").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p.name for p in PAGES],
        "activePageName": PAGES[0].name,
    }, indent=2))
    for p in PAGES:
        pd = d / p.name
        (pd / "visuals").mkdir(parents=True, exist_ok=True)
        (pd / "page.json").write_text(json.dumps({
            "$schema": PAGE_SCHEMA, "name": p.name, "displayName": p.display,
            "displayOption": "FitToPage", "height": H, "width": W,
        }, indent=2))
        for v in p.visuals:
            vd = pd / "visuals" / v["name"]
            vd.mkdir(parents=True, exist_ok=True)
            (vd / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False))
    print("pages:", [(p.display, len(p.visuals)) for p in PAGES])


if __name__ == "__main__":
    main()
