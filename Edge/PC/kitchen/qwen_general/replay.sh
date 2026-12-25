while test -e /proc/93667 && ! grep -q '^State:.*Z' /proc/93667/status;do sleep 1;done
exec bash v23/env.sh mini/general/replay.py
