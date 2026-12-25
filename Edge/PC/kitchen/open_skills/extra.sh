while test -e /proc/91669 && ! grep -q '^State:.*Z' /proc/91669/status;do sleep 1;done
exec bash v23/env.sh mini/free1/holdout.py
