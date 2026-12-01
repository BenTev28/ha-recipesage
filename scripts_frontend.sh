#!/usr/bin/env bash
# Card lint + tests + build in a throwaway Node container (no local Node needed).
# Usage: ./scripts_frontend.sh            # npm ci, lint, test, build
#        ./scripts_frontend.sh install    # npm install (updates package-lock.json)
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == "install" ]]; then
  cmd="npm install --no-audit --no-fund"
else
  cmd="npm ci --no-audit --no-fund && npm run lint && npm run build && npm test"
fi
docker run --rm -v "$PWD:/src" -w /src/frontend -u "$(id -u):$(id -g)" -e HOME=/tmp \
  node:22-slim bash -c "$cmd"
