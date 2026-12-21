from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from services.api.auth.dependencies import get_current_user
from services.api.routers import telemetry
from services.telemetry import analysis


START = "2026-11-08T00:00:00Z"
END = "2026-11-15T00:00:00Z"

REPORT_URL = (
    f"/telemetry/report?start_date={START}&end_date={END}"
)


# ---------------------------------------------------------
# ISOLATED TEST APPLICATION
# ---------------------------------------------------------


@pytest.fixture
def client():

    app = FastAPI()

    app.include_router(telemetry.router)

    app.dependency_overrides[get_current_user] = lambda: {
        "id": 999,
        "email": "test@example.com",
        "is_active": True,
        "role": "user",
    }

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def clear_report_cache():

    telemetry._report_cache.clear()

    yield

    telemetry._report_cache.clear()


@pytest.fixture
def mock_metrics():

    with (
        patch.object(
            telemetry,
            "events_per_day",
            return_value=[
                {
                    "date": "2026-11-11",
                    "count": 3,
                }
            ],
        ) as events_mock,

        patch.object(
            telemetry,
            "error_rate_by_type",
            return_value=[],
        ) as errors_mock,

        patch.object(
            telemetry,
            "api_latency_by_endpoint",
            return_value=[],
        ) as latency_mock,
    ):

        yield events_mock, errors_mock, latency_mock


# ---------------------------------------------------------
# REPORT ENDPOINT TESTS
# ---------------------------------------------------------


def test_report_requires_authentication(
    client,
    mock_metrics,
):

    client.app.dependency_overrides.pop(
        get_current_user
    )

    response = client.get(REPORT_URL)

    assert response.status_code in (401, 403)

    for metric in mock_metrics:
        metric.assert_not_called()


def test_report_returns_three_metrics(
    client,
    mock_metrics,
):

    response = client.get(REPORT_URL)

    assert response.status_code == 200

    data = response.json()

    assert data["period"] == {
        "from": "2026-11-08T00:00:00+00:00",
        "to": "2026-11-15T00:00:00+00:00",
    }

    assert data["metrics"] == {
        "events_per_day": [
            {
                "date": "2026-11-11",
                "count": 3,
            }
        ],
        "error_rate_by_type": [],
        "api_latency_by_endpoint": [],
    }

    expected_start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    expected_end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    for metric in mock_metrics:

        metric.assert_called_once_with(
            expected_start,
            expected_end,
        )


@pytest.mark.parametrize(
    "params",
    [
        {
            "start_date": "invalid",
            "end_date": END,
        },
        {
            "start_date": START,
            "end_date": "invalid",
        },
        {
            "start_date": END,
            "end_date": START,
        },
        {
            "start_date": START,
            "end_date": START,
        },
    ],
)
def test_report_rejects_invalid_dates(
    client,
    mock_metrics,
    params,
):

    response = client.get(
        "/telemetry/report",
        params=params,
    )

    assert response.status_code == 422

    for metric in mock_metrics:
        metric.assert_not_called()


def test_report_rejects_future_end_date(
    client,
    mock_metrics,
):

    future = (
        datetime.now(timezone.utc)
        + timedelta(days=1)
    )

    response = client.get(
        "/telemetry/report",
        params={
            "end_date": future.isoformat(),
        },
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "end_date cannot be in the future"
    )

    for metric in mock_metrics:
        metric.assert_not_called()


def test_report_rejects_period_over_90_days(
    client,
    mock_metrics,
):

    response = client.get(
        "/telemetry/report",
        params={
            "start_date": "2026-01-01",
            "end_date": "2026-05-01",
        },
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "Reporting period cannot exceed 90 days"
    )

    for metric in mock_metrics:
        metric.assert_not_called()


def test_report_accepts_exactly_90_days(
    client,
    mock_metrics,
):

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    start = end - timedelta(days=90)

    response = client.get(
        "/telemetry/report",
        params={
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        },
    )

    assert response.status_code == 200

    for metric in mock_metrics:

        metric.assert_called_once_with(
            start,
            end,
        )


def test_report_normalizes_timezone_offsets(
    client,
    mock_metrics,
):

    response = client.get(
        "/telemetry/report",
        params={
            "start_date": (
                "2026-11-08T01:00:00+01:00"
            ),
            "end_date": (
                "2026-11-15T01:00:00+01:00"
            ),
        },
    )

    assert response.status_code == 200

    assert response.json()["period"] == {
        "from": "2026-11-08T00:00:00+00:00",
        "to": "2026-11-15T00:00:00+00:00",
    }


