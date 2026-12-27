#!/bin/sh
set -eu

: "${APP_DB_PASSWORD:?APP_DB_PASSWORD is required}"

psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set=app_password="$APP_DB_PASSWORD" <<'SQL'
BEGIN;

CREATE ROLE brasaland_backend
LOGIN PASSWORD :'app_password'
NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

GRANT brasaland_app TO brasaland_backend;

COMMIT;
SQL
