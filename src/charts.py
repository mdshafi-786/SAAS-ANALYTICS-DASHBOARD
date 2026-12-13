"""Shared Plotly theme and figure builders for the SaaS Funnel Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.metrics import FunnelStep

# Accessible, colorblind-friendly palette
BLUE_PRIMARY = "#2563EB"
BLUE_DARK = "#1E3A8A"
BLUE_LIGHT = "#93C5FD"
SLATE_TEXT = "#0F172A"
SLATE_MUTED = "#475569"
GRID_COLOR = "#E2E8F0"
GREEN_GOOD = "#16A34A"
RED_BAD = "#DC2626"
AMBER_WARN = "#D97706"
SLATE_NEUTRAL = "#64748B"

FUNNEL_BLUES: list[str] = [
    "#1E3A8A",
    "#1D4ED8",
    "#2563EB",
    "#3B82F6",
    "#60A5FA",
    "#93C5FD",
]


def apply_chart_theme(
    fig: go.Figure,
    *,
    title: str | None = None,
    height: int = 360,
    xaxis_title: str | None = None,
    yaxis_title: str | None = None,
    show_legend: bool = True,
) -> go.Figure:
    """Apply consistent typography, gridlines, margins, and hover styling."""
    fig.update_layout(
        template="plotly_white",
        title=dict(text=title, font=dict(size=15, color=SLATE_TEXT, family="Inter, sans-serif"))
        if title
        else None,
        font=dict(
            family="Inter, -apple-system, BlinkMacSystemFont, sans-serif", size=12, color=SLATE_TEXT
        ),
        height=height,
        margin=dict(l=16, r=16, t=44 if title else 20, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=show_legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(
            bgcolor="#FFFFFF", bordercolor="#CBD5E1", font=dict(color=SLATE_TEXT, size=12)
        ),
    )
    fig.update_xaxes(
        title_text=xaxis_title,
        showgrid=False,
        linecolor="#CBD5E1",
        tickfont=dict(color=SLATE_MUTED),
    )
    fig.update_yaxes(
        title_text=yaxis_title,
        gridcolor=GRID_COLOR,
        zerolinecolor=GRID_COLOR,
        tickfont=dict(color=SLATE_MUTED),
    )
    return fig


def build_kpi_sparkline(values: list[float], color: str = BLUE_PRIMARY) -> go.Figure:
    """Build a compact sparkline for KPI cards."""
    fig = go.Figure(
        go.Scatter(
            y=values,
            mode="lines",
            line=dict(color=color, width=2),
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.08)"
            if color == BLUE_PRIMARY
            else "rgba(100, 116, 139, 0.08)",
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        height=44,
        margin=dict(l=0, r=0, t=4, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=False,
    )
    return fig


def build_funnel_bar_chart(steps: list[FunnelStep]) -> go.Figure:
    """Horizontal funnel bars with count, % of total, and step conversion."""
    stages = [s.stage for s in steps][::-1]
    counts = [s.count for s in steps][::-1]
    pcts = [s.pct_of_total for s in steps][::-1]
    step_convs = [s.step_conversion_pct for s in steps][::-1]
    drops = [s.drop_off_count for s in steps][::-1]
    colors = FUNNEL_BLUES[: len(steps)][::-1]

    labels = []
    hover_texts = []
    for stg, cnt, pct, conv, drp in zip(stages, counts, pcts, step_convs, drops, strict=True):
        conv_txt = f"{conv:.1f}% step" if conv is not None else "n/a"
        labels.append(f"{cnt:,} ({pct:.1f}% total | {conv_txt})")
        hover_texts.append(
            f"<b>{stg}</b><br>Count: {cnt:,}<br>% of Total Leads: {pct:.1f}%<br>"
            f"Step Conversion: {conv_txt}<br>Drop-off from prior stage: {drp:,}"
        )

    fig = go.Figure(
        go.Bar(
            x=counts,
            y=stages,
            orientation="h",
            marker=dict(color=colors, line=dict(width=0)),
            text=labels,
            textposition="outside",
            cliponaxis=False,
            hovertext=hover_texts,
            hoverinfo="text",
        )
    )
    max_x = max(counts) if counts else 1
    apply_chart_theme(
        fig,
        title="Sequential Sales Funnel (Count, % of Total, Step Conversion)",
        height=380,
        xaxis_title="Lead Count",
        yaxis_title="Funnel Stage",
        show_legend=False,
    )
    fig.update_xaxes(range=[0, max_x * 1.38], showgrid=True, gridcolor=GRID_COLOR, tickformat=",")
    fig.update_yaxes(showgrid=False)
    return fig


def build_sankey_chart(nodes: list[str], links: list[tuple[int, int, int]]) -> go.Figure:
    """Sankey diagram showing progression, Won, Closed Lost, Stalled, and Active Open."""
    node_colors = [
        "#1E3A8A",  # Lead
        "#1D4ED8",  # MQL
        "#2563EB",  # Demo Booked
        "#3B82F6",  # Demo Completed
        "#60A5FA",  # Trial
        GREEN_GOOD,  # Customer Won
        RED_BAD,  # Closed Lost
        AMBER_WARN,  # Stalled
        SLATE_NEUTRAL,  # Active Open
    ]
    sources = [s for s, _, _ in links]
    targets = [t for _, t, _ in links]
    values = [v for _, _, v in links]
    link_colors = []
    for _, t, _ in links:
        if t == 5:
            link_colors.append("rgba(22, 163, 74, 0.35)")
        elif t == 6:
            link_colors.append("rgba(220, 38, 38, 0.30)")
        elif t == 7:
            link_colors.append("rgba(217, 119, 6, 0.25)")
        else:
            link_colors.append("rgba(37, 99, 235, 0.20)")

    fig = go.Figure(
        go.Sankey(
            node=dict(
                pad=18,
                thickness=18,
                line=dict(color="#FFFFFF", width=1),
                label=nodes,
                color=node_colors,
            ),
            link=dict(source=sources, target=targets, value=values, color=link_colors),
        )
    )
    apply_chart_theme(
        fig,
        title="Funnel Flow & Outcomes (Won, Closed Lost, Stalled, Active Open)",
        height=420,
        show_legend=False,
    )
    return fig


def build_source_share_comparison_chart(source_df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart comparing Share of Leads (%) vs Share of Bookings Revenue (%)."""
    melted = source_df.melt(
        id_vars=["lead_source"],
        value_vars=["share_of_leads_pct", "share_of_revenue_pct"],
        var_name="Metric",
        value_name="Share (%)",
    )
    melted["Metric"] = melted["Metric"].map(
        {"share_of_leads_pct": "Share of Leads (%)", "share_of_revenue_pct": "Share of Revenue (%)"}
    )
    fig = px.bar(
        melted,
        x="lead_source",
        y="Share (%)",
        color="Metric",
        barmode="group",
        text=melted["Share (%)"].round(1).astype(str) + "%",
        color_discrete_map={"Share of Leads (%)": "#94A3B8", "Share of Revenue (%)": BLUE_PRIMARY},
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig,
        title="Lead Source Efficiency: Share of Leads vs. Share of Bookings Revenue",
        height=370,
        xaxis_title="Lead Source",
        yaxis_title="Share (%)",
    )
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return fig


