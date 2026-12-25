set -eo pipefail
export project=$HOME/portable
cd ~/EdgeHarness-NDcwgT/v2.2-pool
exec 9>"$project/results/worker.lock"
flock -n 9 || exit 2
python3 -c 'import json,os
for i,l in enumerate(open(os.environ["project"]+"/results/brain3/language.jsonl")):print(json.dumps(dict(id=i,text=json.loads(l)["text"])))' |bash v23/env.sh "$project/bus_orin_plan.py"
