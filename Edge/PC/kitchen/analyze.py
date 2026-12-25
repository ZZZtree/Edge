import json,csv,statistics as st
from pathlib import Path
root=Path(__file__).parent
def read(p):return json.loads(p.read_text(encoding="utf8"))
rows=[]
for p in sorted(root.glob('cl0?')):
 for s in read(p/'config.json')['scenes']:
  for m in 'XG':
   f=p/f"{s['seed']}-{m}.json"
   if not f.exists():continue
   a=read(f)
   if len(a['steps'])<2:continue
   b,c=a['steps'][:2]
   tea=next(t for t in a['steps'] if t.get('item')==2)
   assert len(a['steps'])==4 or not a['steps'][-1]['ok']
   e=a['events'][0]
   rows.append(dict(batch=p.name,seed=s['seed'],mode=m,mu=round(s['mu'],4),tea_slot=s['layout'].index(2),hidden=str(a['hidden']),opening=b['opening'],contacts=b['both_steps'],redirect=e['redirect'],plan_ms=e['plan_ms'],first_item=c['item'],first_dest=c['dst'],tea_err=tea['err'],tea_xyz=str(tea['xyz']),control_p99=st.mean(t['control_p99'] for t in a['steps']),steps=len(a['steps']),ok=a['ok']))
with (root/'pairs.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
for r in rows:
 if r['mode']=='G':print(*r.values())
for batches in [['cl01','cl02'],['cl03'],['cl01','cl02','cl03']]:
 for m in 'XG':
  def data(name):
   return [r for d in batches for r in csv.DictReader((root/d/(name+'.csv')).open(encoding='utf-8-sig')) if r['trial'].endswith(m)]
  a=[r for r in rows if r['mode']==m and r['batch'] in batches]
  if not a:continue
  v=data('frames');l=data('language');u=data('runtime')
  ms=lambda t,x,y:[1000*(float(r[x])-float(r[y])) for r in t]
  h=ms(v,'end','due')
  assert len(v)==300*sum(r['steps'] for r in a) and len(l)==3*sum(r['steps'] for r in a)
  print('control',st.mean(r['control_p99'] for r in a),'frame service',st.mean(ms(v,'end','start')),'before start',st.mean(ms(v,'start','due')))
  print(len(batches),m,len(a),sum(r['ok'] for r in a),sum(r['redirect'] for r in a),len(v),len(l),*[round(x,3) for x in (st.quantiles(h,n=100,method='inclusive')[-1],st.mean(ms(l,'first','sent')),st.mean(ms(l,'end','sent')),st.mean(ms([r for r in l if r['trial'].endswith('1-'+m) and r['index']=='1'],'first','sent')),st.median(r['plan_ms'] for r in a),*[sum(int(r[k]) for r in u) for k in ['granted','returned','copied_bytes']])])

for x in rows:
 if x['mode']=='X':
  g=next(y for y in rows if y['mode']=='G' and y['seed']==x['seed'])
  assert all(x[k]==g[k] for k in x if k not in ('mode','plan_ms','control_p99'))
  for m in 'XG':
   a=read(root/x['batch']/f"{x['seed']}-{m}.json")
   e,=a['events']
   assert e['tick']==700 and e['previous']==1 and e['target']==2 and e['discarded']!=e['new']
   assert e['new'][0]==[x['first_item'],x['first_dest']]
   assert all(t['dst']==2 for t in a['steps'] if t.get('item')==2)
print('verified pairs',len(rows)//2)
