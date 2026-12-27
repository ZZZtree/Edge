from .rod_handoff import ready,play
from .dual_offset import DATA
import uuid,time,json,re
def run(brain,text,length,miss,notify):
    if re.search('不要|别|不许|停止|取消|禁止|右手.*(?:传|递|交).*左手',text) or not re.search('传|递|交',text):
        raise ValueError('本场景只支持左手将圆柱递给右手')
    placing=isinstance(miss,tuple) and len(miss)>2 and miss[-1]
    if placing and not re.search('放|搁|落桌',text):raise ValueError('长任务需包含放下指令，或切换普通交接')
    if not placing and re.search('放|搁|落桌',text):raise ValueError('请切换到三摄长任务模式')
    if re.search('盒|托盘|抽屉|堆叠|立起|杯|不要|无需|不放|不准|别放',text):raise ValueError('暂仅支持圆柱递到右手并放在预设桌面目标区')
    start=time.monotonic()
    code=brain(dict(system='判断桌面交接意图。左手传物到右手输出左交右，反向输出右交左，不相关或禁止执行则停。',
        text='桌上是一根横放圆柱。指令：'+text,grammar='root ::= "左交右" | "右交左" | "停"')).strip()
    duration=round(time.monotonic()-start,3)
    if code!='左交右':raise ValueError('未确认左交右，已中止')
    notify(dict(plan=code))
    path=DATA/'gui'/uuid.uuid4().hex[:12]
    if isinstance(miss,tuple):
        from .rod_visual_ui import simulate
        r=simulate(path,length,miss,notify)
    else:r=play(ready(length),path,miss)
    names={'lift':'左手提起','present':'向右递送','receive':'右手确认','release':'左手退出','carry':'右手移走'}
    if 'dag' not in r:r['dag']=[dict(id=names[e['node']]+(' ×' if e['error'] else '')) for e in r['events'] if 'node' in e]
    r.update(mode='handoff',run=path.name,text=text,length=length,raw=code,infer_s=duration)
    if r.get('error')=='both_verified':r['error']='接收手未抓稳，左手保持握持'
    (path/'result.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    return r
