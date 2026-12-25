import base64,json
from pathlib import Path
base=Path(__file__).parent;d=base/'runs/20261220-skill49'
def rows(n):return list(map(json.loads,(d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()))
def src(p):return 'data:image/'+('png' if p.suffix=='.png' else 'jpeg')+';base64,'+base64.b64encode(p.read_bytes()).decode()
data=rows('views')+[json.loads((d/'dual.json').read_text())]
for r in data:
 for a in r['history']:
  import math
  p=a['boxes'][1];q=r['history'][0]['boxes'][1];span={'direct0':480,'direct1':430,'direct2':360,'dual':550}[r['tag']]
  a['xy']=round(math.hypot(p[0]+p[2]-q[0]-q[2],p[1]+p[3]-q[1]-q[3])*span/540,1) if p and q else None
  a['imgs']=[src(d/r['tag']/f"{a['t']}_{j}.jpg") for j in range(3)]
html="""<!DOCTYPE html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>EdgeHarness 49 · 三视角回放</title>
<style>body{background:#101a29;color:#f1f4f9;margin:0 auto;max-width:1240px;font:16px/1.6 system-ui,'Microsoft YaHei';padding:3vw}small,b{color:#6de2ca}h1,h2{margin:8px 0}p{color:#c3cfe1}section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}article{background:#1c2c40;padding:12px;border-radius:10px}img{width:100%;display:block;border-radius:6px}button,select{background:#203951;color:white;border:1px solid #506879;border-radius:6px;font:inherit;padding:6px;margin:4px}button{cursor:pointer}input[type=range]{width:100%;accent-color:#59d9bd}canvas{width:100%;display:block}b{font-size:19px}label{display:inline-block;margin:6px}.num{font-variant-numeric:tabular-nums} @media(max-width:700px){section{grid-template-columns:1fr}article{padding:6px}}</style>
<small>EDGEHARNESS　 /　49　　ORIN · MUJOCO</small><h1>抓、握、捏 · 三视角回放</h1>
<p>单手使用千问在要求必须输出参数时给出的手型，三件均为五指半弯、对掌 45°、同步。腕部轨迹由测试台提供。双臂为独立成功对照。时间以仿真为准。</p>
<select id="pick"><option>糖浆瓶 · 单手</option><option>铝箔盒 · 单手</option><option>棉花糖 · 单手</option><option>糖浆瓶 · 双臂对照</option></select>
<button id="back">上一帧</button><button id="play">播放</button><button id="next">下一帧</button><label><input type=checkbox id="mask" checked>可见区域框</label>
<section><article>斜视 · 接近方向<canvas width=360 height=270></canvas></article><article>俯视 · 可见框平移 <small id="shift"></small><canvas width=360 height=270></canvas></article><article>侧视 · 高度变化<canvas width=360 height=270></canvas></article></section>
<input type=range min=0 value=10 id="bar">
<section class=num><article>仿真时间 / 阶段<br><b id="clock"></b></article><article>接触部位<br><b id="touch"></b></article><article>侧视估计 / 仿真真值<br><b id="height"></b></article></section>
<p id="status"></p><p>框来自 MuJoCo 可见物体分割，受手部遮挡影响。侧视数值按可见框中心移动估算，真值按物体坐标原点计算，单位 mm。仅用框重叠无法判断是否抓牢。双臂对照的接触按左右手统计。</p>
<h2>空手动作对照</h2><p>切换不同描述，查看模型输出的末态。指端间隙取拇指和食指末端碰撞几何的距离。</p>"""
for l,title in [(1,'只给动作名称'),(2,'增加动作描述'),(3,'明确指定手指')]:
 html+='<h3>'+title+'</h3><section>'
 for r in rows('air'):
  if r['level']!=l:continue
  a=next(x for x in rows('intent') if x['case']==r['case'] and x['level']==l)
  html+=f"""<article><small>{a['user']}</small><img src="{src(d/('air'+str(r['pose'])+'.png'))}">{a['raw']}<br>拇食指间隙 {r['gaps'][0]} mm</article>"""
 html+='</section>'
html+='<script>const runs='+json.dumps(data,ensure_ascii=False)+""";
const $=id=>document.getElementById(id),bar=$('bar'),p=$('pick'),can=[...document.querySelectorAll('canvas')];
let timer=null,rev=0;
function draw(){const r=runs[p.selectedIndex],h=r.history;bar.max=h.length-1;const a=h[+bar.value],token=++rev;
 const ims=can.map((_,j)=>{const im=new Image();im.src=a.imgs[j];return im});
 Promise.all(ims.map(i=>i.decode())).then(()=>{if(token!==rev)return;
 can.forEach((c,j)=>{let ctx=c.getContext('2d');ctx.drawImage(ims[j],0,0);const box=a.boxes[j];if(box&&$('mask').checked){let [x,y,u,v]=box;ctx.strokeStyle='#3cf5be';ctx.lineWidth=1.5;ctx.strokeRect(x,y,u-x,v-y)}});
 const t=a.t,dual=p.selectedIndex==3,phase= t<(dual?1600:400)?'接近':t<(dual?3375:1000)?'闭合':t<(dual?4950:1500)?'提腕':'保持';
 $('clock').textContent=(t/1000).toFixed(3)+' s · '+phase;
 $('touch').textContent=a.fingers.map(k=>({tf:'拇指',if:'食指',mf:'中指',rf:'无名指',lf:'小指',arm:'掌部',l:'左手',r:'右手'})[k]).join('、')||'无';
 $('shift').textContent=a.xy==null?'不可见':a.xy+' mm';
 $('height').textContent=(a.image_dz??'不可见')+' / '+a.z+' mm';
 $('status').textContent=['瓶身受力后倾倒，1.3 秒采样时已脱手。','手部碰桌，物体发生穿透。该次结果不能用于精确力学评估。','物体留在桌面，短暂双指接触没有形成稳定捏持。','参考双臂夹持并抬起。这里没有使用千问生成的单手动作。'][p.selectedIndex]+(a.desk?'　当前有手桌接触。':'');
 });}
function stop(){clearTimeout(timer);timer=null;$('play').textContent='播放'}
function tick(){draw();let h=runs[p.selectedIndex].history,i=+bar.value;if(i==h.length-1){stop();return}timer=setTimeout(()=>{bar.value=i+1;tick()},h[i+1].t-h[i].t)}
$('play').onclick=()=>{if(timer){stop();return}if(bar.value==bar.max)bar.value=0;$('play').textContent='暂停';tick()};
bar.oninput=()=>{stop();draw()};p.onchange=()=>{stop();bar.value=0;draw()};$('mask').onchange=draw;
$('next').onclick=()=>{stop();bar.stepUp();draw()};$('back').onclick=()=>{stop();bar.stepDown();draw()};draw();
</script></html>"""
(base/'EdgeHarness-49.html').write_text(html,encoding='utf8')
