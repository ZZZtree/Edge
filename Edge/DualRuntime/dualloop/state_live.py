"""Live paired simulation, share exactly identical physical branches."""
from .future_zone import *
from .state_gate import Manager
from .state_brain import base,setup,plan,feedback
def run(b,s):
    cool();w,_=init(s);rig=ColorRig(w);net=Actor(ROOT)
    try:
        im=detect(frame(w,rig),partial=True)
        obs=[vars(im[h][0]) for h in ('orange','green') if len(im[h])==1]
        states={}
        for side in (-1,1):
            nodes=[asdict(n) for n in dag(s,side)]
            row=dict(seed=s,side=side,nodes=nodes,obs=obs,results={})
            if len(obs)==2:
                answer=plan(b,obs,nodes);row['plan']=answer;branches={}
                for mode in ('A0','A1','A2','A3'):
                    manager=Manager()
                    order=manager.order(mode,obs,nodes,answer['answer'])
                    r=dict(order=order,status='no_plan',attempts=0)
                    for k in order:
                        if k not in states:
                            z=clone(w);dst=nodes[0]['dst']
                            first=act(z,net,SimpleNamespace(**obs[0]),0,dst,(dst[0]+30*k,dst[1]))
                            states[k]=(first,z)
                        first,z=states[k];r['attempts']+=len(first['labels'])
                        if not first['ok']:r['status']='first';continue
                        r['k']=k
                        if k not in branches:
                            v=detect(frame(z,rig),partial=True)['green']
                            branches[k]=dict(green=vars(v[0]) if len(v)==1 else None)
                        branch=branches[k];v=branch['green']
                        delta=float(np.hypot(v['x']-obs[1]['x'],v['y']-obs[1]['y'])) if v else 0.
                        manager.update('orange',True,True);manager.update('green',bool(v),True,delta)
                        manager.update('hand',True,True)
                        ticket=manager.ticket(['orange','green','hand'])
                        if mode=='A2':
                            text='橙件已放稳，手空闲。下一步抓绿色物体，位置误差限5毫米。'+(f'新观测相对原抓点偏移{delta:.1f}毫米。' if v else '无新鲜观测。')
                            r['feedback']=feedback(b,text);gate=r['feedback']['answer']
                        elif mode=='A0':gate='A'
                        else:gate=manager.gate(ticket)
                        r.update(gate=gate,delta=delta)
                        if not v or gate not in ('A','B'):r['status']='blocked';break
                        point=v if gate=='B' or mode=='A0' else obs[1]
                        key='new' if point is v else 'old'
                        if key not in branch:
                            zz=clone(z);goal=nodes[1]['dst']
                            second=act(zz,net,SimpleNamespace(**point),1,goal,goal)
                            err=float(np.linalg.norm(zz.d.body(items[0]).xpos[:2]*1000-nodes[0]['dst']))
                            branch[key]='second' if not second['ok'] else 'ok' if err<=45 else 'displaced'
                        r['status']=branch[key];break
                    r['events']=manager.events;row['results'][mode]=r
            (base/f'live_{s}_{side}.json').write_text(json.dumps(row))
            print(s,side,[r['status'] for r in row['results'].values()],flush=True)
    finally:rig.rr.close()
if __name__=='__main__':
    from types import SimpleNamespace
    b=setup('online')
    try:
        for s in range(17400,17404):run(b,s)
    finally:b.close()
