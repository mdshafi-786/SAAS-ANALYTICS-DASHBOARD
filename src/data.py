"""Dataset loading, date parsing, and validation utilities."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_PATH = PROJECT_ROOT / "Dataset" / "saas_funnel_data.csv"

DATE_COLUMNS: tuple[str, ...] = (
    "created_date",
    "mql_date",
    "demo_booked_date",
    "demo_completed_date",
    "trial_start_date",
    "closed_date",
)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "lead_id",
    "created_date",
    "lead_source",
    "company_size",
    "industry",
    "sales_rep",
    "current_stage",
    "mql_date",
    "demo_booked_date",
    "days_mql_to_demo_booked",
    "demo_completed_date",
    "trial_start_date",
    "closed_date",
    "deal_value",
    "churned",
)

VALID_STAGES: tuple[str, ...] = (
    "Lead",
    "MQL",
    "Demo Booked",
    "Demo Completed",
    "Closed Lost",
    "Closed Won",
    "Churned",
)


def validate_funnel_dataframe(df: pd.DataFrame) -> None:
    """Validate schema, uniqueness, date parsing, monotonicity, and day deltas.

    Raises:
        ValueError: If any validation check fails.
    """
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {', '.join(missing_cols)}")

    if df["lead_id"].isna().any():
        raise ValueError("Found null values in 'lead_id'.")

    dup_count = int(df["lead_id"].duplicated().sum())
    if dup_count > 0:
        raise ValueError(f"Found {dup_count} duplicate 'lead_id' values.")

    if df["created_date"].isna().any():
        raise ValueError("Found null or unparseable values in 'created_date'.")

    invalid_stages = set(df["current_stage"].dropna().unique()) - set(VALID_STAGES)
    if invalid_stages:
        raise ValueError(f"Unexpected current_stage values: {sorted(invalid_stages)}")

    # Check monotonic stage dates where present
    for idx in range(len(DATE_COLUMNS) - 1):
        earlier_col = DATE_COLUMNS[idx]
        for later_col in DATE_COLUMNS[idx + 1 :]:
            both_present = df[earlier_col].notna() & df[later_col].notna()
            violations = df.loc[both_present & (df[earlier_col] > df[later_col])]
            if not violations.empty:
                sample_ids = ", ".join(violations["lead_id"].head(5).astype(str))
                raise ValueError(
                    f"Date order violation ({earlier_col} > {later_col}) "
                    f"for {len(violations)} row(s), e.g. {sample_ids}."
                )

    # Check days_mql_to_demo_booked matches (demo_booked_date - mql_date)
    both_mql_demo = df["mql_date"].notna() & df["demo_booked_date"].notna()
    expected_days = (
        df.loc[both_mql_demo, "demo_booked_date"] - df.loc[both_mql_demo, "mql_date"]
    ).dt.days
    actual_days = df.loc[both_mql_demo, "days_mql_to_demo_booked"]
    if actual_days.isna().any():
        raise ValueError(
            "Missing 'days_mql_to_demo_booked' where both mql_date and demo_booked_date exist."
        )
    mismatch = (expected_days - actual_days).abs() > 1e-6
    if mismatch.any():
        raise ValueError(
            f"'days_mql_to_demo_booked' does not match date difference for {int(mismatch.sum())} row(s)."
        )


def load_funnel_data(path: str | Path | None = None) -> pd.DataFrame:
    """Load, parse, validate, and enrich the SaaS funnel CSV dataset.

    Args:
        path: Optional path to CSV file. Defaults to Dataset/saas_funnel_data.csv
            resolved relative to the project root.

    Returns:
        Validated DataFrame with parsed datetime columns and `created_month`.
    """
    csv_path = Path(path) if path is not None else DEFAULT_DATA_PATH
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found at: {csv_path}")

    df = pd.read_csv(csv_path)

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {', '.join(missing_cols)}")

    for col in DATE_COLUMNS:
        raw_non_null = df[col].notna()
        parsed = pd.to_datetime(df[col], errors="coerce")
        failed = raw_non_null & parsed.isna()
        if failed.any():
            raise ValueError(
                f"Failed to parse {int(failed.sum())} date value(s) in column '{col}'."
            )
        df[col] = parsed

    validate_funnel_dataframe(df)
    df["created_month"] = df["created_date"].dt.to_period("M").astype(str)
    return df


def get_as_of_date(df: pd.DataFrame) -> pd.Timestamp | None:
    """Return the maximum date across all funnel date columns, or None if empty."""
    if df.empty:
        return None
    max_dates = [
        df[col].max() for col in DATE_COLUMNS if col in df.columns and df[col].notna().any()
    ]
    if not max_dates:
        return None
    return max(max_dates)
