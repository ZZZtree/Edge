set -e
for k in "$@";do DUAL_STD_LOG=$C/$k.model DUAL_REQ_LOG=$C/$k.req python3 -u $C/test.py $k;done
