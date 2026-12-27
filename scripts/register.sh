#!/usr/bin/env bash
# Inside the authorized Sprite only. Supply the exact assigned hostname.
set -eu
cd "$(dirname "$0")/.."
test -f data/box.sqlite
test "$#" -ge 1
for hostname in "$@"; do
  [[ "$hostname" =~ ^[a-z0-9][a-z0-9-]{0,62}\.sprites\.app$ ]] || exit 2
done
.venv/bin/python -c 'from rescue.__main__ import check_public; check_public("data/box.sqlite")'
sprite-env service register http --port 8080 --protocol http --restart always -- /bin/bash "$PWD/scripts/serve.sh" "$@"
