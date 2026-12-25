#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exec bash v23/env.sh qt30/studio31.py "$@"
