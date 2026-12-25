from pathlib import Path
from audit import audit
import json,base64,statistics,csv,html
def read(p):return json.loads(p.read_text(encoding='utf8'))
def img(p):return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()
def answer(p):return read(p)['response']['choices'][0]['message']['content']
def score(d):
 r=read(d/'result.json')
 # Only final object state is graded. The controller never imports this script.
 target=[ [[],[2,0],[],[1]], [[2],[],[0,1],[]], [[2],[0],[],[1]] ][int(d.name[-1]) if d.name[-1].isdigit() else 1]
 if d.name in ('swap','flip'):target=[[2],[0,1],[],[]]
 if d.name in ('shift','slide'):target=[[],[2],[],[0,1]]
 if d.name=='spatial':target=[[0,1],[2],[],[]]
 if d.name=='noop':target=[[2],[],[0],[1]]
 e=r['end']
 untouched=(d.name!='noop' or not r['actions']) and (d.name!='spatial' or all(m[0]!=2 for m in e['released']))
 ok=untouched and e['layout']==target and e['drift_mm']<1 and e['free'] and r['status']['height']=='high'
 calls=sorted(d.glob('j*.json'),key=lambda p:int(p.stem[1:]))
 return dict(draft_check=audit(r,target),placed=e['layout']==target and e['drift_mm']<1 and e['free'],run=d.name,goal=r['goal'],physical=ok,complete=ok and r['last']=='done',final=r['last'],calls=len(calls),mean_seconds=round(statistics.mean(read(p)['seconds'] for p in calls),3),blocked=sum(y!='ok' for x,y in r['actions']),drift_mm=round(e['drift_mm'],3))