def test_report_accepts_date_only(
    client,
    mock_metrics,
):

    response = client.get(
        "/telemetry/report",
        params={
            "start_date": "2026-11-08",
            "end_date": "2026-11-15",
        },
    )

    assert response.status_code == 200

    assert response.json()["period"] == {
        "from": "2026-11-08T00:00:00+00:00",
        "to": "2026-11-15T00:00:00+00:00",
    }


def test_report_defaults_to_seven_days(
    client,
    mock_metrics,
):

    response = client.get(
        "/telemetry/report"
    )

    assert response.status_code == 200

    period = response.json()["period"]

    start = datetime.fromisoformat(
        period["from"]
    )

    end = datetime.fromisoformat(
        period["to"]
    )

    assert end - start == timedelta(days=7)

    assert end <= datetime.now(timezone.utc)

    assert start.utcoffset() == timedelta(0)

    assert end.utcoffset() == timedelta(0)


# ---------------------------------------------------------
# REPORT CACHE TESTS
# ---------------------------------------------------------


def test_report_reuses_cached_result(
    client,
    mock_metrics,
):

    first = client.get(REPORT_URL)

    second = client.get(REPORT_URL)

    assert first.status_code == 200

    assert second.status_code == 200

    assert first.json() == second.json()

    assert len(telemetry._report_cache) == 1

    for metric in mock_metrics:
        metric.assert_called_once()


def test_report_recalculates_expired_cache(
    client,
    mock_metrics,
):

    first = client.get(REPORT_URL)

    assert first.status_code == 200

    cache_key = next(
        iter(telemetry._report_cache)
    )

    expires_at, report = (
        telemetry._report_cache[cache_key]
    )

    telemetry._report_cache[cache_key] = (
        expires_at
        - telemetry.REPORT_CACHE_TTL_SECONDS
        - 1,
        report,
    )

    second = client.get(REPORT_URL)

    assert second.status_code == 200

    for metric in mock_metrics:
        assert metric.call_count == 2


def test_report_cache_capacity(
    client,
    mock_metrics,
    monkeypatch,
):

    monkeypatch.setattr(
        telemetry,
        "REPORT_CACHE_MAX_ENTRIES",
        2,
    )

    base = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    for offset in range(3):

        start = base + timedelta(days=offset)

        end = start + timedelta(days=1)

        response = client.get(
            "/telemetry/report",
            params={
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
            },
        )

        assert response.status_code == 200

    assert len(telemetry._report_cache) == 2

    oldest_key = (
        base.isoformat(),
        (base + timedelta(days=1)).isoformat(),
    )

    assert oldest_key not in (
        telemetry._report_cache
    )

    for metric in mock_metrics:
        assert metric.call_count == 3


def test_cached_report_still_requires_authentication(
    client,
    mock_metrics,
):

    first = client.get(REPORT_URL)

    assert first.status_code == 200

    client.app.dependency_overrides.pop(
        get_current_user
    )

    second = client.get(REPORT_URL)

    assert second.status_code in (401, 403)

    for metric in mock_metrics:
        metric.assert_called_once()


def test_report_returns_503_on_database_error(
    client,
    mock_metrics,
):

    events_mock, errors_mock, latency_mock = (
        mock_metrics
    )

    events_mock.side_effect = SQLAlchemyError(
        "Simulated database error"
    )

    response = client.get(REPORT_URL)

    assert response.status_code == 503

    assert response.json()["detail"] == (
        "Telemetry report unavailable"
    )

    assert telemetry._report_cache == {}

    errors_mock.assert_not_called()

    latency_mock.assert_not_called()


# ---------------------------------------------------------
# ISOLATED ANALYSIS TESTS
# ---------------------------------------------------------


def make_fake_connection(rows):

    connection = MagicMock()

    connection.execute.return_value \
        .mappings.return_value \
        .all.return_value = rows

    context_manager = MagicMock()

    context_manager.__enter__.return_value = (
        connection
    )

    context_manager.__exit__.return_value = False

    return context_manager, connection


def test_events_per_day():

    start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    rows = [
        {
            "timestamp": datetime(
                2026, 11, 11, 10,
                tzinfo=timezone.utc,
            ),
        },
        {
            "timestamp": datetime(
                2026, 11, 11, 12,
                tzinfo=timezone.utc,
            ),
        },
        {
            "timestamp": datetime(
                2026, 11, 12, 9,
                tzinfo=timezone.utc,
            ),
        },
    ]

    context, connection = make_fake_connection(
        rows
    )

    with patch.object(
        analysis.engine,
        "connect",
        return_value=context,
    ):

        result = analysis.events_per_day(
            start,
            end,
        )

    assert result == [
        {
            "date": "2026-11-11",
            "count": 2,
        },
        {
            "date": "2026-11-12",
            "count": 1,
        },
    ]

    query, parameters = (
        connection.execute.call_args.args
    )

    assert ">= :start_date" in str(query)

    assert "< :end_date" in str(query)

    assert parameters == {
        "start_date": start,
        "end_date": end,
    }


