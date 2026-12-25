from pathlib import Path
import json,base64
base=Path(__file__).resolve().parent
d=base/'runs/20261220-skill48'
def rows(n):return list(map(json.loads,(d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()))
def pic(n):
 return '<img alt="'+n+'" src="data:image/png;base64,'+base64.b64encode((d/(n+'.png')).read_bytes()).decode()+'">'
html="""<!DOCTYPE html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>EdgeHarness 48 · 灵巧手实测</title>
<style>body{margin:auto;padding:4vw;max-width:1140px;background:#0d1724;color:#e8edf4;font:16px/1.65 'Microsoft Yahei',sans-serif}strong,small{color:#6de0cf}p{color:#b6c6db}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:14px}article{background:#17283a;border-radius:14px;padding:14px}img{width:100%;border-radius:8px;display:block;margin:10px 0}button{border:1px solid #57728a;background:none;color:#eee;border-radius:9px;padding:10px;cursor:pointer;margin:4px}button.on{color:#113333;background:#6de0cf}b{float:right;font-size:14px}h2{margin-top:40px}.fail{color:#f4b08c}.pass{color:#6de0cf}em{font-style:normal;color:#ddd}h1{line-height:1.3}</style>
<small>EDGEHARNESS  /  48　 ·　 ORIN　 /　 MUJOCO</small><h1>从单指控制到物品抓取</h1>
<p>右手掌面视角，腕部方向固定。点击切换指令和输出方式。判定只覆盖指形、V 字分离及 OK 指端间隙，不评价整个手势的朝向。图像用末态关节角重建，隐藏背景。橙色为拇指，蓝色为食指。</p>"""
buttons='';panels=''
for l,label in [(4,'手势名 · 伸弯'),(1,'手势名 · 角度'),(5,'逐指说明 · 伸弯'),(2,'逐指说明 · 角度')]:
 subset=[a for a in rows('poses') if a['level']==l]
 buttons+=f'<button onclick="show({l})" id="b{l}">{label}　{sum(a["check"] for a in subset)}/8</button>'
 panels+=f'<section id="s{l}">'
 for a in subset:
  c=a['case'];title=['张开','握拳','点赞','指向','胜利 V','电话','OK','数字三'][c]
  cap=next(x for x in rows('gesture' if l<3 else 'objects') if x['level']==l and x['case']==c)
  panels+='<article><b class="'+('pass">通过' if a['check'] else 'fail">未通过')+'</b>'+title+pic('front'+str(a['pose']))+'<small>'+cap["user"]+'</small><br>'+cap['raw']+'</article>'
 panels+='</section>'
html+=buttons+panels+"""<script>function show(i){for(const j of [1,2,4,5]){document.querySelector('#s'+j).style.display=i==j?'grid':'none';document.querySelector('#b'+j).className=i==j?'on':''}}show(4)</script>
<h2>物品实测 · 自动读取双侧接触</h2><p>固定的双臂轨迹执行接近和夹持。千问选择下一步，控制器校验动作。下方依次为初态、合拢、保持或恢复状态。首次自由规划三件日用品均未通过，以下展示加入接触检查后的独立实验。</p>"""
for r in rows('guarded'):
 c=r['case'];name=['带盖糖浆瓶','铝箔盒','棉花糖','方块对照'][c]
 desc='未通过' if not r['ok'] else '稳定保持'
 html+='<h3>'+name+'　<small>'+desc+'</small></h3><section>'
 for tag in ['start','close','hold','reopen']:
  key=f'guard{c}_{tag}'
  if (d/(key+'.png')).exists():html+=pic(key)
 html+='</section><p>模型输出　'+' → '.join(x['raw'] for x in rows('guarded_steps') if x['case']//10==c)
 if r['ok']:html+=f'　·　高度变化 {r["min_mm"]:.1f}–{r["max_mm"]:.1f} mm　·　双侧接触 {r["hold"]}/100'
 if r.get('contact')==[]:html+='　·　没有双侧接触，终止抬升并张开。'
 html+='</p>'
html+='<h2>OK 手势的离散搜索对照</h2><section><article>千问按手势名称输出'+pic('front12')+'</article><article>控制器搜索后的指尖接近姿态'+pic('front99')+'</article></section><p>搜索结果指端碰撞表面间距 1.89 mm，仅证明几何上能靠近，不能证明接触、成环或稳定捏持。</p></html>'
(base/'EdgeHarness-48.html').write_text(html,encoding='utf8')
