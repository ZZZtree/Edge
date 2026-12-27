import json,csv
from pathlib import Path
C=Path(__file__).parent
def assess():
 cases=list(map(json.loads,open(C/'games.jsonl')))+list(map(json.loads,open(C/'stress.jsonl')))
 alerts=[]
 for x in cases:
  # Calibrated on 71px slot spacing. Invalidate if motion exceeds half the spacing.
  p=x['pixels'];bound=min(b-a for a,b in zip(p,p[1:]))/2
  ambiguous=x['lost'] or x['peak']>=bound
  good=x['order'].index(x['seen'])+1==x['correct']
  alerts.append(dict(group='stress' if x['j']>=200 else x['group'],j=x['j'],reject=int(ambiguous),tracked=int(good),peak=x['peak'],limit=round(bound,2)))
 with open(C/'guard.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=alerts[0]);w.writeheader();w.writerows(alerts)
 for g in dict.fromkeys(r['group'] for r in alerts):
  z=[r for r in alerts if r['group']==g]
  print(g,len(z),sum(r['tracked'] for r in z),sum(r['reject'] for r in z))
if __name__=='__main__':assess()
