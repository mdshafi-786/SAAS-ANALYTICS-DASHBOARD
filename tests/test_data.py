"""Tests for dataset loading and validation in src/data.py."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data import get_as_of_date, load_funnel_data, validate_funnel_dataframe


def test_load_funnel_data_succeeds() -> None:
    df = load_funnel_data()
    assert len(df) == 4200
    assert "created_month" in df.columns
    as_of = get_as_of_date(df)
    assert as_of is not None
    assert as_of >= df["created_date"].max()


def test_validate_rejects_missing_columns() -> None:
    df = load_funnel_data().drop(columns=["deal_value"])
    with pytest.raises(ValueError, match="Missing required columns"):
        validate_funnel_dataframe(df)


def test_validate_rejects_duplicate_lead_id() -> None:
    df = load_funnel_data().head(5).copy()
    df.loc[df.index[1], "lead_id"] = df.loc[df.index[0], "lead_id"]
    with pytest.raises(ValueError, match="duplicate 'lead_id'"):
        validate_funnel_dataframe(df)


def test_validate_rejects_non_monotonic_dates() -> None:
    df = load_funnel_data()
    with_mql = df[df["mql_date"].notna()].head(3).copy()
    with_mql.loc[with_mql.index[0], "mql_date"] = with_mql.loc[
        with_mql.index[0], "created_date"
    ] - pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="Date order violation"):
        validate_funnel_dataframe(with_mql)


def test_validate_rejects_mismatched_days_mql_to_demo_booked() -> None:
    df = load_funnel_data()
    with_demo = df[df["demo_booked_date"].notna()].head(3).copy()
    with_demo.loc[with_demo.index[0], "days_mql_to_demo_booked"] = 999.0
    with pytest.raises(ValueError, match="days_mql_to_demo_booked"):
        validate_funnel_dataframe(with_demo)
