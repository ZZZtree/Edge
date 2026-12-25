from pathlib import Path
import json,base64
d=Path('runs/20261220-skill51')
def rows(n):return [json.loads(x) for x in (d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()]
a=rows('bench');b=rows('matched');h=rows('feedback')
assert len(a)==24 and len(b)==18 and len(h)==10
for i in range(6):
 for j in range(1,4):
  r=next(r for r in a if r['c']==i and r['l']==j)
  assert r['text']==next(x for x in rows('plans') if x['level']==j and x['case']==i)['raw']
for r in a+b+h:
 for q in r['frames']:
  q['img']=['data:image/jpeg;base64,'+base64.b64encode((d/(q['name']+'_'+str(j)+'.jpg')).read_bytes()).decode() for j in range(3)]
for i in range(6):
 rr=[r for r in rows('screen')+rows('extra') if r['c']==i and r['air']['cross_mm']>=-1]
 print(i,len(rr),sum(r['valid'] for r in rr),sum(r['ok'] for r in rr),[r['key'] for r in rr if r['ok']])
html="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>EdgeHarness 51 · 手型与定位</title>
<style>body{max-width:1190px;margin:auto;padding:3vw;background:#101a28;color:#ebf1f7;font:16px/1.65 system-ui,"Microsoft YaHei"}small,strong{color:#6ce2ce}p{color:#c4d5e2}b{color:#ffc17c}button,select{cursor:pointer;background:#243c53;color:white;border:1px solid #526b83;border-radius:7px;padding:7px 10px;font:inherit;margin:3px}button.on{background:#6ce2ce;color:#0a252f}section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}article{background:#1b2c40;border-radius:12px;padding:14px;margin-top:14px}img{width:100%;display:block;border-radius:8px}h1,h2{margin:4px 0} @media(max-width:680px){section{grid-template-columns:1fr}}</style>
<small>EDGEHARNESS / 51　 ·　 ORIN · MUJOCO</small><h1>先看手型，再看位置</h1>
<p>标准位置测试三种模型输出。棉花糖另有等时对照和固定手型的三视角校正。五件商品为几何替身，棉花糖为厨房原始刚体资产。所有相机同步，前两项实验只用图像记录结果。</p>
<select id=kind><option>01　千问手型 · 标准位置</option><option>02　棉花糖 · 起始手型对照</option><option>03　棉花糖 · 定位对照</option></select>
<select id=choice></select><div id=panels></div>
<p>握持验收要求提起 100 ± 10 mm，末段至少 39/41 次拇指与其他手指同时接触，手不碰桌，物理穿透小于 4 mm。空手筛查另排除不同手指之间超过 1 mm 的穿透。未进入提起阶段时不计保持。</p>
<script>const [bench,matched,feedback]="""+json.dumps([a,b,h],ensure_ascii=False)+""";
const $=id=>document.getElementById(id),kind=$('kind'),choice=$('choice'),panels=$('panels');
const names=['铅笔 8 mm','口红 20 mm','棉花糖 31.3 mm','胶棒 35 mm','饮料罐 66 mm','牛奶盒 70 mm'];
function setup(){choice.replaceChildren();const k=kind.selectedIndex;choice.hidden=k==1;
(k==0?names:['0','-12','12','-7','6']).forEach((n,i)=>choice.add(new Option(n+(k?' mm':''),k?n:i)));choice.selectedIndex=2;draw()}
function draw(){panels.replaceChildren();const k=kind.selectedIndex;
for(const a of (k==0?bench.filter(r=>r.l>0&&r.c==choice.value):k==1?matched.filter(r=>r.c==2):feedback.filter(r=>r.dx==choice.value))){
 const r=a.result||a, el=document.createElement('article');panels.append(el);
 const title=k==0?['','直接角度','指组与开度','通用 Skill'][a.l]:({neutral:'全张开等待 250 ms',as_is:'预成形 250 ms',no_wait:'全张开直接接近',fixed:'固定动作',visual:'三视角规则校正'})[a.mode];
 const invalid=a.air&&a.air.cross_mm< -1;
 const label=invalid?'空手指间穿透':!r.valid?'接触异常':!r.lift?'未建立对向接触':r.ok?'通过':'未通过保持验收';
 function display(i){let v=a.frames[i];el.innerHTML='<h2>'+title+'　'+(label==='通过'?'<strong>通过</strong>':'<b>'+label+'</b>')+'</h2>'+(a.text?'<p>模型输出　'+a.text+'　·　空手末态拇食指间隙 '+a.air.gap+' mm</p>':'')+'<div></div><section>'+v.img.map((u,j)=>'<div><small>'+['斜视','俯视','侧视'][j]+'</small><img src="'+u+'"></div>').join('')+'</section><p>模拟 '+v.t+' ms　·　物体升高 '+v.truth[0]+' mm　·　接触 '+(v.truth[1].map(x=>({tf:'拇指',if:'食指',mf:'中指',rf:'无名指',lf:'小指',arm:'掌部'})[x]).join('、')||'无')+'</p><small>整段最大穿透 '+r.pen+' mm　·　'+(r.lift?'保持最低高度 '+r.minz+' mm　·　对向接触 '+r.hold+'/41':'未提起')+'</small>';
 a.frames.forEach((f,j)=>{const btn=document.createElement('button');btn.textContent=({start:'开始',near:'就位',close:'闭合',up:'提腕',hold:'保持'})[f.stage];btn.className=i==j?'on':'';btn.onclick=()=>display(j);el.querySelector('div').append(btn)})}
 display(a.frames.length-1)
}}
kind.onchange=setup;choice.onchange=draw;setup()
</script></html>"""
Path('EdgeHarness-51.html').write_text(html,encoding='utf8')
import subprocess
subprocess.run(['node','--check'],input=html.split('<script>')[1].split('</script>')[0].encode(),check=True)

