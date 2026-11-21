"""Clean the raw hotel bookings data and build a star schema for Power BI.

Input : data/raw/hotel_bookings.csv
Output: data/processed/fact_bookings.csv   one row per booking
        data/processed/dim_date.csv        calendar table (mark as Date table in Power BI)
        data/processed/dim_country.csv     ISO-3 code -> country name / continent

Usage:
    python src/clean_data.py
    python src/clean_data.py --input path/to/hotel_bookings.csv --output path/to/folder
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pycountry
import pycountry_convert as pcc

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "hotel_bookings.csv"
DEFAULT_OUTPUT = ROOT / "data" / "processed"

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_NUM = {name: i for i, name in enumerate(MONTHS, start=1)}

# From the dataset paper: "Undefined" and "SC" both mean no meal package.
MEAL_NAMES = {
    "BB": "Bed & Breakfast",
    "HB": "Half Board",
    "FB": "Full Board",
    "SC": "No Meal",
    "Undefined": "No Meal",
}

SEASONS = {12: "Winter", 1: "Winter", 2: "Winter",
           3: "Spring", 4: "Spring", 5: "Spring",
           6: "Summer", 7: "Summer", 8: "Summer",
           9: "Autumn", 10: "Autumn", 11: "Autumn"}

LEAD_TIME_BINS = [-1, 7, 30, 90, 180, 365, np.inf]
LEAD_TIME_LABELS = ["0-7 days", "8-30 days", "31-90 days", "91-180 days", "181-365 days", "365+ days"]

STAY_BINS = [-1, 0, 2, 4, 7, np.inf]
STAY_LABELS = ["Day use (0)", "1-2 nights", "3-4 nights", "5-7 nights", "8+ nights"]

ADR_MAX = 1000  # one booking has ADR = 5,400 (data-entry error); everything else is < 600

# Codes in the data that are not valid ISO-3166 alpha-3.
COUNTRY_OVERRIDES = {
    "CN": ("China", "Asia"),          # alpha-2 code used for some bookings
    "TMP": ("Timor-Leste", "Asia"),   # old code for East Timor
    "UNK": ("Unknown", "Unknown"),
}


def load_raw(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Return a cleaned, enriched copy of the raw bookings table."""
    df = df.copy()

    # --- Missing values ---------------------------------------------------
    df["children"] = df["children"].fillna(0).astype(int)
    df["country"] = df["country"].fillna("UNK")
    df["agent"] = df["agent"].fillna(0).astype(int)      # 0 = booked without an agent
    df["company"] = df["company"].fillna(0).astype(int)  # 0 = not a company booking

    # --- Invalid rows -----------------------------------------------------
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df = df[df["total_guests"] > 0]                      # bookings with no guests
    df = df[(df["adr"] >= 0) & (df["adr"] <= ADR_MAX)]   # negative / outlier rates
    df = df[df["market_segment"] != "Undefined"]          # 2 rows with no segment

    # --- Dates ------------------------------------------------------------
    df["arrival_date"] = pd.to_datetime(
        dict(
            year=df["arrival_date_year"],
            month=df["arrival_date_month"].map(MONTH_NUM),
            day=df["arrival_date_day_of_month"],
        )
    )
    df["booking_date"] = df["arrival_date"] - pd.to_timedelta(df["lead_time"], unit="D")
    df["reservation_status_date"] = pd.to_datetime(df["reservation_status_date"])

    # --- Derived measures & labels ---------------------------------------
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df["booking_value"] = (df["adr"] * df["total_nights"]).round(2)  # revenue if the guest stays
    df["booking_status"] = np.where(df["is_canceled"] == 1, "Canceled", "Not Canceled")
    df["guest_type"] = np.where(df["is_repeated_guest"] == 1, "Repeat Guest", "New Guest")
    df["has_kids"] = np.where(df["children"] + df["babies"] > 0, "With Kids", "Adults Only")
    df["room_changed"] = np.where(df["reserved_room_type"] != df["assigned_room_type"], "Yes", "No")
    df["meal_plan"] = df["meal"].map(MEAL_NAMES).fillna("No Meal")
    df["season"] = df["arrival_date"].dt.month.map(SEASONS)
    df["lead_time_group"] = pd.cut(df["lead_time"], LEAD_TIME_BINS, labels=LEAD_TIME_LABELS).astype(str)
    df["stay_length_group"] = pd.cut(df["total_nights"], STAY_BINS, labels=STAY_LABELS).astype(str)

    # Sort keys so Power BI can order the bucket labels correctly ("Sort by column").
    df["lead_time_group_order"] = df["lead_time_group"].map({l: i for i, l in enumerate(LEAD_TIME_LABELS)})
    df["stay_length_group_order"] = df["stay_length_group"].map({l: i for i, l in enumerate(STAY_LABELS)})

    df = df.sort_values(["arrival_date", "hotel"]).reset_index(drop=True)
    df.insert(0, "booking_id", np.arange(1, len(df) + 1))
    return df


