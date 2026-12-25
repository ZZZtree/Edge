set -eu
while test -e /proc/119067 && ! grep -q '^State:.*Z' /proc/119067/status;do sleep 1;done
test "$(wc -l <pressure_runs.jsonl)" = 8
cp pressure_runs.jsonl pressure_legacy.jsonl
bash pressure_build.sh
cd ..
bash v23/env.sh rc365/pressure.py >rc365/pressure_fixed.log 2>&1
