set -eu
cd "$(dirname "$0")"
while test -e /proc/111890 && ! grep -q '^State:.*Z' /proc/111890/status;do sleep 2;done
bash build_live.sh >build_native.log 2>&1
cd ..
bash v23/env.sh rc365/native_bench.py >rc365/native_bench.log 2>&1
bash v23/env.sh rc365/chunk_live.py >rc365/chunk_live.log 2>&1