# Columns exported to Power BI. Kept lean so the CSV stays under GitHub's 25 MB
# browser-upload limit: season lives in dim_date, and reservation_status already
# tells canceled / no-show / check-out apart.
FACT_COLUMNS = [
    "booking_id", "hotel", "is_canceled", "reservation_status",
    "arrival_date", "booking_date", "lead_time",
    "lead_time_group", "lead_time_group_order",
    "stays_in_weekend_nights", "stays_in_week_nights", "total_nights",
    "stay_length_group", "stay_length_group_order",
    "adults", "children", "babies", "total_guests", "has_kids",
    "meal_plan", "country", "market_segment", "distribution_channel",
    "guest_type", "previous_cancellations",
    "reserved_room_type", "assigned_room_type", "room_changed", "booking_changes",
    "deposit_type", "agent", "days_in_waiting_list", "customer_type",
    "adr", "booking_value", "required_car_parking_spaces", "total_of_special_requests",
]


def build_fact(clean_df: pd.DataFrame) -> pd.DataFrame:
    return clean_df[FACT_COLUMNS].copy()


def build_dim_date(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Continuous calendar covering whole years from start to end."""
    dates = pd.date_range(f"{start.year}-01-01", f"{end.year}-12-31", freq="D")
    dim = pd.DataFrame({"date": dates})
    dim["year"] = dim["date"].dt.year
    dim["quarter"] = "Q" + dim["date"].dt.quarter.astype(str)
    dim["month_num"] = dim["date"].dt.month
    dim["month_name"] = dim["date"].dt.month_name()
    dim["month_short"] = dim["date"].dt.strftime("%b")
    dim["year_month"] = dim["date"].dt.strftime("%Y-%m")
    dim["weekday_num"] = dim["date"].dt.dayofweek + 1  # Monday = 1
    dim["weekday_name"] = dim["date"].dt.day_name()
    dim["is_weekend"] = np.where(dim["weekday_num"] >= 6, "Weekend", "Weekday")
    dim["season"] = dim["month_num"].map(SEASONS)
    return dim


def _country_lookup(code: str) -> tuple[str, str]:
    """ISO-3 code -> (country name, continent)."""
    if code in COUNTRY_OVERRIDES:
        return COUNTRY_OVERRIDES[code]

    country = pycountry.countries.get(alpha_3=code)
    if country is None:
        return (code, "Unknown")

    name = getattr(country, "common_name", None) or country.name
    try:
        continent_code = pcc.country_alpha2_to_continent_code(country.alpha_2)
        continent = pcc.convert_continent_code_to_continent_name(continent_code)
    except KeyError:  # e.g. Antarctica, some territories
        continent = "Other"
    return (name, continent)


def build_dim_country(codes: pd.Series) -> pd.DataFrame:
    unique_codes = sorted(codes.dropna().unique())
    rows = [(code, *_country_lookup(code)) for code in unique_codes]
    return pd.DataFrame(rows, columns=["country", "country_name", "continent"])


def run(input_path: Path = DEFAULT_INPUT, output_dir: Path = DEFAULT_OUTPUT) -> dict[str, pd.DataFrame]:
    raw = load_raw(input_path)
    cleaned = clean(raw)

    tables = {
        "fact_bookings": build_fact(cleaned),
        # calendar covers the arrival years (2015-2017) so year slicers show no empty years
        "dim_date": build_dim_date(cleaned["arrival_date"].min(), cleaned["arrival_date"].max()),
        "dim_country": build_dim_country(cleaned["country"]),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output_dir / f"{name}.csv", index=False, date_format="%Y-%m-%d")

    removed = len(raw) - len(cleaned)
    print(f"raw rows      : {len(raw):,}")
    print(f"removed rows  : {removed:,} (no guests / invalid ADR / undefined segment)")
    for name, table in tables.items():
        print(f"{name:<14}: {len(table):,} rows x {table.shape[1]} cols")
    return tables


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()
