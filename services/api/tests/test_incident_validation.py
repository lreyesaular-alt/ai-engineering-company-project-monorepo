from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from services.api.routers.incidents import (
    create_incident,
    update_incident_status,
)


@pytest.mark.parametrize("field,value", [
    ("location_id", "INVALID"),
    ("category", "INVALID"),
    ("status", "INVALID"),
    ("description", "abc"),
    ("description", "     "),
    ("description", "x" * 2001),
    ("reporter_id", "   "),
    ("reporter_id", "x" * 129),
    ("satisfaction_score", 0),
    ("satisfaction_score", 6),
    ("satisfaction_score", float("nan")),
    ("satisfaction_score", float("inf")),
])
def test_invalid_incident(field, value):
    db = MagicMock()

    data = {
        "location_id": "COL-01",
        "category": "EQUIPMENT",
        "description": "Test incident",
        "reporter_id": "LAB-001",
        "status": "OPEN",
        "satisfaction_score": None,
    }

    data[field] = value

    with pytest.raises(HTTPException) as error:
        create_incident(**data, db=db)

    assert error.value.status_code == 422
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_valid_incident():
    db = MagicMock()

    incident = create_incident(
        location_id="COL-01",
        category="EQUIPMENT",
        description="  Test incident  ",
        reporter_id="LAB-001",
        status="OPEN",
        satisfaction_score=4,
        db=db,
    )

    assert incident.description == "Test incident"
    assert incident.satisfaction_score == 4
    db.add.assert_called_once()
    db.commit.assert_called_once()


def test_invalid_status_update():
    db = MagicMock()
    incident = db.get.return_value
    incident.status = "OPEN"

    with pytest.raises(HTTPException) as error:
        update_incident_status(
            incident_id=1,
            status="INVALID",
            db=db,
        )

    assert error.value.status_code == 422
    assert incident.status == "OPEN"
    db.commit.assert_not_called()
