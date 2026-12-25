
from io import BytesIO

import pandas as pd


VALID_LOCATIONS = {
    "COL-01",
    "COL-02",
    "COL-03",
    "COL-04",
    "COL-05",
    "COL-06",
    "COL-07",
    "COL-08",
    "COL-09",
    "COL-10",
    "FLA-01",
    "FLA-02",
    "FLA-03",
    "FLA-04",
}


VALID_CATEGORIES = {
    "CUSTOMER_COMPLAINT",
    "EQUIPMENT",
    "SUPPLY",
    "FOOD_QUALITY",
    "STAFF",
}


VALID_STATUSES = {
    "OPEN",
    "CLOSED",
    "DISCARDED",
}


REQUIRED_COLUMNS = {
    "location_id",
    "category",
    "description",
    "reporter_id",
    "status",
    "satisfaction_score",
}


def analyze_csv(contents: bytes):
    if not contents.strip():
        raise ValueError("El archivo está vacío.")

    df = pd.read_csv(
        BytesIO(contents),
        dtype="string",
        keep_default_na=False,
    )

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Faltan columnas: {sorted(missing_columns)}"
        )

    for column in REQUIRED_COLUMNS:
        df[column] = (
            df[column]
            .astype("string")
            .fillna("")
            .str.strip()
        )

    invalid_location = ~df["location_id"].isin(
        VALID_LOCATIONS
    )

    invalid_category = ~df["category"].isin(
        VALID_CATEGORIES
    )

    invalid_description = (
        df["description"].str.len() < 5
    )

    invalid_reporter = df["reporter_id"] == ""

    invalid_status = ~df["status"].isin(
        VALID_STATUSES
    )

    score_values = df["satisfaction_score"]

    score = pd.to_numeric(
        score_values,
        errors="coerce",
    )

    score_missing = score_values == ""

    missing_closed_score = (
        (df["status"] == "CLOSED")
        & score_missing
    )

    invalid_score = (
        ~score_missing
        & (
            score.isna()
            | ~score.between(1, 5).fillna(False)
        )
    )

    invalid_any = (
        invalid_location
        | invalid_category
        | invalid_description
        | invalid_reporter
        | invalid_status
        | missing_closed_score
        | invalid_score
    ).fillna(True)

    valid_df = df.loc[~invalid_any].copy()

    closed_df = valid_df[
        valid_df["status"] == "CLOSED"
    ]

    closed_scores = pd.to_numeric(
        closed_df["satisfaction_score"],
        errors="coerce",
    )

    average_satisfaction = (
        round(float(closed_scores.mean()), 2)
        if not closed_scores.empty
        else None
    )

    return {
        "total_records": len(df),
        "valid_records": len(valid_df),
        "invalid_records": int(invalid_any.sum()),
        "invalid_breakdown": {
            "invalid_location": int(
                invalid_location.sum()
            ),
            "invalid_category": int(
                invalid_category.sum()
            ),
            "invalid_description": int(
                invalid_description.sum()
            ),
            "invalid_reporter": int(
                invalid_reporter.sum()
            ),
            "invalid_status": int(
                invalid_status.sum()
            ),
            "missing_closed_score": int(
                missing_closed_score.sum()
            ),
            "invalid_score": int(
                invalid_score.sum()
            ),
        },
        "by_category": {
            str(key): int(value)
            for key, value in (
                valid_df["category"]
                .value_counts()
                .items()
            )
        },
        "by_status": {
            str(key): int(value)
            for key, value in (
                valid_df["status"]
                .value_counts()
                .items()
            )
        },
        "closed_incidents": len(closed_df),
        "average_satisfaction": average_satisfaction,
    }
