set -eu
for pair in live2:0 live3:3;do
 name=${pair%:*}
 AHEAD=${pair#*:} python3 v24/monitor.py "$name" paced &
 pid=$!
 python3 v24/demo.py "$name" >"v24/$name.demo"
 wait "$pid"
done
