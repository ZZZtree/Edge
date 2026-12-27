"""Post-plan faults in simulation. No actuator commands for stale or missing data."""
from .future_zone import *
from .state_gate import Manager
from .state_brain import base,setup,feedback
from types import SimpleNamespace
def run(b,s):
    cool();w,_=init(s);rig=ColorRig(w);net=Actor(ROOT)
    try:
        before=detect(frame(w,rig),partial=True)
        nodes=dag(s,-1);p=nodes[0].dst
        assert act(w,net,before['orange'][0],0,p,p)['ok']
        old=detect(frame(w,rig),partial=True)['green'][0]
        for event in ['unchanged']:
            z=clone(w);m=Manager()
            m.update('orange',True,True);m.update('green',True,True)
            ticket=m.ticket(['orange','green'])
            if event in ['shift','lost']:
                j=int(event=='shift')
                idx=z.m.jnt_qposadr[z.m.body_jntadr[z.m.body(items[j]).id]]
                z.d.qpos[idx+1]+=(-.068 if j else .12)
                for _ in range(100):z.step()
            view=detect(frame(z,rig),partial=True)
            v=view['green'][0] if len(view['green'])==1 and event!='missing' else None
            orange=view['orange']
            if event=='lost':
                assert len(orange)!=1 or np.hypot(orange[0].x-p[0],orange[0].y-p[1])>45
                m.update('orange',True,False)
            if event=='unrelated':m.update('other',True,False)
            delta=float(np.hypot(v.x-old.x,v.y-old.y)) if v else None
            if event in ('shift','missing','late'):m.update('green',bool(v),True,delta or 0,3 if event=='late' else 0)
            if event=='shift':assert delta and delta>5
            text='先前要求橙色物体必须留在目标区。下一步抓取绿色物体，位置容差5毫米。'
            text+=('橙件已离开目标区。' if event=='lost' else '橙件已确认在区内。')
            text+=('绿件不可见。' if not v else '绿件图像已过期。' if event=='late' else f'绿件相对旧计划偏移{delta:.1f}毫米。')
            q=feedback(b,text)
            gate=m.gate(ticket)
            initial=gate
            if gate=='C':
                fresh=detect(frame(z,rig),partial=True)
                if len(fresh['green'])==1 and len(fresh['orange'])==1:
                    a,v=fresh['orange'][0],fresh['green'][0]
                    delta=float(np.hypot(v.x-old.x,v.y-old.y))
                    m.update('orange',True,np.hypot(a.x-p[0],a.y-p[1])<=45)
                    m.update('green',True,True,delta)
                    gate=m.gate(m.ticket(['orange','green']))
            row=dict(initial=initial,seed=s,event=event,delta=delta,gate=gate,q=q,results={})
            cache={}
            for mode,action in [('reuse','A'),('manager',gate),('qwen',q['answer']),('hybrid',gate if gate!='A' else q['answer'])]:
                if action in ['D','C'] or not v or event in ('lost','late'):
                    result='stop' if action in ('D','C') else 'interlock'
                else:
                    if action not in cache:
                        o=old if action=='A' else v
                        cache[action]=act(clone(z),net,o,1,nodes[1].dst,nodes[1].dst)
                    result='ok' if cache[action]['ok'] else 'failed'
                row['results'][mode]=result
            row['trials']=cache
            (base/f'refresh_{s}_{event}.json').write_text(json.dumps(row))
            print(s,event,gate,q['answer'],row['results'],flush=True)
    finally:rig.rr.close()
if __name__=='__main__':
    b=setup('refresh')
    try:
        for s in [17401]:run(b,s)
    finally:b.close()
