# Setup once (see README Quickstart): python -m venv .venv, then install the dependencies from pyproject.toml
# xlrd is needed for the legacy .xls KRA template: pip install xlrd
PY := $(shell if [ -x .venv/Scripts/python ]; then echo .venv/Scripts/python; else echo .venv/bin/python; fi)

.PHONY: ingest
ingest:
	$(PY) src/ingest/run_all.py

.PHONY: sync-bi
sync-bi:
	$(PY) src/export/sync_duckdb_to_postgres.py
