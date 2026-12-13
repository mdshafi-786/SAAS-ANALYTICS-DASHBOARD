# Sales Funnel Analytics Dashboard

*Interactive B2B SaaS sales-funnel, segment efficiency, velocity, and cohort analytics built with Streamlit and Plotly.*

[![CI](https://github.com/mdshafi-786/SAAS-ANALYTICS-DASHBOARD/actions/workflows/ci.yml/badge.svg)](https://github.com/mdshafi-786/SAAS-ANALYTICS-DASHBOARD/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## Live Demo

> **Live Demo:** _Pending Streamlit Community Cloud deployment — update this link after deploying `app.py`._

---

## Project Overview

This portfolio project analyzes a 4,200-lead synthetic B2B SaaS sales funnel (`2025-04-01` to `2026-03-31`, as-of `2026-05-01`) with a single-source-of-truth metrics layer (`src/metrics.py`), load-time data validation (`src/data.py`), dynamic plain-English insights (`src/insights.py`), and a 7-tab executive-to-drilldown Streamlit interface (`app.py`).

### Key Verified Findings

- **Channel Efficiency:** **Referral** generates **51.4%** of bookings revenue (\$2,010,742) from only **9.4%** of leads (395 leads, 16.71% lead-to-customer conversion). **Paid Ads** brings **35.7%** of leads (1,498) but only **6.4%** of revenue (\$251,664, 0.60% conversion).
- **Company Size:** **Mid-Market (51-200)** achieves the highest lead-to-customer conversion (**4.60%**) and win rate (**42.3%**), while **Enterprise (200+)** yields the highest revenue per lead (**\$3,457**) and average deal size (**\$85,688**).
- **Speed to Demo (Booked Leads Only):** Among the 1,429 leads that booked a demo, shorter MQL-to-booking windows (**1–2 days**: 12.5%, **3–4 days**: 14.0%) correlate with higher conversion than slower windows (**5–7 days**: 4.9%, **8–14 days**: 2.7%).
- **Funnel Bottlenecks:** The largest volume drop-off occurs between **Lead and MQL** (1,629 leads exit; 61.2% step conversion). Overall **Lead → Customer Conversion** is **3.17%** (133/4,200) and **Win Rate** is **30.0%** (133/444 decided trials).

---

## Architecture

```text
SAAS-ANALYTICS-DASHBOARD/
├── .github/workflows/ci.yml   # Ruff lint + format check + Pytest on push/PR
├── .streamlit/config.toml     # Light theme, blue accent, typography
├── Dataset/
│   └── saas_funnel_data.csv   # 4,200-row synthetic B2B SaaS funnel dataset
├── src/
│   ├── __init__.py
│   ├── data.py                # Pathlib loading, date parsing, schema & monotonicity validation
│   ├── metrics.py             # Pure canonical metric & aggregation functions (no Streamlit)
│   ├── insights.py            # Dynamic key insights & chart "So what" captions
│   ├── charts.py              # Shared Plotly theme & figure builders (no dual-axis charts)
│   └── ui.py                  # Sidebar filters, KPI cards with PoP deltas, 7-tab layout
├── tests/
│   ├── test_data.py
│   ├── test_metrics.py
│   └── test_insights.py
├── app.py                     # Thin Streamlit entrypoint
├── quick_eda.py               # Terminal EDA script reusing src/metrics.py
├── Dockerfile                 # python:3.12-slim, non-root user, healthcheck
├── pyproject.toml             # Ruff & Pytest configuration
├── requirements.txt           # Pinned runtime dependencies
└── requirements-dev.txt       # Pinned dev/test dependencies (pytest, ruff)
```

---

## Metric Definitions

All metrics are implemented once in `src/metrics.py` and shared across the dashboard, EDA script, and test suite:

| Metric | Definition | Full-Dataset Value |
|---|---|---|
| **Total Leads** | Row count of filtered leads | `4,200` |
| **Customers Acquired** | `current_stage` in `{Closed Won, Churned}` | `133` |
| **Active Customers** | `current_stage == Closed Won` | `110` |
| **Churned Customers** | `current_stage == Churned` | `23` |
| **Closed Lost** | `current_stage == Closed Lost` | `311` |
| **Win Rate** | `Customers Acquired / (Customers Acquired + Closed Lost)` | `30.0%` (`133 / 444`) |
| **Lead → Customer Conversion** | `Customers Acquired / Total Leads` | `3.17%` (`133 / 4,200`) |
| **Customer Churn Rate** | `Churned Customers / Customers Acquired` (lifetime, small sample) | `17.3%` (`23 / 133`) |
| **Bookings Revenue** | `sum(deal_value)` for Customers Acquired | `\$3,914,872` |
| **Active Revenue** | `sum(deal_value)` for Active Customers | `\$3,461,435` |
| **Churned Revenue** | `sum(deal_value)` for Churned Customers | `\$453,438` |
| **Median Sales Cycle** | Median `(closed_date - created_date)` in days for Customers Acquired | `30 days` |
| **Stalled Leads** | Open-stage leads (`Lead`, `MQL`, `Demo Booked`, `Demo Completed`) aged `> threshold` (default `60` days) at `as_of_date` | `3,429` |

---

## Dataset Schema

`Dataset/saas_funnel_data.csv` contains 4,200 synthetic rows and 15 columns:

| Column | Type | Description |
|---|---|---|
| `lead_id` | string | Unique lead identifier (`L-0001` … `L-4200`) |
| `created_date` | date | Lead creation date (`2025-04-01` to `2026-03-31`) |
| `lead_source` | string | `Paid Ads`, `Organic Search`, `LinkedIn`, `Cold Outreach`, `Referral` |
| `company_size` | string | `Startup (1-10)`, `SMB (11-50)`, `Mid-Market (51-200)`, `Enterprise (200+)` |
| `industry` | string | 8 industries (`E-commerce`, `EdTech`, `FinTech`, `HR Tech`, `HealthTech`, `Logistics`, `Marketing`, `SaaS`) |
| `sales_rep` | string | Assigned sales rep (5 reps) |
| `current_stage` | string | `Lead`, `MQL`, `Demo Booked`, `Demo Completed`, `Closed Lost`, `Closed Won`, `Churned` |
| `mql_date` | date | Date lead reached MQL (nullable) |
| `demo_booked_date` | date | Date demo was booked (nullable) |
| `days_mql_to_demo_booked` | float | Days from `mql_date` to `demo_booked_date` (nullable) |
| `demo_completed_date` | date | Date demo was completed (nullable) |
| `trial_start_date` | date | Date trial began (nullable) |
| `closed_date` | date | Date deal closed as Won/Lost/Churned (nullable) |
| `deal_value` | float | Deal value (`> 0` for Customers Acquired, `0.0` otherwise) |
| `churned` | bool | Whether an acquired customer later churned |

---

## Setup, Run & Test

```bash
# 1. Clone and enter the repository
git clone https://github.com/mdshafi-786/SAAS-ANALYTICS-DASHBOARD.git
cd SAAS-ANALYTICS-DASHBOARD

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows PowerShell

# 3. Install runtime (and optional dev) dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 4. Run tests and linter
pytest -v
ruff check .
ruff format --check .

# 5. Run terminal EDA summary
python quick_eda.py

# 6. Launch the Streamlit dashboard
streamlit run app.py --server.port 8505
```

### Docker

```bash
docker build -t saas-funnel-dashboard .
docker run -p 8501:8501 saas-funnel-dashboard
```

---

## Limitations

- **Synthetic data:** All records are synthetically generated for portfolio demonstration.
- **Correlation ≠ causation:** Speed-to-demo metrics only include leads that booked a demo and reflect observational correlation (e.g., high-intent Referral leads book faster and convert higher).
- **Small churn sample:** Lifetime churn is based on `n=23` churned customers (`n=133` total customers) and is indicative only.
- **No spend or recurring-plan data:** Without channel spend, CAC/LTV/ROAS cannot be computed; `deal_value` represents single-deal bookings rather than MRR/ARR cohorts.
- **Heuristic stalled threshold:** Stalled leads are classified using a configurable age threshold (default `60` days open as of the dataset's max date).

---

## License

Open source under the [MIT License](LICENSE).