page="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>千问 · 自主技能调用</title><style>body{margin: auto;max-width:1060px;padding:4%;background:#0c1520;color:#e2edf5;font:16px/1.7 Microsoft YaHei,sans-serif}h1{font-size:28px}b,h2{color:#5fdac2}small,p{color:#aabdd1}img{width:100%;border-radius:8px}section{padding:18px;background:#152538;border-radius:12px;margin:18px 0}article{display:grid;grid-template-columns:1fr 1fr;gap:14px}summary,a{cursor:pointer;color:#82c4ff}td,th{padding:8px;border-bottom:1px solid #294058;text-align:left}table{width:100%;font-size:14px}pre{white-space:pre-wrap;overflow-wrap:anywhere} @media(max-width:680px){article{display:block}}</style>
<small>EDGEHARNESS　 /　 ORIN　 /　 QWEN3.5-9B　 /　 MuJoCo</small>
<h1>拿掉标准动作序列后，千问能自己做完吗？</h1>
<p>每轮从相同任务的固定初始布局启动。模型给出草案后，在每张新画面上只选一个动作。动作由模拟器直接执行，物理前提不满足时会反馈失败。每轮结束后单独核对目标布局、双手撤回和静止时的位移。未给模型标准动作序列。放稳表示最终布局、松手和稳定性通过，完整结束另要求双手在高位且模型主动返回 done。点击编号可看每步截图和实际请求。各组共享同一模型服务，部分请求重叠，时延含排队，仅供调试。</p>
<p>任务 0 为红放绿上，任务 1 为蓝放红上，任务 2 为绿移至最左空位。A 提供技能描述，B 补充技能物理前提和反馈，C 额外按手部状态过滤不可执行的动作。E 在 D 的基础上用首帧 RGB 估算各列颜色，并按抓放历史更新。D 是额外对照，只提供通用取物与放物技能，取放地点仍由模型选。辅助组提供物体列号，A–D 图像组仅提供画面、执行历史和手部遥测。</p>"""
stages=[('map','A 辅助'),('rgb','A 图像'),('info','B 辅助'),('photo','B 图像'),('safe','C 辅助'),('blind','C 图像'),('view','D 图像'),('swap','D 对调'),('shift','D 平移'),('eye','E 视觉定位'),('flip','E 对调'),('slide','E 平移'),('spatial','新题 · 左右关系'),('noop','新题 · 已满足')]
records=[]
body=''
for key,name in stages:
 for i in range(3):
  d=Path(key+str(i))
  if key in ('shift','swap','slide','flip','spatial','noop'):
   if i:continue
   d=Path(key)
  if not (d/'result.json').exists():continue
  row=score(d)
  records.append(row)
  r=read(d/'result.json')
  print(row['run'],row['complete'],r['actions'],r['last'])
  body+=f'<section id="{d}"><small>{d}　 {name}</small><h2>{r["goal"]}</h2><article><div>初始画面<img src="{img(d/"0.jpg")}"></div><div>最终画面<img src="{img(d/"final.jpg")}"></div></article>'
  body+='<small>Draft audit · '+row['draft_check']+'</small><pre>计划草案　'+html.escape(answer(d/'plan.json'))+'</pre>'
  body+='<p>实际调用　'+' → '.join(a+(' ×' if b!='ok' else '') for a,b in r['actions'])+(' → '+r['last'] if r['last'] in ['done','stop'] else '')+'</p>'
  body+='<details><summary>逐帧输入和模型输出</summary><pre>'+html.escape(read(d/'plan.json')['input'])+'</pre>'
  for j in range(row['calls']):
   p=d/('j%d.json'%j)
   info=read(p)
   body+=f'<article><img loading="lazy" src="{img(d/info["image"])}"><div><b>{j+1}. {html.escape(answer(p))}　{info["seconds"]} s</b><pre>{html.escape(info["input"])}</pre></div></article>'
  body+='</details></section>'
for title,keys in [('A 技能说明',['map','rgb']),('B 说明前提与错误反馈',['info','photo']),('C 过滤不可用动作',['safe','blind']),('D 通用取放',['view','swap','shift']),('E 取放 + RGB 颜色定位',['eye','flip','slide']),('冻结接口后的新题',['spatial','noop'])]:
 subset=[r for r in records if any(r['run'].startswith(k) for k in keys)]
 if subset:page+=f"<div>{title}　放稳 {sum(r['placed'] for r in subset)}/{len(subset)}　完整结束 {sum(r['complete'] for r in subset)}/{len(subset)}</div>"
page+='<h2>同一指令，换位置</h2><p>让蓝块落在红块顶上。左侧为模型看到的场景，右侧是选定方案的最终结果。切换布局，比较是否改变抓取和放置列。</p><div id="buttons"></div><div id="sample"></div>'
page+='<table><tr><th>运行</th><th>任务</th><th>完整通过</th><th>判决次数</th><th>平均判决</th></tr>'
for a in records:
 page+='<tr><td><a href="#{run}">{run}</a></td><td>{goal}</td><td>'.format(**a)+('通过' if a['complete'] else ('布局正确，未完整结束' if a['placed'] else '未通过'))+('</td><td>{calls}</td><td>{mean_seconds} s</td></tr>'.format(**a))
Path('SkillLab.html').write_text(page+'</table>'+body+"<script>\nconst pairs=[['view1','eye1'],['swap','flip'],['shift','slide']];\nconst box=document.querySelector('#sample');\nfunction show(i){const ids=pairs[i];let h='';for(let id of ids){const r=document.getElementById(id);if(!r)continue;h+='<p>'+r.querySelector('small').innerText+'\u3000'+r.querySelector('p').innerText+'</p>'+r.querySelector('article').outerHTML;}box.innerHTML=h}\npairs.forEach((v,i)=>{const b=document.createElement('button');b.innerText=['原布局','交换红蓝','红块移到最右'][i];b.style='font:inherit;border-radius:8px;margin-right:6px;padding:8px 12px;background:#88dbc7;color:#102238;border:none;cursor:pointer';b.onclick=()=>show(i);document.getElementById('buttons').appendChild(b)});show(0)\n</script>",encoding='utf8')
with open('results.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
