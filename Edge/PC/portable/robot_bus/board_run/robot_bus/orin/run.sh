set -e
./orin/ipc
for m in 0 1 2 3 3 2 1 0;do ./orin/ipc $m;done
cd ..
python3 -u robot_bus/orin/check.py >robot_bus/orin/replay.jsonl
