"""Presentation adapter for the simulation only. Truth labels stay in result.json."""
from .sight_eval import run
import numpy as np
import cv2
STAGE=dict(table='左手闭合',lift='左手试提',present='递送',open='右手接近',grip='右手闭合',probe='上探 12 mm',back='复位确认',alone='右手独持',precarry='搬运前复核',carry='横移验证',aligned='横向纠偏',lower='下降至放置区',placed='右手撤离',settled='落点复核')
STATE=dict(UNKNOWN='画面或目标不足',LOST='未提起或已掉落',UNVERIFIED='持物证据不足',TRACKED='跟踪通过',READY='已建立基准',TRANSFER_CANDIDATE='允许左手松开')
FAULT=[('正常','normal'),('左手抓空','left_miss'),('递送中掉落','source_drop'),('右手未闭合','miss'),('右手半闭合','partial'),('接手后掉落','receiver_drop'),('头部断流','head'),('双腕断流','wrist'),('三摄断流','black')]
def simulate(path,length,options,notify):
    path.mkdir(parents=True)
    radius,fault=options[:2]
    x,reach,place=options[2:] or (435,60,False)
    base=[]
    def progress(e,views,q):
        top=e['obs'].get('top')
        if not base:base.append(top)
        delta='' if top is None or base[0] is None else f"   中段升高 {top-base[0]:+.1f} mm"
        if e['obs'].get('landing'):delta='  视觉落点 '+str(e['obs']['landing'])+' mm'
        e['caption']=f"{STAGE[e['stage']]}   ·   {STATE[e['state']]}{delta}   ·   视觉 {e['vision_ms']:.1f} ms"
        strip=np.hstack([cv2.resize(v[0],(256,160),interpolation=cv2.INTER_AREA) for v in views])
        image=path/(e['stage']+'.jpg')
        if not cv2.imwrite(str(image),cv2.cvtColor(strip,cv2.COLOR_RGB2BGR)):raise RuntimeError('三摄图保存失败')
        notify(dict(pose=q,caption=e['caption'],image=str(image)))
    r=run(path,length,fault,4,radius,progress,x,reach,place,place)
    if r.get('halt'):
        e=r['events'][-1]
        r['error']=STAGE[e['stage']]+' · '+STATE[e['state']]+('，已松手，停止后续动作' if r['release'] else '，未发出左手释放指令')
    r['dag']=[dict(id=STAGE[e['stage']]) for e in r['events']]
    return r
