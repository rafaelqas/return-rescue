#!/usr/bin/env bash
# Run inside the approved Sprite, from an extracted release.
set -eu
cd "$(dirname "$0")/.."
umask 077
python3 -c 'import sys; assert sys.version_info >= (3,11)'
python3 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -q