def test_error_rate_by_type():

    start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    timestamp = datetime(
        2026, 11, 11, 10,
        tzinfo=timezone.utc,
    )

    rows = [
        {
            "timestamp": timestamp,
            "event_type": "api_request_failed",
            "level": "error",
        },
        {
            "timestamp": timestamp,
            "event_type": "api_request_failed",
            "level": "info",
        },
    ]

    context, connection = make_fake_connection(
        rows
    )

    with patch.object(
        analysis.engine,
        "connect",
        return_value=context,
    ):

        result = analysis.error_rate_by_type(
            start,
            end,
        )

    assert result == [
        {
            "date": "2026-11-11",
            "event_type": "api_request_failed",
            "total_events": 2,
            "error_events": 1,
            "error_rate": 50.0,
        },
    ]

    query, parameters = (
        connection.execute.call_args.args
    )

    assert ">= :start_date" in str(query)

    assert "< :end_date" in str(query)

    assert parameters == {
        "start_date": start,
        "end_date": end,
    }


def test_api_latency_by_endpoint():

    start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    timestamp = datetime(
        2026, 11, 11, 10,
        tzinfo=timezone.utc,
    )

    rows = [
        {
            "timestamp": timestamp,
            "endpoint_id": "inventory",
            "duration_ms": "100",
        },
        {
            "timestamp": timestamp,
            "endpoint_id": "inventory",
            "duration_ms": "200",
        },
        {
            "timestamp": timestamp,
            "endpoint_id": "inventory",
            "duration_ms": "invalid",
        },
        {
            "timestamp": timestamp,
            "endpoint_id": "",
            "duration_ms": "300",
        },
        {
            "timestamp": timestamp,
            "endpoint_id": "   ",
            "duration_ms": "300",
        },
        {
            "timestamp": timestamp,
            "endpoint_id": "inventory",
            "duration_ms": "-5",
        },
    ]

    context, connection = make_fake_connection(
        rows
    )

    with patch.object(
        analysis.engine,
        "connect",
        return_value=context,
    ):

        result = (
            analysis.api_latency_by_endpoint(
                start,
                end,
            )
        )

    assert result == [
        {
            "endpoint_id": "inventory",
            "request_count": 2,
            "average_latency_ms": 150.0,
        },
    ]

    query, parameters = (
        connection.execute.call_args.args
    )

    assert "api_latency_recorded" in str(query)

    assert "endpoint_id" in str(query)

    assert "duration_ms" in str(query)

    assert ">= :start_date" in str(query)

    assert "< :end_date" in str(query)

    assert parameters == {
        "start_date": start,
        "end_date": end,
    }


@pytest.mark.parametrize(
    "metric",
    [
        analysis.events_per_day,
        analysis.error_rate_by_type,
        analysis.api_latency_by_endpoint,
    ],
)
def test_analysis_returns_empty_list(metric):

    start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    context, _ = make_fake_connection([])

    with patch.object(
        analysis.engine,
        "connect",
        return_value=context,
    ):

        result = metric(start, end)

    assert result == []

@pytest.mark.parametrize(
    "invalid_duration",
    [
        "inf",
        "-inf",
        "Infinity",
        "-Infinity",
        "NaN",
    ],
)
def test_api_latency_rejects_non_finite_values(
    invalid_duration,
):

    start = datetime(
        2026, 11, 8,
        tzinfo=timezone.utc,
    )

    end = datetime(
        2026, 11, 15,
        tzinfo=timezone.utc,
    )

    rows = [
        {
            "timestamp": start,
            "endpoint_id": "inventory",
            "duration_ms": "100",
        },
        {
            "timestamp": start,
            "endpoint_id": "inventory",
            "duration_ms": "200",
        },
        {
            "timestamp": start,
            "endpoint_id": "inventory",
            "duration_ms": invalid_duration,
        },
    ]

    context, _ = make_fake_connection(rows)

    with patch.object(
        analysis.engine,
        "connect",
        return_value=context,
    ):

        result = analysis.api_latency_by_endpoint(
            start,
            end,
        )

    assert result == [
        {
            "endpoint_id": "inventory",
            "request_count": 2,
            "average_latency_ms": 150.0,
        },
    ]