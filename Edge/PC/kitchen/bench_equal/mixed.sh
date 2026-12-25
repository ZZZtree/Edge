set -eu
while test -e /proc/83615 && ! grep -q '^State:.*Z' /proc/83615/status;do sleep 1;done
exec bash v23/env.sh bench_equal/mixed.py
