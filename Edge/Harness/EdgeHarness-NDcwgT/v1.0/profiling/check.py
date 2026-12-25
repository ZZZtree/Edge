"""Integrity and coverage checks for the recorded five-mode run."""
from pathlib import Path
import json,sys
from report import rows,report
base=Path(sys.argv[1] if len(sys.argv)>1 else 'measured')
data=report(base)
perf=json.loads((base/'metrics.json').read_text(encoding='utf8'))
jobs=rows(base/'requests.csv')
def check(valid,msg):
    if not valid:raise ValueError(msg)
check(len(jobs)==7290,'unexpected request count')
check(len(rows(base/'ledger.csv'))==10,'round count')
ref={r['id']:r['output'] for r in jobs if r['task']=='qwen' and r['mode']=='f'}
for m in 'bcfkt':
    s=data[m]
    check(s['online']['low']==s['online']['peak']==12,'online CPU count')
    for key in ['gpu_pct','process_cores','rss_mib','system_cpu_pct','emc_pct','watts']:
        check(s[key]['n']>=130, 'insufficient samples: '+key)
    check(s['free_mib']['n']>=65 and s['nvmap_mib']['n']>=30,'device coverage')
    check(s['nvmap_mib']['low']>0 and s['free_mib']['low']>0,'bad memory readings')
    check(not any(perf[m][k+'_diff'] for k in ['g1','yolox','vosk']),'periodic/ASR mismatch')
    diff=sum(r['output']!=ref[r['id']] for r in jobs if r['mode']==m and r['task']=='qwen')
    if m!='b':check(diff==0,'fixed-size block output mismatch')
    print(m,'token differences vs fixed-32:',diff)
print('PASS 7290 completions / 10 trials, CPU, GPU, memory, power coverage')
