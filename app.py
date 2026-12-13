"""Thin Streamlit entrypoint for the B2B SaaS Sales Funnel Analytics Dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.data import get_as_of_date, load_funnel_data
from src.metrics import (
    compute_kpis,
    compute_monthly_cohorts,
    compute_previous_period_kpis,
)
from src.ui import (
    inject_custom_css,
    render_data_tab,
    render_funnel_tab,
    render_insights_box,
    render_kpi_row,
    render_lost_stalled_churn_tab,
    render_overview_tab,
    render_reps_tab,
    render_segments_tab,
    render_sidebar_filters,
    render_velocity_tab,
)

st.set_page_config(page_title="B2B SaaS Sales Funnel Analytics", layout="wide")
inject_custom_css()


@st.cache_data
def get_dataset() -> pd.DataFrame:
    return load_funnel_data()


try:
    df = get_dataset()
except (FileNotFoundError, ValueError) as exc:
    st.error(f"Dataset validation error: {exc}")
    st.stop()

as_of_date = get_as_of_date(df)
filters = render_sidebar_filters(df)
if filters is None:
    st.info("Select both a start date and an end date in the sidebar to view the dashboard.")
    st.stop()

non_date_df = df[
    df["company_size"].isin(filters.company_sizes)
    & df["lead_source"].isin(filters.lead_sources)
    & df["sales_rep"].isin(filters.sales_reps)
    & df["industry"].isin(filters.industries)
]

start_ts = pd.Timestamp(filters.start_date)
end_ts = pd.Timestamp(filters.end_date)
fdf = non_date_df[
    (non_date_df["created_date"] >= start_ts) & (non_date_df["created_date"] <= end_ts)
].copy()

st.title("B2B SaaS Sales Funnel Analytics")
st.caption(
    f"Created date range: {filters.start_date} to {filters.end_date} | "
    f"Filtered leads: {len(fdf):,} of {len(df):,} | "
    f"As-of date: {as_of_date.date() if as_of_date is not None else 'n/a'}"
)

if fdf.empty:
    st.warning("No leads match the selected filters. Adjust or reset filters in the sidebar.")
    st.stop()

kpis = compute_kpis(fdf, as_of_date=as_of_date, stalled_threshold_days=filters.stalled_days)
prev_kpis = compute_previous_period_kpis(
    non_date_df,
    start_ts,
    end_ts,
    as_of_date=as_of_date,
    stalled_threshold_days=filters.stalled_days,
)
monthly_df = compute_monthly_cohorts(fdf)

render_kpi_row(kpis, prev_kpis, monthly_df)
render_insights_box(fdf, as_of_date=as_of_date, stalled_days=filters.stalled_days)

tabs = st.tabs(["Overview", "Funnel", "Segments", "Velocity", "Reps", "Lost & Stalled", "Data"])

with tabs[0]:
    render_overview_tab(fdf, kpis, filters.stalled_days)
with tabs[1]:
    render_funnel_tab(fdf, as_of_date, filters.stalled_days)
with tabs[2]:
    render_segments_tab(fdf)
with tabs[3]:
    render_velocity_tab(fdf)
with tabs[4]:
    render_reps_tab(fdf)
with tabs[5]:
    render_lost_stalled_churn_tab(fdf, as_of_date, filters.stalled_days)
with tabs[6]:
    render_data_tab(fdf)

st.divider()
st.caption(
    "B2B SaaS Sales Funnel Analytics Dashboard | Synthetic dataset | Built with Streamlit & Plotly"
)
