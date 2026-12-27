from .state_brain import *
from .state_gate import Manager
from collections import Counter
import csv,numpy as np
def lines(name):return list(map(json.loads,(base/f'{name}.jsonl').open()))
def save(name,rows):
    with (base/f'{name}.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def benchmark():
    a=lines('answers')
    q={(x['seed'],x['side']):x for x in a if 'seed' in x}
    lang={(x['seed'],x['side']):x for x in lines('language')}
    assert len(q)==len(lang)==33
    out=[];times=[]
    for f in sorted((data/'temporal_v1/test').glob('*.json')):
        d=read(f);s=d['seed']
        for side in ['-1','1','0']:
            for mode in ['A0','A1','A2','A3','language']:
                m=Manager();reason='vision';n=0;guess='';path=[]
                if d['visible']:
                    nodes=d['plans'][side]['nodes']
                    guess=q[s,side]['answer']
                    if mode=='language':
                        guess=lang[s,side]['answer']
                        # Only magnitude supplied, direction inferred from text.
                        x,y=nodes[0]['dst'];u,v=nodes[1]['dst']
                        gap=abs(u-x)
                        nodes=[nodes[0],dict(parents=[0],dst=[x+(-gap if guess=='L' else gap),y+(285 if guess=='F' else 0)])]
                    start=time.perf_counter_ns()
                    order=m.order('A3' if mode=='language' else mode,d['rgb'],nodes,guess)
                    if mode=='A1':times.append((time.perf_counter_ns()-start)/1e6)
                    for k in order:
                        path.append(k);b=d['first'][str(k)]
                        n+=len(b['labels'])
                        if not b['ok']:reason='first';continue
                        reason=next(e['reason'] for e in d['episodes'] if e['k']==k and e['side']==int(side));break
                out.append(dict(seed=s,side=side,mode=mode,status=reason,first_previews=n,offsets='|'.join(str(k*30) for k in path),model=guess if mode not in ('A0','A1') else '',conflict=int(any(x['kind']=='conflict' for x in m.events))))
    save('branches',out)
    for name in ['A0','A1','A2','A3','language']:
        sub=[x for x in out if x['mode']==name]
        print(name,Counter(x['status'] for x in sub),sum(x['first_previews'] for x in sub),sum(x['conflict'] for x in sub))
    print('relation',sum(r['answer'][0]=={'-1':'L','1':'R','0':'F'}[s] for (_,s),r in q.items()))
    for i in range(4):
        print('style',i,Counter(x['answer']=={'-1':'L','1':'R','0':'F'}[s] for (_,s),x in lang.items() if x['style']==i))
    eff=lines('effects')
    print('pre/post',*[sum(x['answer'][i]==x['ref'][i] for x in eff) for i in range(2)])
    tests=[x for x in a if 'ref' in x];assert len(tests)==42
    # Independent structured input for each probe template, not parsed from the model response.
    probes_data=[(True,True,2,0),(True,True,28,0),(False,True,0,2),(True,False,0,0),(True,True,0,0),(True,True,0,3),(True,False,0,0)]
    results=[]
    for i,x in enumerate(tests):
        m=Manager();args=probes_data[i%7]
        ticket=m.ticket([])
        m.update('fact',*args);ticket=m.ticket(['fact'])
        rule=m.gate(ticket);assert x['ref']==rule
        results.append(dict(text=x['text'],expected=x['ref'],model=x['answer'],structured=rule,ms=x['ms']))
    save('events',results)
    print('model events',sum(x['expected']==x['model'] for x in results))
    for k,ms in [('geometry',times),('planning',[v['ms'] for v in q.values()][1:]),('feedback',[v['ms'] for v in tests])]:
        print(k,np.percentile(ms,[50,95]))
    m=Manager();m.update('a',True,True);token=m.ticket(['a'])
    m.update('b',True,False);assert m.gate(token)=='A'
    m.update('a',True,True);assert m.gate(token)=='B'
    m.update('a',True,False);assert m.gate(token)=='D'
    m.update('a',True,True,age=3);assert m.gate(token)=='C'
    assert m.gate(m.ticket(['unknown']))=='C'
    live=[]
    for p in sorted(base.glob('live_*.json')):
        d=read(p)
        for mode in ['A0','A1','A2','A3']:
            x=d['results'].get(mode,{})
            live.append(dict(seed=d['seed'],side=d['side'],mode=mode,status=x.get('status','vision'),gate=x.get('gate',''),offset=x.get('k',0)*30 if 'k' in x else '',previews=x.get('attempts',0)))
    if live:save('online',live)
    print('online',Counter((x['mode'],x['status']) for x in live))
if __name__=='__main__':benchmark()
