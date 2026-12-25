while test -e /proc/90965 && ! grep -q '^State:.*Z' /proc/90965/status;do sleep 1;done
exec bash v23/env.sh mini/free1/bounded.py safe0 safe1 safe2 blind1 blind2
