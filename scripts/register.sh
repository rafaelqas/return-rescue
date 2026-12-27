#!/usr/bin/env bash
# Only inside the approved Sprite, after a successful Box scan.
set -eu
cd "$(dirname "$0")/.."
test -f data/box.sqlite
.venv/bin/python -c 'from rescue.__main__ import check_public; check_public("data/box.sqlite")'
sprite-env service register http --port 8080 --protocol http --restart always -- /bin/bash "$PWD/scripts/serve.sh"
