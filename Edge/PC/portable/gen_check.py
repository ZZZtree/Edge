from gen_policy import *
rules=build()
rows=load('known')+load('novel')
t=[json.loads(l) for l in (dest/'timing.jsonl').read_text().splitlines()]
assert len(t)==40
for m in ['base','rsi']:
 a=[x for x in t if x['mode']==m]
 print(m,len(a),sum(len(x['order']) for x in a),sum(x['ok'] for x in a),st.mean(x['ms'] for x in a),st.median(x['ms'] for x in a))
 for x in a:
  r=next(r for r in rows if r['seed']==x['seed'])
  y=play(r,rules,m)
  assert y['order']==x['order'] and y['win']==x['ok']
for r in rows:
 o=r['options']
 first=next(iter(o.values()))['sensor']
 assert first and all(v['sensor']==first for v in o.values())
 assert first['flat'] != r['pose'][1]
 keys=list(o)
 if '2' in keys and not -8<=first['yaw']<=19:keys=['2']+[k for k in keys if k!='2']
 assert keys==rank(first,list(o),rules,'rsi')
print('100% agreement with conditional clipping')
print('cost by first failure',[(m,st.median([q['cost'] for r in rows for q in r['options'].values() if q['reason'].startswith(m)])) for m in ['IK','ok']])
print('all IK',sum(all(x['reason'].startswith('IK') for x in r['options'].values()) for r in rows))
print('hard IK',sum(all(x['reason'].startswith('IK') for x in r['options'].values()) for r in rows if not r['pose'][1] and abs(r['pose'][2])>=60))
