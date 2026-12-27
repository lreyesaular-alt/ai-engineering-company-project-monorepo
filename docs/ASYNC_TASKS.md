
# Async Tasks with Celery, Redis and Flower

## Overview

BrasaLand uses FastAPI, Redis and Celery to process
long-running tasks asynchronously.

- FastAPI receives authenticated requests and returns task IDs.
- Redis acts as the message broker and result backend.
- Celery executes background tasks independently.
- Flower monitors workers and task execution.
- PostgreSQL stores task ownership and permanent failures.

## Requirements

- Python virtual environment.
- Docker Desktop.
- PostgreSQL connection configured in `services/api/.env`.
- Valid BrasaLand user account.
- Database migrations applied.

Install dependencies from the repository root:

    python -m pip install -r services/api/requirements.txt

Never commit database credentials, JWT tokens or `.env` files.

## Database migration

The migration file is:

    services/api/migrations/003_async_tasks_security.sql

This migration:

- Creates the `async_task_registry` table.
- Adds an index for task ownership lookups.
- Enables row-level security on the task registry and DLQ.
- Revokes direct table privileges from public application roles.

Apply the migration only after verifying the target database
and creating a backup.

The migration has been tested against an isolated PostgreSQL
database and applied to the configured Supabase database.

Do not execute it again on a database where it has already
been applied.

The backend requires an authorized database connection.

## Start Redis and Flower

From the repository root:

    docker compose up -d redis flower

Local endpoints:

- Redis: 127.0.0.1:6379
- Flower: http://127.0.0.1:5555

Both ports are bound to the local loopback interface.

Redis database allocation:

| Database | Purpose |
| --- | --- |
| 0 | Legacy tasks preserved for inspection |
| 1 | Isolated development laboratory |
| 2 | Main BrasaLand asynchronous tasks |

The main application uses Redis database 2 by default.

Do not flush Redis or start a worker against database 0
without reviewing the preserved legacy tasks.

## Start the Celery worker

Open PowerShell with the virtual environment activated:

    $env:REDIS_URL = "redis://127.0.0.1:6379/2"
    python -m celery -A services.celery_app:celery_app worker --loglevel=info --pool=solo -E -n brasaland-worker@%h

The solo pool is used for local Windows development.

Registered tasks:

- `brasaland.test_async_task`
- `brasaland.analyze_incidents_csv`

Wait until the worker reports that it is ready.

Restart the worker after modifying task implementation code.

## Start FastAPI

In another terminal:

    $env:REDIS_URL = "redis://127.0.0.1:6379/2"
    python -m uvicorn services.api.main:app --reload --host 127.0.0.1 --port 8000

API documentation:

http://127.0.0.1:8000/docs

Health endpoint:

    GET /api/health

The API and worker must use the same Redis database and
compatible PostgreSQL configuration.

## Authentication and task ownership

All asynchronous task endpoints require a valid bearer token.

HTTP authorization header:

    Authorization: Bearer <access_token>

The authenticated user ID is stored in PostgreSQL before
publishing a task to Celery.

Only the registered owner can retrieve the task status.

Unknown tasks and tasks belonging to another user return
HTTP 404.

Task identifiers must be valid UUIDs.

Internal database and broker errors are not returned directly
to API clients.

## Enqueue a test task

Endpoint:

    POST /tasks

Example JSON body:

    {"seconds": 5}

The accepted duration is between 1 and 30 seconds.

Default duration: 5 seconds.

Expected response:

    HTTP 202 Accepted
    {"task_id": "generated-task-uuid"}

Retrieve the task status:

    GET /tasks/{task_id}

Possible API statuses:

- pending
- started
- success
- failure
- revoked

Retrying tasks are reported as pending.

Successful tasks return their result.

Failed tasks return a generic error message.

## Analyze incidents asynchronously

Endpoint:

    POST /api/incidents/analyze

Upload a CSV using multipart/form-data with the field
name `file`.

Maximum accepted file size: 10 MiB (10,485,760 bytes).

Empty files and unsupported filename extensions are rejected.

CSV content validation is performed by the worker.

Uploaded files are stored temporarily under:

    data/async_uploads/

Each file receives a generated UUID-based filename.

The original client filename is not used as a storage path.

The API validates the storage path before writing the file
and uses exclusive creation to prevent overwriting an
existing file.

The worker validates the path again before processing.

Relative paths, unauthorized paths, detectable symbolic
links and redirected storage directories are rejected.

The API responds with HTTP 202 Accepted and a task ID.

Retrieve the analysis using:

    GET /tasks/{task_id}

The API and worker must share the same upload directory
and compatible absolute filesystem paths.

## CSV analysis

The analyzer validates:

- Location identifiers.
- Incident categories.
- Description length.
- Reporter identifiers.
- Incident statuses.
- Satisfaction scores.

Closed incidents require a satisfaction score.

Provided scores must be numeric and between 1 and 5.

The result includes:

- Total, valid and invalid records.
- Invalid record breakdown.
- Incident counts by category and status.
- Closed incident count.
- Average satisfaction.

Temporary files are removed after successful processing
or permanent task failure when cleanup succeeds.

Files are retained when publication has been attempted
but the broker response is uncertain.

## Retries and dead-letter queue

Tasks support up to three retries with exponential backoff.

The test task retries ValueError exceptions.

The CSV analysis task retries OSError exceptions.

