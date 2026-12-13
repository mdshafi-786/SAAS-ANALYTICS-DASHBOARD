"""Data-driven plain-English insights and chart 'So what' captions."""

from __future__ import annotations

import pandas as pd

from src.metrics import (
    DEFAULT_STALLED_DAYS,
    compute_company_size_metrics,
    compute_funnel_steps,
    compute_kpis,
    compute_lead_source_metrics,
    compute_velocity_buckets,
)


def generate_key_insights(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None = None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> list[str]:
    """Generate 3-5 plain-English insight sentences grounded in the filtered DataFrame."""
    if df.empty:
        return ["No leads match the current filters; adjust the selection to generate insights."]

    insights: list[str] = []
    kpis = compute_kpis(df, as_of_date=as_of_date, stalled_threshold_days=stalled_threshold_days)

    # 1. Top lead source by revenue share
    sources = compute_lead_source_metrics(df)
    if not sources.empty and kpis.bookings_revenue > 0:
        top_src = sources.iloc[0]
        insights.append(
            f"**Top revenue channel:** {top_src['lead_source']} generated "
            f"{top_src['share_of_revenue_pct']:.1f}% of bookings revenue "
            f"(${top_src['bookings_revenue']:,.0f}) from {top_src['share_of_leads_pct']:.1f}% of leads "
            f"({int(top_src['customers'])} customers)."
        )

    # 2. Best-converting company size
    sizes = compute_company_size_metrics(df)
    valid_sizes = sizes[sizes["leads"] >= 10].dropna(subset=["conversion_pct"])
    if valid_sizes.empty:
        valid_sizes = sizes[sizes["leads"] > 0].dropna(subset=["conversion_pct"])
    if not valid_sizes.empty and valid_sizes["conversion_pct"].max() > 0:
        best_sz = valid_sizes.sort_values("conversion_pct", ascending=False).iloc[0]
        sample_note = " (small sample)" if best_sz["leads"] < 30 else ""
        insights.append(
            f"**Highest-converting segment:** {best_sz['company_size']} converts at "
            f"{best_sz['conversion_pct']:.2f}% lead-to-customer{sample_note} "
            f"({int(best_sz['customers'])}/{int(best_sz['leads'])} leads)."
        )

    # 3. Fastest-converting book-speed bucket
    buckets = compute_velocity_buckets(df)
    valid_buckets = buckets[buckets["leads"] >= 10].dropna(subset=["conversion_pct"])
    if not valid_buckets.empty and valid_buckets["conversion_pct"].max() > 0:
        top_bkt = valid_buckets.sort_values("conversion_pct", ascending=False).iloc[0]
        insights.append(
            f"**Speed-to-demo pattern:** Among demo-booked leads, the {top_bkt['bucket']} "
            f"booking window shows the highest conversion at {top_bkt['conversion_pct']:.1f}% "
            f"(observational correlation only)."
        )

    # 4. Biggest funnel drop-off
    steps = compute_funnel_steps(df)
    transitions = [s for s in steps[1:] if s.drop_off_count > 0]
    if transitions:
        biggest_drop = max(transitions, key=lambda s: s.drop_off_count)
        prev_idx = steps.index(biggest_drop) - 1
        prev_stage = steps[prev_idx].stage
        conv_str = (
            f"{biggest_drop.step_conversion_pct:.1f}%"
            if biggest_drop.step_conversion_pct is not None
            else "n/a"
        )
        insights.append(
            f"**Largest funnel drop-off:** {biggest_drop.drop_off_count:,} leads exited between "
            f"{prev_stage} and {biggest_drop.stage} (step conversion: {conv_str})."
        )

    # 5. Stalled lead share
    if kpis.total_leads > 0:
        stalled_pct = (kpis.stalled_leads / kpis.total_leads) * 100.0
        insights.append(
            f"**Stalled backlog:** {kpis.stalled_leads:,} open leads ({stalled_pct:.1f}% of filtered leads) "
            f"have been open for more than {stalled_threshold_days} days without closing."
        )

    return insights[:5]


def funnel_so_what(df: pd.DataFrame) -> str:
    """Return a data-driven one-line takeaway for the funnel chart."""
    steps = compute_funnel_steps(df)
    if df.empty or len(steps) < 2:
        return "So what: No funnel transitions available for the current filter selection."
    transitions = [s for s in steps[1:] if s.step_conversion_pct is not None]
    if not transitions:
        return "So what: Insufficient progression data to identify a bottleneck."
    tightest = min(transitions, key=lambda s: s.step_conversion_pct or 100.0)
    prev_stage = steps[steps.index(tightest) - 1].stage
    return (
        f"So what: The tightest stage gate is {prev_stage} -> {tightest.stage} "
        f"({tightest.step_conversion_pct:.1f}% conversion, {tightest.drop_off_count:,} leads lost/stalled)."
    )


def source_so_what(df: pd.DataFrame) -> str:
    """Return a data-driven one-line takeaway for the lead-source comparison."""
    sources = compute_lead_source_metrics(df)
    if sources.empty:
        return "So what: No lead-source data available."
    top_rev = sources.sort_values("bookings_revenue", ascending=False).iloc[0]
    top_vol = sources.sort_values("leads", ascending=False).iloc[0]
    if top_rev["lead_source"] == top_vol["lead_source"]:
        return (
            f"So what: {top_rev['lead_source']} leads on both volume ({top_rev['share_of_leads_pct']:.1f}%) "
            f"and revenue ({top_rev['share_of_revenue_pct']:.1f}%)."
        )
    return (
        f"So what: {top_vol['lead_source']} drives the most volume ({top_vol['share_of_leads_pct']:.1f}% of leads), "
        f"while {top_rev['lead_source']} drives {top_rev['share_of_revenue_pct']:.1f}% of revenue."
    )


def size_so_what(df: pd.DataFrame) -> str:
    """Return a data-driven one-line takeaway for company-size performance."""
    sizes = compute_company_size_metrics(df)
    valid = sizes[sizes["leads"] > 0].dropna(subset=["conversion_pct", "revenue_per_lead"])
    if valid.empty:
        return "So what: No company-size segment has closed customers in this slice."
    best_conv = valid.sort_values("conversion_pct", ascending=False).iloc[0]
    best_rpl = valid.sort_values("revenue_per_lead", ascending=False).iloc[0]
    return (
        f"So what: {best_conv['company_size']} converts highest ({best_conv['conversion_pct']:.2f}%), "
        f"while {best_rpl['company_size']} yields the highest revenue per lead (${best_rpl['revenue_per_lead']:,.0f})."
    )
