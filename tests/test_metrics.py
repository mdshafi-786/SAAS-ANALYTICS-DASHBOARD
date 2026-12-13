"""Tests for canonical metric definitions in src/metrics.py."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data import get_as_of_date, load_funnel_data
from src.metrics import compute_funnel_steps, compute_kpis, get_stalled_mask


@pytest.fixture(scope="module")
def funnel_df() -> pd.DataFrame:
    return load_funnel_data()


def test_canonical_kpis_on_full_dataset(funnel_df: pd.DataFrame) -> None:
    as_of = get_as_of_date(funnel_df)
    kpis = compute_kpis(funnel_df, as_of_date=as_of)

    assert kpis.total_leads == 4200
    assert kpis.customers_acquired == 133
    assert kpis.active_customers == 110
    assert kpis.churned_customers == 23
    assert kpis.closed_lost == 311

    assert kpis.win_rate == pytest.approx(133 / 444, abs=1e-4)
    assert kpis.lead_to_customer_conversion == pytest.approx(133 / 4200, abs=1e-4)
    assert kpis.customer_churn_rate == pytest.approx(23 / 133, abs=1e-4)

    assert kpis.bookings_revenue == pytest.approx(3_914_872.21, abs=1.0)
    assert kpis.active_revenue == pytest.approx(3_461_434.57, abs=1.0)
    assert kpis.churned_revenue == pytest.approx(453_437.64, abs=1.0)
    assert kpis.median_sales_cycle_days == pytest.approx(30.0, abs=0.1)


def test_step_conversions_on_full_dataset(funnel_df: pd.DataFrame) -> None:
    steps = {s.stage: s for s in compute_funnel_steps(funnel_df)}
    assert steps["Lead"].count == 4200
    assert steps["MQL"].step_conversion_pct == pytest.approx(61.2, abs=0.15)
    assert steps["Demo Booked"].step_conversion_pct == pytest.approx(55.6, abs=0.15)
    assert steps["Demo Completed"].step_conversion_pct == pytest.approx(70.9, abs=0.15)
    assert steps["Trial"].step_conversion_pct == pytest.approx(43.8, abs=0.15)
    assert steps["Customer Acquired"].step_conversion_pct == pytest.approx(30.0, abs=0.15)


def test_empty_dataframe_safety(funnel_df: pd.DataFrame) -> None:
    empty_df = funnel_df.iloc[0:0].copy()
    kpis = compute_kpis(empty_df)
    assert kpis.total_leads == 0
    assert kpis.customers_acquired == 0
    assert kpis.win_rate is None
    assert kpis.lead_to_customer_conversion is None
    assert kpis.customer_churn_rate is None
    assert kpis.bookings_revenue == 0.0
    assert kpis.avg_deal_size is None
    assert kpis.median_sales_cycle_days is None

    steps = compute_funnel_steps(empty_df)
    assert all(s.count == 0 for s in steps)


def test_single_row_safety(funnel_df: pd.DataFrame) -> None:
    one_lead = funnel_df[funnel_df["current_stage"] == "Lead"].head(1).copy()
    kpis = compute_kpis(one_lead)
    assert kpis.total_leads == 1
    assert kpis.customers_acquired == 0
    assert kpis.win_rate is None
    assert kpis.lead_to_customer_conversion == 0.0


def test_stalled_lead_threshold_respected(funnel_df: pd.DataFrame) -> None:
    as_of = get_as_of_date(funnel_df)
    stalled_30 = int(get_stalled_mask(funnel_df, as_of, stalled_threshold_days=30).sum())
    stalled_60 = int(get_stalled_mask(funnel_df, as_of, stalled_threshold_days=60).sum())
    stalled_120 = int(get_stalled_mask(funnel_df, as_of, stalled_threshold_days=120).sum())
    assert stalled_30 >= stalled_60 >= stalled_120 >= 0
    assert stalled_30 > stalled_120