Invalid CSV content fails without retrying.

Permanent failures are recorded in PostgreSQL in the
`dead_letter_tasks` table.

Each record contains:

- Task ID.
- Task name.
- Retry count.
- Sanitized exception type and traceback frame information.
- Failure timestamp.

New DLQ records exclude raw exception messages, source
code lines and local variables.

Duplicate task IDs do not create duplicate DLQ records.

Historical failure records are preserved.

DLQ persistence depends on database availability.

## Monitoring

Open Flower:

http://127.0.0.1:5555

Flower displays workers, task execution, successful tasks
and failures.

Flower is intended for trusted local development use.

Do not expose Redis or Flower publicly without additional
authentication and network security controls.

## Automated tests

Run the asynchronous test suite:

    python -m pytest services/api/tests/test_incident_analysis.py services/api/tests/test_async_tasks.py services/api/tests/test_async_uploads.py -q

Verified result:

    71 passed

Run the combined regression suite:

    python -m pytest services/api/tests/test_inventory.py services/api/tests/test_telemetry.py services/api/tests/test_reporting.py services/api/tests/test_incident_analysis.py services/api/tests/test_async_tasks.py services/api/tests/test_async_uploads.py -q

Verified result:

    147 passed

The combined regression run reported 490 deprecation
warnings grouped into two warning types:

- asyncio.iscoroutinefunction deprecation.
- anyio.abc.BlockingPortal deprecation.

The asynchronous tests use mocked external dependencies
and isolated temporary directories.

The combined suite does not include all legacy API tests
or PostgreSQL integration tests.

## Integration verification

Manual integration checks performed during development:

- Real Celery execution through Redis.
- Authenticated task creation and retrieval.
- Task ownership isolation.
- CSV upload and asynchronous analysis.
- Temporary file cleanup.
- Retry execution and permanent failure recording.
- Duplicate DLQ record prevention.
- Flower worker monitoring.
- PostgreSQL migration and backup restoration checks.

The original incidents CSV produced:

| Indicator | Result |
| --- | --- |
| Total records | 100 |
| Valid records | 96 |
| Invalid records | 4 |
| Closed incidents | 50 |
| Open incidents | 32 |
| Discarded incidents | 14 |
| Average satisfaction | 3.46 |

The original source file was preserved.

## Known limitations

- Redis results expire after 24 hours.
- Task ownership records persist independently of results.
- An expired result or uncertain publication may appear
  as pending.
- Automatic registry retention and orphan file cleanup
  policies are not yet implemented.
- File cleanup is best effort and may fail.
- Filesystem path checks do not eliminate every concurrent
  filesystem manipulation risk.
- Symbolic link integration testing remains incomplete
  on Windows.
- Multipart requests may be parsed before the application
  enforces the file size limit.
- Celery internal logs, Redis failure metadata and Flower
  events may contain sensitive task information.
- Historical DLQ records may contain unsanitized details.
- Windows solo workers do not enforce all task time limits.
- Late acknowledgements may cause task redelivery.
- The API task registry and broker publication are not
  a single atomic transaction.
- The public backoffice upload interface for asynchronous
  analysis is not yet implemented.
- The standalone API, worker, PostgreSQL, Redis and backoffice integration has been verified.
- Flower is not included in the standalone deployment.

These limitations must be reviewed before production
deployment.

## Stop services

Stop FastAPI and Celery using Ctrl+C in their terminals.

Stop only Redis and Flower:

    docker compose stop redis flower

Do not remove Redis volumes or unrelated containers.

Stopping Redis temporarily interrupts asynchronous task
processing and status retrieval.

## Performance

Asynchronous endpoints are designed to return a task ID
without waiting for task completion.

The historical local response-time measurement was
7.6 milliseconds, with a target below 200 milliseconds.

That measurement predates the current authentication
and task ownership implementation.

Updated performance benchmarks are pending.

Local development measurements are not production
performance guarantees.

## Standalone Docker integration

See the [deployment guide](DEPLOYMENT.md) for configuration,
startup, persistence and local access.

Verified on 2026-12-27:

- All six standalone services running.
- Combined API and pipeline test suite: 291 passed, 2 warnings.
- Authenticated CSV upload returns HTTP 202.
- Celery processes valid CSV data successfully.
- Invalid CSV data produces a controlled failure.
- Failed task responses do not expose internal results.
- Temporary files are removed after success and failure.
- Task ownership records persist in PostgreSQL.
- Successful tasks produce no DLQ record.
- Failed tasks produce exactly one DLQ record.

The standalone deployment operates independently of Supabase.
These checks do not constitute production certification.


## Weekly reporting tasks

The administrator-only POST /reporting/pipeline-runs endpoint accepts
a Monday week_start and returns HTTP 202 with a task identifier.
The task owner can poll GET /tasks/{task_id}.

The brasaland.weekly_performance task runs Prefect through Celery,
with a 14-minute soft limit and a 15-minute hard limit.

Standalone Celery Beat schedules the previous completed UTC week
every Monday at 06:00 UTC. Its persistent scheduler does not require
database credentials. Run only one Beat instance.

Concurrent runs for the same week are protected by a PostgreSQL
session advisory lock. Interrupted runs are reconciled on the next
execution of that week.

Real worker execution and scheduler configuration have been verified.
The first real scheduled dispatch remains to be confirmed.
