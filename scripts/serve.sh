#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
exec .venv/bin/python -m rescue serve --box --sprite --port 8080