def build_source_size_heatmap(heatmap_df: pd.DataFrame) -> go.Figure:
    """Heatmap of Lead-to-Customer Conversion (%) by Lead Source × Company Size."""
    pivot_conv = heatmap_df.pivot(
        index="lead_source", columns="company_size", values="conversion_pct"
    )
    pivot_leads = heatmap_df.pivot(index="lead_source", columns="company_size", values="leads")
    pivot_cust = heatmap_df.pivot(index="lead_source", columns="company_size", values="customers")
    pivot_low = heatmap_df.pivot(index="lead_source", columns="company_size", values="low_sample")

    text_matrix = []
    hover_matrix = []
    for src in pivot_conv.index:
        row_txt = []
        row_hov = []
        for sz in pivot_conv.columns:
            conv = pivot_conv.loc[src, sz]
            leads = int(pivot_leads.loc[src, sz])
            cust = int(pivot_cust.loc[src, sz])
            is_low = bool(pivot_low.loc[src, sz])
            flag = " *" if is_low else ""
            row_txt.append(f"{conv:.1f}%{flag}\n(n={leads})")
            note = " [Low sample: n<30]" if is_low else ""
            row_hov.append(
                f"<b>{src} × {sz}</b><br>Conversion: {conv:.2f}%<br>"
                f"Customers: {cust:,} / {leads:,} leads{note}"
            )
        text_matrix.append(row_txt)
        hover_matrix.append(row_hov)

    fig = go.Figure(
        go.Heatmap(
            z=pivot_conv.values,
            x=[str(c) for c in pivot_conv.columns],
            y=[str(r) for r in pivot_conv.index],
            colorscale="Blues",
            text=text_matrix,
            texttemplate="%{text}",
            hovertext=hover_matrix,
            hoverinfo="text",
            colorbar=dict(title="Conv %"),
        )
    )
    apply_chart_theme(
        fig,
        title="Lead-to-Customer Conversion (%) by Source × Company Size (* indicates n < 30)",
        height=390,
        xaxis_title="Company Size",
        yaxis_title="Lead Source",
        show_legend=False,
    )
    return fig


