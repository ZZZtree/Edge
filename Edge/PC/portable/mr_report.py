from pathlib import Path
import json,csv,statistics,html
p=Path(__file__).parent/'results'
def read(f):return [json.loads(l) for l in (p/(f+'.jsonl')).read_text(encoding='utf8').splitlines()]
live=read('mr_live');old=read('whole2');calls=read('mr_live_calls');hold=read('mr_hold')
assert len(live)==len(old)==36 and len(calls)==sum(len(r['trace']) for r in live)==62
assert len({r['idx'] for r in live})==36
assert len(hold)==12
for r in live:
 x=next(z for z in old if z['idx']==r['idx'])
 assert x['pose']==r['pose']
 assert [t['raw'] for t in r['trace']]==[c['raw'] for c in calls if c['case']==r['idx']]
 assert all(r['done'].index(k)>r['done'].index(dep) for k,v in r['dag'].items() for dep in v)
 if r['result']:
  assert r['trace'][-1]['preview']['ok']
  assert r['ok']==r['result']['ok']
print('prior / integrated',[(sum(bool(r['result']) for r in data),sum(r['ok'] for r in data)) for data in [old,live]])
modes=['direct','basic','full','serial_db','parallel_single','native_single','native_db']
names=['直连串行','基础串行','完整并行','串行双缓冲','并行单缓冲','零延迟并行单缓冲','零延迟并行双缓冲']
ms=[]
for mode,name in zip(modes,names):
 group=[json.loads((p/'mr_orin'/f'test_{mode}_{i}.json').read_text()) for i in range(1,4)]
 assert all(x['mode']==mode and x['err']<.005 and x['readings'] for x in group)
 row={k:round(statistics.mean(x[k] for x in group),6) for k in ['sim','elapsed','cpu','energy','watts','rss','err']}
 ms.append(dict(mode=mode,name=name,**row));print(mode,round(row['elapsed'],4),round(row['energy'],3))
with (p/'mr_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=ms[0]);w.writeheader();w.writerows(ms)
page="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MotionRuntime · 验收记录</title>
<style>body{font:15px/1.7 system-ui;max-width:1170px;background:#eef3f7;color:#143449;margin:auto;padding:24px 4%}article,details{padding:14px;background:white;border-radius:12px;margin:10px 0;overflow:auto}table{width:100%;white-space:nowrap;border-collapse:collapse}td,th{padding:8px;text-align:right;border-bottom:1px solid #e4eaef}td:first-child,th:first-child{text-align:left}tr:hover{background:#f0f9fa}h1,h2{margin:7px 0}small{color:#577080}summary,select{cursor:pointer}select{font:inherit;padding:6px}pre{white-space:pre-wrap;overflow:auto;max-height:420px}b{color:#037669}</style>
<small>MARVIN　/　MOTIONRUNTIME　·　MuJoCo</small><h1>运动执行框架验收记录</h1>
<article><b>在线 36 组　 ·　千问 62 次请求　 ·　10 组放行并成功　 ·　26 组未放行</b>
<br>三视角观测 → EdgeHarness / Qwen → 运动请求 → 动作 DAG → 预演 → 执行 → 结果验证。在线仿真在 Windows，模型在 Orin。性能测试单独在 Orin 执行。</article>
<h2>Orin 双臂独立往返 · 三轮均值</h2><article><table><tr><th>配置</th><th>仿真 s</th><th>墙钟 s</th><th>CPU s</th><th>三路 J</th><th>平均 W</th><th>RSS MiB</th><th>终点误差 rad</th></tr>"""
for r in ms:page+='<tr><td>'+r['name']+'</td><td>'+'</td><td>'.join(str(v) for v in list(r.values())[2:])+'</td></tr>'
page+='</table><p>直连不做预演或分块。基础与完整都包含预演，非零延迟组每 50 个采样点模拟 3 ms 生成等待。墙钟为尽快运行仿真的实际耗时。功耗按 Orin 三路电源采样积分，未扣除空闲基线。</p></article><h2>持物暂停 300 ms · 12 组配对复测</h2><article><table><tr><th>场景</th><th>连续搬运</th><th>暂停后</th><th>有效保持 / 已采样</th><th>最终位移 mm</th></tr>'
for r in hold:
 t=r['pause'];page+=f"<tr><td>#{r['idx']} {r['name']}</td><td>{r['base']['why']}</td><td>{t['why']}</td><td>{t['held']} / {t['samples']}</td><td>{t['delta']}</td></tr>"
page+='</table>lost_hold 表示连续三次失稳后中止仿真分支。drift 表示未达到末端搬运验收标准。</article><h2>在线场景明细</h2>展开查看模型输入、实际手势、预演记录与动作 DAG。<select onchange="for(let el of document.querySelectorAll(\'details\'))el.hidden=this.value&&el.dataset.flag!=this.value"><option value="">全部</option><option>成功</option><option>未通过</option></select>'
for r in live:
 status='成功' if r['ok'] else '未通过'
 seq=' → '.join(t['raw']+'/'+t['k']+' '+t['preview']['why'] for t in r['trace'])
 payload=dict(requests=[dict(c,user=json.loads(c['user'])) for c in calls if c['case']==r['idx']],execution=r)
 page+=f"<details data-flag='{status}'><summary>#{r['idx']}　{r['name']}　{'直立' if r['pose'][1] else '横放'}　<b>{status}</b>　{html.escape(seq)}</summary><pre>{html.escape(json.dumps(payload,indent=2,ensure_ascii=False))}</pre></details>"
(p/'MotionRuntime.html').write_text(page,encoding='utf8')

