#!/usr/bin/env bash
# Обёртка для scripts/release.py. Пример: ./scripts/release.sh --push
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 scripts/release.py "$@"
