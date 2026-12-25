import json,base64,statistics,collections
from pathlib import Path
p=Path(__file__).parent
d=p/'runs/20261220-skill50'
def rows(n):return list(map(json.loads,(d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()))
groups=['fixed','rule','servo','model','simple','hybrid','testfixed','testservo','testhybrid','confirm','testconfirm','soft']
data={}
for group in groups:
 a=rows(group)
 assert len(a)==(4 if group=='soft' or group.startswith('test') else 9)
 print(group,len(a),sum(r['ok'] for r in a),collections.Counter(r['reason'] for r in a))
 for r in a:
  assert not r['ok'] or (r['hold']>=39 and 90<=r['minz']<=r['maxz']<=110 and r['pen']<=4)
  if r['c']==2:print(r['dx'],r['reason'],r['minz'],r['maxz'],r['hold'],r['pen'])
  for v in r['frames']:
   v['img']=['data:image/jpeg;base64,'+base64.b64encode((d/(v['tag']+'_'+str(j)+'.jpg')).read_bytes()).decode() for j in range(3)]
  data[(group+r['policy'] if group=='soft' else group)+'_'+str(r['c'])+'_'+str(r['dx'])]=r
for name in ['requests','simple_steps','hybrid_steps','confirm_steps']:
 a=rows(name)
 print(name,len(a),statistics.median(r['ms'] for r in a[1:]),collections.Counter(r['raw'] for r in a))
html="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>EdgeHarness 50 · 单手闭环对照</title><style>
body{background:#101927;color:#eff5fc;font:16px/1.6 system-ui,"Microsoft YaHei";max-width:1180px;margin:auto;padding:3vw}small,strong{color:#71e4cc}p{color:#bdd0e4}button,select{color:#ebf3ff;background:#21405c;border:1px solid #476078;border-radius:6px;padding:7px;font:inherit;margin:3px;cursor:pointer}section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}article{padding:14px;background:#1b2d42;border-radius:10px;margin:10px 0}img{width:100%;display:block;border-radius:6px}h1,h2{margin:4px 0}b{color:#f9cb85}button.on{color:#101927;background:#71e4cc} @media(max-width:680px){section{grid-template-columns:1fr}}
</style><small>EDGEHARNESS　/　50　 ·　 ORIN · MUJOCO</small><h1>单手闭环 · 同场景对照</h1>
<p>同一物品与横向偏差，比较不同动作选择方式。点击阶段切换三个同步视角。各组按动作节点展示，模拟时间可能不同。</p>
<select id=scene></select><select id=method></select><div id=panels></div>
<p>验收要求最后 200 ms 物体高度变化保持在 90–110 mm，至少 39/41 次拇指与其他手指同时接触，手无碰桌且最大几何穿透小于 4 mm。松指扰动在试提高度达标前触发。提前终止时显示停止节点，未完成保持验收。</p>
<p>位置来自仿真分割，侧视按可见框中心估高，物理真值单独显示。千问接收文本观测，未接收图像。规则组的修正由控制器执行。分工组中定位与合指由控制器负责，千问只参与验抓和抬升中判断。</p>
<script>const data="""+json.dumps(data,ensure_ascii=False)+""";
const scene=document.querySelector('#scene'),method=document.querySelector('#method'),panels=document.querySelector('#panels');
const methods={fixed:'固定动作',rule:'规则 · 对齐与接触检查',servo:'规则 · 增加高度补偿',model:'千问逐步选择',simple:'千问简短提示',hybrid:'千问与控制器分工',confirm:'千问二选一'};
const labels={start:'初始',align:'对齐',near:'接近',close:'合指',adjust:'加深',half:'试提',up:'提腕',correct:'高度补偿',hold:'保持',open:'松开'};
const reason={finished:'完成轨迹',release:'松开',blocked:'拦截',abstain:'停止','slip or stop':'中途停止','invalid geometry':'接触异常','unsafe approach':'接近异常'};
for(const i of [2,0,1])for(const x of (i===2?[-12,0,12,-17,-7,6,15]:[-12,0,12]))scene.add(new Option(['糖浆瓶','铝箔盒','棉花糖'][i]+'　'+x+' mm'+(![-12,0,12].includes(x)?' · 新位置':''),i+'_'+x));
for(const x of [0,12])scene.add(new Option('棉花糖　'+x+' mm · 松指扰动','2_'+x));function draw(){panels.replaceChildren();for(const k of ['fixed',method.value]){
 const a=data[(scene.selectedOptions[0].text.includes('新位置')?'test':scene.selectedOptions[0].text.includes('扰动')?'soft':'')+k+'_'+scene.value],el=document.createElement('article');panels.append(el);
 function frame(i){let v=a.frames[i];el.innerHTML='<h2>'+methods[k]+'　'+(a.ok?'<strong>通过</strong>':'<b>未通过 · '+reason[a.reason]+'</b>')+'</h2><div class=buttons></div><section>'+v.img.map((u,j)=>'<div><small>'+['斜视','俯视','侧视'][j]+'</small><img src="'+u+'"></div>').join('')+'</section><div>仿真 '+v.sim_ms+' ms　·　侧视估高 '+(v.delta??'遮挡')+' mm　·　真值 '+v.true_z+' mm　·　拇食指间距 '+v.gap+' mm　·　接触 '+(v.contacts.map(t=>({tf:'拇',if:'食',mf:'中',rf:'环',lf:'小',arm:'掌'})[t]).join('、')||'无')+'</div><small>动作记录　'+(a.choices.map(o=>o.selected).join(' → ')||'按固定轨迹执行')+'</small>';
 a.frames.forEach((s,j)=>{const btn=document.createElement('button');btn.textContent=labels[s.stage];btn.className=i===j?'on':'';btn.onclick=()=>frame(j);el.querySelector('.buttons').append(btn)})}
 frame(a.frames.length-1)
}}
function populate(){method.replaceChildren();for(const k of (scene.selectedOptions[0].text.includes('新位置')?['servo','hybrid','confirm']:scene.selectedOptions[0].text.includes('扰动')?['servo']:['servo','rule','model','simple','hybrid','confirm']))method.add(new Option(methods[k],k));draw()}
scene.onchange=populate;method.onchange=draw;populate()
</script></html>"""
(p/'EdgeHarness-50.html').write_text(html,encoding='utf8')
import subprocess
subprocess.run(['node','--check'],input=html.split('<script>')[1].split('</script>')[0].encode(),check=True)

