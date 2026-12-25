while test -e /proc/93319 && ! grep -q '^State:.*Z' /proc/93319/status;do sleep 1;done
exec bash v23/env.sh mini/general/runopt.py
