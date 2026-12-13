"""Tests for dynamic insights and Phase 1 metric aggregations."""

from __future__ import annotations

import pandas as pd
import pytest

from src.data import get_as_of_date, load_funnel_data
from src.insights import funnel_so_what, generate_key_insights, size_so_what, source_so_what
from src.metrics import (
    compute_company_size_metrics,
    compute_industry_metrics,
    compute_lead_source_metrics,
    compute_rep_leaderboard,
    compute_sankey_flows,
    compute_source_size_heatmap,
    compute_velocity_buckets,
    compute_velocity_split,
)


@pytest.fixture(scope="module")
def funnel_df() -> pd.DataFrame:
    return load_funnel_data()


def test_generate_key_insights_full_data(funnel_df: pd.DataFrame) -> None:
    as_of = get_as_of_date(funnel_df)
    insights = generate_key_insights(funnel_df, as_of_date=as_of)
    assert 3 <= len(insights) <= 5
    joined = " ".join(insights)
    assert "Referral" in joined
    assert "Mid-Market" in joined


def test_generate_key_insights_empty_and_small_sample(funnel_df: pd.DataFrame) -> None:
    empty_insights = generate_key_insights(funnel_df.iloc[0:0])
    assert len(empty_insights) == 1
    assert "No leads match" in empty_insights[0]

    tiny = funnel_df.head(5)
    tiny_insights = generate_key_insights(tiny)
    assert len(tiny_insights) >= 1


def test_phase1_aggregations_on_full_data(funnel_df: pd.DataFrame) -> None:
    sources = compute_lead_source_metrics(funnel_df)
    assert sources.iloc[0]["lead_source"] == "Referral"
    assert sources.iloc[0]["share_of_revenue_pct"] > 45.0

    sizes = compute_company_size_metrics(funnel_df)
    best_conv_size = sizes.sort_values("conversion_pct", ascending=False).iloc[0]["company_size"]
    best_rpl_size = sizes.sort_values("revenue_per_lead", ascending=False).iloc[0]["company_size"]
    assert best_conv_size == "Mid-Market (51-200)"
    assert best_rpl_size == "Enterprise (200+)"

    industries = compute_industry_metrics(funnel_df)
    assert len(industries) == 8

    reps = compute_rep_leaderboard(funnel_df)
    assert len(reps) == 5

    heatmap = compute_source_size_heatmap(funnel_df)
    assert len(heatmap) == 20  # 5 sources x 4 sizes

    split_df, cutoff = compute_velocity_split(funnel_df)
    assert cutoff is not None
    assert len(split_df) == 2

    buckets = compute_velocity_buckets(funnel_df)
    assert not buckets.empty

    nodes, links = compute_sankey_flows(funnel_df, as_of_date=get_as_of_date(funnel_df))
    assert len(nodes) == 9
    assert len(links) > 0

    assert "So what:" in funnel_so_what(funnel_df)
    assert "So what:" in source_so_what(funnel_df)
    assert "So what:" in size_so_what(funnel_df)
