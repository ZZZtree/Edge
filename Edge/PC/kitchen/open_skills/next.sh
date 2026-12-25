while test -e /proc/90732 && ! grep -q '^State:.*Z' /proc/90732/status;do sleep 1;done
exec bash v23/env.sh mini/free1/contracts.py info0 info1 info2 photo1 photo2
