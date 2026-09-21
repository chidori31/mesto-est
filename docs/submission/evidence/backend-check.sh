#!/bin/sh
set -eu
python -m venv /tmp/m13-venv
/tmp/m13-venv/bin/python -m pip install --require-hashes -r requirements.lock
/tmp/m13-venv/bin/python -m pip install --no-deps --no-build-isolation -e .
/tmp/m13-venv/bin/python -m pip check
/tmp/m13-venv/bin/python -m ruff check . ../scripts --config pyproject.toml
/tmp/m13-venv/bin/python -m ruff format --check . ../scripts --config pyproject.toml
/tmp/m13-venv/bin/python -m pytest -q --junitxml=../reports/m13-backend.xml