def build_company_size_charts(size_df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Return separate charts for Company Size Conversion (%) and Revenue per Lead ($)."""
    fig_conv = px.bar(
        size_df,
        x="company_size",
        y="conversion_pct",
        text=size_df["conversion_pct"].fillna(0).round(2).astype(str) + "%",
        color_discrete_sequence=[BLUE_PRIMARY],
    )
    fig_conv.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig_conv,
        title="Lead-to-Customer Conversion (%) by Company Size",
        height=340,
        xaxis_title="Company Size",
        yaxis_title="Conversion (%)",
        show_legend=False,
    )
    fig_conv.update_yaxes(ticksuffix="%", rangemode="tozero")

    fig_rpl = px.bar(
        size_df,
        x="company_size",
        y="revenue_per_lead",
        text=size_df["revenue_per_lead"].fillna(0).map(lambda v: f"${v:,.0f}"),
        color_discrete_sequence=[BLUE_DARK],
    )
    fig_rpl.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig_rpl,
        title="Bookings Revenue per Lead ($) by Company Size",
        height=340,
        xaxis_title="Company Size",
        yaxis_title="Revenue per Lead ($)",
        show_legend=False,
    )
    fig_rpl.update_yaxes(tickprefix="$", tickformat=",", rangemode="tozero")
    return fig_conv, fig_rpl


def build_industry_chart(industry_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of Bookings Revenue by Industry with conversion labels."""
    ordered = industry_df.sort_values("bookings_revenue", ascending=True)
    fig = px.bar(
        ordered,
        x="bookings_revenue",
        y="industry",
        orientation="h",
        text=ordered.apply(
            lambda r: f"${r['bookings_revenue']:,.0f} ({r['conversion_pct']:.1f}% conv)", axis=1
        ),
        color_discrete_sequence=[BLUE_PRIMARY],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig,
        title="Bookings Revenue & Conversion by Industry",
        height=380,
        xaxis_title="Bookings Revenue ($)",
        yaxis_title="Industry",
        show_legend=False,
    )
    max_rev = float(ordered["bookings_revenue"].max()) if not ordered.empty else 1.0
    fig.update_xaxes(
        tickprefix="$",
        tickformat=",",
        range=[0, max_rev * 1.35],
        showgrid=True,
        gridcolor=GRID_COLOR,
    )
    fig.update_yaxes(showgrid=False)
    return fig


def build_rep_source_mix_chart(mix_df: pd.DataFrame) -> go.Figure:
    """100% stacked horizontal bar chart of each sales rep's lead-source mix."""
    fig = px.bar(
        mix_df,
        x="share_pct",
        y="sales_rep",
        color="lead_source",
        orientation="h",
        text=mix_df["share_pct"].round(0).astype(int).astype(str) + "%",
        color_discrete_sequence=["#1E3A8A", "#2563EB", "#60A5FA", "#94A3B8", "#CBD5E1"],
    )
    fig.update_layout(barmode="stack")
    apply_chart_theme(
        fig,
        title="Lead-Source Mix by Sales Rep (% of Assigned Leads)",
        height=340,
        xaxis_title="Share of Leads (%)",
        yaxis_title="Sales Rep",
    )
    fig.update_xaxes(ticksuffix="%", range=[0, 100])
    fig.update_yaxes(showgrid=False)
    return fig


def build_velocity_buckets_chart(buckets_df: pd.DataFrame) -> go.Figure:
    """Bar chart of Lead-to-Customer Conversion (%) by days-to-book bucket."""
    fig = px.bar(
        buckets_df,
        x="bucket",
        y="conversion_pct",
        text=buckets_df.apply(
            lambda r: f"{r['conversion_pct']:.1f}% (n={int(r['leads'])})", axis=1
        ),
        color_discrete_sequence=[BLUE_PRIMARY],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig,
        title="Lead-to-Customer Conversion (%) by Days from MQL to Demo Booking",
        height=350,
        xaxis_title="Days from MQL to Demo Booked",
        yaxis_title="Conversion (%)",
        show_legend=False,
    )
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return fig


def build_velocity_histogram(booked_df: pd.DataFrame, threshold_days: int) -> go.Figure:
    """Histogram of days MQL -> Demo Booked with configurable threshold marker."""
    work = booked_df.copy()
    work["Outcome"] = work["current_stage"].apply(
        lambda s: "Customer Acquired" if s in {"Closed Won", "Churned"} else s
    )
    fig = px.histogram(
        work,
        x="days_mql_to_demo_booked",
        color="Outcome",
        nbins=14,
        barmode="stack",
        color_discrete_map={
            "Customer Acquired": GREEN_GOOD,
            "Closed Lost": RED_BAD,
            "Demo Booked": "#60A5FA",
            "Demo Completed": "#2563EB",
        },
    )
    fig.add_vline(
        x=threshold_days,
        line_dash="dash",
        line_color=SLATE_TEXT,
        annotation_text=f"Threshold: {threshold_days}d",
        annotation_position="top right",
    )
    apply_chart_theme(
        fig,
        title="Distribution of Days from MQL to Demo Booking",
        height=350,
        xaxis_title="Days (MQL -> Demo Booked)",
        yaxis_title="Booked Leads",
    )
    return fig


def build_lost_stalled_chart(breakdown_df: pd.DataFrame, group_col: str, title: str) -> go.Figure:
    """Grouped bar chart of Closed Lost (%) vs Stalled (%) across a dimension."""
    melted = breakdown_df.melt(
        id_vars=[group_col],
        value_vars=["lost_pct", "stalled_pct"],
        var_name="Outcome",
        value_name="Share (%)",
    )
    melted["Outcome"] = melted["Outcome"].map(
        {"lost_pct": "Closed Lost (%)", "stalled_pct": "Stalled Open (%)"}
    )
    fig = px.bar(
        melted,
        x=group_col,
        y="Share (%)",
        color="Outcome",
        barmode="group",
        text=melted["Share (%)"].round(1).astype(str) + "%",
        color_discrete_map={"Closed Lost (%)": RED_BAD, "Stalled Open (%)": AMBER_WARN},
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig,
        title=title,
        height=340,
        xaxis_title=group_col.replace("_", " ").title(),
        yaxis_title="Share of Leads (%)",
    )
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return fig


def build_monthly_cohort_charts(monthly_df: pd.DataFrame) -> tuple[go.Figure, go.Figure, go.Figure]:
    """Return 3 separate monthly cohort charts (no dual-axis): Leads, Conversion %, Revenue."""
    fig_leads = px.bar(
        monthly_df,
        x="created_month",
        y="leads",
        text="leads",
        color_discrete_sequence=["#60A5FA"],
    )
    fig_leads.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig_leads,
        title="Monthly Cohort Volume (Leads Created)",
        height=300,
        xaxis_title="Created Month",
        yaxis_title="Leads",
        show_legend=False,
    )
    fig_leads.update_yaxes(tickformat=",", rangemode="tozero")

    fig_conv = px.line(
        monthly_df,
        x="created_month",
        y="conversion_pct",
        markers=True,
        color_discrete_sequence=[BLUE_PRIMARY],
    )
    apply_chart_theme(
        fig_conv,
        title="Monthly Cohort Lead-to-Customer Conversion (%)",
        height=300,
        xaxis_title="Created Month",
        yaxis_title="Conversion (%)",
        show_legend=False,
    )
    fig_conv.update_yaxes(ticksuffix="%", rangemode="tozero")

    fig_rev = px.bar(
        monthly_df,
        x="created_month",
        y="bookings_revenue",
        color_discrete_sequence=[BLUE_DARK],
    )
    apply_chart_theme(
        fig_rev,
        title="Monthly Cohort Bookings Revenue ($)",
        height=300,
        xaxis_title="Created Month",
        yaxis_title="Bookings Revenue ($)",
        show_legend=False,
    )
    fig_rev.update_yaxes(tickprefix="$", tickformat=",", rangemode="tozero")
    return fig_leads, fig_conv, fig_rev


def build_churn_chart(churn_df: pd.DataFrame, group_col: str) -> go.Figure:
    """Bar chart of Churned Customers by segment."""
    fig = px.bar(
        churn_df,
        x=group_col,
        y="churned_customers",
        text=churn_df.apply(
            lambda r: f"{int(r['churned_customers'])} ({r['churn_rate_pct']:.1f}%)", axis=1
        ),
        color_discrete_sequence=[RED_BAD],
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    apply_chart_theme(
        fig,
        title=f"Churned Customers by {group_col.replace('_', ' ').title()} (small sample)",
        height=320,
        xaxis_title=group_col.replace("_", " ").title(),
        yaxis_title="Churned Customers",
        show_legend=False,
    )
    fig.update_yaxes(rangemode="tozero")
    return fig
