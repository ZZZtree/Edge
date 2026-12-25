from pathlib import Path
import json,base64,html
from audit_arm import read,root
dest=Path.home()/'Downloads'
page="""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Marvin · 整臂抓取复核</title>
<style>body{max-width:1150px;margin:30px auto;padding:0 18px;background:#eff4f7;color:#153044;font:15px/1.7 'Microsoft Yahei',sans-serif}article,details{background:white;padding:14px;margin:10px 0;border-radius:10px}section{display:grid;grid-template-columns:1fr 1fr;gap:8px}img{width:100%;border-radius:8px}summary{cursor:pointer}pre{overflow:auto;max-height:480px}b{color:#007766}button,select{font:inherit;padding:6px;margin:6px}h2{margin:22px 0 6px}</style>
<h1>Marvin · 整臂抓取复核</h1>
<article>Windows 三相机仿真 → 观测 JSON → Orin EdgeHarness → Qwen3.5-9B → 手势 → 整臂 IK → 路径检查 → 接触预演 → 抬升与搬运 → 独立验收。<br>两轮各 36 组，均严格成功 10 组。两轮位置不同，不能归因于单一优化。横放 24 组均失败。</article>
<h2>第一轮 #25 · 饮料罐</h2>同一场景按日志重跑，使用圆柱体模拟饮料罐。上排为全景，下排为手部近景。
<div id=stage></div>"""
for i,(t,title) in enumerate(zip([900,2170,2770,3630],['进手','闭合','抬升','横移并保持'])):
 page+=f'<button onclick="show({i})">{title}</button>'
for i,t in enumerate([900,2170,2770,3630]):
 page+=f'<div class="snap" style="display:{"block" if i==3 else "none"}">'
 for name in ['full','hand']:
  page+='<img src="data:image/jpeg;base64,'+base64.b64encode((root/f'{name}{t}.jpg').read_bytes()).decode()+'">'
 page+='</div>'
page+='<h2>72 组运行记录</h2>展开查看原始请求、模型返回、物体位移与检测结果。手势 A 表示侧握，B 表示两指捏，R 表示申请推荐。'
page+='<select onchange="for(let d of document.querySelectorAll(\'details\'))d.hidden=this.value&&d.dataset.kind!=this.value"><option value="">全部</option><option>成功</option><option>未放行</option><option>执行失败</option></select>'
for n,k in enumerate(['whole','whole2'],1):
 calls=read(k+'_calls')
 for r in read(k):
  status='成功' if r['ok'] else '执行失败' if r['result'] else '未放行'
  label='直立' if r['pose'][1] else '横放'
  tr=' → '.join(t['raw']+' / '+t['k']+' · '+t['preview']['why'] for t in r['trace'])
  payload=dict(requests=[dict(c,user=json.loads(c['user'])) for c in calls if c['case']==r['idx']],episode=r)
  page+=f'<details data-kind="{status}"><summary>第 {n} 轮　#{r["idx"]}　{r["name"]}　{label}　<b>{status}</b>　{html.escape(tr)}</summary><pre>'+html.escape(json.dumps(payload,ensure_ascii=False,indent=2))+'</pre></details>'
page+='<script>function show(i){document.querySelectorAll(".snap").forEach((d,j)=>d.style.display=i==j?"block":"none")}</script>'
(dest/'Marvin-Whole.html').write_text(page,encoding='utf8')

