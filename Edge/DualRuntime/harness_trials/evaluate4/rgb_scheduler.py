"""EdgeHarness Engine adapter. Immutable image estimates -> DAG -> one physics writer."""
import time,cv2,numpy as np
from graphlib import TopologicalSorter
from .rgb_actions import prepare
from .color_perception import mask,detect
from .engine import Engine,Order
from .dual_tasks import LeaseManager

def compile_graph(obs,rules,scope='full'):
    graph={};resource={};last={}
    # Local targets first, ordered from near to far on each side.
    for k,o in sorted(obs.items(),key=lambda t:(t[1].hue=='orange',t[1].x)):
        src='left' if o.y>0 else 'right'
        dst=rules[o.hue]
        if scope in ('left','right') and (o.hue=='orange' or src!=scope):continue
        if scope=='local' and o.hue=='orange':continue
        if dst=='swap':dst='right' if src=='left' else 'left'
        cross=src!=dst
        if cross!=(o.hue=='orange'):raise ValueError('unsupported skill')
        arms=('left','right','shared') if cross else (src,)
        graph[k]=set(last[a] for a in arms if a in last)
        resource[k]=arms
        for a in arms:last[a]=k
    sorter=TopologicalSorter(graph);sorter.prepare()
    levels=[]
    while sorter.is_active():
        batch=tuple(sorted(sorter.get_ready()))
        levels.append(batch);sorter.done(*batch)
    return levels,resource,{k:sorted(v) for k,v in graph.items()}

def edge(im,row,stage,prior):
    strip=slice(500,530) if row>310 and stage in ('grip','probe','back') else slice(455,505)
    m=mask(im,'orange')[:,strip].sum(1)>(16 if strip.start==500 else 22)
    v=np.flatnonzero(m)
    ends=[float(a[-1]) for a in np.split(v,np.where(np.diff(v)>1)[0]+1) if len(a)>5]
    predicted=prior if prior is not None else row+16-(0 if stage=='table' else 50)
    if not ends:raise ValueError('no visible rod')
    return min(ends,key=lambda x:abs(x-predicted))

class Lane(Engine):
    def plan(self):
        while (c:=self.waiting.get()) is not None:
            try:
                c.check();t=time.monotonic()
                c.batch=tuple(c.order.text.split(','))
                c.batch=tuple(c.batch)
                self.emit(c.id,'prepare',batch=c.batch,during=self.state.phase)
                c.paths=prepare(self.kin,c.batch,self.obs)
                c.check()
                self.emit(c.id,'prepared',cost_ms=round(1000*(time.monotonic()-t),2))
                self.ready.put(c)
            except Exception as e:self.finish(c,str(e))
        self.ready.put(None)

