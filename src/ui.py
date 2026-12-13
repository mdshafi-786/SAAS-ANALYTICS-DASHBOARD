"""Streamlit UI components, sidebar filters, KPI cards, and tab renderers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd
import streamlit as st

from src.charts import (
    BLUE_PRIMARY,
    SLATE_NEUTRAL,
    build_churn_chart,
    build_company_size_charts,
    build_funnel_bar_chart,
    build_industry_chart,
    build_kpi_sparkline,
    build_lost_stalled_chart,
    build_monthly_cohort_charts,
    build_rep_source_mix_chart,
    build_sankey_chart,
    build_source_share_comparison_chart,
    build_source_size_heatmap,
    build_velocity_buckets_chart,
    build_velocity_histogram,
)
from src.insights import funnel_so_what, generate_key_insights, size_so_what, source_so_what
from src.metrics import (
    COMPANY_SIZE_ORDER,
    DEFAULT_STALLED_DAYS,
    FunnelKPIs,
    compute_churn_breakdown,
    compute_company_size_metrics,
    compute_funnel_steps,
    compute_industry_metrics,
    compute_lead_source_metrics,
    compute_lost_and_stalled_breakdown,
    compute_monthly_cohorts,
    compute_rep_leaderboard,
    compute_rep_source_mix,
    compute_sankey_flows,
    compute_source_size_heatmap,
    compute_velocity_buckets,
    compute_velocity_split,
)


@dataclass(frozen=True)
class FilterState:
    """Validated sidebar filter selections."""

    start_date: date
    end_date: date
    company_sizes: list[str]
    lead_sources: list[str]
    sales_reps: list[str]
    industries: list[str]
    stalled_days: int


def inject_custom_css() -> None:
    """Apply subtle typography and card spacing without breaking dark/light themes."""
    st.markdown(
        """
        <style>
        .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
        .kpi-label { font-size: 0.78rem; font-weight: 600; color: #64748B; text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 0.15rem; }
        .kpi-value { font-size: 1.55rem; font-weight: 700; color: #0F172A; line-height: 1.2; }
        .kpi-delta-pos { font-size: 0.8rem; font-weight: 600; color: #16A34A; }
        .kpi-delta-neg { font-size: 0.8rem; font-weight: 600; color: #DC2626; }
        .kpi-delta-neutral { font-size: 0.8rem; font-weight: 500; color: #64748B; }
        .so-what { font-size: 0.86rem; color: #475569; margin-top: -0.4rem; margin-bottom: 0.8rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_filters(df: pd.DataFrame) -> FilterState | None:
    """Render sidebar filters with Reset button and return FilterState (or None if incomplete)."""
    min_date = df["created_date"].min().date()
    max_date = df["created_date"].max().date()
    all_sizes = [s for s in COMPANY_SIZE_ORDER if s in df["company_size"].unique()]
    all_sources = sorted(df["lead_source"].unique().tolist())
    all_reps = sorted(df["sales_rep"].unique().tolist())
    all_industries = sorted(df["industry"].unique().tolist())

    if "filter_date_range" not in st.session_state:
        st.session_state["filter_date_range"] = (min_date, max_date)
    if "filter_sizes" not in st.session_state:
        st.session_state["filter_sizes"] = all_sizes
    if "filter_sources" not in st.session_state:
        st.session_state["filter_sources"] = all_sources
    if "filter_reps" not in st.session_state:
        st.session_state["filter_reps"] = all_reps
    if "filter_industries" not in st.session_state:
        st.session_state["filter_industries"] = all_industries
    if "filter_stalled_days" not in st.session_state:
        st.session_state["filter_stalled_days"] = DEFAULT_STALLED_DAYS

    st.sidebar.subheader("Filters")
    if st.sidebar.button("Reset filters", width="stretch"):
        st.session_state["filter_date_range"] = (min_date, max_date)
        st.session_state["filter_sizes"] = all_sizes
        st.session_state["filter_sources"] = all_sources
        st.session_state["filter_reps"] = all_reps
        st.session_state["filter_industries"] = all_industries
        st.session_state["filter_stalled_days"] = DEFAULT_STALLED_DAYS
        st.rerun()

    date_range = st.sidebar.date_input(
        "Created date range",
        min_value=min_date,
        max_value=max_date,
        key="filter_date_range",
    )
    if not isinstance(date_range, (tuple, list)) or len(date_range) < 2:
        st.sidebar.info("Select an end date to complete the range.")
        return None

    sizes = st.sidebar.multiselect("Company Size", options=all_sizes, key="filter_sizes")
    sources = st.sidebar.multiselect("Lead Source", options=all_sources, key="filter_sources")
    reps = st.sidebar.multiselect("Sales Rep", options=all_reps, key="filter_reps")
    industries = st.sidebar.multiselect("Industry", options=all_industries, key="filter_industries")
    stalled_days = st.sidebar.slider(
        "Stalled lead threshold (days)",
        min_value=14,
        max_value=180,
        step=7,
        key="filter_stalled_days",
    )

    active_parts = [
        f"Dates: {date_range[0]} to {date_range[1]}",
        f"Sizes: {len(sizes)}/{len(all_sizes)}",
        f"Sources: {len(sources)}/{len(all_sources)}",
        f"Reps: {len(reps)}/{len(all_reps)}",
        f"Industries: {len(industries)}/{len(all_industries)}",
        f"Stalled > {stalled_days}d",
    ]
    st.sidebar.caption("Active: " + " | ".join(active_parts))

    return FilterState(
        start_date=date_range[0],
        end_date=date_range[1],
        company_sizes=sizes,
        lead_sources=sources,
        sales_reps=reps,
        industries=industries,
        stalled_days=stalled_days,
    )


def _format_delta(
    curr: float | None,
    prev: float | None,
    *,
    is_pct: bool = False,
    is_currency: bool = False,
    lower_is_better: bool = False,
    suffix: str = "",
) -> tuple[str, str]:
    """Return (formatted_delta_text, css_class) comparing current vs prior period."""
    if curr is None or prev is None:
        return "vs prior period: n/a", "kpi-delta-neutral"
    diff = curr - prev
    if abs(diff) < 1e-9:
        return "0 vs prior period", "kpi-delta-neutral"

    sign = "+" if diff > 0 else ""
    if is_pct:
        text = f"{sign}{diff * 100:.1f} pp vs prior"
    elif is_currency:
        text = f"{sign}${diff:,.0f} vs prior"
    else:
        text = f"{sign}{diff:,.0f}{suffix} vs prior"

    is_good = (diff < 0) if lower_is_better else (diff > 0)
    css = "kpi-delta-pos" if is_good else "kpi-delta-neg"
    return text, css


def render_kpi_row(
    kpis: FunnelKPIs,
    prev_kpis: FunnelKPIs | None,
    monthly_df: pd.DataFrame,
) -> None:
    """Render the 6 executive KPI cards with previous-period deltas and sparklines."""
    leads_series = monthly_df["leads"].tolist() if not monthly_df.empty else [0]
    cust_series = monthly_df["customers"].tolist() if not monthly_df.empty else [0]
    win_series = monthly_df["win_rate_pct"].fillna(0).tolist() if not monthly_df.empty else [0]
    conv_series = monthly_df["conversion_pct"].fillna(0).tolist() if not monthly_df.empty else [0]
    rev_series = monthly_df["bookings_revenue"].tolist() if not monthly_df.empty else [0]

    cards = [
        (
            "Total Leads",
            f"{kpis.total_leads:,}",
            *_format_delta(kpis.total_leads, prev_kpis.total_leads if prev_kpis else None),
            leads_series,
            BLUE_PRIMARY,
        ),
        (
            "Customers Acquired",
            f"{kpis.customers_acquired:,}",
            *_format_delta(
                kpis.customers_acquired, prev_kpis.customers_acquired if prev_kpis else None
            ),
            cust_series,
            BLUE_PRIMARY,
        ),
        (
            "Win Rate",
            f"{kpis.win_rate * 100:.1f}%" if kpis.win_rate is not None else "n/a",
            *_format_delta(kpis.win_rate, prev_kpis.win_rate if prev_kpis else None, is_pct=True),
            win_series,
            BLUE_PRIMARY,
        ),
        (
            "Lead -> Customer",
            f"{kpis.lead_to_customer_conversion * 100:.2f}%"
            if kpis.lead_to_customer_conversion is not None
            else "n/a",
            *_format_delta(
                kpis.lead_to_customer_conversion,
                prev_kpis.lead_to_customer_conversion if prev_kpis else None,
                is_pct=True,
            ),
            conv_series,
            BLUE_PRIMARY,
        ),
        (
            "Bookings Revenue",
            f"${kpis.bookings_revenue:,.0f}",
            *_format_delta(
                kpis.bookings_revenue,
                prev_kpis.bookings_revenue if prev_kpis else None,
                is_currency=True,
            ),
            rev_series,
            BLUE_PRIMARY,
        ),
        (
            "Median Sales Cycle",
            f"{kpis.median_sales_cycle_days:.0f} days"
            if kpis.median_sales_cycle_days is not None
            else "n/a",
            *_format_delta(
                kpis.median_sales_cycle_days,
                prev_kpis.median_sales_cycle_days if prev_kpis else None,
                lower_is_better=True,
                suffix="d",
            ),
            [kpis.median_sales_cycle_days or 0.0] * max(len(leads_series), 2),
            SLATE_NEUTRAL,
        ),
    ]

    cols = st.columns(6)
    for idx, (col, (label, val, delta_txt, delta_css, spark_vals, spark_color)) in enumerate(
        zip(cols, cards, strict=True)
    ):
        with col:
            with st.container(border=True):
                st.markdown(f'<div class="kpi-label">{label}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="kpi-value">{val}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="{delta_css}">{delta_txt}</div>', unsafe_allow_html=True)
                st.plotly_chart(
                    build_kpi_sparkline(spark_vals, color=spark_color),
                    width="stretch",
                    key=f"kpi_spark_{idx}",
                    config={"displayModeBar": False},
                )


def render_insights_box(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None,
    stalled_days: int,
) -> None:
    """Render the Key Insights callout box."""
    insights = generate_key_insights(df, as_of_date=as_of_date, stalled_threshold_days=stalled_days)
    with st.container(border=True):
        st.markdown("**Key Insights (Dynamic from Filtered Data)**")
        for item in insights:
            st.markdown(f"- {item}")


def _so_what(text: str) -> None:
    st.markdown(f'<div class="so-what">{text}</div>', unsafe_allow_html=True)


def render_overview_tab(df: pd.DataFrame, kpis: FunnelKPIs, stalled_days: int) -> None:
    """Render Overview tab with pipeline/outcome summary and separate monthly cohort charts."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Active Customers", f"{kpis.active_customers:,}", f"${kpis.active_revenue:,.0f} active rev"
    )
    c2.metric(
        "Churned Customers",
        f"{kpis.churned_customers:,}",
        f"{kpis.customer_churn_rate * 100:.1f}% lifetime churn (small sample)"
        if kpis.customer_churn_rate is not None
        else "n/a",
        delta_color="off",
    )
    c3.metric("Closed Lost", f"{kpis.closed_lost:,}")
    c4.metric(
        f"Stalled Leads (>{stalled_days}d)",
        f"{kpis.stalled_leads:,}",
        f"{kpis.active_open_leads:,} active open",
        delta_color="off",
    )

    monthly = compute_monthly_cohorts(df)
    if monthly.empty:
        st.info("No monthly cohort data available.")
        return

    fig_leads, fig_conv, fig_rev = build_monthly_cohort_charts(monthly)
    st.plotly_chart(fig_leads, width="stretch")
    peak_month = monthly.sort_values("leads", ascending=False).iloc[0]
    _so_what(
        f"So what: Lead volume peaked in {peak_month['created_month']} ({int(peak_month['leads']):,} leads) "
        f"across {len(monthly)} monthly cohorts."
    )

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(fig_conv, width="stretch")
        best_conv_m = monthly.dropna(subset=["conversion_pct"]).sort_values(
            "conversion_pct", ascending=False
        )
        if not best_conv_m.empty:
            top_m = best_conv_m.iloc[0]
            _so_what(
                f"So what: {top_m['created_month']} recorded the highest cohort conversion "
                f"at {top_m['conversion_pct']:.2f}% ({int(top_m['customers'])} customers)."
            )
    with col2:
        st.plotly_chart(fig_rev, width="stretch")
        best_rev_m = monthly.sort_values("bookings_revenue", ascending=False).iloc[0]
        _so_what(
            f"So what: {best_rev_m['created_month']} generated the highest cohort bookings "
            f"(${best_rev_m['bookings_revenue']:,.0f})."
        )


def render_funnel_tab(df: pd.DataFrame, as_of_date: pd.Timestamp | None, stalled_days: int) -> None:
    """Render Funnel tab with horizontal bar funnel, Sankey flow, and stage table."""
    steps = compute_funnel_steps(df)
    st.plotly_chart(build_funnel_bar_chart(steps), width="stretch")
    _so_what(funnel_so_what(df))

    nodes, links = compute_sankey_flows(
        df, as_of_date=as_of_date, stalled_threshold_days=stalled_days
    )
    if links:
        st.plotly_chart(build_sankey_chart(nodes, links), width="stretch")
        _so_what(
            "So what: Every trial-stage lead resolves to either Customer Won or Closed Lost; "
            "open leads are separated into Active Open vs. Stalled."
        )

    step_df = pd.DataFrame(
        [
            {
                "Stage": s.stage,
                "Count": s.count,
                "% of Total Leads": round(s.pct_of_total, 2),
                "Step Conversion (%)": round(s.step_conversion_pct, 1)
                if s.step_conversion_pct is not None
                else None,
                "Drop-off from Prior": s.drop_off_count,
            }
            for s in steps
        ]
    )
    st.dataframe(step_df, width="stretch", hide_index=True)


def render_segments_tab(df: pd.DataFrame) -> None:
    """Render Segments tab: Lead Source, Source × Size Heatmap, Company Size, Industry."""
    st.subheader("Lead Source Performance")
    src_df = compute_lead_source_metrics(df)
    st.plotly_chart(build_source_share_comparison_chart(src_df), width="stretch")
    _so_what(source_so_what(df))
    st.dataframe(
        src_df.style.format(
            {
                "leads": "{:,}",
                "share_of_leads_pct": "{:.1f}%",
                "customers": "{:,}",
                "conversion_pct": "{:.2f}%",
                "win_rate_pct": "{:.1f}%",
                "bookings_revenue": "${:,.0f}",
                "share_of_revenue_pct": "{:.1f}%",
                "revenue_per_lead": "${:,.0f}",
                "avg_deal_size": "${:,.0f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    st.subheader("Lead Source × Company Size Conversion Matrix")
    heatmap_df = compute_source_size_heatmap(df)
    st.plotly_chart(build_source_size_heatmap(heatmap_df), width="stretch")
    _so_what(
        "So what: Cells marked with * have fewer than 30 leads and should be interpreted cautiously."
    )

    st.divider()
    st.subheader("Company Size Performance")
    size_df = compute_company_size_metrics(df)
    fig_conv, fig_rpl = build_company_size_charts(size_df)
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(fig_conv, width="stretch")
    with c2:
        st.plotly_chart(fig_rpl, width="stretch")
    _so_what(size_so_what(df))
    st.dataframe(
        size_df.style.format(
            {
                "leads": "{:,}",
                "customers": "{:,}",
                "conversion_pct": "{:.2f}%",
                "win_rate_pct": "{:.1f}%",
                "bookings_revenue": "${:,.0f}",
                "revenue_per_lead": "${:,.0f}",
                "avg_deal_size": "${:,.0f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    st.subheader("Industry Performance")
    ind_df = compute_industry_metrics(df)
    st.plotly_chart(build_industry_chart(ind_df), width="stretch")
    if not ind_df.empty:
        top_ind = ind_df.iloc[0]
        _so_what(
            f"So what: {top_ind['industry']} leads in bookings revenue (${top_ind['bookings_revenue']:,.0f}, "
            f"{top_ind['conversion_pct']:.2f}% lead-to-customer conversion)."
        )


def render_velocity_tab(df: pd.DataFrame) -> None:
    """Render Velocity tab with configurable threshold slider and days-to-book buckets."""
    booked = df[df["days_mql_to_demo_booked"].notna()].copy()
    if booked.empty:
        st.info("No demo-booked leads in the current filter selection.")
        return

    st.info(
        "Note: This analysis includes only leads that booked a demo "
        f"(n={len(booked):,}) and shows observational correlation, not proven causation."
    )

    median_days = int(booked["days_mql_to_demo_booked"].median())
    min_d = int(booked["days_mql_to_demo_booked"].min())
    max_d = int(booked["days_mql_to_demo_booked"].max())
    if min_d < max_d:
        threshold = st.slider(
            "Fast vs. Slow booking threshold (days from MQL to Demo Booked)",
            min_value=min_d,
            max_value=max_d,
            value=median_days,
        )
    else:
        threshold = min_d

    split_df, _ = compute_velocity_split(df, threshold_days=threshold)
    buckets_df = compute_velocity_buckets(df)

    c1, c2 = st.columns([1, 1.5])
    with c1:
        st.markdown("**Fast vs. Slow Comparison**")
        st.dataframe(
            split_df.style.format(
                {
                    "leads": "{:,}",
                    "customers": "{:,}",
                    "conversion_pct": "{:.2f}%",
                    "win_rate_pct": "{:.1f}%",
                    "bookings_revenue": "${:,.0f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    with c2:
        st.plotly_chart(build_velocity_buckets_chart(buckets_df), width="stretch")

    st.plotly_chart(build_velocity_histogram(booked, threshold_days=threshold), width="stretch")
    if not buckets_df.empty:
        best_bkt = buckets_df.sort_values("conversion_pct", ascending=False).iloc[0]
        _so_what(
            f"So what: The {best_bkt['bucket']} booking window converts at {best_bkt['conversion_pct']:.1f}% "
            f"(n={int(best_bkt['leads']):,} booked leads)."
        )


def render_reps_tab(df: pd.DataFrame) -> None:
    """Render Sales Rep leaderboard and lead-source mix."""
    st.info(
        "Caveat: Rep conversion and revenue differences may reflect assigned lead-source "
        "and company-size mix rather than rep skill alone. Check the source-mix chart below."
    )
    rep_df = compute_rep_leaderboard(df)
    st.dataframe(
        rep_df[
            [
                "sales_rep",
                "leads",
                "customers",
                "conversion_pct",
                "win_rate_pct",
                "bookings_revenue",
                "avg_deal_size",
                "median_cycle_days",
            ]
        ].style.format(
            {
                "leads": "{:,}",
                "customers": "{:,}",
                "conversion_pct": "{:.2f}%",
                "win_rate_pct": "{:.1f}%",
                "bookings_revenue": "${:,.0f}",
                "avg_deal_size": "${:,.0f}",
                "median_cycle_days": "{:.0f}d",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    mix_df = compute_rep_source_mix(df)
    st.plotly_chart(build_rep_source_mix_chart(mix_df), width="stretch")
    if not rep_df.empty:
        top_rep = rep_df.iloc[0]
        _so_what(
            f"So what: {top_rep['sales_rep']} leads in bookings revenue (${top_rep['bookings_revenue']:,.0f}, "
            f"{top_rep['win_rate_pct']:.1f}% win rate)."
        )


def render_lost_stalled_churn_tab(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None,
    stalled_days: int,
) -> None:
    """Render Closed Lost, Stalled Leads, and Churn (n=23 caveat) analyses."""
    st.subheader(f"Where Deals Die: Closed Lost & Stalled (>{stalled_days}d open)")
    by_source = compute_lost_and_stalled_breakdown(df, "lead_source", as_of_date, stalled_days)
    by_size = compute_lost_and_stalled_breakdown(df, "company_size", as_of_date, stalled_days)
    by_rep = compute_lost_and_stalled_breakdown(df, "sales_rep", as_of_date, stalled_days)

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            build_lost_stalled_chart(
                by_source, "lead_source", "Closed Lost & Stalled Share by Lead Source"
            ),
            width="stretch",
        )
    with c2:
        st.plotly_chart(
            build_lost_stalled_chart(
                by_size, "company_size", "Closed Lost & Stalled Share by Company Size"
            ),
            width="stretch",
        )

    st.plotly_chart(
        build_lost_stalled_chart(by_rep, "sales_rep", "Closed Lost & Stalled Share by Sales Rep"),
        width="stretch",
    )

    st.divider()
    st.subheader("Customer Churn Breakdown")
    st.warning(
        "Small-sample caveat: Churn metrics are based on lifetime churn across only "
        f"{int((df['current_stage'] == 'Churned').sum())} churned customers in the current filter "
        "(n=23 in full dataset; indicative only)."
    )
    churn_size = compute_churn_breakdown(df, "company_size")
    churn_src = compute_churn_breakdown(df, "lead_source")
    cc1, cc2 = st.columns(2)
    with cc1:
        st.plotly_chart(build_churn_chart(churn_size, "company_size"), width="stretch")
    with cc2:
        st.plotly_chart(build_churn_chart(churn_src, "lead_source"), width="stretch")


def render_data_tab(df: pd.DataFrame) -> None:
    """Render searchable filtered dataset table and CSV download button."""
    search = st.text_input("Search by Lead ID, Industry, Source, or Sales Rep", "")
    view_df = df.copy()
    if search.strip():
        q = search.strip().lower()
        mask = (
            view_df["lead_id"].astype(str).str.lower().str.contains(q, na=False)
            | view_df["industry"].astype(str).str.lower().str.contains(q, na=False)
            | view_df["lead_source"].astype(str).str.lower().str.contains(q, na=False)
            | view_df["sales_rep"].astype(str).str.lower().str.contains(q, na=False)
        )
        view_df = view_df[mask]

    st.caption(f"Showing {len(view_df):,} rows")
    st.dataframe(view_df, width="stretch", hide_index=True)
    csv_bytes = view_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download filtered CSV",
        data=csv_bytes,
        file_name="saas_funnel_filtered.csv",
        mime="text/csv",
    )
