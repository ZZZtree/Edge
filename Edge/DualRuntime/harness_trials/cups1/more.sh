set -e
for i in M N;do
 DUAL_STD_LOG=$C/$i.log DUAL_REQ_LOG=$C/$i.req python3 -u $C/run.py $i
done
