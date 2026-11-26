#!/usr/bin/env bash
# Python lint + tests in a throwaway Python 3.14 container.
set -euo pipefail
cd "$(dirname "$0")"
docker run --rm -v "$PWD:/src" -w /src \
  -v recipesage-ha-pip:/root/.cache/pip python:3.14-slim bash -c '
    set -e
    pip install -q -r requirements_test.txt ruff >/dev/null 2>&1
    ruff check .
    ruff format --check .
    python -m pytest -q -p no:cacheprovider "$@"' _ "$@"
