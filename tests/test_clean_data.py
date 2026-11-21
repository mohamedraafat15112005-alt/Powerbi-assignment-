"""Unit tests for src/clean_data.py, using a tiny hand-made dataset."""

import numpy as np
import pandas as pd
import pytest

from clean_data import build_dim_country, build_dim_date, build_fact, clean, FACT_COLUMNS


def make_raw(**overrides) -> pd.DataFrame:
    """One valid raw booking; pass column=value (or lists) to override."""
    row = {
        "hotel": "City Hotel", "is_canceled": 0, "lead_time": 10,
        "arrival_date_year": 2016, "arrival_date_month": "August",
        "arrival_date_week_number": 32, "arrival_date_day_of_month": 5,
        "stays_in_weekend_nights": 1, "stays_in_week_nights": 2,
        "adults": 2, "children": 0.0, "babies": 0, "meal": "BB", "country": "PRT",
        "market_segment": "Online TA", "distribution_channel": "TA/TO",
        "is_repeated_guest": 0, "previous_cancellations": 0,
        "previous_bookings_not_canceled": 0, "reserved_room_type": "A",
        "assigned_room_type": "A", "booking_changes": 0, "deposit_type": "No Deposit",
        "agent": 9.0, "company": np.nan, "days_in_waiting_list": 0,
        "customer_type": "Transient", "adr": 100.0, "required_car_parking_spaces": 0,
        "total_of_special_requests": 1, "reservation_status": "Check-Out",
        "reservation_status_date": "2016-08-08",
    }
    df = pd.DataFrame([row])
    if overrides:
        n = max(len(v) if isinstance(v, list) else 1 for v in overrides.values())
        df = pd.concat([df] * n, ignore_index=True)
        for col, value in overrides.items():
            df[col] = value
    return df


def test_arrival_and_booking_dates():
    out = clean(make_raw())
    assert out.loc[0, "arrival_date"] == pd.Timestamp("2016-08-05")
    assert out.loc[0, "booking_date"] == pd.Timestamp("2016-07-26")  # 10 days earlier


def test_nights_and_booking_value():
    out = clean(make_raw())
    assert out.loc[0, "total_nights"] == 3
    assert out.loc[0, "booking_value"] == pytest.approx(300.0)


def test_missing_values_filled():
    out = clean(make_raw(children=[np.nan], country=[np.nan], agent=[np.nan]))
    assert out.loc[0, "children"] == 0
    assert out.loc[0, "country"] == "UNK"
    assert out.loc[0, "agent"] == 0


def test_invalid_rows_removed():
    raw = make_raw(adults=[2, 0, 2, 2, 2], adr=[100.0, 100.0, -5.0, 5400.0, 100.0],
                   market_segment=["Direct", "Direct", "Direct", "Direct", "Undefined"])
    out = clean(raw)
    assert len(out) == 1          # no-guest, negative/outlier ADR and undefined segment dropped
    assert out.loc[0, "adr"] == 100.0


def test_labels():
    raw = make_raw(meal=["Undefined", "HB"], is_canceled=[1, 0], is_repeated_guest=[0, 1],
                   assigned_room_type=["D", "A"], babies=[1, 0])
    out = clean(raw).set_index("is_canceled")
    assert out.loc[1, "meal_plan"] == "No Meal"
    assert out.loc[0, "meal_plan"] == "Half Board"
    assert out.loc[0, "guest_type"] == "Repeat Guest"
    assert out.loc[1, "room_changed"] == "Yes"
    assert out.loc[1, "has_kids"] == "With Kids"


@pytest.mark.parametrize("lead, group", [(0, "0-7 days"), (7, "0-7 days"), (8, "8-30 days"),
                                          (365, "181-365 days"), (400, "365+ days")])
def test_lead_time_groups(lead, group):
    assert clean(make_raw(lead_time=[lead])).loc[0, "lead_time_group"] == group


def test_fact_has_expected_columns_and_unique_ids():
    fact = build_fact(clean(make_raw(lead_time=[1, 2, 3])))
    assert list(fact.columns) == FACT_COLUMNS
    assert fact["booking_id"].is_unique


def test_dim_date_is_continuous_full_years():
    dim = build_dim_date(pd.Timestamp("2015-03-10"), pd.Timestamp("2016-02-01"))
    assert dim["date"].min() == pd.Timestamp("2015-01-01")
    assert dim["date"].max() == pd.Timestamp("2016-12-31")
    assert len(dim) == 365 + 366
    assert dim["date"].diff().dropna().eq(pd.Timedelta(days=1)).all()


def test_dim_country_lookup():
    dim = build_dim_country(pd.Series(["PRT", "CN", "UNK", "PRT"])).set_index("country")
    assert len(dim) == 3
    assert dim.loc["PRT", "country_name"] == "Portugal"
    assert dim.loc["PRT", "continent"] == "Europe"
    assert dim.loc["CN", "country_name"] == "China"