def schedule(player,obs,snap,record,prefetch=True,double=True,scope='full',rules=None,fault='',**kw):
    rules=rules or dict(blue='left',green='right',orange='swap')
    levels,resources,record['graph']=compile_graph(obs,rules,scope)
    if kw.get('two_chains'):
        graph=record['graph']
        if set(graph)!={f'p{i}{j}' for i in range(4) for j in range(2)}|{'t0','t1'}:raise ValueError('ten items required')
        for i in (0,2):
            for side in (0,1):graph[f'p{i}{side}']=[]
            graph[f't{i//2}']=[f'p{i+1}0',f'p{i+1}1']
    life=None
    if kw.get('object_life',False):
        from .rgb_lifecycle import Life
        life=Life(record['graph'],obs,kw.get('object_reads',{}),getattr(player.robot,'stations',(435,575)),record)
        if kw.get('object_reads') or kw.get('two_chains'):
            sorter=TopologicalSorter(record['graph']);sorter.prepare();levels=[]
            while sorter.is_active():
                layer=tuple(sorted(sorter.get_ready()));levels.append(layer);sorter.done(*layer)
    initial=player.q.copy()
    from .rgb_repair import Repair,confirm
    import os
    repair=Repair(kw.get('recovery',os.getenv('RGB_RECOVERY','full')),record)
    lease=LeaseManager()
    from .rgb_frontier import Frontier
    dag=Frontier(record['graph'],kw.get('dynamic',os.getenv('RGB_DYNAMIC_DAG','1')=='1'),record)
    if kw.get('two_chains') or life:dag.resources=resources
    if life and kw.get('two_chains'):prefetch=False
    dag.immediate=kw.get('immediate',False)
    judge=kw.get('evaluator')
    if judge is not None:
        record['expectations']=judge.bind(record['graph'],obs)
        record['evaluations']=judge.log
        if tuple(getattr(player.robot,'stations',(435,575)))!=(435,575):
            raise ValueError('evaluator requires calibrated six-object layout')
    done=dag.done;record['levels']=levels;record['vision']=[]
    def motion(c):
        c.check()
        if c.order.width!=dag.version:
            c.emit('discard_stale',batch=c.batch)
            return dict(ok=True,discarded=True)
        player.control=c
        if not all(set(record['graph'][k])<=done for k in c.batch):raise ValueError('stale dependency')
        k=c.batch[0];o=obs[k];hist={};cache={}
        required=tuple(a for key in c.batch for a in resources[key])
        if not lease.acquire_all('rgb',required)[0]:raise ValueError('lease')
        def evaluate(name,stage,views):
            item=obs[name]
            gx=(435,575)[int(name[1])]
            def assess(label,v):
                c.check()
                return judge.observe(name,label,v,item,gx,dag.version,record['graph'][name],player.n)
            event=assess(stage,views)
            if stage=='done' and event['status']!='FAILED':
                for _ in range(2):
                    player.wait(120)
                    event=assess('verify',snap(name+'_verify'))
                    if event['status'] in ('SUCCESS','FAILED'):break
            if stage=='done' and event['status'] not in ('SUCCESS','FAILED'):
                raise ValueError('evaluator withheld '+name+' '+event['reason'])
            return event['status']
        def watch(stage):
            c.phase(stage)
            ims=snap(k+'_'+stage)
            if fault=='black' and stage=='grip':ims=tuple(np.zeros_like(a) for a in ims)
            if judge and o.hue!='orange' and stage!='done':
                for key in c.batch:
                    if evaluate(key,stage,ims)=='UNKNOWN':raise ValueError('missing or stale RGB '+stage)
            if any(im.std()<2 for im in ims):
                if judge and stage=='done' and o.hue!='orange':
                    for key in c.batch:evaluate(key,stage,ims)
                raise ValueError('missing RGB '+stage)
            if life and stage in ('lift','alone'):
                for key in c.batch:life.set(key,'HOLD_EXPECTED',player.n)
            entry=dict(node=k,stage=stage)
            record['vision'].append(entry)
            if o.hue!='orange' and stage=='done':
                # Verify a matching color region at each commanded goal, without a physics query.
                for name in c.batch:
                    item=obs[name]
                    gx=getattr(player.robot,'stations',(435,575))[int(name[1])]-25.43
                    d=(gx+503)*.70710678
                    u=int(480-np.sign(item.y)*545*436.5/d)
                    v=int(300+(503-gx)*.70710678*436.5/d)
                    radius=14 if kw.get('two_chains') else 40
                    count=int(mask(ims[0],item.hue)[v-radius:v+radius,u-48:u+48].sum())
                    entry[name]=count
                    evaluation=evaluate(name,stage,ims) if judge else None
                    if count<500 or evaluation=='FAILED':
                        reason='missing at destination '+name
                        if repair.mode!='full':raise ValueError(reason)
                        started=False
                        def replace():
                            nonlocal started
                            # Arm and region remain leased to this batch. Never replay its successful peer.
                            frames=snap(name+'_locate')
                            if any(im.std()<2 for im in frames):return False
                            if fault in ('occluded','persistent') and name=='p00':
                                return False  # fault injection: no usable localization during immediate repair
                            candidates=[a for a in detect(frames[0],partial=True)[item.hue]
                                        if np.hypot(a.x-item.x,a.y-item.y)<40
                                        and abs(a.length-item.length)<18 and abs(a.diameter-item.diameter)<7]
                            if len(candidates)!=1:return False
                            c.check()
                            plan=prepare(player.robot,(name,),{name:candidates[0]})
                            c.emit('repair_plan',key=name,steps=['pick','carry','release','verify'])
                            def inspect(phase):
                                c.check()
                                views=snap(name+'_fix'+phase)
                                if any(im.std()<2 for im in views):raise ValueError('missing repair RGB')
                                if judge:
                                    result=evaluate(name,phase,views)
                                    if phase=='done' and result!='SUCCESS':raise ValueError('repair unverified '+name)
                                if phase=='done':
                                    entry[name+'_fixed']=int(mask(views[0],item.hue)[v-radius:v+radius,u-48:u+48].sum())
                            started=True
                            player.pair(plan,inspect)
                            return entry[name+'_fixed']>=500
                        try:repair.insert(c,name,reason,[('repick',replace)])
                        except ValueError as exc:
                            if str(exc)!=reason or started:raise
                            dag.defer(name,reason)
                            snap(name+'_suspend')
            if o.hue=='orange' and stage=='done' and repair.mode=='full':
                from .rgb_repair import landing
                entry['landing']=landing(ims[0],k)
                if not entry['landing']:
                    def settle():
                        player.wait(300)
                        return landing(snap(k+'_settle')[0],k)
                    repair.insert(c,k,'unverified landing '+k,[('settle',settle)])
            if o.hue!='orange' or stage=='done':return
            prior=list(hist.values())[-1] if hist and stage!='lift' else None
            y=edge(ims[0],o.row,stage,prior)
            hist[stage]=entry['row']=y
            wrist=ims[1 if o.y<0 else 2]
            if stage=='open':cache['open']=wrist
            if stage=='grip':cache['diff']=entry['wrist_change']=float(cv2.absdiff(wrist,cache['open']).mean())
            if stage=='back':
                    if cache['diff']<2 or hist['grip']-hist['probe']<1 or y-hist['probe']<1 or abs(y-hist['grip'])>7:
                        if repair.mode!='full' or cache['diff']<2:raise ValueError('unconfirmed transfer '+k)
                        def reprobe():
                            src,a,b,_=c.paths[k]
                            dst=1-src
                            vals=[]
                            for start,end,label in [(120,138,'up'),(138,120,'return')]:
                                player.move({dst:(b,start,end)},300)
                                im=snap(k+'_'+label)
                                if any(v.std()<2 for v in im):return False
                                vals.append(edge(im[0],o.row,'probe',y))
                            entry['reprobe']=vals
                            return y-vals[0]>=2 and vals[1]-vals[0]>=2 and abs(vals[1]-y)<=6 and hist['table']-vals[1]>=16
                        repair.insert(c,k,'unconfirmed transfer '+k,[('reprobe',reprobe)])
            if stage not in ('table',) and hist['table']-y<16:raise ValueError('lift lost '+k)
            if stage=='carry' and kw.get('servo',True):
                # Vertical image motion is ambiguous; use a deadband and cap the correction.
                delta=y-hist['back']
                entry['correction_mm']=float(np.clip(delta*.7,-15,15)) if abs(delta)>15 else 0.
                return entry['correction_mm']
            if stage=='aligned' and abs(y-hist['back'])>abs(hist['carry']-hist['back'])+12:
                raise ValueError('residual increased '+k)
        try:
            c.phase('recheck')
            if o.hue=='orange' and any(obs[key].hue=='orange' for key in done):
                from .rod_trial import mirror
                player.blend({0:initial[0,:7],1:mirror(initial[1,:7])},1100)
                player.wait(120)
                c.emit('clear_view')
            returning=k in dag.retried
            views=snap(k+('_resume' if returning else '_recheck'))
            if any(im.std()<2 for im in views):raise ValueError('missing RGB recheck')
            if life:
                views=life.gate(c,dag,player,snap,views)
                if views is None:return dict(ok=True,deferred=True)
                if any(im.std()<2 for im in views):raise ValueError('missing RGB after gate')
            current=views[0]
            if returning and fault=='persistent':raise ValueError('persistent localization failure '+k)
            fresh=detect(current,partial=True)
            updates={}
            for name in c.batch:
                ref=obs[name]
                choices=[a for a in fresh[ref.hue] if np.sign(a.y)==np.sign(ref.y) and abs(a.length-ref.length)<18 and abs(a.diameter-ref.diameter)<7]
                near=[a for a in choices if np.hypot(a.x-ref.x,a.y-ref.y)<40]
                if not near:
                    def retry():
                        player.wait(120)
                        view=snap(k+'_retry')[0]
                        return [a for a in detect(view,partial=True)[ref.hue]
                                if np.sign(a.y)==np.sign(ref.y) and abs(a.length-ref.length)<18
                                and abs(a.diameter-ref.diameter)<7 and np.hypot(a.x-ref.x,a.y-ref.y)<40]
                    def local():
                        if ref.hue!='orange' or kw.get('initial_rgb') is None:return []
                        for label in ['roi','confirm']:
                            player.wait(60)
                            if not confirm(snap(k+'_'+label)[0],kw['initial_rgb'],ref):return []
                        return [ref]
                    try:
                        near=repair.insert(c,name,'reobserve '+name,[('retry',retry),('roi',local)])
                    except ValueError as exc:
                        if str(exc)!='reobserve '+name or not name.startswith('p'):raise
                        dag.defer(name,str(exc))
                        snap(name+'_suspend')
                        return dict(ok=True,deferred=name)
                    c.paths=None
                if len(near)>1:raise ValueError('ambiguous '+name)
                err=float(np.hypot(near[0].x-ref.x,near[0].y-ref.y))
                if err>4:updates[name]=near[0]
                c.emit('image_residual',key=name,mm=round(err,2))
            if updates or c.paths is None:
                updated=dict(obs,**updates)
                c.paths=prepare(player.robot,c.batch,updated);o=updated[k]
                c.emit('local_replan',keys=list(updates))
            if life:
                c.check()
                life.validate(c.batch,player.n)
                for key in c.batch:life.set(key,'EXECUTING',player.n)
            if o.hue=='orange':player.transfer(k,o,c.paths[k],watch)
            else:
                paths=c.paths
                if fault in ('skip_one','occluded','persistent') and k=='p00' and len(paths)==2:
                    paths={name:p for name,p in paths.items() if name!=k}
                player.pair(paths,watch)
            c.check()
            dag.complete(c.batch)
            if life:life.commit(set(c.batch)&done,player.n)
            return dict(ok=True)
        except Exception as exc:
            if judge:judge.escalate(c.batch,dag.version,str(exc))
            raise
        finally:lease.release('rgb',confirm=True)
    # Permit precomputation but never run a prefetched sibling after an unhandled failure.
    cursor=0
    def guarded(c):
        nonlocal cursor
        if c.order.seed!=cursor:raise ValueError('predecessor not committed')
        value=motion(c)
        c.check()
        if not value.get('discarded'):cursor+=1
        return value
    lane=Lane(None,guarded,on_motion_close=kw.get('release'))
    lane.kin=player.robot;lane.obs=obs
    def push(batch,version,index):return lane.submit(Order(index,','.join(batch),version,'tidy',timeout=180))
    try:
        i=0
        future=None
        while len(done)<len(dag.graph):
            version=dag.version
            batch=dag.next()
            if future is None:future=push(batch,version,i)
            ahead=None
            if prefetch and not version and i+1<len(levels):
                ahead=push(levels[i+1],version,i+1)
            result=future.result(timeout=190)
            if result['status']!='done':raise ValueError(result['status'])
            if version!=dag.version and ahead:
                stale=ahead.result(timeout=190)
                if not stale.get('result',{}).get('discarded'):raise ValueError('invalidated prefetch failed')
                ahead=None
            future=ahead
            i+=1
    finally:
        lane.close();record['engine']=lane.events
