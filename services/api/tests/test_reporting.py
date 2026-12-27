
"""Pruebas aisladas del servicio de informes de Brasaland."""

from datetime import date
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.auth.dependencies import get_current_user
from services.reporting.router import router

from uuid import UUID
from importlib import import_module
from services.api.database import get_db

reporting_module = import_module("services.reporting.router")
from data.pipelines import reporting_queries
from data.pipelines import run_registry


@pytest.fixture
def reporting_client(monkeypatch):
    """Crea una API aislada sin conexiones reales a Supabase."""

    app = FastAPI()
    app.include_router(router)

    current_user = {
        "id": 999,
        "email": "reporting-test@example.com",
        "is_active": True,
        "role": "user",
    }

    app.dependency_overrides[get_current_user] = (
        lambda: current_user
    )

    queries_mock = Mock(return_value=[])

    registry_mock = Mock(
        return_value={
            "id": "test-run",
            "pipeline_name": "brasaland-weekly-performance",
            "week_start": "2026-11-16",
            "status": "completed",
            "rows_processed": 0,
            "error_message": None,
        }
    )

    pipeline_mock = Mock()
    register_mock = Mock()
    db_mock = Mock()

    app.dependency_overrides[get_db] = lambda: db_mock

    monkeypatch.setattr(
        reporting_module,
        "register_task",
        register_mock,
    )

    monkeypatch.setattr(
        reporting_queries,
        "get_weekly_location_performance",
        queries_mock,
    )

    monkeypatch.setattr(
        run_registry,
        "get_latest_pipeline_run",
        registry_mock,
    )

    monkeypatch.setattr(
        reporting_module.weekly_performance_task,
        "apply_async",
        pipeline_mock,
    )

    with TestClient(app) as client:
        yield {
            "client": client,
            "app": app,
            "user": current_user,
            "queries": queries_mock,
            "registry": registry_mock,
            "pipeline": pipeline_mock,
            "register": register_mock,
            "db": db_mock,
        }

    app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "method,path",
    [
        (
            "GET",
            "/reporting/weekly-location-performance"
            "?week_start=2026-11-16",
        ),
        (
            "GET",
            "/reporting/pipeline-runs/latest",
        ),
        (
            "POST",
            "/reporting/pipeline-runs"
            "?week_start=2026-11-16",
        ),
    ],
)
def test_reporting_requires_authentication(
    reporting_client,
    method,
    path,
):
    reporting_client["app"].dependency_overrides.clear()

    response = reporting_client["client"].request(
        method,
        path,
    )

    assert response.status_code in (401, 403)

    reporting_client["queries"].assert_not_called()
    reporting_client["registry"].assert_not_called()
    reporting_client["pipeline"].assert_not_called()
    reporting_client["register"].assert_not_called()


