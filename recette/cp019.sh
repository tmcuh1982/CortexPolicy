#!/bin/sh
# Run from the local checkout with the four existing simulation environments.
set -eu
cd "$(dirname "$0")/.."
export UV_OFFLINE=1 UV_NO_SYNC=1 UV_NO_CACHE=1 PYTHONDONTWRITEBYTECODE=1
export PYTEST_ADDOPTS="-p no:cacheprovider --tb=no"
unset PYTHONPATH
echo "CortexPolicy"
uv run pytest -q
echo "CortexIdentity"
(cd ../CortexIdentity && uv run pytest -q tests/test_guard.py tests/test_household.py tests/test_phone.py tests/test_revocation.py)
echo "CortexMemory"
(cd ../CortexMemory && uv run pytest -q tests/test_acceptance.py tests/test_api.py tests/test_memory.py tests/test_service.py tests/test_recovery.py tests/test_obsidian.py)
echo "CortexReachy"
(cd ../CortexReachy && uv run pytest -q tests/test_homes.py tests/test_google_private.py)
echo "CP-019"
PYTHONPATH=src:../CortexIdentity/src:../CortexMemory/src:../CortexReachy/src \
    ../CortexReachy/.venv/bin/python -B -m pytest -q recette/test_cp019.py
