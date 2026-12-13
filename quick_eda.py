"""Exploratory Data Analysis script for the B2B SaaS Sales Funnel dataset.

Reuses canonical metric definitions from `src.data` and `src.metrics` so terminal
output matches the Streamlit dashboard exactly.
"""

from __future__ import annotations

from src.data import get_as_of_date, load_funnel_data
from src.insights import generate_key_insights
from src.metrics import (
    compute_company_size_metrics,
    compute_funnel_steps,
    compute_kpis,
    compute_lead_source_metrics,
    compute_rep_leaderboard,
    compute_velocity_buckets,
)


def main() -> None:
    df = load_funnel_data()
    as_of_date = get_as_of_date(df)
    kpis = compute_kpis(df, as_of_date=as_of_date)

    print("=" * 64)
    print("B2B SAAS SALES FUNNEL — CANONICAL EDA SUMMARY")
    print("=" * 64)
    print(
        f"Rows: {len(df):,} x {df.shape[1]} columns | As-of date: {as_of_date.date() if as_of_date else 'n/a'}"
    )
    print(f"Total Leads:               {kpis.total_leads:,}")
    print(
        f"Customers Acquired:        {kpis.customers_acquired:,} ({kpis.active_customers} active / {kpis.churned_customers} churned)"
    )
    print(f"Closed Lost:               {kpis.closed_lost:,}")
    print(f"Stalled Open (>60d):       {kpis.stalled_leads:,}")
    print(
        f"Win Rate:                  {kpis.win_rate * 100:.1f}%"
        if kpis.win_rate is not None
        else "Win Rate: n/a"
    )
    print(
        f"Lead -> Customer Conv:     {kpis.lead_to_customer_conversion * 100:.2f}%"
        if kpis.lead_to_customer_conversion is not None
        else "Lead -> Customer Conv: n/a"
    )
    print(
        f"Lifetime Churn (n=23):     {kpis.customer_churn_rate * 100:.1f}%"
        if kpis.customer_churn_rate is not None
        else "Lifetime Churn: n/a"
    )
    print(f"Bookings Revenue:          ${kpis.bookings_revenue:,.2f}")
    print(f"Active Revenue:            ${kpis.active_revenue:,.2f}")
    print(f"Churned Revenue:           ${kpis.churned_revenue:,.2f}")
    if kpis.median_sales_cycle_days is not None:
        print(f"Median Sales Cycle:        {kpis.median_sales_cycle_days:.0f} days")

    print("\n" + "=" * 64)
    print("SEQUENTIAL FUNNEL & STEP-TO-STEP CONVERSION")
    print("=" * 64)
    for step in compute_funnel_steps(df):
        step_str = (
            f"{step.step_conversion_pct:5.1f}%"
            if step.step_conversion_pct is not None
            else "  n/a "
        )
        print(
            f"  {step.stage:<18} {step.count:>5,}  "
            f"({step.pct_of_total:5.2f}% of total | step conv: {step_str} | drop-off: {step.drop_off_count:,})"
        )

    print("\n" + "=" * 64)
    print("LEAD SOURCE PERFORMANCE")
    print("=" * 64)
    print(
        compute_lead_source_metrics(df)[
            [
                "lead_source",
                "leads",
                "share_of_leads_pct",
                "customers",
                "conversion_pct",
                "win_rate_pct",
                "bookings_revenue",
                "share_of_revenue_pct",
            ]
        ].to_string(index=False)
    )

    print("\n" + "=" * 64)
    print("COMPANY SIZE PERFORMANCE")
    print("=" * 64)
    print(
        compute_company_size_metrics(df)[
            [
                "company_size",
                "leads",
                "customers",
                "conversion_pct",
                "win_rate_pct",
                "revenue_per_lead",
                "avg_deal_size",
            ]
        ].to_string(index=False)
    )

    print("\n" + "=" * 64)
    print("SPEED TO DEMO BUCKETS (BOOKED LEADS ONLY, CORRELATION NOT CAUSATION)")
    print("=" * 64)
    print(compute_velocity_buckets(df).to_string(index=False))

    print("\n" + "=" * 64)
    print("SALES REP LEADERBOARD")
    print("=" * 64)
    print(
        compute_rep_leaderboard(df)[
            [
                "sales_rep",
                "leads",
                "customers",
                "conversion_pct",
                "win_rate_pct",
                "bookings_revenue",
                "median_cycle_days",
            ]
        ].to_string(index=False)
    )

    print("\n" + "=" * 64)
    print("KEY INSIGHTS")
    print("=" * 64)
    for bullet in generate_key_insights(df, as_of_date=as_of_date):
        print(f"  - {bullet}")


if __name__ == "__main__":
    main()
