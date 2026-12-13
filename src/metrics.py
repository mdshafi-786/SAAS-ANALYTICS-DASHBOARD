"""Single source of truth for all SaaS sales-funnel metric definitions.

All functions in this module are pure Python/pandas functions with zero UI/Streamlit
dependencies. Every function handles empty or single-row DataFrames safely.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

CUSTOMER_STAGES: frozenset[str] = frozenset({"Closed Won", "Churned"})
OPEN_STAGES: frozenset[str] = frozenset({"Lead", "MQL", "Demo Booked", "Demo Completed"})
COMPANY_SIZE_ORDER: tuple[str, ...] = (
    "Startup (1-10)",
    "SMB (11-50)",
    "Mid-Market (51-200)",
    "Enterprise (200+)",
)
DEFAULT_STALLED_DAYS: int = 60
LOW_SAMPLE_THRESHOLD: int = 30


@dataclass(frozen=True)
class FunnelKPIs:
    """Core KPIs computed from a funnel DataFrame."""

    total_leads: int
    customers_acquired: int
    active_customers: int
    churned_customers: int
    closed_lost: int
    win_rate: float | None
    lead_to_customer_conversion: float | None
    customer_churn_rate: float | None
    bookings_revenue: float
    active_revenue: float
    churned_revenue: float
    avg_deal_size: float | None
    median_sales_cycle_days: float | None
    stalled_leads: int
    active_open_leads: int


@dataclass(frozen=True)
class FunnelStep:
    """Single stage or transition in the sequential funnel."""

    stage: str
    count: int
    pct_of_total: float
    step_conversion_pct: float | None
    drop_off_count: int


def _safe_div(numerator: float, denominator: float) -> float | None:
    """Return numerator / denominator, or None if denominator is zero."""
    if denominator == 0:
        return None
    return float(numerator) / float(denominator)


def get_stalled_mask(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> pd.Series:
    """Return boolean mask of open-stage leads older than `stalled_threshold_days`."""
    if df.empty or as_of_date is None:
        return pd.Series(False, index=df.index, dtype=bool)
    is_open = df["current_stage"].isin(OPEN_STAGES)
    age_days = (as_of_date - df["created_date"]).dt.days
    return is_open & (age_days > stalled_threshold_days)


def compute_kpis(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None = None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> FunnelKPIs:
    """Compute all core SaaS funnel KPIs using canonical definitions."""
    if df.empty:
        return FunnelKPIs(
            total_leads=0,
            customers_acquired=0,
            active_customers=0,
            churned_customers=0,
            closed_lost=0,
            win_rate=None,
            lead_to_customer_conversion=None,
            customer_churn_rate=None,
            bookings_revenue=0.0,
            active_revenue=0.0,
            churned_revenue=0.0,
            avg_deal_size=None,
            median_sales_cycle_days=None,
            stalled_leads=0,
            active_open_leads=0,
        )

    total_leads = int(len(df))
    is_active = df["current_stage"] == "Closed Won"
    is_churned = df["current_stage"] == "Churned"
    is_customer = df["current_stage"].isin(CUSTOMER_STAGES)
    is_lost = df["current_stage"] == "Closed Lost"

    active_customers = int(is_active.sum())
    churned_customers = int(is_churned.sum())
    customers_acquired = int(is_customer.sum())
    closed_lost = int(is_lost.sum())

    decided = customers_acquired + closed_lost
    win_rate = _safe_div(customers_acquired, decided)
    lead_to_customer_conversion = _safe_div(customers_acquired, total_leads)
    customer_churn_rate = _safe_div(churned_customers, customers_acquired)

    bookings_revenue = float(df.loc[is_customer, "deal_value"].sum())
    active_revenue = float(df.loc[is_active, "deal_value"].sum())
    churned_revenue = float(df.loc[is_churned, "deal_value"].sum())

    avg_deal_size = _safe_div(bookings_revenue, customers_acquired)

    customer_closed = df.loc[is_customer & df["closed_date"].notna()]
    if customer_closed.empty:
        median_sales_cycle_days = None
    else:
        cycle_days = (customer_closed["closed_date"] - customer_closed["created_date"]).dt.days
        median_sales_cycle_days = float(cycle_days.median())

    ref_date = as_of_date if as_of_date is not None else df["created_date"].max()
    stalled_mask = get_stalled_mask(df, ref_date, stalled_threshold_days)
    stalled_leads = int(stalled_mask.sum())
    open_leads = int(df["current_stage"].isin(OPEN_STAGES).sum())
    active_open_leads = open_leads - stalled_leads

    return FunnelKPIs(
        total_leads=total_leads,
        customers_acquired=customers_acquired,
        active_customers=active_customers,
        churned_customers=churned_customers,
        closed_lost=closed_lost,
        win_rate=win_rate,
        lead_to_customer_conversion=lead_to_customer_conversion,
        customer_churn_rate=customer_churn_rate,
        bookings_revenue=bookings_revenue,
        active_revenue=active_revenue,
        churned_revenue=churned_revenue,
        avg_deal_size=avg_deal_size,
        median_sales_cycle_days=median_sales_cycle_days,
        stalled_leads=stalled_leads,
        active_open_leads=active_open_leads,
    )


def compute_funnel_steps(df: pd.DataFrame) -> list[FunnelStep]:
    """Compute sequential funnel counts, % of total, and step-to-step conversions."""
    total = int(len(df))
    if total == 0:
        return [
            FunnelStep(
                stage=name, count=0, pct_of_total=0.0, step_conversion_pct=None, drop_off_count=0
            )
            for name in (
                "Lead",
                "MQL",
                "Demo Booked",
                "Demo Completed",
                "Trial",
                "Customer Acquired",
            )
        ]

    counts = [
        ("Lead", total),
        ("MQL", int(df["mql_date"].notna().sum())),
        ("Demo Booked", int(df["demo_booked_date"].notna().sum())),
        ("Demo Completed", int(df["demo_completed_date"].notna().sum())),
        ("Trial", int(df["trial_start_date"].notna().sum())),
        ("Customer Acquired", int(df["current_stage"].isin(CUSTOMER_STAGES).sum())),
    ]

    steps: list[FunnelStep] = []
    for idx, (stage, count) in enumerate(counts):
        pct_of_total = (count / total) * 100.0
        if idx == 0:
            step_conv = 100.0
            drop_off = 0
        else:
            prev_count = counts[idx - 1][1]
            step_conv = (count / prev_count) * 100.0 if prev_count > 0 else None
            drop_off = max(prev_count - count, 0)
        steps.append(
            FunnelStep(
                stage=stage,
                count=count,
                pct_of_total=pct_of_total,
                step_conversion_pct=step_conv,
                drop_off_count=drop_off,
            )
        )
    return steps


def compute_sankey_flows(
    df: pd.DataFrame,
    as_of_date: pd.Timestamp | None = None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> tuple[list[str], list[tuple[int, int, int]]]:
    """Build node labels and (source_idx, target_idx, value) links for funnel Sankey."""
    nodes = [
        "Lead",  # 0
        "MQL",  # 1
        "Demo Booked",  # 2
        "Demo Completed",  # 3
        "Trial",  # 4
        "Customer Won",  # 5
        "Closed Lost",  # 6
        "Stalled",  # 7
        "Active Open",  # 8
    ]
    if df.empty:
        return nodes, []

    ref_date = as_of_date if as_of_date is not None else df["created_date"].max()
    stalled_mask = get_stalled_mask(df, ref_date, stalled_threshold_days)

    has_mql = df["mql_date"].notna()
    has_booked = df["demo_booked_date"].notna()
    has_completed = df["demo_completed_date"].notna()
    has_trial = df["trial_start_date"].notna()
    is_customer = df["current_stage"].isin(CUSTOMER_STAGES)
    is_lost = df["current_stage"] == "Closed Lost"

    links: list[tuple[int, int, int]] = []

    def add_link(src: int, dst: int, count: int) -> None:
        if count > 0:
            links.append((src, dst, int(count)))

    # Forward progression
    add_link(0, 1, int(has_mql.sum()))
    add_link(1, 2, int((has_mql & has_booked).sum()))
    add_link(2, 3, int((has_booked & has_completed).sum()))
    add_link(3, 4, int((has_completed & has_trial).sum()))
    add_link(4, 5, int((has_trial & is_customer).sum()))
    add_link(4, 6, int((has_trial & is_lost).sum()))

    # Open-stage exits (Stalled vs Active Open) by current stage
    stage_to_node = {"Lead": 0, "MQL": 1, "Demo Booked": 2, "Demo Completed": 3}
    for stage_name, node_idx in stage_to_node.items():
        in_stage = df["current_stage"] == stage_name
        add_link(node_idx, 7, int((in_stage & stalled_mask).sum()))
        add_link(node_idx, 8, int((in_stage & ~stalled_mask).sum()))

    return nodes, links


def _aggregate_dimension(
    df: pd.DataFrame,
    group_col: str,
    order: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Aggregate standard funnel metrics across any categorical dimension."""
    columns = [
        group_col,
        "leads",
        "share_of_leads_pct",
        "customers",
        "active_customers",
        "churned_customers",
        "closed_lost",
        "conversion_pct",
        "win_rate_pct",
        "bookings_revenue",
        "share_of_revenue_pct",
        "revenue_per_lead",
        "avg_deal_size",
        "median_cycle_days",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    work = df.copy()
    work["_is_customer"] = work["current_stage"].isin(CUSTOMER_STAGES)
    work["_is_active"] = work["current_stage"] == "Closed Won"
    work["_is_churned"] = work["current_stage"] == "Churned"
    work["_is_lost"] = work["current_stage"] == "Closed Lost"
    work["_cust_rev"] = work["deal_value"].where(work["_is_customer"], 0.0)
    work["_cycle_days"] = (work["closed_date"] - work["created_date"]).dt.days.where(
        work["_is_customer"] & work["closed_date"].notna()
    )

    agg = (
        work.groupby(group_col, observed=False)
        .agg(
            leads=("lead_id", "count"),
            customers=("_is_customer", "sum"),
            active_customers=("_is_active", "sum"),
            churned_customers=("_is_churned", "sum"),
            closed_lost=("_is_lost", "sum"),
            bookings_revenue=("_cust_rev", "sum"),
            median_cycle_days=("_cycle_days", "median"),
        )
        .reset_index()
    )

    if order is not None:
        agg[group_col] = pd.Categorical(agg[group_col], categories=list(order), ordered=True)
        agg = agg.sort_values(group_col).reset_index(drop=True)
        agg[group_col] = agg[group_col].astype(str)

    total_leads = float(agg["leads"].sum())
    total_rev = float(agg["bookings_revenue"].sum())

    agg["share_of_leads_pct"] = (agg["leads"] / total_leads * 100.0) if total_leads > 0 else 0.0
    agg["share_of_revenue_pct"] = (
        (agg["bookings_revenue"] / total_rev * 100.0) if total_rev > 0 else 0.0
    )
    agg["conversion_pct"] = (
        agg["customers"] / agg["leads"].replace(0, float("nan")) * 100.0
    ).astype(float)
    decided = agg["customers"] + agg["closed_lost"]
    agg["win_rate_pct"] = (agg["customers"] / decided.replace(0, float("nan")) * 100.0).astype(
        float
    )
    agg["revenue_per_lead"] = (
        agg["bookings_revenue"] / agg["leads"].replace(0, float("nan"))
    ).astype(float)
    agg["avg_deal_size"] = (
        agg["bookings_revenue"] / agg["customers"].replace(0, float("nan"))
    ).astype(float)

    return agg[columns]


def compute_lead_source_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute lead-source performance sorted by bookings revenue descending."""
    agg = _aggregate_dimension(df, "lead_source")
    if agg.empty:
        return agg
    return agg.sort_values("bookings_revenue", ascending=False).reset_index(drop=True)


def compute_company_size_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute company-size performance ordered from Startup to Enterprise."""
    return _aggregate_dimension(df, "company_size", order=COMPANY_SIZE_ORDER)


def compute_industry_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute industry performance sorted by bookings revenue descending."""
    agg = _aggregate_dimension(df, "industry")
    if agg.empty:
        return agg
    return agg.sort_values("bookings_revenue", ascending=False).reset_index(drop=True)


def compute_source_size_heatmap(
    df: pd.DataFrame,
    low_sample_threshold: int = LOW_SAMPLE_THRESHOLD,
) -> pd.DataFrame:
    """Compute Lead Source × Company Size conversion matrix with sample-size flags."""
    columns = [
        "lead_source",
        "company_size",
        "leads",
        "customers",
        "conversion_pct",
        "bookings_revenue",
        "low_sample",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    work = df.copy()
    work["_is_customer"] = work["current_stage"].isin(CUSTOMER_STAGES)
    work["_cust_rev"] = work["deal_value"].where(work["_is_customer"], 0.0)

    grouped = (
        work.groupby(["lead_source", "company_size"], observed=False)
        .agg(
            leads=("lead_id", "count"),
            customers=("_is_customer", "sum"),
            bookings_revenue=("_cust_rev", "sum"),
        )
        .reset_index()
    )
    grouped["conversion_pct"] = (
        grouped["customers"] / grouped["leads"].replace(0, float("nan")) * 100.0
    ).fillna(0.0)
    grouped["low_sample"] = grouped["leads"] < low_sample_threshold
    grouped["company_size"] = pd.Categorical(
        grouped["company_size"], categories=list(COMPANY_SIZE_ORDER), ordered=True
    )
    return grouped.sort_values(["lead_source", "company_size"]).reset_index(drop=True)[columns]


def compute_rep_leaderboard(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Sales Rep leaderboard sorted by bookings revenue descending."""
    agg = _aggregate_dimension(df, "sales_rep")
    if agg.empty:
        return agg
    return agg.sort_values("bookings_revenue", ascending=False).reset_index(drop=True)


def compute_rep_source_mix(df: pd.DataFrame) -> pd.DataFrame:
    """Compute each sales rep's lead-source percentage mix."""
    if df.empty:
        return pd.DataFrame(columns=["sales_rep", "lead_source", "leads", "share_pct"])
    counts = (
        df.groupby(["sales_rep", "lead_source"], observed=False).size().reset_index(name="leads")
    )
    totals = counts.groupby("sales_rep")["leads"].transform("sum")
    counts["share_pct"] = (counts["leads"] / totals * 100.0).round(1)
    return counts


def compute_velocity_split(
    df: pd.DataFrame,
    threshold_days: int | None = None,
) -> tuple[pd.DataFrame, int | None]:
    """Compare fast vs slow MQL-to-demo-booking cohorts at a configurable threshold."""
    cols = [
        "speed_group",
        "leads",
        "customers",
        "conversion_pct",
        "win_rate_pct",
        "bookings_revenue",
    ]
    booked = df[df["days_mql_to_demo_booked"].notna()].copy()
    if booked.empty:
        return pd.DataFrame(columns=cols), None

    cutoff = (
        int(booked["days_mql_to_demo_booked"].median())
        if threshold_days is None
        else int(threshold_days)
    )
    booked["speed_group"] = booked["days_mql_to_demo_booked"].apply(
        lambda d: f"Fast (<= {cutoff}d)" if d <= cutoff else f"Slow (> {cutoff}d)"
    )
    agg = _aggregate_dimension(booked, "speed_group")
    return agg[
        ["speed_group", "leads", "customers", "conversion_pct", "win_rate_pct", "bookings_revenue"]
    ], cutoff


def compute_velocity_buckets(df: pd.DataFrame) -> pd.DataFrame:
    """Compute conversion by days-to-book bucket: 1-2, 3-4, 5-7, 8-14."""
    bucket_order = ("1-2 days", "3-4 days", "5-7 days", "8-14 days", "15+ days")
    cols = ["bucket", "leads", "customers", "conversion_pct", "win_rate_pct"]
    booked = df[df["days_mql_to_demo_booked"].notna()].copy()
    if booked.empty:
        return pd.DataFrame(columns=cols)

    def _bucket(days: float) -> str:
        if days <= 2:
            return "1-2 days"
        if days <= 4:
            return "3-4 days"
        if days <= 7:
            return "5-7 days"
        if days <= 14:
            return "8-14 days"
        return "15+ days"

    booked["bucket"] = booked["days_mql_to_demo_booked"].apply(_bucket)
    agg = _aggregate_dimension(booked, "bucket", order=bucket_order)
    agg = agg[agg["leads"] > 0].reset_index(drop=True)
    return agg[cols]


def compute_lost_and_stalled_breakdown(
    df: pd.DataFrame,
    group_col: str,
    as_of_date: pd.Timestamp | None = None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> pd.DataFrame:
    """Break down Closed Lost and Stalled leads by a grouping column."""
    cols = [group_col, "total_leads", "closed_lost", "lost_pct", "stalled_leads", "stalled_pct"]
    if df.empty:
        return pd.DataFrame(columns=cols)

    ref_date = as_of_date if as_of_date is not None else df["created_date"].max()
    work = df.copy()
    work["_is_lost"] = work["current_stage"] == "Closed Lost"
    work["_is_stalled"] = get_stalled_mask(work, ref_date, stalled_threshold_days)

    agg = (
        work.groupby(group_col, observed=False)
        .agg(
            total_leads=("lead_id", "count"),
            closed_lost=("_is_lost", "sum"),
            stalled_leads=("_is_stalled", "sum"),
        )
        .reset_index()
    )
    agg["lost_pct"] = (agg["closed_lost"] / agg["total_leads"] * 100.0).round(2)
    agg["stalled_pct"] = (agg["stalled_leads"] / agg["total_leads"] * 100.0).round(2)
    return agg[cols].sort_values("closed_lost", ascending=False).reset_index(drop=True)


def compute_monthly_cohorts(df: pd.DataFrame) -> pd.DataFrame:
    """Compute monthly cohort leads, customers, conversion, and revenue."""
    cols = [
        "created_month",
        "leads",
        "customers",
        "closed_lost",
        "conversion_pct",
        "win_rate_pct",
        "bookings_revenue",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    agg = (
        _aggregate_dimension(df, "created_month")
        .sort_values("created_month")
        .reset_index(drop=True)
    )
    return agg[cols]


def compute_churn_breakdown(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Compute churned customer counts, churn rate, and avg churned deal value."""
    cols = [
        group_col,
        "customers_acquired",
        "churned_customers",
        "churn_rate_pct",
        "churned_revenue",
        "avg_churned_deal",
    ]
    customers = df[df["current_stage"].isin(CUSTOMER_STAGES)].copy()
    if customers.empty:
        return pd.DataFrame(columns=cols)

    customers["_is_churned"] = customers["current_stage"] == "Churned"
    customers["_churned_rev"] = customers["deal_value"].where(customers["_is_churned"], 0.0)

    agg = (
        customers.groupby(group_col, observed=False)
        .agg(
            customers_acquired=("lead_id", "count"),
            churned_customers=("_is_churned", "sum"),
            churned_revenue=("_churned_rev", "sum"),
        )
        .reset_index()
    )
    agg["churn_rate_pct"] = (
        agg["churned_customers"] / agg["customers_acquired"].replace(0, float("nan")) * 100.0
    ).fillna(0.0)
    agg["avg_churned_deal"] = (
        agg["churned_revenue"] / agg["churned_customers"].replace(0, float("nan"))
    ).astype(float)
    return agg[cols].sort_values("churned_customers", ascending=False).reset_index(drop=True)


def compute_previous_period_kpis(
    full_df: pd.DataFrame,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
    as_of_date: pd.Timestamp | None = None,
    stalled_threshold_days: int = DEFAULT_STALLED_DAYS,
) -> FunnelKPIs | None:
    """Compute KPIs for the immediately preceding period of equal length.

    Returns None if no rows fall in the preceding period.
    """
    if full_df.empty:
        return None
    period_days = (end_date - start_date).days + 1
    prev_end = start_date - pd.Timedelta(days=1)
    prev_start = prev_end - pd.Timedelta(days=period_days - 1)
    prev_df = full_df[
        (full_df["created_date"] >= prev_start) & (full_df["created_date"] <= prev_end)
    ]
    if prev_df.empty:
        return None
    return compute_kpis(
        prev_df, as_of_date=as_of_date, stalled_threshold_days=stalled_threshold_days
    )
