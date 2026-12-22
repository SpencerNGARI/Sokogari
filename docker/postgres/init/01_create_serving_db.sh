#!/bin/sh
# Runs once, on first start of an empty data volume. Creates the BI serving database.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
SELECT 'CREATE DATABASE "${BI_SERVING_DB}"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${BI_SERVING_DB}')\gexec
SQL
