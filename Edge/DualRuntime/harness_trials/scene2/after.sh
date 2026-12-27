set -e
cd ~/Edge/DualRuntime
python3 "$W/holdout.py"
python3 "$W/audit.py" > "$W/audit.log"
cd "$W"
for script in paired pairval;do python3 $script.py;done
for tag in op val;do python3 score.py $tag >$tag.log;python3 metric.py $tag >>$tag.log;done
