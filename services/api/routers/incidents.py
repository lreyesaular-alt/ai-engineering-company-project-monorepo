from services.api.incident_analysis import (
    VALID_LOCATIONS,
    VALID_CATEGORIES,
    VALID_STATUSES,
)

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from services.api.database import get_db
from services.api.models import Incident
from services.api.auth.dependencies import get_current_user


router = APIRouter(
    prefix="/api/incidents",
    tags=["Incidents"],
    dependencies=[Depends(get_current_user)],
)


# LISTAR INCIDENTES

@router.get("", response_model=list[Incident])
def get_incidents(
    db: Session = Depends(get_db),
):
    return db.exec(select(Incident)).all()


# CONSULTAR INCIDENTE

@router.get("/{incident_id}", response_model=Incident)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
):
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incidente no encontrado.",
        )

    return incident


# CREAR INCIDENTE

@router.post(
    "",
    response_model=Incident,
    status_code=status.HTTP_201_CREATED,
)
def create_incident(
    location_id: str,
    category: str,
    description: str,
    reporter_id: str,
    status: str = "OPEN",
    satisfaction_score: float | None = None,
    db: Session = Depends(get_db),
):

    location_id = location_id.strip()
    category = category.strip()
    description = description.strip()
    reporter_id = reporter_id.strip()
    status = status.strip()

    if location_id not in VALID_LOCATIONS:
        raise HTTPException(status_code=422, detail="Invalid location")

    if category not in VALID_CATEGORIES:
        raise HTTPException(status_code=422, detail="Invalid category")

    if status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid status")

    if not 5 <= len(description) <= 2000:
        raise HTTPException(status_code=422, detail="Invalid description length")

    if not 1 <= len(reporter_id) <= 128:
        raise HTTPException(status_code=422, detail="Invalid reporter")

    if satisfaction_score is not None and not 1 <= satisfaction_score <= 5:
        raise HTTPException(status_code=422, detail="Invalid satisfaction score")

    incident = Incident(
        location_id=location_id,
        category=category,
        description=description,
        reporter_id=reporter_id,
        status=status,
        satisfaction_score=satisfaction_score,
    )

    db.add(incident)
    db.commit()
    db.refresh(incident)

    return incident


# ACTUALIZAR ESTADO

@router.patch("/{incident_id}/status")
def update_incident_status(
    incident_id: int,
    status: str,
    db: Session = Depends(get_db),
):
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incidente no encontrado.",
        )

    status = status.strip()

    if status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid status")

    incident.status = status

    db.add(incident)
    db.commit()
    db.refresh(incident)

    return {
        "id": incident.id,
        "status": incident.status,
    }