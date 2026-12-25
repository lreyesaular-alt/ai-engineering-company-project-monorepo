
import pytest

from services.api.incident_analysis import analyze_csv


HEADER = (
    "location_id,category,description,"
    "reporter_id,status,satisfaction_score\n"
)


def analyze_rows(*rows):
    contents = HEADER + "\n".join(rows)
    return analyze_csv(contents.encode("utf-8"))


def test_empty_file():
    with pytest.raises(ValueError, match="vacío"):
        analyze_csv(b"")


def test_missing_columns():
    with pytest.raises(ValueError, match="Faltan columnas"):
        analyze_csv(b"category,status\nSUPPLY,OPEN\n")


def test_header_only():
    result = analyze_csv(HEADER.encode("utf-8"))

    assert result["total_records"] == 0
    assert result["valid_records"] == 0
    assert result["invalid_records"] == 0
    assert result["average_satisfaction"] is None


def test_valid_closed_incident():
    result = analyze_rows(
        "COL-01,SUPPLY,Falta producto,001,CLOSED,4"
    )

    assert result["valid_records"] == 1
    assert result["closed_incidents"] == 1
    assert result["average_satisfaction"] == 4.0


def test_normalized_categories_and_statuses():
    result = analyze_rows(
        "COL-01, SUPPLY ,Falta producto,001, CLOSED ,5",
        "COL-02,SUPPLY,Falta producto,002,CLOSED,3",
    )

    assert result["valid_records"] == 2
    assert result["by_category"] == {"SUPPLY": 2}
    assert result["by_status"] == {"CLOSED": 2}
    assert result["average_satisfaction"] == 4.0


@pytest.mark.parametrize("status", ["OPEN", "DISCARDED"])
def test_optional_score(status):
    result = analyze_rows(
        f"COL-01,SUPPLY,Falta producto,001,{status},"
    )

    assert result["valid_records"] == 1
    assert result["average_satisfaction"] is None


def test_closed_incident_requires_score():
    result = analyze_rows(
        "COL-01,SUPPLY,Falta producto,001,CLOSED,"
    )

    assert result["invalid_records"] == 1
    assert result["invalid_breakdown"]["missing_closed_score"] == 1


@pytest.mark.parametrize("status", ["OPEN", "CLOSED", "DISCARDED"])
@pytest.mark.parametrize("score", ["abc", "0", "6", "NaN", "inf"])
def test_invalid_scores(status, score):
    result = analyze_rows(
        f"COL-01,SUPPLY,Falta producto,001,{status},{score}"
    )

    assert result["invalid_records"] == 1
    assert result["invalid_breakdown"]["invalid_score"] == 1


@pytest.mark.parametrize(
    "row,reason",
    [
        (
            "COL-99,SUPPLY,Falta producto,001,OPEN,",
            "invalid_location",
        ),
        (
            "COL-01,UNKNOWN,Falta producto,001,OPEN,",
            "invalid_category",
        ),
        (
            "COL-01,SUPPLY,,001,OPEN,",
            "invalid_description",
        ),
        (
            "COL-01,SUPPLY,abc,001,OPEN,",
            "invalid_description",
        ),
        (
            "COL-01,SUPPLY,Falta producto,,OPEN,",
            "invalid_reporter",
        ),
        (
            "COL-01,SUPPLY,Falta producto,001,,",
            "invalid_status",
        ),
        (
            "COL-01,SUPPLY,Falta producto,001,UNKNOWN,",
            "invalid_status",
        ),
    ],
)
def test_invalid_fields(row, reason):
    result = analyze_rows(row)

    assert result["valid_records"] == 0
    assert result["invalid_records"] == 1
    assert result["invalid_breakdown"][reason] == 1


def test_multiple_errors_count_as_one_invalid_record():
    result = analyze_rows(
        "UNKNOWN,UNKNOWN,,,UNKNOWN,abc"
    )

    assert result["total_records"] == 1
    assert result["invalid_records"] == 1
    assert sum(result["invalid_breakdown"].values()) == 6


def test_mixed_valid_and_invalid_records():
    result = analyze_rows(
        "COL-01,SUPPLY,Falta producto,001,CLOSED,5",
        "COL-02,SUPPLY,Falta producto,002,CLOSED,3",
        "COL-03,STAFF,Incidente personal,003,OPEN,",
        "COL-99,SUPPLY,Falta producto,004,OPEN,",
    )

    assert result["total_records"] == 4
    assert result["valid_records"] == 3
    assert result["invalid_records"] == 1
    assert result["closed_incidents"] == 2
    assert result["average_satisfaction"] == 4.0
