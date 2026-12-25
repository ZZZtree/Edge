import json,zipfile,subprocess
from pathlib import Path
from score import *
S=rows('steps')
def stage(j,r):return fingers(parse(r)) if j==1 else parse(r)==['下','','上','右','下','00000'][j]
fmt=[]
for r in S:r['ok']=stage(r['stage'],r['answer'])
data=dict(binary=analyze('plans'),names=analyze('words'),steps=S,free=rows('natural'))
page="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MotionRuntime 11 | 动作编排</title>
<style>body{background:#101821;color:#ebf4ff;font:16px/1.7 system-ui;max-width:1000px;margin:30px auto;padding:0 20px}small,p{color:#aec3d4}h2{margin:.2em 0}button,select{background:#243649;color:white;border:0;border-radius:6px;padding:8px 12px;margin:4px;font:inherit;cursor:pointer}.active{background:#087369}section{padding:16px 20px;background:#182431;border:1px solid #324457;border-radius:10px;margin:14px 0}b{color:#6edcc8}strong{color:#ffb385}i{display:inline-block;background:#283b50;padding:2px 6px;border-radius:5px;font-style:normal;margin:4px 0}table{width:100%;text-align:left}td{border-top:1px solid #344456}p{margin:7px 0}</style>
<small>MOTIONRUNTIME　11　 /　 QWEN3.5 9B　 /　 ORIN</small>
<h2>动作编排 · 模型原始输出</h2>
<p>位置假设已对准，未运行抓取仿真。点击物件查看不同指令下的动作序列。</p>
<div id="items"></div>
<section><select id="task"></select><p id="prompt"></p><div id="seq"></div><p>指位顺序为拇、食、中、环、小。1 表示握，0 表示张。结论仅指符号顺序检查。</p></section>
<section><h3>独立单步测试</h3><p>每行重新提供当前状态，上一行答错不会影响下一行。</p><table><thead><tr><th>已知状态</th><th>千问输出</th><th>检查</th></tr></thead><tbody id="rows"></tbody></table></section>
<section id="free"></section>
<script>
const d=__DATA__,g=id=>document.getElementById(id),tasks={A:'搬到右盘',B:'右盘同义指令',C:'拿起悬停',D:'持物放左盘',E:'仅拇食可参与',F:'仅拇中可参与'},states=['空手悬于物体上方','张手对准物体两侧','已夹稳，仍在桌上','抓稳悬空，位于原处','持物悬空，已到右盘上方','右盘中放稳，仍未松手'];let current=0;
function paint(){let a=d.binary.find(v=>v.i===current&&v.kind===g('task').value),b=d.names.find(v=>v.i===current&&v.kind===a.kind);g('prompt').textContent=a.text;g('seq').innerHTML=[a,b].map((r,i)=>'<h3>'+(i?'中文动作':'五位编码')+'　'+(r.result==='通过'?'<b>通过</b>':'<strong>'+r.result+'</strong>')+'</h3>'+r.answer.split(/[ ，]/).map(x=>'<i>'+x+'</i>').join(' → ')).join('');g('rows').innerHTML=d.steps.filter(v=>v.i===current).sort((a,b)=>a.stage-b.stage).map(r=>'<tr><td>'+states[r.stage]+'</td><td>'+r.answer+'</td><td>'+(r.ok?'<b>通过</b>':'<strong>未通过</strong>')+'</td></tr>').join('');let v=d.free.find(v=>v.i===current);g('free').hidden=!v;if(v)g('free').textContent='自由短答（右盘任务）　'+v.answer}
function choose(i){current=i;document.querySelectorAll('button').forEach((el,j)=>el.classList.toggle('active',i===j));let value=g('task').value;g('task').replaceChildren(...d.binary.filter(v=>v.i===i).map(v=>new Option(tasks[v.kind],v.kind)));if(d.binary.some(r=>r.i===i&&r.kind===value))g('task').value=value;paint()}
d.binary.filter(v=>v.kind==='A').forEach(v=>{let el=document.createElement('button');el.textContent=v.item;el.onclick=()=>choose(v.i);g('items').append(el)});g('task').onchange=paint;choose(0)
</script></html>""".replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
(dest/'MotionRuntime-11.html').write_text(page,encoding='utf8')
Path('syntax.js').write_text(page.split('<script>')[1].split('</script>')[0],encoding='utf8')
subprocess.run(['node','--check','syntax.js'],check=True)
with zipfile.ZipFile(dest/'MotionRuntime-11.zip','a',8) as z:z.write(dest/'MotionRuntime-11.html','MotionRuntime-11.html')

