"""Checks for the two published trials, including a mask control and response timing."""
import csv,hashlib
from pathlib import Path
from statistics import mean
from score import read,measure,need,write

root=Path(__file__).resolve().parent
for line in (root/'source.sha').read_text().splitlines():
    sha,file=line.split()
    need(hashlib.sha256((root/file).read_bytes()).hexdigest()==sha,file)
need((root/'experiments/inputs.sha').read_bytes()==(root/'repeat/inputs.sha').read_bytes(),'binary/input mismatch')
table=read(root/'combined/scores.csv')
need(len(table)==37,'trial count')
for r in table:
    d=root/r['batch']/r['trial']
    body=read(d/'body.csv')
    events=read(d/'events.csv')
    for tag,count in [('motor',300),('camera',182),('brain',1),('voice',2)]:
        jobs=[x for x in events if x['lane']==tag]
        need(len(jobs)+int(r[tag+'_skipped'])==count,'job counts')
        need(all(float(x['end_ms'])>=float(x['start_ms']) for x in jobs),'duration')
        if tag=='brain':
            n=int(r['blocks32'])*32+int(r['blocks64'])*64
            need(n==(0 if r['mode']=='b' else 512),'prompt length')
    need(int(r['repeat_matches'])==2,'ASR changes')
    need(float(r['lag_p99'])<2,'host lag')
    if r['mode']=='n':
        need(int(r['seen'])==0 and int(r['success'])==1,'blank scene')
    else:
        need(int(r['seen'])>0 and any(float(x['vx'])>0 for x in body),'never started')
        need(len(set(x['range'] for x in body))>20,'range stuck')
        need(len(set(x['score'] for x in body))>10,'camera stuck')
    if r['mode']=='a':
        need(int(r['emc_reads'])>0,'missing feedback')
results=[]
for k in 'bcfa':
    subset=[x for x in table if x['mode']==k]
    need(len(subset)==9,'unbalanced')
    for phase in ['650','1720','2020']:
        z=[float(r['error_cm']) for r in subset if r['phase']==phase]
        need(len(z)==3,'scenario count')
        results.append(dict(mode=k,phase_ms=phase,n=len(z),mean_abs_error_cm=mean(z),minimum_cm=min(z),maximum_cm=max(z)))
    print(k,'within final longitudinal tolerance of 5/10/15/16 cm',
           [sum(float(r['error_cm'])<=t for r in subset) for t in (5,10,15,16)])
write(root/'combined/scenarios.csv',results)
print('PASS input identity, timing, sensor variation, workloads, feedback and 37 trials')
