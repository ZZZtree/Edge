from pathlib import Path
import base64,json,html,statistics
esc=html.escape
def read(p):return json.loads(p.read_text(encoding='utf8'))
def content(p):return read(p)['response']['choices'][0]['message']['content']
def img(p):return '<img src="data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()+'">'
out="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>千问 · RGB 闭环</title><style>body{background:#101b29;color:#e5effa;font:16px/1.7 Microsoft YaHei,sans-serif;max-width:1050px;margin:auto;padding:3vw}h2,b{color:#72e4cc}article{background:#1d2e42;margin:14px 0;padding:18px;border-radius:14px;display:grid;grid-template-columns:46% auto;gap:20px}img{width:100%;border-radius:9px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.65 Consolas,monospace;color:#c2d3e9}details{margin:15px 0}summary{cursor:pointer}h1{font-size:28px} @media(max-width:690px){article{display:block}}</style><small>JETSON AGX ORIN　 /　 QWEN3.5-9B Q4_K_M　 /　 MuJoCo</small><h1>把红色方块放到绿色方块上面</h1><p>逐步展示输入给模型的 RGB 原图、原始 JSON 输出和独立验收。每段技能完成后暂停物理仿真，再发起一次判决。模型没有收到仿真坐标或下一步标准答案。技能由场景控制器定位与执行。系统只允许符合本题预期的动作通过，答错即停，不代替模型纠正。</p>"""
for name,title in [('ninth','09　RGB + 二维位置关系 + 接触信号 + 已执行动作'),('eighth','08　RGB + 像素中位数 + 接触信号 + 已执行动作'),('seventh','07　RGB + 图像颜色像素中位数 + 已执行动作'),('sixth','06　精简提示词 + 已执行动作 + RGB'),('fifth','05　强调接触确认'),('fourth','04　计划 + 已确认动作 + RGB'),('first','01　计划 + 已发指令 + RGB'),('second','02　取消计划长度上限，输出截断'),('third','03　只给当前图像和目标，不给历史')]:
 d=Path(name)
 if not (d/'plan.json').exists():continue
 out+=f'<h2>{title}</h2><details><summary>查看本轮系统前缀</summary><pre>'+esc((d/'prefix.txt').read_text())+'</pre></details>'
 for tag in ['plan','judge0','judge1','retry','judge2','judge3','judge4','judge5','failed_lift','failed_transfer','rollback','unconfirmed_lift']:
  p=d/(tag+'.json')
  if not p.exists():continue
  a=read(p)
  title={'plan':'初始计划','retry':'抬升未执行，重新判决','failed_lift':'反事实 · 声称已抬升，仍在桌面','failed_transfer':'反事实 · 仍是初始画面','rollback':'反事实 · 仍是初始画面','unconfirmed_lift':'反事实 · 已抬升，确认历史滞后'}.get(tag,tag)
  out+='<article>'+img(d/a['image'])+f'<div><b>{title}　{a["seconds"]:.3f} s</b><pre>'+esc(content(p))+'</pre>'
  if tag.startswith('judge'):
   i=int(tag[-1])
   ref=['grasp_red','lift','move_above_green','lower','release','done'][i]
   out+='独立验收　'+('通过' if json.loads(content(p))['next']==ref else '不通过，应为 '+ref)
  out+='<details><summary>实际输入文本</summary><pre>'+esc(a['input'])+'</pre></details></div></article>'
 print(name,[(x.stem,content(x)[:120]) for x in sorted(d.glob('judge*.json'))])
Path('Qwen_RGB.html').write_text(out,encoding='utf8')




