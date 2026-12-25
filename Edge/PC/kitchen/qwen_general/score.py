"""Offline scoring only. Model and simulator do not import this file."""
from pathlib import Path
import json,csv,statistics as st,math
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
cases=read('cases.json')
def target(c):
 t=[[x] if x!=None else [] for x in c['layout']]
 a=c['item'];i=c['layout'].index(a);j=c['layout'].index(c['base'])
 t[i]=[];t[j].append(a)
 return t,i+1,j+1
def check(c,truth,ans):
 t,i,j=target(c)
 xyz=truth['xyz']
 held=next((k for k,n in enumerate(truth['contact']) if n==2),None)
 name=['red','blue','green'][held] if held is not None else 'empty'
 goal=held is None and not truth['pose']
 for k,col in enumerate(t):
    for level,obj in enumerate(col):
        x,y,z=xyz[obj]
        goal=goal and math.hypot(x-.594,y-[-.57,-.19,.19,.57][k])<.025 and abs(z-(-.155+level*.16))<.005
 if goal:ref='done'
 elif held==c['item']:ref='put_'+str(j)
 elif held is not None:ref='put_'+str(c['layout'].index(held)+1)
 else:
    y=xyz[c['item']][1]
    ref='pick_'+str(1+min(range(4),key=lambda z:abs(y-(-.57+.38*z))))
 return dict(true_hand=name,true_goal=goal,reference=ref,hand_ok=ans['holding']==name,goal_ok=ans['satisfied']==goal,next_ok=ans['next']==ref)
def calc(c,folder,tag,x):
 r=x['response']
 ans=x.get('answer') or json.loads(r['choices'][0]['message']['content'])
 truth=read(folder/('truth'+tag[1:]+'.json'))
 t=r['timings']
 return dict(run=folder.name,step=tag,**ans,**check(c,truth,ans),ms=x['seconds']*1000,input_ms=t['prompt_ms'],decode_ms=t['predicted_ms'],tokens=t['predicted_n'],prefill=t['prompt_n'],cache=t['cache_n'])
def write(path,rows):
 if not rows:return
 with open(path,'w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def summarize(rows):
 if not rows:return {}
 out={k:round(st.mean(x[k] for x in rows),2) for k in ['ms','input_ms','decode_ms','tokens','prefill','cache']}
 return dict(n=len(rows),**out,**{k:sum(x[k] for x in rows) for k in ('hand_ok','goal_ok','next_ok')},joint=sum(x['hand_ok'] and x['goal_ok'] and x['next_ok'] for x in rows))
steps=[];runs=[];replays=[]
for mode in ['case','opt']:
 for i,c in enumerate(cases):
    d=Path(mode+str(i))
    if not (d/'result.json').exists():continue
    r=read(d/'result.json')
    assert r['initial']==c['layout'] and c['text']==r['goal']
    t,a,b=target(c)
    draft=r['draft']
    good=draft in [['pick_'+str(a),'put_'+str(b)],['pick_'+str(a),'put_'+str(b),'done']]
    e=r['end']
    placed=e['layout']==t and e['drift_mm']<1 and e['free'] and r['status']['height']=='high'
    rows=[calc(c,d,p.stem,read(p)) for p in sorted(d.glob('j*.json'))]
    steps.extend(rows)
    runs.append(dict(run=d.name,goal=c['text'],fault=c['drop'],injected=any('no motion' in y for x,y in r['actions']),plan_ok=good,placed=placed,complete=placed and r['last']=='done',last=r['last'],calls=len(rows),plan_s=read(d/'plan.json')['seconds'],judge_s=round(sum(x['ms'] for x in rows)/1000,3)))
 forMode=[x for x in runs if x['run'].startswith(mode)]
 print(mode,len(forMode),[sum(x[k] for x in forMode) for k in ['plan_ok','placed','complete','injected']],summarize([x for x in steps if x['run'].startswith(mode)]))
for j in range(4):
 group=[]
 for f in sorted(Path('replay').glob('*-'+str(j)+'.json')):
    x=read(f);src=Path(x['source'])
    a=calc(cases[int(src.parent.name[-1])],src.parent,src.name,x)
    group.append(dict(policy=j,**a))
 if group:print(j,summarize(group))
 replays.extend(group)
write('decisions.csv',steps);write('runs.csv',runs);write('paired.csv',replays)
