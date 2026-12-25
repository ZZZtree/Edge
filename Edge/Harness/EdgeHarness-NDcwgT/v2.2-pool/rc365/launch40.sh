#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exec bash v23/env.sh rc365/studio40.py "$@"
