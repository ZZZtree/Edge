set -e
cd "$R"
until [ $(wc -l <paired.jsonl) -ge 18 ];do sleep 2;done
sleep 3
sed "s/cases=\[.*/cases=['D32','H32','D16','H16']/;s/test(mode,interval,24,2)/test(mode,interval,32,2)/" bench.py >pressure.py
sed 's/bench.py/pressure.py/' run.sh >press.sh
bash press.sh pressure 3 60
