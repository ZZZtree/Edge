from score import *
import html,base64
def esc(v):return html.escape(str(v))
def picture(path):
 return '<img loading="lazy" src="data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode()+'">'
def stat(row,key,true):
 value=row[key]
 return ('<b>' if value==row[true] else '<em>')+esc(value)+(' </b>' if value==row[true] else ' → '+esc(row[true])+'</em>')
page="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Qwen3.5 · 随机闭环与推理剖析</title>
<style>
body{margin:auto;padding:3vw;max-width:1100px;background:#101923;color:#e2ecf8;font:16px/1.65 "Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
small,p{color:#a7bdd1}h1{font-size:clamp(22px,4vw,34px)}h2{font-size:21px;margin-top:30px}section,article{background:#1b2b3c;border-radius:14px;padding:18px;margin:14px 0}article{background:#24384b}table{width:100%;border-collapse:collapse;text-align:right}td,th{padding:9px;border-bottom:1px solid #34485d}th:first-child,td:first-child{text-align:left}b,summary{color:#63dac5}summary,button{cursor:pointer}em{color:#ffb782;font-style:normal}img{width:100%;border-radius:7px}button{font:inherit;background:#314961;border:0;border-radius:7px;color:#e7f1f9;padding:5px 14px;margin:5px}button.on{background:#63dac5;color:#112533}small{letter-spacing:.4px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:15px}.bar{display:flex;height:19px;background:#24394e;border-radius:5px;overflow:hidden;margin:4px 0 12px}.bar i{background:#55baad}.bar u{background:#8583d2}.row{display:flex;justify-content:space-between}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 Consolas,monospace}.scroll{overflow:auto}
@media(max-width:700px){.grid{grid-template-columns:1fr}body{font-size:14px}td,th{white-space:nowrap}}
</style><small>EDGEHARNESS　/　AGX ORIN　/　QWEN3.5-9B　/　SEED 4261</small>
<h1>千问选对下一步时，也看懂当前状态了吗？</h1><p>8 个随机布局，4 次堆叠、4 次移至空位。最后两例尝试丢弃首次抓取。先由千问制定计划，再逐阶段独立返回手中物体、是否达标、下一动作。验收器在试验结束后读取仿真记录。</p>
<h2>01　真实闭环</h2><div class=scroll><table><tr><th>配置</th><th>草案取放正确</th><th>放稳</th><th>完整结束</th><th>持物判断</th><th>下一步</th><th>三项全对</th></tr>"""
for key,title in [('case','原始 JSON'),('opt','优化版')]:
 a=[r for r in runs if r['run'].startswith(key)]
 z=summarize([x for x in steps if x['run'].startswith(key)])
 if not a:continue
 page+='<tr><td>'+title+'</td>'+''.join('<td>%s/%s</td>'%(sum(x[k] for x in a),len(a)) for k in ['plan_ok','placed','complete'])+''.join('<td>%s/%s</td>'%(z[k],z['n']) for k in ['hand_ok','next_ok','joint'])+'</tr>'
page+='</table></div><p>放稳要求布局、释放、撤手和稳定性均通过，完整结束还要求模型主动返回 done。不同策略到达的状态与调用次数不同。优化版包含图像缩放、紧凑协议、当前遥测提示和物理动作过滤，不能把闭环变化归因于单独一项。</p>'
a=[x for x in steps if x['run'].startswith('opt') and x['true_goal']]
page+=f'<section><b>为什么放好了又抓起来？</b><p>优化组有 {len(a)} 次判决时已经达标，只有 {sum(x["satisfied"] for x in a)} 次报告达标，{sum(x["next"].startswith("pick") for x in a)} 次又选择抓取。这里统计的是阶段，同一局可能多次达标。完整结束按最终物理状态和 done 验收，允许回答字段之间存在矛盾。</p></section>'
if replays:
 page+='<h2>02　相同输入回放 · 单次判决耗时</h2><section><p><b>绿色为输入处理</b>　<span style="color:#b6afff">紫色为生成</span>　右侧是含图像处理与通信的平均总时延。</p>'
 zs=[summarize([r for r in replays if r['policy']==i]) for i in range(4)]
 top=max(a.get('ms',0) for a in zs)
 for name,v in zip(['原图 + JSON','缩图 + JSON','原图 + 紧凑格式','缩图 + 紧凑格式'],zs):
    if v:page+=f"""<div class=row><span>{name}</span><b>{v['ms']:.0f} ms</b></div><div class=bar><i style="width:{100*v['input_ms']/top}%"></i><u style="width:{100*v['decode_ms']/top}%"></u></div>"""
 page+='<p>相同四张真实请求原图，按轮换顺序逐个回放。仅对图像尺寸和输出协议做交叉对照。未启用动作过滤。紧凑协议与 JSON 都返回三项语义，Token 数可能不同。</p><details><summary>逐条核对输出</summary><div class=scroll><table><tr><th>配置</th><th>输入</th><th>手中物体</th><th>达标</th><th>下一步</th><th>毫秒</th></tr>'
 for x in replays:
    page+=f"""<tr><td>{x['policy']}</td><td>{x['run']}/{x['step']}</td><td>{stat(x,'holding','true_hand')}</td><td>{stat(x,'satisfied','true_goal')}</td><td>{stat(x,'next','reference')}</td><td>{x['ms']:.0f}</td></tr>"""
 page+='</table></div></details></section>'
page+='<h2>03　逐阶段查看原始回答</h2><p>选择布局，展开每个判决。<em>橙色为错误，箭头右侧是离线核验值。</em> 图片显示缩放前的输入。编号从 0 开始。</p><nav>'
for i in range(8):page+=f'<button onclick="show({i})">{i}　'+('堆叠' if not i%2 else '移位')+(' · 故障' if i>5 else '')+'</button>'
page+='</nav>'
for i,c in enumerate(cases):
 page+=f"""<div id="s{i}" hidden><h2>{esc(c['text'])}</h2><div class=grid>"""
 for key in ['case','opt']:
    d=Path(key+str(i))
    if not (d/'result.json').exists():continue
    r=read(d/'result.json')
    info=next(x for x in runs if x['run']==d.name)
    page+=f"""<section><b>{'原始 JSON' if key=='case' else '优化版'}</b>　{'完整通过' if info['complete'] else '仅放稳' if info['placed'] else '未完成'}<p>初始 / 最终</p><div class=grid>{picture(d/'0.jpg')}{picture(d/'final.jpg')}</div><pre>草案　{esc(r['draft'])}</pre>"""
    for n,x in enumerate(a for a in steps if a['run']==d.name):
        req=read(d/(x['step']+'.json'))
        raw=req['response']['choices'][0]['message']['content']
        act=r['actions'][n][1] if n<len(r['actions']) else r['last']
        page+=f"""<article><details><summary>{n+1}　{esc(x['next'])}　{esc(act)}　{int(x['ms'])} ms</summary>{picture(d/req['image'])}<pre>{esc(req['input'])}</pre><pre>{esc(raw)}</pre></details>持物　{stat(x,'holding','true_hand')}<br>达标　{stat(x,'satisfied','true_goal')}<br>下一步　{stat(x,'next','reference')}</article>"""
    page+='</section>'
 page+='</div></div>'
page+="""<script>function show(i){document.querySelectorAll('button').forEach((b,n)=>{b.classList.toggle('on',i===n);document.getElementById('s'+n).hidden=n!==i})}show(0)</script></html>"""
Path('QwenGeneral.html').write_text(page,encoding='utf8')
