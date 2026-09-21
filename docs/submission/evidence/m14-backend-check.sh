#!/bin/sh
set -eu
python -m venv /tmp/m14-venv
/tmp/m14-venv/bin/python -m pip install --require-hashes -r requirements.lock
/tmp/m14-venv/bin/python -m pip install --no-deps --no-build-isolation -e .
/tmp/m14-venv/bin/python -m pip check
/tmp/m14-venv/bin/python -m ruff check . ../scripts --config pyproject.toml
/tmp/m14-venv/bin/python -m ruff format --check . ../scripts --config pyproject.toml
/tmp/m14-venv/bin/python -m pytest -q --junitxml=../reports/m14-backend.xml
/tmp/m14-venv/bin/python ../scripts/verify_submission.py
/tmp/m14-venv/bin/python ../scripts/dependency_inventory.py python > ../reports/m14-python-dependencies.json
cd ..
/tmp/m14-venv/bin/python scripts/dependency_inventory.py npm > reports/m14-frontend-dependencies.json
