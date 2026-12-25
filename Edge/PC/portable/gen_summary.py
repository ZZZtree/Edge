from gen_policy import *
rules=json.loads((dest/'policy.json').read_text())
rows=load('known')+load('novel')
assert len({r['seed'] for r in rows+load('learn')+load('gate')})==200
print('options',sum(len(r['options']) for phase in ['learn','gate','known','novel'] for r in load(phase)))
def summarize(rs):
 a=[]
 for mode in ('base','rsi','always'):
  v=[play(r,rules,mode) for r in rs]
  a.append([sum(x[k] for x in v) for k in ('first','win','tries','false')])
 return a
for key,group in [('all',rows),('known',rows[:50]),('novel',rows[50:]),('flat',[r for r in rows if not r['pose'][1]]),('upright',[r for r in rows if r['pose'][1]]),('steep',[r for r in rows if not r['pose'][1] and abs(r['pose'][2])>=60])]+[(i,[x for x in rows if x['i']==i]) for i in sorted(set(r['i'] for r in rows))]:
 print(key,len(group),summarize(group))
a=[r for r in rows if play(r,rules,'base')['order'][0]!=play(r,rules,'rsi')['order'][0]]
print('changed',len(a),collections.Counter((x['options']['0']['reason'].split('_')[0],x['options']['2']['reason'].split('_')[0]) for x in a))
print('delta',collections.Counter(play(r,rules,'rsi')['first']-play(r,rules,'base')['first'] for r in rows))
print('diff',sum(play(r,rules,'rsi')['order']!=play(r,rules,'always')['order'] for r in rows))
print('false',[(x['seed'],x['i'],x['pose'],x['options'][play(x,rules,'rsi')['order'][-1]]['delta']) for x in rows if play(x,rules,'rsi')['false']])
print('missing',[(r['seed'],choice(r)) for r in rows if r['pose'][1]==(choice(r)!='upright')])
with (dest/'pairs.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['组','种子','直径','高度','直立','角度','偏移X','偏移Y','感知分组','原始首选','经验首选','规则首选','原始预演次数','经验预演次数','原始最终通过','经验最终通过','经验误放','候选结果'])
 for x in rows:
  b,r,h=[play(x,rules,m) for m in ('base','rsi','always')]
  w.writerow([x['phase'],x['seed'],*x['dim'],*x['pose'][1:],choice(x),b['first'],r['first'],h['first'],b['tries'],r['tries'],b['win'],r['win'],r['false'],str({k:z['reason'] for k,z in x['options'].items()})])