def test_weekly_report_returns_empty_locations(reporting_client):
    response = reporting_client["client"].get(
        "/reporting/weekly-location-performance",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 200

    assert response.json() == {
        "week_start": "2026-11-16",
        "locations": [],
    }

    reporting_client["queries"].assert_called_once_with(
        date(2026, 11, 16)
    )


def test_weekly_report_returns_business_metrics(reporting_client):
    locations = [
        {
            "location_id": "COL-01",
            "country": "CO",
            "currency": "COP",
            "week_start": "2026-11-16",
            "total_purchase_cost": 200.0,
            "total_waste_cost": 30.0,
            "waste_ratio": 0.15,
            "stockout_events_count": 2,
            "price_alert_events_count": 1,
            "computed_at": "2026-11-23T10:00:00+00:00",
        }
    ]

    reporting_client["queries"].return_value = locations

    response = reporting_client["client"].get(
        "/reporting/weekly-location-performance",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 200
    assert response.json()["locations"] == locations


@pytest.mark.parametrize(
    "invalid_date",
    [
        "2026-11-17",
        "2026-11-22",
        "not-a-date",
        "2026-02-30",
    ],
)
def test_weekly_report_rejects_invalid_dates(
    reporting_client,
    invalid_date,
):
    response = reporting_client["client"].get(
        "/reporting/weekly-location-performance",
        params={"week_start": invalid_date},
    )

    assert response.status_code == 422

    reporting_client["queries"].assert_not_called()


def test_weekly_report_requires_week_start(reporting_client):
    response = reporting_client["client"].get(
        "/reporting/weekly-location-performance"
    )

    assert response.status_code == 422

    reporting_client["queries"].assert_not_called()


def test_weekly_report_handles_service_failure(reporting_client):
    reporting_client["queries"].side_effect = RuntimeError(
        "Internal database details"
    )

    response = reporting_client["client"].get(
        "/reporting/weekly-location-performance",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Servicio de informes no disponible."
    }

    assert "Internal database details" not in response.text


def test_latest_pipeline_run_returns_history(reporting_client):
    response = reporting_client["client"].get(
        "/reporting/pipeline-runs/latest"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["rows_processed"] == 0
    assert response.json()["error_message"] is None

    reporting_client["registry"].assert_called_once_with()


def test_latest_pipeline_run_returns_404_without_history(
    reporting_client,
):
    reporting_client["registry"].return_value = None

    response = reporting_client["client"].get(
        "/reporting/pipeline-runs/latest"
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "No existen ejecuciones registradas."
    }


def test_latest_pipeline_run_hides_internal_errors(
    reporting_client,
):
    reporting_client["registry"].return_value = {
        "id": "failed-run",
        "pipeline_name": "brasaland-weekly-performance",
        "week_start": "2026-11-16",
        "status": "failed",
        "rows_processed": 0,
        "error_message": "Sensitive internal database details",
    }

    response = reporting_client["client"].get(
        "/reporting/pipeline-runs/latest"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "failed"

    assert response.json()["error_message"] == (
        "La ejecucion del pipeline ha fallado."
    )

    assert "Sensitive internal database details" not in response.text

    assert reporting_client["registry"].return_value[
        "error_message"
    ] == "Sensitive internal database details"


def test_latest_pipeline_run_handles_service_failure(
    reporting_client,
):
    reporting_client["registry"].side_effect = RuntimeError(
        "Internal database details"
    )

    response = reporting_client["client"].get(
        "/reporting/pipeline-runs/latest"
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Historial de ejecuciones no disponible."
    }

    assert "Internal database details" not in response.text


def test_normal_user_cannot_trigger_pipeline(reporting_client):
    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 403

    assert response.json() == {
        "detail": "Se requieren permisos de administrador."
    }

    reporting_client["pipeline"].assert_not_called()
    reporting_client["register"].assert_not_called()


def test_user_without_role_cannot_trigger_pipeline(
    reporting_client,
):
    reporting_client["user"].pop("role")

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 403

    reporting_client["pipeline"].assert_not_called()
    reporting_client["register"].assert_not_called()


def test_admin_can_trigger_pipeline(reporting_client):
    reporting_client["user"]["role"] = "admin"

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 202

    data = response.json()
    task_id = UUID(data["task_id"])

    assert data == {
        "task_id": str(task_id),
        "pipeline_name": "brasaland-weekly-performance",
        "week_start": "2026-11-16",
        "status": "pending",
    }

    reporting_client["register"].assert_called_once_with(
        db=reporting_client["db"],
        task_id=task_id,
        owner_id="999",
        task_name="brasaland.weekly_performance",
    )

    reporting_client["pipeline"].assert_called_once_with(
        args=["2026-11-16"],
        task_id=str(task_id),
    )


def test_admin_cannot_trigger_pipeline_with_invalid_week(
    reporting_client,
):
    reporting_client["user"]["role"] = "admin"

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-17"},
    )

    assert response.status_code == 422

    reporting_client["pipeline"].assert_not_called()
    reporting_client["register"].assert_not_called()


def test_admin_pipeline_requires_week_start(reporting_client):
    reporting_client["user"]["role"] = "admin"

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs"
    )

    assert response.status_code == 422

    reporting_client["pipeline"].assert_not_called()


def test_pipeline_failure_returns_safe_error(reporting_client):
    reporting_client["user"]["role"] = "admin"

    reporting_client["pipeline"].side_effect = RuntimeError(
        "Sensitive internal pipeline details"
    )

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "No se pudo confirmar el envio del pipeline."
    }
    assert "Sensitive internal pipeline details" not in response.text


def test_pipeline_registry_failure_prevents_publication(reporting_client):
    reporting_client["user"]["role"] = "admin"
    reporting_client["register"].side_effect = RuntimeError(
        "Sensitive internal database details"
    )

    response = reporting_client["client"].post(
        "/reporting/pipeline-runs",
        params={"week_start": "2026-11-16"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "No se pudo registrar la tarea del pipeline."
    }
    assert "Sensitive internal database details" not in response.text
    reporting_client["db"].rollback.assert_called_once_with()
    reporting_client["pipeline"].assert_not_called()
