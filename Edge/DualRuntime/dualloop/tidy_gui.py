"""Qt binding for the six-item MuJoCo test, with a fixed goal layout."""
from .tidy_run import run
from .tidy import mj,np
import time,json,uuid,cv2,re
PROMPT='把蓝色短柱放到左侧区，绿色短柱放到右侧区，两根橙色长杆各自交换到对面。'
STAGES=dict(lift='试提',carry='搬运',placed='放下',table='抓取',present='递送',open='接收手就位',grip='闭合',probe='上探',back='复位复核',alone='独立持物',aligned='视觉纠偏',done='释放撤手')
def caption(label):
    if label=='start':return '六件初始布局'
    if label=='final':return '仿真结束 · 查看落点结果'
    if label.startswith('t'):
        key,op=label.split('_')
        return ('③ 右手 → 左手' if key=='t0' else '④ 左手 → 右手')+'  ·  '+STAGES[op]
    return ('① 第一对短柱' if label[-1]=='0' else '② 第二对短柱')+'  ·  双手并行'+STAGES[label[:-1]]
def rings(scene,goals):
    for x,y in goals.values():
        for t in np.linspace(0,2*np.pi,24,endpoint=False):
            if scene.ngeom>=scene.maxgeom:return
            p=np.array([x+45*np.cos(t),y+45*np.sin(t),-233])*.001
            mj.mjv_initGeom(scene.geoms[scene.ngeom],mj.mjtGeom.mjGEOM_SPHERE,np.array([.003]*3),p,np.eye(3).flatten(),np.array([.95,.13,.29,1.],np.float32))
            scene.ngeom+=1
def execute(brain,text,seed,span,base,notify,rgb=False):
    if re.search('不要|禁止|别|停止|取消|不许|不用|暂不|不换',text) or not all(k in text for k in '蓝绿橙'):
        raise ValueError('本场景需同时指定蓝、绿、橙三类整理目标。未执行。')
    from .rgb_lifecycle import parse_dependencies
    import os
    task_text,refs=parse_dependencies(text)
    if refs and not rgb:raise ValueError('此依赖条件需要 RGB 仿真')
    t=time.monotonic()
    rules={}
    for kind in ('蓝色短柱','绿色短柱','橙色长杆'):
        notify(dict(plan='千问解析 · '+kind))
        rules[kind]=brain(dict(system='抽取指令中指定类别的收纳规则。目标是左侧区输出左，目标是右侧区输出右，交换到对面输出换。只输出一个字。',
            text=task_text+'只查询这一类：'+kind+'。该类别对应哪条规则？',grammar='root ::= "左" | "右" | "换"')).strip()
    infer=round(time.monotonic()-t,3)
    if list(rules.values())!=['左','右','换']:
        raise ValueError('无法匹配当前整理流程 · '+str(rules)+' · 已停止')
    path=base/uuid.uuid4().hex[:12]
    points=[]
    def report(w,rig,label):
        info=dict(caption=caption(label)+'    ·    种子 '+str(seed),frame=len(w.snapshots))
        if label!='final':
            views=getattr(w,'current_views',None) or rig.snap()
            strip=np.hstack([cv2.resize(v[0],(256,160),interpolation=cv2.INTER_AREA) for v in views])
            file=path/(label+'.jpg')
            if not cv2.imwrite(str(file),cv2.cvtColor(strip,cv2.COLOR_RGB2BGR)):raise RuntimeError('相机画面保存失败')
            info['image']=str(file)
        points.append(info)
        notify(dict(info,pose=w.d.qpos.copy()))
    if rgb:
        from .rgb_table import run as task
        def show(label,views,q,frame):
            if label=='initial':title='RGB 初始扫描'
            else:
                k,stage=label.split('_',1)
                if stage.startswith('stable_'):stage='物体稳定性复查 '+stage[7:]+' ms'
                title={'t0':'右递左','t1':'左递右','p00':'第一对短柱','p10':'第二对短柱'}.get(k,k)
                title+=' · '+dict(STAGES,verify='结果复核',approach='接近',recheck='重检位置',suspend='挂起 · 先执行独立任务',resume='回补 · 重新定位',locate='插队 · 重定位',fixapproach='补抓 · 接近',fixlift='补抓 · 试提',fixcarry='补抓 · 搬运',fixdone='补抓 · 落点验证',retry='插队 · 等待重拍',roi='插队 · 局部轮廓匹配',confirm='复核 · 二次确认',up='插队 · 再次试提',**{'return':'复核 · 接手复位','settle':'插队 · 静置复查'}).get(stage,stage)
            img=np.hstack([cv2.resize(a,(256,160),interpolation=cv2.INTER_AREA) for a in views])
            file=path/(label+'-'+str(len(points))+'.jpg')
            cv2.imwrite(str(file),cv2.cvtColor(img,cv2.COLOR_RGB2BGR))
            info=dict(caption='RGB  /  '+title+'    ·    种子 '+str(seed),frame=frame,image=str(file))
            points.append(info);notify(dict(info,pose=q))
        actions={a:{'左':'left','右':'right','换':'swap'}[rules[b]] for a,b in zip(('blue','green','orange'),('蓝色短柱','绿色短柱','橙色长杆'))}
        evaluator=None
        if os.getenv('EDGE_TASK_EVALUATOR')=='1':
            from harness_trials.evaluate4.task_evaluator import Monitor
            from pathlib import Path as DiskPath
            root=DiskPath(__file__).resolve().parents[1]/'harness_trials'/'evaluate4'
            evaluator=Monitor(root/'outbox',path.name,text,root/'weights.json')
        r=task(path,seed,span,'full',rules=actions,display=show,object_life=bool(refs) or os.getenv('RGB_OBJECT_LIFE')=='1',object_reads=refs,evaluator=evaluator)
        r['verdict']={k:dict(dist=d,ok=v) for k,(d,v) in r.get('scores',{}).items()}
        r['ok']=len(r['verdict'])==6 and all(s['ok'] for s in r['verdict'].values())
        r['rgb_only']=True
    else:r=run(base,seed,2,correct=1,span=span,observer=report,folder=path)
    r.update(mode='tidy',text=text,run=path.name,rules=rules,raw='蓝左 · 绿右 · 橙换边',infer_s=infer,sim_s=round(r['sim'],2),points=points)
    (path/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    return r
