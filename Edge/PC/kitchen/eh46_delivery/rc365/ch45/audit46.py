"""Audit the 33.33 ms budget using original timestamps. No GPU required."""
from pathlib import Path
import csv,json,statistics as st,sys,hashlib
D=1000/30
def load(d,name):
 with (d/name).open(encoding='utf8') as f:
  for line in f:yield json.loads(line)
def avg(v):return round(st.mean(v),4) if v else None
def pct(v,p):
 if not v:return None
 w=sorted(v);z=(len(w)-1)*p/100;i=int(z)
 return round(w[i]+(w[min(i+1,len(w)-1)]-w[i])*(z-i),4)
def save(d,name,rows):
 with (d/name).open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.DictWriter(f,list(rows[0]));wr.writeheader();wr.writerows(rows)
def audit(d,single):
 m=json.loads((d/'manifest.json').read_text(encoding='utf8'));final=json.loads((d/'final.json').read_text(encoding='utf8'))
 for file,h in m['code'].items():
  if file.endswith('.so'):continue
  assert hashlib.sha256((Path(__file__).parent/file).read_bytes()).hexdigest()==h,file
 assert final['stats']['live']==final['details']['device']==final['details']['used']==0
 assert final['details']['alloc']==final['details']['release']
 rows=list(load(d,'trials.jsonl'));assert len(rows)==(12 if d.name.endswith('offset46') else 6 if single else 20)
 index={r['run_id']:r for r in rows}
 verified=set()
 for e in load(d,'events.jsonl'):
  tag=e['run_id'];r=index[tag]
  if e['event']=='ready' and e.get('model')=='yolox':
   key=(tag,e['frame_seq'],e['state'][0])
   assert key not in verified and len(e['result'])==3 and all(v==m['labels'][key[2]] for v in e['result'])
   verified.add(key)
 for r in rows:
  assert r['ok'] and r['match']
  assert r['stats']['live']==0 and r['stats']['granted']==r['stats']['returned']
  assert len(r['frames'])+r['skipped']==(125 if single else 250)
  if r['cap']:
   assert max(r['blocks'])==r['cap'] and len(r['commits'])==3
  else:assert not r['blocks']
  assert len(r['frames'])==r['calls']==len(r['records'])
  for f,record in zip(r['frames'],r['records']):
   assert (r['run_id'],f[0],f[1]) in verified
   assert record[:2]==[f[1],f[0]] and [x[-1] for x in record[2]]==[False,True,True]
 assert len(verified)==sum(len(r['frames']) for r in rows)
 return rows,m
def summary(rs,cam=None):
 cams=1 if rs[0]['group']=='solo' else 2
 denom=125*len(rs)*(cams if cam is None else 1)
 age=[];intervals=[];first=[];worst_streak=0
 for r in rs:
  for c in (range(cams) if cam is None else [cam]):
   f={x[0]:x[2] for x in r['frames'] if x[1]==c}
   age+=list(f.values());prev=None;streak=0
   for i in range(125):
    if f.get(i,1e6)>D:streak+=1
    else:streak=0
    worst_streak=max(worst_streak,streak)
    if i not in f:continue
    ready=(i*1_000_000_000//30)/1e6+f[i]
    if prev!=None:intervals.append(ready-prev)
    prev=ready
  if cams==2 and r['group']!='offset':
   a={x[0]:x[2] for x in r['frames'] if x[1]==0}
   first += [x[2]-a[x[0]] for x in r['frames'] if x[1]==1 and x[0] in a]
 late=sum(x>D for x in age);hit=len(age)-late
 ctrl=[x for r in rs for x in r['lag']];steady=[x for r in rs for x in r['lag'][100:]]
 blocks=sum(r['op']['blocks'] for r in rs)
 return dict(group=rs[0]['group'],tokens=rs[0]['cap'],cam='all' if cam is None else cam,n=len(rs),target=denom,processed=len(age),skipped=denom-len(age),late=late,ontime=hit,rate=round(100*hit/denom,3),avg_ms=avg(age),p50=pct(age,50),p95=pct(age,95),p99=pct(age,99),maximum=pct(age,100),streak=worst_streak,interval99=pct(intervals,99),intervalMax=pct(intervals,100),second_extra_avg=avg(first),control_n=len(ctrl),control99=pct(ctrl,99),control_late=sum(v>10 for v in ctrl),steady99=pct(steady,99),steady_late=sum(v>10 for v in steady),voice99=pct([x for r in rs for x in r['audio_ms']],99),prefill_block_ms=round(sum(r['op']['prefill_ns'] for r in rs)/blocks/1e6,3) if blocks else None,chain_ms=avg([r['wall'] for r in rs if r['wall']!=None]))
def main(out,use_solo):
 dual,m=audit(out,False);summary_rows=[];per=[];phases=[]
 groups=[[r for r in dual if r['cap']==k] for k in (0,16,32,64)]
 if use_solo:
  one,m1=audit(out.parent/'20261220-solo46',True)
  assert all(m[k]==m1[k] for k in ('images','model','vision','voice','power','governor','times'))
  groups.append(one)
 if use_solo:
  off,m2=audit(out.parent/'20261220-offset46',False)
  assert all(m[k]==m2[k] for k in ('images','model','vision','voice','power','governor','times'))
  groups += [[r for r in off if r['group']==k] for k in ('sync','offset')]
 for rs in groups:
  assert (len(rs)==6 and {r['index'] for r in rs}==set(m['indices'])) if rs[0]['cap'] else len(rs)==2
  summary_rows.append(summary(rs))
  for c in ([0] if rs[0]['group']=='solo' else [0,1]):
   summary_rows.append(summary(rs,c))
   for p in range(3):
    a=[x[2] for r in rs for x in r['frames'] if x[1]==c and x[4]==p]
    if a:phases.append(dict(group=rs[0]['group'],cap=rs[0]['cap'],cam=c,at_issue=('other','prefill','decode')[p],count=len(a),late=sum(x>D for x in a),rate=round(sum(x<=D for x in a)*100/len(a),3),p99=pct(a,99)))
  for r in rs:per.append(dict(run=r['run_id'],**summary([r])))
 save(out,'timing.csv',summary_rows);save(out,'per_trial.csv',per);save(out,'phase.csv',phases)
 for r in summary_rows:
  print(*(r[k] for k in ['group','tokens','cam','target','late','skipped','rate','avg_ms','p95','p99','maximum','interval99','prefill_block_ms','chain_ms','control_late']))
if __name__=='__main__':main(Path(sys.argv[1]),'--dual' not in sys.argv)

