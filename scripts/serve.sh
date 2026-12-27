#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
hosts=()
for hostname in "$@"; do hosts+=(--host "$hostname"); done
exec .venv/bin/python -m rescue serve --box --sprite --port 8080 "${hosts[@]}"
