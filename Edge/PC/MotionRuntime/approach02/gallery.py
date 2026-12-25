import json,base64,statistics,subprocess
from pathlib import Path
d=Path('results')
def rows(n):return list(map(json.loads,(d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()))
def pics(tag):
 return [] if not tag else ['data:image/jpeg;base64,'+base64.b64encode((d/f'{tag}_{j}.jpg').read_bytes()).decode() for j in range(3)]
data={}
for n in ['direct','choice','sparse','axis','single','rule']:
 a=sorted(rows(n),key=lambda r:r['c'])
 assert len(a)==6
 print(n,sum(r['success'] for r in a),[(r['c'],r['status'],r['path'][-1]['mm'],r.get('grasp',{}).get('ok')) for r in a])
 for r in a:
  for f in r['path']+r.get('grasp',{}).get('frames',[]):f['img']=pics(f['tag'])
 data[n]=a
for n in ['asks','axis_asks','choice_asks','sparse_asks']:
 a=[r for r in rows(n) if r['level']!=3]
 print(n,len(a),statistics.median(r['ms'] for r in a[1:]))
t=rows('trim');assert len(t)==18
for r in t:
 for f in r['grasp']['frames']:f['img']=pics(f['tag'])
 if r['grasp']['ok']:print(r['c'],r['chosen'],r['grasp']['minz'],r['grasp']['maxz'])
data['trim']=t
html="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MotionRuntime 02 · 粗定位与抓取</title><style>body{max-width:1150px;margin:auto;background:#111b28;color:#eff4fa;font:16px/1.65 system-ui;padding:3vw}small,strong{color:#75e2ca}p{color:#bbccde}button,select{color:inherit;background:#203852;border:1px solid #4d6884;border-radius:7px;padding:7px;margin:3px;font:inherit;cursor:pointer}.on{background:#75e2ca;color:#121b28}article{background:#192a40;margin:14px 0;padding:14px;border-radius:10px}section{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}img{display:block;width:100%;border-radius:8px}h1,h2,h3{margin:6px 0}b{color:#ffbd88}@media(max-width:640px){section{grid-template-columns:1fr}}</style>
<small>MOTIONRUNTIME / 02 · ORIN · MUJOCO</small><h1>先靠近，再试抓</h1>
<p>每轮根据两路侧视估计目标位置，俯视用于复核。一次走 12 或 30 mm。点击步骤查看移动前的画面和待执行指令。误差用物理真值独立评分。</p>
<select id=object></select><select id=mode><option value=axis>控制器先选轴，千问答方向</option><option value=direct>千问选方向与步幅</option><option value=choice>千问从三轴描述中选方向</option><option value=sparse>千问从待移动方向列表中选</option><option value=single>规则 · 单轴</option><option value=rule>规则 · 多轴</option></select>
<div id=display></div>
<h2>独立对照 · 视觉微调后三种手型</h2><p>从控制器先选轴的同一落点回放，再按视觉残差对齐一次。三个手型从相同状态开始。橙色表示未通过，几何异常不能用于评价模型的选择。</p><div id=test></div>
<script>const data="""+json.dumps(data,ensure_ascii=False)+""";
const $=x=>document.getElementById(x),o=$('object'),m=$('mode');
['铅笔','口红','棉花糖','胶棒','饮料罐','牛奶盒'].forEach((s,i)=>o.add(new Option(s,i)));o.value='2';
const views=f=>'<section>'+f.img.map((x,j)=>'<div><small>'+['正视','侧视','俯视'][j]+'</small><img src="'+x+'"></div>').join('')+'</section>';
function grip(g,pick){const a=document.createElement('article');function show(i){let f=g.frames[i];a.innerHTML='<h3>'+g.grip+(pick?' · 千问选择':'')+' '+(g.ok?'<strong>通过</strong>':'<b>'+(g.desk||g.pen>=4?'几何异常':'未拿稳')+'</b>')+'</h3><div></div>'+views(f)+'物体升高 '+f.z+' mm　·　接触 '+(f.touch.map(x=>({tf:'拇指',if:'食指',mf:'中指',rf:'无名指',lf:'小指',arm:'掌部'})[x]).join('、')||'无');g.frames.forEach((v,j)=>{let b=document.createElement('button');b.textContent=({near:'下降',close:'闭合',lift:'抬升后'})[v.stage];b.className=i===j?'on':'';b.onclick=()=>show(j);a.querySelector('div').append(b)})}show(g.frames.length-1);return a}
function draw(){const c=+o.value,r=data[m.value][c],p=r.path,box=$('display');box.replaceChildren();let a=document.createElement('article');box.append(a);
function show(i){let f=p[i];a.innerHTML='<h2>'+({arrived:'进入预抓取区域',bounds:'越界前停止',oscillation:'往返前停止',limit:'步数用尽',early_stop:'模型提前停止',occluded:'遮挡停止'})[r.status]+' · '+p[0].mm+' → '+p.at(-1).mm+' mm</h2><div></div>'+views(f)+'<p>视觉残差 XYZ　'+f.est.join(' / ')+' mm　·　真值距离 '+f.mm+' mm　·　'+(f.raw||'到位')+(f.raw&&!f.move?'（已拦截）':'')+'</p>';
p.forEach((s,j)=>{let b=document.createElement('button');b.textContent=j+' · '+s.mm+' mm';b.className=j===i?'on':'';b.onclick=()=>show(j);a.querySelector('div').append(b)})}
show(p.length-1);if(r.grasp)box.append(grip(r.grasp,true));$('test').replaceChildren(...data.trim.filter(t=>t.c===c).map(t=>grip(t.grasp,t.chosen)))}
m.onchange=o.onchange=draw;draw()</script></html>"""
Path('MotionRuntime-02.html').write_text(html,encoding='utf8')
subprocess.run(['node','--check'],input=html.split('<script>')[1].split('</script>')[0].encode(),check=True)
