"""Simulation-only planner + durable cooperative execution batches."""
from .dual_tasks import nodes,Journal,LeaseManager,correct,lifted,require,grip
from .dual_offset import make,adapt,DATA,np,mj
from .bimanual_plan import Brain,ask
import re,json,time,sys,uuid

SPECIAL={'双抬':'together','左交右':'exchange','左稳后右扶':'dependent','左开后右存后左关':'drawer'}
def compile_plan(obs,code,text):
    if code=='停': raise ValueError('模型拒绝')
    if re.search('不要|别抓|停止|取消|禁止|红球|红色|杯子|黄色|放下|扔|摔|堆叠',text):
        raise ValueError('指令超出当前技能')
    if code in SPECIAL:
        if obs!=('左抽屉右绿罐' if SPECIAL[code]=='drawer' else '双把手杆'):raise ValueError('场景不符')
        if not (re.search('杆|棒|工件',text) if obs=='双把手杆' else '抽屉' in text):raise ValueError('目标不明')
        if '右手' in text and re.search('右手.*(?:交|递|传).*左手',text):raise ValueError('暂不支持反向交接')
        if re.search('交|递|传',text) and code!='左交右':raise ValueError('交接意图冲突')
        return [(label,fn,[0,1]) for label,fn in nodes(SPECIAL[code])]
    if not obs.startswith(('左蓝盒','左绿罐')): raise ValueError('场景不符')
    picks=re.split('[并后]',code)
    legal={'左'+obs[2]:0,'右'+obs[5]:1}
    if not all(k in legal for k in picks) or len(set(picks))!=len(picks):raise ValueError('手臂或目标冲突')
    if not re.search('抓|提|举|拿|抬|拾',text):raise ValueError('未识别提取动作')
    needed={k for k in '罐盒' if k in text}
    if re.search('两个都|两件都|全部',text):needed=set('罐盒')
    if needed!={p[1] for p in picks}:raise ValueError('目标集合不符')
    if len(picks)==1 and ('左右'[1-legal[code]]+'手') in text:raise ValueError('越侧')
    if len(picks)==2:
        if re.search('同时|一起|同步',text) and '并' not in code:raise ValueError('需要同步')
        if re.search('先|再|然后|依次',text) and ('后' not in code or text.find(picks[0][1])>text.find(picks[1][1])):raise ValueError('顺序冲突')
    def batch(group):return arm_batch(group,[legal[k] for k in group])
    return [batch(group.split('并')) for group in code.split('后')]

def arm_batch(group,hands):
    def execute(w):
        w.advance(hands)
        for j in hands:
            # Recheck the grasp between small adjustments. Stop at the first verified height.
            from .dual_drawer import move
            for trial in range(2):
                _,height,table=w.status()[j]
                if table or not grip(w,j) or not 80<=height<90: break
                w.events.append(dict(event='small_lift',arm=j,mm=height,tick=w.ticks))
                move(w,j,[0,0,min(0.005,(94-height)/1000)],210)
                for _ in range(210):w.step()
        for j in hands:require(lifted(w,j),'hold_failed_'+str(j))
    return ('+'.join(group),execute,hands)

def execute(w,steps,path):
    leases=LeaseManager()
    j=Journal(path/'journal.db')
    spec={}
    held=set()
    for label,_,hands in steps:
        spec[label]=dict(deps=list(spec)[-1:],arms=hands,parallel=label.split('+'))
    j.plan('motion',0,spec)
    try:
        for label,fn,hands in steps:
            rev,ready=j.ready('motion')
            require(label in ready,'dependency')
            ticket=j.start('motion',rev,label)
            error=None
            try:
                require(leases.acquire_all('motion',('left','right','shared'))[0],'busy')
                if held:
                    require(all(lifted(w,k) for k in held),'stale_hold')
                    def monitor(b):
                        for k in held:
                            require(not b.tail[-1][1][k] and any(q[0][k]==3 for q in b.tail[-25:]),'lost_first')
                    w.monitor=monitor
                fn(w)
                if not (w.joined or w.drawer):
                    for k in sorted(held):
                        height=w.status()[k][1]
                        if grip(w,k) and 70<=height<90 and not w.status()[k][2]:
                            from .dual_drawer import move
                            w.events.append(dict(event='recover_prior',arm=k,mm=height,tick=w.ticks))
                            move(w,k,[0,0,(102-height)/1000],490)
                            for _ in range(210):w.step()
                    held.update(hands)
                    require(all(lifted(w,k) for k in held),'final_hold')
            except RuntimeError as e:error=str(e)
            finally:
                w.monitor=None
            ev=dict(node=label,tick=w.ticks,error=error,status=w.status())
            w.events.append(ev)
            j.finish('motion',ticket,label,error is None,ev)
            if error:raise RuntimeError(error)
    finally:
        leases.release('motion',confirm=True)
        j.close()

def run(brain,kind,seed,text,base,retarget=True,span=30,notify=lambda a:None,free=False):
    w,obs,shift=make(kind,seed,span)
    path=base/uuid.uuid4().hex[:12]
    path.mkdir(parents=True)
    r=dict(free=free,run=path.name,kind=kind,seed=seed,text=text,obs=obs,shift=shift,retarget=retarget,span=span,ok=False)
    start=time.monotonic()
    try:
        code,r['infer_s']=ask(brain,obs,text,free=free)
        r['raw']=code
        steps=compile_plan(obs,code,text)
        r['dag']=[dict(id=k,arms=h,deps=[steps[i-1][0]] if i else []) for i,(k,_,h) in enumerate(steps)]
        notify(dict(plan=code,dag=r['dag']))
        if kind=='pair' and retarget:adapt(w,shift)
        execute(w,steps,path)
        r['ok']=True
    except (RuntimeError,ValueError) as e:r['error']=str(e)
    r.update(wall_s=round(time.monotonic()-start,3),sim_s=round(w.ticks*w.dt,3),events=w.events,status=w.status())
    np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
    (path/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    return r

def test(base):
    base.mkdir(exist_ok=False)
    b=Brain()
    try:
        tests=[]
        for n in range(20,32):
            for enabled in [bool(n%2),not n%2]:
                tests.append(('pair',n,['同时抓起绿罐和蓝盒','蓝盒和绿罐一起提起来','两件都拿起来'][n%3],enabled))
        tests+= [('pair',n,t,True) for n,t in enumerate(['把罐子拿起来','帮我提起蓝盒','先抓蓝盒再提绿罐','先拿起罐子然后提起盒子','拿起红球','不要抓取绿罐','将蓝盒和绿罐同时举起','只抓绿罐'],40)]
        tests += [('bar',0,t,True) for t in ['两只手一起把杆抬高','把杆从左手传给右手','左手先抓稳杆，再让右手协助抬起']]
        tests.append(('drawer',0,'把绿罐收入抽屉再关上',True))
        for args in tests:
            r=run(b,*args[:3],base,args[3])
            print(r['seed'],r['obs'],r['text'],r.get('raw'),r['retarget'],r.get('error','OK'),flush=True)
            with (base/'records.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
    finally:b.close()
if __name__=='__main__':test(DATA/sys.argv[1])
